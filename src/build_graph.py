"""Step 5: build the drug-toxicity knowledge graph from extraction output.

  python src/build_graph.py --pred outputs/pred_10k.jsonl --out outputs/graph
  python src/build_graph.py --pred outputs/pred_10k.jsonl --query-drug acetaminophen

Chain per record: Drug -> Target/Gene -> Mechanism(category) -> Organ -> Toxicity (+ direct Drug -> Toxicity).
Edges carry the supporting PMIDs; weight = number of distinct papers. Only evidence-verified,
non-negated records are used unless --include-unverified is set."""
import argparse
import csv
import json
from collections import defaultdict
import networkx as nx
from normalise import mechanism_categories, norm_drug, tox_category


def build(pred_rows, include_unverified=False, min_papers=1):
    G = nx.DiGraph()
    edges = defaultdict(lambda: {"pmids": set(), "texts": []})

    def node(label, ntype):
        if label and label not in G:
            G.add_node(label, type=ntype)
        return label

    def edge(a, b, rel, pmid, text=None):
        if not a or not b:
            return
        e = edges[(a, b, rel)]
        e["pmids"].add(pmid)
        if text and text not in e["texts"] and len(e["texts"]) < 3:
            e["texts"].append(text)

    for row in pred_rows:
        if not row.get("parse_ok"):
            continue
        pmid = row["pmid"]
        for r in row["records"]:
            if r["negated"] or not (r["evidence_verified"] or include_unverified):
                continue
            drug = node(norm_drug(r["drug"]), "Drug")
            if not drug:
                continue
            genes = [node(g.strip(), "Gene/Protein") for g in r["target_or_gene"]]
            mechs = [node(c, "Mechanism") for c in mechanism_categories(r["mechanism_or_pathway"])]
            organ = node((r["organ_or_system"] or "").strip().title() or None, "Organ")
            tox = node(tox_category(r["toxicity"]), "Toxicity")
            for g in genes:
                edge(drug, g, "TARGETS", pmid)
            for m in mechs:
                edge(drug, m, "VIA_MECHANISM", pmid, r["mechanism_or_pathway"])
                for g in genes:
                    edge(g, m, "IN_MECHANISM", pmid)
                edge(m, organ, "AFFECTS", pmid)
            if not mechs:
                edge(drug, organ, "AFFECTS", pmid)
            edge(organ, tox, "SHOWS", pmid)
            edge(drug, tox, "CAUSES", pmid)

    for (a, b, rel), e in edges.items():
        if len(e["pmids"]) >= min_papers:
            G.add_edge(a, b, relation=rel, weight=len(e["pmids"]),
                       pmids="; ".join(sorted(e["pmids"])[:20]), examples=" | ".join(e["texts"]))
    G.remove_nodes_from([n for n in list(G) if G.degree(n) == 0])
    return G


def export(G, prefix):
    nx.write_graphml(G, prefix + ".graphml")
    with open(prefix + "_edges.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["source", "relation", "target", "n_papers", "pmids", "examples"])
        for a, b, d in sorted(G.edges(data=True), key=lambda x: -x[2]["weight"]):
            w.writerow([a, d["relation"], b, d["weight"], d["pmids"], d["examples"]])
    with open(prefix + "_nodes.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["node", "type", "degree"])
        for n, d in G.nodes(data=True):
            w.writerow([n, d["type"], G.degree(n)])
    try:
        from pyvis.network import Network
        colors = {"Drug": "#4c78a8", "Gene/Protein": "#54a24b", "Mechanism": "#f58518",
                  "Organ": "#b279a2", "Toxicity": "#e45756"}
        net = Network(height="850px", width="100%", directed=True, cdn_resources="in_line")
        for n, d in G.nodes(data=True):
            net.add_node(n, label=n, color=colors.get(d["type"], "#999"), title=d["type"])
        for a, b, d in G.edges(data=True):
            net.add_edge(a, b, title=f'{d["relation"]} ({d["weight"]} papers)', value=d["weight"])
        net.write_html(prefix + ".html")
    except ImportError:
        print("pyvis not installed -> skipped interactive HTML (pip install pyvis)")


def query_drug(G, drug, top=8):
    d = norm_drug(drug)
    if d not in G:
        print(f"'{d}' not in graph")
        return
    print(f"\n== {d} ==")
    for rel in ("VIA_MECHANISM", "TARGETS", "CAUSES"):
        rows = sorted(((G[d][t]["weight"], t) for t in G[d] if G[d][t]["relation"] == rel), reverse=True)[:top]
        print(f"{rel}: " + (", ".join(f"{t} ({w})" for w, t in rows) or "-"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pred", required=True)
    ap.add_argument("--out", default="outputs/graph")
    ap.add_argument("--include-unverified", action="store_true")
    ap.add_argument("--min-papers", type=int, default=1)
    ap.add_argument("--query-drug", default=None)
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(a.pred, encoding="utf-8") if l.strip()]
    G = build(rows, a.include_unverified, a.min_papers)
    types = defaultdict(int)
    for _, d in G.nodes(data=True):
        types[d["type"]] += 1
    print(f"graph: {G.number_of_nodes()} nodes {dict(types)} | {G.number_of_edges()} edges")
    if a.query_drug:
        query_drug(G, a.query_drug)
    else:
        export(G, a.out)
        print(f"wrote {a.out}.graphml / _edges.csv / _nodes.csv / .html")


if __name__ == "__main__":
    main()
