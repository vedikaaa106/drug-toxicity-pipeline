"""Step 1: clean the gold sheet and make a dev/test split (by paper, fixed seed)."""
import json
import random
import re
import pandas as pd
from normalise import norm_drug

SRC = "data/gold_standard_benchmark.xlsx"

df = pd.read_excel(SRC)
df = df.drop(columns=[c for c in df.columns if str(c).startswith("Unnamed")])
df["PMID"] = df["PMID"].astype(int).astype(str)


def clean(x):
    if pd.isna(x):
        return None
    x = str(x).strip()
    return None if x.lower() in {"null", "nan", ""} else x


COLS = ["Drug", "Target_or_Gene", "Mechanism_or_Pathway", "Organ_or_System", "Toxicity"]
for c in COLS:
    df[c] = df[c].map(clean)


def split_multi(x):  # split only on " / " (keeps "JAK/STAT")
    return [] if (x is None or pd.isna(x)) else [p.strip() for p in re.split(r"\s+/\s+", x) if p.strip()]


df["Target_list"] = df["Target_or_Gene"].map(split_multi)
df["Toxicity_list"] = df["Toxicity"].map(split_multi)
df["Drug_norm"] = df["Drug"].map(norm_drug)

# Entries that are not ordinary drugs. REVIEW THIS LIST YOURSELF.
NON_DRUG = {"arsenic", "cadmium", "mercury", "cccp", "digitonin", "rotenone", "antiepileptics",
            "anti-tuberculosis drugs", "antineoplastic agents", "tinospora sagittata", "dictamni cortex",
            "arctium lappa phytochemicals"}
df["is_standard_drug"] = ~df["Drug_norm"].isin(NON_DRUG)

df = df.drop_duplicates(subset=["PMID", "Drug_norm", "Mechanism_or_Pathway"]).reset_index(drop=True)
df.to_json("data/gold_clean.json", orient="records", indent=2, force_ascii=False)

pmids = sorted(df["PMID"].unique())
random.Random(42).shuffle(pmids)
json.dump({"dev": pmids[:10], "test": pmids[10:]}, open("data/split.json", "w"), indent=2)

print(f"rows: {len(df)} | papers: {len(pmids)} | dev: 10 | test: {len(pmids) - 10}")
print(f"null targets: {df['Target_or_Gene'].isna().sum()} | non-standard drug rows: {(~df['is_standard_drug']).sum()}")
