"""Single paper extraction & Knowledge Graph pipeline.

Usage:
  # By PMID (fetches title & abstract from PubMed automatically):
  python src/predict_paper.py --pmid 41516355

  # By direct text input:
  python src/predict_paper.py --title "..." --abstract "..."

  # Interactive mode (prompts you to paste text):
  python src/predict_paper.py --interactive
"""
import argparse
import json
import os
import sys

# Ensure src/ is on sys.path
sys.path.insert(0, os.path.dirname(__file__))

from extract import call_llm, extract_json, validate
from prompts import build_messages, prompt_sha
from build_graph import build, export, query_drug
from pubmed import fetch_records


def extract_single(title, abstract, pmid="custom_01", base_url="http://localhost:11434/v1", model="qwen2.5:7b-instruct"):
    cfg = {
        "base_url": base_url,
        "model": model,
        "api_key_env": None,
        "json_mode": False,
        "temperature": 0.0,
        "max_tokens": 900,
        "timeout": 300,
    }
    msgs = build_messages(title, abstract)
    text = call_llm(cfg, msgs)
    raw_json = extract_json(text)
    records = validate(raw_json, abstract)
    return {
        "pmid": str(pmid),
        "title": title,
        "abstract": abstract,
        "model": model,
        "prompt_sha": prompt_sha(),
        "parse_ok": True,
        "records": records,
    }


def print_chain(result):
    print("\n" + "=" * 80)
    print(f"PMID: {result['pmid']}")
    print(f"Title: {result['title']}")
    print("=" * 80)
    recs = result.get("records", [])
    if not recs:
        print("No drug-induced liver injury records identified in this text.")
        return

    print(f"\nExtracted {len(recs)} Causal Toxicity Chain(s):\n")
    for i, r in enumerate(recs, 1):
        drug = r.get("drug", "Unknown Drug")
        targets = ", ".join(r.get("target_or_gene", [])) or "None stated"
        mech = r.get("mechanism_or_pathway") or "Not stated"
        organ = r.get("organ_or_system") or "Liver"
        tox = r.get("toxicity") or "Hepatotoxicity"
        ev = r.get("evidence_sentence") or "None"
        verified = "VERIFIED" if r.get("evidence_verified") else "UNVERIFIED"

        print(f"  [Chain {i}]:")
        print(f"    DRUG:      {drug}")
        print(f"       │")
        print(f"       ▼")
        print(f"    TARGETS:   {targets}")
        print(f"       │")
        print(f"       ▼")
        print(f"    MECHANISM: {mech}")
        print(f"       │")
        print(f"       ▼")
        print(f"    ORGAN:     {organ}")
        print(f"       │")
        print(f"       ▼")
        print(f"    TOXICITY:  {tox}")
        print()
        print(f"    Verbatim Evidence ({verified}):")
        print(f"    \"{ev}\"")
        print("-" * 80)


def run_pipeline(title, abstract, pmid="input_paper", out_prefix="outputs/paper_graph", base_url="http://localhost:11434/v1", model="qwen2.5:7b-instruct"):
    print(f"Reading and analyzing text with {model}...")
    res = extract_single(title, abstract, pmid=pmid, base_url=base_url, model=model)
    print_chain(res)

    if res.get("records"):
        os.makedirs(os.path.dirname(out_prefix) or ".", exist_ok=True)
        G = build([res])
        export(G, out_prefix)
        html_file = os.path.abspath(out_prefix + ".html")
        print(f"\n>>> Knowledge Graph generated successfully!")
        print(f"    Interactive HTML Viewer: file:///{html_file.replace(os.sep, '/')}")
        print(f"    GraphML (for Cytoscape): {out_prefix}.graphml")
        print(f"    Edges CSV:               {out_prefix}_edges.csv")
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pmid", default=None, help="PubMed ID to auto-fetch title & abstract")
    ap.add_argument("--title", default="", help="Paper title")
    ap.add_argument("--abstract", default="", help="Paper abstract")
    ap.add_argument("--interactive", action="store_true", help="Prompt user for text in terminal")
    ap.add_argument("--out", default="outputs/paper_graph", help="Prefix for graph outputs")
    ap.add_argument("--base-url", default="http://localhost:11434/v1")
    ap.add_argument("--model", default="qwen2.5:7b-instruct")
    a = ap.parse_args()

    title, abstract, pmid = a.title, a.abstract, a.pmid or "custom_paper"

    if a.pmid:
        print(f"Fetching PMID {a.pmid} from PubMed E-utilities...")
        recs = list(fetch_records([str(a.pmid)]))
        if not recs:
            print(f"Error: Could not retrieve record for PMID {a.pmid}", file=sys.stderr)
            sys.exit(1)
        title = recs[0]["title"]
        abstract = recs[0]["abstract"]
    elif a.interactive:
        print("\n--- Enter Paper Details ---")
        title = input("Enter paper title (or press Enter to skip): ").strip()
        print("\nEnter or paste the abstract (type END on a new line when finished):")
        lines = []
        while True:
            line = input()
            if line.strip() == "END":
                break
            lines.append(line)
        abstract = " ".join(lines).strip()
        if not abstract:
            print("Error: Abstract cannot be empty.", file=sys.stderr)
            sys.exit(1)

    if not abstract:
        ap.print_help()
        sys.exit(1)

    run_pipeline(title, abstract, pmid=pmid, out_prefix=a.out, base_url=a.base_url, model=a.model)


if __name__ == "__main__":
    main()
