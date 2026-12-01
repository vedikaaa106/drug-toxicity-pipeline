"""Step 4: score predictions against the cleaned gold sheet.

  python src/evaluate.py --pred outputs/pred_gold.jsonl --subset dev
  python src/evaluate.py --pred outputs/pred_gold.jsonl --subset test --embed-model sentence-transformers/all-MiniLM-L6-v2

Matching is fuzzy because the gold text is free-form:
  drug       -> normalised name equal / near-equal
  target     -> recall of gold targets (substring or near-equal); gold 'null' counts as correct if we output none
  mechanism  -> similarity >= threshold (embeddings if --embed-model given, else lexical)
  toxicity   -> same canonical category OR similarity >= threshold
  organ      -> mentions liver/hepatic
Report dev and test separately; only tune prompts on dev."""
import argparse
import csv
import json
from collections import defaultdict
from normalise import norm_drug, tox_category, is_liver
from textutil import ratio, text_sim


def drug_match(a, b):
    na, nb = norm_drug(a), norm_drug(b)
    if not na or not nb:
        return False
    return na == nb or ratio(na, nb) >= 0.85 or (min(len(na), len(nb)) >= 5 and (na in nb or nb in na))


def target_match(g, p):
    g, p = g.lower().strip(), p.lower().strip()
    if not g or not p:
        return False
    return g == p or ratio(g, p) >= 0.8 or (min(len(g), len(p)) >= 3 and (g in p or p in g))


def make_sim(embed_name):
    if not embed_name:
        return text_sim, 0.35
    from sentence_transformers import SentenceTransformer, util
    model = SentenceTransformer(embed_name)
    cache = {}

    def emb(t):
        if t not in cache:
            cache[t] = model.encode(t, normalize_embeddings=True)
        return cache[t]

    return (lambda a, b: float(util.cos_sim(emb(a), emb(b)))), 0.60


