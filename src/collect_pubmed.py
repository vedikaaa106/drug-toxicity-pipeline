"""Step 2: collect PubMed abstracts.

  python src/collect_pubmed.py --gold --email you@x.com --api-key KEY        # the 46 gold abstracts
  python src/collect_pubmed.py --target 10000 --email you@x.com --api-key KEY  # ~10k for the graph

Free NCBI API key: https://account.ncbi.nlm.nih.gov/settings/ (API Key Management).
Output is JSONL, resumable (re-run the same command to continue), and gold PMIDs are excluded
from the large set so the benchmark stays untouched."""
import argparse
import json
import math
import os
import sys
from pubmed import esearch, fetch_records

# Extra well-known hepatotoxic drugs, added to the drugs found in your gold sheet.
EXTRA_DRUGS = [
    "halothane", "flutamide", "tolcapone", "felbamate", "dantrolene", "azathioprine", "tamoxifen",
    "leflunomide", "carbamazepine", "phenytoin", "sulfasalazine", "allopurinol", "nimesulide",
    "benzbromarone", "bromfenac", "ticlopidine", "lapatinib", "pazopanib", "regorafenib", "idelalisib",
    "terbinafine", "efavirenz", "nevirapine", "stavudine", "didanosine", "telithromycin", "isotretinoin",
    "methyldopa", "tacrine", "trovafloxacin", "doxorubicin", "paracetamol", "tigecycline", "sulfamethoxazole",
]
TOX = ('("hepatotoxicity"[Title/Abstract] OR "drug-induced liver injury"[Title/Abstract] OR '
       '"liver injury"[Title/Abstract] OR hepatotoxic*[Title/Abstract])')
MECH = ('(mechanism*[Title/Abstract] OR pathway*[Title/Abstract] OR "oxidative stress"[Title/Abstract] OR '
        'mitochondria*[Title/Abstract] OR apoptosis[Title/Abstract] OR metabolite*[Title/Abstract] OR '
        'immune[Title/Abstract])')


def build_query(drug, y0, y1, no_reviews):
    q = f'("{drug}"[Title/Abstract]) AND {TOX} AND {MECH} AND hasabstract[text] AND english[lang] AND {y0}:{y1}[dp]'
    if no_reviews:
        q += " NOT review[Publication Type]"
    return q


def load_jsonl(path):
    if not os.path.exists(path):
        return []
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", action="store_true", help="fetch only the gold-sheet abstracts")
    ap.add_argument("--target", type=int, default=10000)
    ap.add_argument("--out", default=None)
    ap.add_argument("--email", default=None)
    ap.add_argument("--api-key", default=os.environ.get("NCBI_API_KEY"))
    ap.add_argument("--year-from", type=int, default=2010)
    ap.add_argument("--year-to", type=int, default=2026)
    ap.add_argument("--no-reviews", action="store_true", help="exclude review articles")
    a = ap.parse_args()

    gold = json.load(open("data/gold_clean.json", encoding="utf-8"))
    gold_pmids = sorted({r["PMID"] for r in gold})

    if a.gold:
        out = a.out or "data/abstracts_gold.jsonl"
        recs = list(fetch_records(gold_pmids, a.api_key, a.email))
        with open(out, "w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        empty = [r["pmid"] for r in recs if len(r["abstract"]) < 100]
        missing = [p for p in gold_pmids if p not in {r["pmid"] for r in recs}]
        print(f"gold abstracts: {len(recs)}/{len(gold_pmids)} | empty/short: {empty} | not returned: {missing}")
        return

    out = a.out or "data/abstracts_10k.jsonl"
    done = {r["pmid"] for r in load_jsonl(out)}
    exclude = set(gold_pmids) | done
    drugs = sorted({r["Drug_norm"] for r in gold if r["is_standard_drug"]} | set(EXTRA_DRUGS))
    cap = math.ceil(a.target * 1.5 / len(drugs))
    print(f"{len(drugs)} drugs | up to {cap} PMIDs each | already have {len(done)}")

    per_drug = {}
    for i, d in enumerate(drugs, 1):
        try:
            ids = esearch(build_query(d, a.year_from, a.year_to, a.no_reviews), cap, a.api_key, a.email)
        except Exception as e:  # keep going if one query fails
            print(f"  ! {d}: {e}", file=sys.stderr)
            ids = []
        per_drug[d] = ids
        print(f"  [{i}/{len(drugs)}] {d}: {len(ids)} PMIDs")

    # round-robin so the final cut stays balanced across drugs
    order, owner, seen = [], {}, set(exclude)
    depth = max((len(v) for v in per_drug.values()), default=0)
    for k in range(depth):
        for d in drugs:
            if k < len(per_drug[d]) and per_drug[d][k] not in seen:
                seen.add(per_drug[d][k])
                order.append(per_drug[d][k])
                owner[per_drug[d][k]] = d

    need = a.target - len(done)
    cand = order[: int(need * 1.15) + 50]
    kept = 0
    with open(out, "a", encoding="utf-8") as f:
        for r in fetch_records(cand, a.api_key, a.email):
            if len(r["abstract"]) < 200 or r["pmid"] in exclude:
                continue
            r["query_drug"] = owner.get(r["pmid"])
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            f.flush()
            exclude.add(r["pmid"])
            kept += 1
            if kept >= need:
                break
    total = len(load_jsonl(out))
    print(f"done: added {kept}, file now has {total} abstracts -> {out}")
    if total < a.target:
        print("Fewer than target: widen --year-from, drop --no-reviews, or add drugs to EXTRA_DRUGS.")


if __name__ == "__main__":
    main()
