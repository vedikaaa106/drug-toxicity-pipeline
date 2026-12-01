# Drug-Toxicity Literature Mining & Knowledge Graph Pipeline

An enterprise-ready, privacy-preserving AI pipeline that extracts causal toxicity chains from scientific literature:
$$\text{Drug} \longrightarrow \text{Target / Gene} \longrightarrow \text{Mechanism} \longrightarrow \text{Organ} \longrightarrow \text{Toxicity}$$
and automatically compiles them into interactive Knowledge Graphs and structured data tables.

---

## ⚡ Quick Start for Company Users

### 1. Launch the Interactive Web UI
Open the browser-based dashboard to paste papers, search PMIDs, inspect causal chains, and explore interactive graphs:
```bash
streamlit run app.py
```
*(Access via browser at `http://localhost:8501`)*

### 2. Analyze a Single Paper via Command Line
Fetch and extract any paper directly from PubMed by PMID:
```bash
python src/predict_paper.py --pmid 41516355
```
Or paste custom title and abstract text:
```bash
python src/predict_paper.py --title "Troglitazone hepatotoxicity" --abstract "Troglitazone induces cholestasis by inhibiting the bile salt export pump (BSEP/ABCB11)..."
```

Outputs generated:
- **Terminal output**: Visual causal chain with verbatim text quotes.
- **Interactive Graph**: [outputs/paper_graph.html](outputs/paper_graph.html) (double-click to open in Chrome/Edge).
- **Edge Table**: `outputs/paper_graph_edges.csv` (opens in Excel).
- **Network File**: `outputs/paper_graph.graphml` (for Cytoscape, Gephi, or Neo4j).

---

## 🧬 What the System Extracts

Every paper is parsed into a verified 5-stage causal chain:

```
[ DRUG ]  ──────►  [ TARGET / GENE ]  ──────►  [ MECHANISM ]  ──────►  [ ORGAN ]  ──────►  [ TOXICITY ]
Acetaminophen      CYP2E1                     NAPQI depletion          Liver               Centrilobular Necrosis
                   (or null if none)          of glutathione
```

Each record contains:
- **`drug`**: Standard chemical entity name.
- **`target_or_gene`**: Specific biological target protein, receptor, or enzyme (explicitly `null` if the paper does not identify one).
- **`mechanism_or_pathway`**: Upstream cellular, mitochondrial, or metabolic pathway.
- **`organ_or_system`**: Standardized anatomical site (`Liver`, `Kidney`, `Heart`, etc.).
- **`toxicity`**: Specific pathological manifestation (e.g., `cholestasis`, `steatohepatitis`, `necrosis`).
- **`evidence_sentence`**: Exact verbatim quotation extracted from the text.
- **`evidence_verified`**: Algorithmic check ensuring the quote exists word-for-word in the abstract.
- **`needs_review`**: Automated flag triggering human-in-the-loop review if evidence is missing.

---

## 📊 Output Formats

| Format | File Location | Purpose | How to Use |
| :--- | :--- | :--- | :--- |
| **Interactive Graph** | `outputs/*.html` | Visual exploration of drug-target-toxicity clusters | Double click to open in any web browser. Zoom, drag nodes, search. |
| **Edge Table (CSV)** | `outputs/*_edges.csv` | Relational table of all causal hops | Open directly in Microsoft Excel, Pandas, or SQL databases. |
| **Node Table (CSV)** | `outputs/*_nodes.csv` | Metadata list of all entities and biological categories | Filter by entity type (`drug`, `target`, `mechanism`, `toxicity`). |
| **GraphML** | `outputs/*.graphml` | Enterprise graph database ingest | Import directly into Cytoscape, Gephi, or Neo4j. |
| **Raw JSONL** | `outputs/*.jsonl` | Complete provenance with prompt SHA hashes | Machine-readable records for automated data pipelines. |

---

## 🔒 Enterprise Privacy & Security

