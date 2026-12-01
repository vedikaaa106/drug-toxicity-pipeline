"""Split remaining abstracts into 5 shards for parallel execution across 5 machines."""
import json
import os
import re

LIVER_RX = re.compile(r"liver|hepat|dili|cholesta", re.I)
MECH_RX = re.compile(r"mechanis|pathway|oxidative|mitochond|apopto|metabol|inflamm|immun|stress|signal|"
                     r"express|gene|protein|receptor|enzym|glutathione|cytochrome", re.I)

os.makedirs("data/shards", exist_ok=True)
os.makedirs("outputs/shards", exist_ok=True)

done_pmids = set()
if os.path.exists("outputs/pred_10k.jsonl"):
    for l in open("outputs/pred_10k.jsonl", encoding="utf-8"):
        if l.strip():
            done_pmids.add(json.loads(l)["pmid"])

all_abstracts = [json.loads(l) for l in open("data/abstracts_10k.jsonl", encoding="utf-8") if l.strip()]
remaining = [p for p in all_abstracts if p["pmid"] not in done_pmids and LIVER_RX.search(p.get("abstract", "")) and MECH_RX.search(p.get("abstract", ""))]

n_shards = 5
shards = [[] for _ in range(n_shards)]
for i, paper in enumerate(remaining):
    shards[i % n_shards].append(paper)

print(f"Total abstracts in 10k file: {len(all_abstracts)}")
print(f"Already extracted: {len(done_pmids)}")
print(f"Remaining prefiltered to extract: {len(remaining)}")

for k in range(n_shards):
    shard_path = f"data/shards/shard_{k+1}.jsonl"
    with open(shard_path, "w", encoding="utf-8") as f:
        for p in shards[k]:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    print(f"  Shard {k+1} -> {shard_path} ({len(shards[k])} abstracts)")
