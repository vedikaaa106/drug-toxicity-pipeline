"""Add the quality flags (drug_in_text, needs_review) to prediction files made BEFORE the drugtox package,
so nothing has to be re-extracted. Works with the old src/ layout or the new package (stdlib only).

  python backfill_flags.py --pred outputs/pred_10k.jsonl --abstracts data/abstracts_10k.jsonl --out outputs/pred_10k_flagged.jsonl
  python backfill_flags.py --pred outputs/pred_gold.jsonl --abstracts data/abstracts_gold.jsonl --out outputs/pred_gold_flagged.jsonl

Optional: --prompt-sha <12 chars> stamps rows that lack one (get it with:
  python -c "from drugtox.prompts import prompt_sha; print(prompt_sha())"  after pasting your frozen prompt into drugtox/prompts.py).
The original file is never modified."""
import argparse
import difflib
import json
import re


def norm_ws(s):
    return re.sub(r"\s+", " ", s or "").strip().lower()


def term_in_text(term, text):
    t, tx = norm_ws(term), norm_ws(text)
    if not t or not tx:
        return False
    if t in tx:
        return True
    base = re.sub(r"\s*\(.*?\)", "", t).strip()
    if base and base in tx:
        return True
    toks = re.findall(r"[a-z0-9\-\+]+", tx)
    n = max(1, len(base.split()))
    grams = {" ".join(toks[i:i + n]) for i in range(max(0, len(toks) - n + 1))}
    return any(difflib.SequenceMatcher(None, base, g).ratio() >= 0.85 for g in grams)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pred", required=True)
    ap.add_argument("--abstracts", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--prompt-sha", default=None)
    a = ap.parse_args()
    ab = {}
    for l in open(a.abstracts, encoding="utf-8"):
        if l.strip():
            r = json.loads(l)
            ab[r["pmid"]] = r
    n_rows = n_rec = n_flag = n_nodrug = n_missing = 0
    with open(a.out, "w", encoding="utf-8") as f:
        for l in open(a.pred, encoding="utf-8"):
            if not l.strip():
                continue
            row = json.loads(l)
            n_rows += 1
            src = ab.get(row["pmid"])
            if a.prompt_sha and not row.get("prompt_sha"):
                row["prompt_sha"] = a.prompt_sha
            if src is None:
                n_missing += 1
            else:
                text = f'{src.get("title", "")} {src.get("abstract", "")}'
                for r in row.get("records", []):
                    ins = term_in_text(r["drug"], text)
                    r["drug_in_text"] = ins
                    r["needs_review"] = not (bool(r.get("evidence_verified")) and ins)
                    n_rec += 1
                    n_flag += r["needs_review"]
                    n_nodrug += not ins
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"{n_rows} papers, {n_rec} records | flagged needs_review: {n_flag} ({100 * n_flag / max(n_rec, 1):.1f}%) "
          f"| drug not in text: {n_nodrug} | papers without abstract found: {n_missing}")


if __name__ == "__main__":
    main()