def run_eval(gold, preds, sim, thr, include_nonstandard=False, only_verified=False):
    ignored = []  # non-standard "drugs" are ignored on BOTH sides (not scored as TP, FP or FN)
    if not include_nonstandard:
        ignored = [(g["PMID"], g["Drug"]) for g in gold if not g["is_standard_drug"]]
        gold = [g for g in gold if g["is_standard_drug"]]
    pmids = sorted({g["PMID"] for g in gold})
    have = [p for p in pmids if p in preds]
    gold = [g for g in gold if g["PMID"] in preds]

    pred_recs = {p: [r for r in preds[p] if not r["negated"] and (r["evidence_verified"] or not only_verified)]
                 for p in have}
    gpairs = {(g["PMID"], g["Drug_norm"]) for g in gold}
    ppairs = {(p, r["drug_norm"] or norm_drug(r["drug"])) for p in have for r in pred_recs[p]
              if not any(p == pm and drug_match(r["drug"], d) for (pm, d) in ignored)}
    tp_g = sum(any(pm == p and drug_match(d, q) for (p, q) in ppairs) for (pm, d) in gpairs)
    tp_p = sum(any(pm == p and drug_match(d, q) for (p, d) in gpairs) for (pm, q) in ppairs)
    prec = tp_p / len(ppairs) if ppairs else 0.0
    rec = tp_g / len(gpairs) if gpairs else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0

    cnt = defaultdict(float)
    details = []
    for g in gold:
        cands = [r for r in pred_recs[g["PMID"]] if drug_match(g["Drug"], r["drug"])]
        row = {"PMID": g["PMID"], "Drug": g["Drug"], "drug_found": bool(cands)}
        if cands:
            cnt["matched"] += 1
            gt, pt = g["Target_list"], [t for r in cands for t in r["target_or_gene"]]
            if not gt:
                cnt["null_n"] += 1
                ok = not pt
                cnt["null_ok"] += ok
                row["target"] = "null_ok" if ok else "null_violated"
            else:
                frac = sum(any(target_match(x, y) for y in pt) for x in gt) / len(gt)
                cnt["target_n"] += 1
                cnt["target_recall_sum"] += frac
                row["target"] = round(frac, 2)
            best = max([sim(g["Mechanism_or_Pathway"], r["mechanism_or_pathway"])
                        for r in cands if r["mechanism_or_pathway"]] or [0.0])
            cnt["mech_hit"] += best >= thr
            row["mech_sim"] = round(best, 2)
            gtox = g["Toxicity_list"] or [g["Toxicity"] or ""]
            tox_ok = False
            for gx in gtox:
                for r in cands:
                    if r["toxicity"] and (tox_category(gx) == tox_category(r["toxicity"]) or sim(gx, r["toxicity"]) >= thr):
                        tox_ok = True
            cnt["tox_hit"] += tox_ok
            row["tox_hit"] = tox_ok
            org_ok = any(is_liver(r["organ_or_system"]) for r in cands)
            cnt["organ_hit"] += org_ok
            row["organ_hit"] = org_ok
        details.append(row)

    m = max(cnt["matched"], 1)
    allp = [r for p in have for r in preds[p]]
    metrics = {
        "papers_evaluated": len(have), "papers_without_predictions": len(pmids) - len(have),
        "gold_pairs": len(gpairs), "pred_pairs": len(ppairs),
        "drug_precision": round(prec, 3), "drug_recall": round(rec, 3), "drug_f1": round(f1, 3),
        "on_matched_drugs": {
            "target_recall": round(cnt["target_recall_sum"] / cnt["target_n"], 3) if cnt["target_n"] else None,
            "target_null_agreement": round(cnt["null_ok"] / cnt["null_n"], 3) if cnt["null_n"] else None,
            "mechanism_hit_rate": round(cnt["mech_hit"] / m, 3),
            "toxicity_hit_rate": round(cnt["tox_hit"] / m, 3),
            "organ_accuracy": round(cnt["organ_hit"] / m, 3),
            "n_matched": int(cnt["matched"])},
        "evidence_unverified_rate": round(sum(not r["evidence_verified"] for r in allp) / len(allp), 3) if allp else None,
        "similarity_threshold": thr,
    }
    return metrics, details


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", default="data/gold_clean.json")
    ap.add_argument("--pred", required=True)
    ap.add_argument("--split", default="data/split.json")
    ap.add_argument("--subset", choices=["dev", "test", "all"], default="all")
    ap.add_argument("--embed-model", default=None)
    ap.add_argument("--threshold", type=float, default=None)
    ap.add_argument("--include-nonstandard", action="store_true")
    ap.add_argument("--only-verified", action="store_true", help="drop records whose evidence sentence is not verbatim")
    ap.add_argument("--out-prefix", default="eval/result")
    a = ap.parse_args()

    gold = json.load(open(a.gold, encoding="utf-8"))
    if a.subset != "all":
        keep = set(json.load(open(a.split))[a.subset])
        gold = [g for g in gold if g["PMID"] in keep]
    preds = {}
    for l in open(a.pred, encoding="utf-8"):
        if l.strip():
            r = json.loads(l)
            if r.get("parse_ok"):
                preds[r["pmid"]] = r["records"]
    sim, thr = make_sim(a.embed_model)
    thr = a.threshold if a.threshold is not None else thr
    metrics, details = run_eval(gold, preds, sim, thr, a.include_nonstandard, a.only_verified)
    print(json.dumps(metrics, indent=2))
    tag = f"{a.out_prefix}_{a.subset}"
    json.dump(metrics, open(tag + "_metrics.json", "w"), indent=2)
    with open(tag + "_details.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=sorted({k for d in details for k in d}))
        w.writeheader()
        w.writerows(details)
    print(f"saved {tag}_metrics.json and {tag}_details.csv (use the CSV for error analysis)")


if __name__ == "__main__":
    main()