- **100% On-Premise / Local Inference**: Operates via local Ollama daemon (`qwen2.5:7b-instruct`).
- **Zero Data Leakage**: No confidential compounds, pre-patent abstracts, or internal trial notes are ever transmitted to third-party cloud APIs (OpenAI, Anthropic, Google).
- **Audit Provenance**: Every extracted fact is tagged with git commit `59c9a32` (tag `prompt-v1-frozen`) and prompt SHA `5ef0c4fa02fa`.

---

## 📈 Proven Accuracy & Verification Benchmarks

The system was evaluated against human toxicologist annotations (Gold Benchmark) and audited on raw PubMed literature:

| Metric | Score | Industry Benchmark Meaning |
| :--- | :--- | :--- |
| **Drug Precision (Test Set)** | **97.7%** | When the model extracts a toxic drug, it is correct 98 out of 100 times. |
| **Organ Accuracy** | **100.0%** | Zero organ misclassifications across all test papers. |
| **Target Null Agreement** | **100.0%** | Never hallucinates a target protein when the paper states none. |
| **Real-World Literature Precision** | **88.0%** | Empirical precision verified by manual audit of 50 uncurated PubMed abstracts. |
| **Parse Failure Rate** | **0.0%** | Strict JSON schema enforcement eliminates malformed outputs. |

*Detailed evaluation records: `eval/precision_check_50.csv`, `eval/miss_analysis_24.json`, `eval/manual_rating_20_pairs.csv`.*

---

## ⚙️ Batch Processing & Scaling (For Data Teams)

### 1. Requirements & Setup
```bash
pip install -r requirements.txt
# Ensure Ollama daemon is running locally:
ollama run qwen2.5:7b-instruct
```

### 2. Large-Scale Literature Mining
To mine thousands of abstracts across a pharmacopeia:
```bash
# Extract from abstract corpus (supports multi-worker threading):
python src/extract.py --input data/abstracts_10k.jsonl --output outputs/pred_10k.jsonl --workers 1

# Quality audit & flag backfill:
python backfill_flags.py --pred outputs/pred_10k.jsonl --abstracts data/abstracts_10k.jsonl --out outputs/pred_10k_flagged.jsonl

# Build and export full Knowledge Graph:
python src/build_graph.py --pred outputs/pred_10k_flagged.jsonl --out outputs/graph
```

### 3. Distributed Sharding
Workloads can be split across multiple laptops using the included shard generator:
```bash
python split_shards.py
```
Teammates process their respective shard (`shard_1` through `shard_5`) and outputs are merged seamlessly via standard concatenation.

---

## 📂 Repository Structure

```
drug-tox-pipeline/
├── app.py                      # Interactive Streamlit Web UI
├── backfill_flags.py           # Automated quality control & evidence validation
├── split_shards.py             # Multi-machine workload partitioner
├── README.md                   # System documentation & user guide
├── requirements.txt            # Python dependencies
│
├── src/
│   ├── predict_paper.py        # Single-paper CLI extractor & graph generator
│   ├── extract.py              # Batch extraction engine with LLM caller
│   ├── build_graph.py          # NetworkX & PyVis graph constructor
│   ├── evaluate.py             # Evaluation scoring against gold benchmark
│   ├── prompts.py              # Frozen prompt v5 (SHA: 5ef0c4fa02fa)
│   ├── pubmed.py               # NCBI PubMed E-utilities client
│   └── normalise.py            # Entity normalization (MeSH / HGNC)
│
├── data/
│   ├── abstracts_gold.jsonl    # 46 benchmark papers (10 dev / 36 test)
│   ├── abstracts_10k.jsonl     # 2,705 PubMed abstracts across 73 drugs
│   └── shards/                 # Distributed batch files (shard_1 to shard_5)
│
├── eval/
│   ├── precision_check_50.csv  # 50-record real-world empirical audit
│   ├── miss_analysis_24.json   # 24-miss diagnostic failure breakdown
│   └── manual_rating_20_pairs.csv # Semantic & expert toxicologist ratings
│
└── outputs/
    ├── graph_gold.html         # Interactive benchmark Knowledge Graph
    ├── graph_gold.graphml      # Cytoscape export of gold graph
    └── shards/                 # Completed batch predictions
```
