"""Step 3: LLM extraction. Works with ANY OpenAI-compatible endpoint, so one script covers:
  Ollama (laptop):        --base-url http://localhost:11434/v1 --model qwen2.5:7b-instruct
  vLLM (Kaggle/Colab GPU): --base-url http://localhost:8000/v1  --model Qwen/Qwen2.5-7B-Instruct-AWQ
  free API tiers (Groq, Gemini OpenAI-compat, HF router): set --base-url/--model and --api-key-env
Resumable: re-run the same command and finished PMIDs are skipped."""
import argparse
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from normalise import norm_drug
from prompts import build_messages
from textutil import evidence_verified

NULLS = {"", "null", "none", "n/a", "na", "not stated", "not reported", "unknown"}
LIVER_RX = re.compile(r"liver|hepat|dili|cholesta", re.I)
MECH_RX = re.compile(r"mechanis|pathway|oxidative|mitochond|apopto|metabol|inflamm|immun|stress|signal|"
                     r"express|gene|protein|receptor|enzym|glutathione|cytochrome", re.I)


def clean_str(x):
    if x is None:
        return None
    if isinstance(x, (list, tuple)):
        x = "; ".join(str(i) for i in x)
    x = str(x).strip()
    return None if x.lower() in NULLS else x


def clean_list(x):
    if x is None:
        return []
    if isinstance(x, str):
        x = re.split(r"\s*(?:;|,|\s/\s)\s*", x)
    out = []
    for i in x:
        i = clean_str(i)
        if i and i not in out:
            out.append(i)
    return out


def extract_json(text):
    if text is None:
        raise ValueError("empty response")
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.I)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    s, e = t.find("{"), t.rfind("}")
    if s != -1 and e > s:
        return json.loads(t[s:e + 1])
    raise ValueError("no JSON object found")


def validate(obj, abstract):
    if isinstance(obj, list):
        obj = {"records": obj}
    recs = obj.get("records") if isinstance(obj, dict) else None
    if not isinstance(recs, list):
        raise ValueError("missing 'records' list")
    out = []
    for r in recs:
        if not isinstance(r, dict):
            continue
        drug = clean_str(r.get("drug"))
        if not drug:
            continue
        ev = clean_str(r.get("evidence_sentence"))
        out.append({
            "drug": drug,
            "drug_norm": norm_drug(drug),
            "target_or_gene": clean_list(r.get("target_or_gene")),
            "mechanism_or_pathway": clean_str(r.get("mechanism_or_pathway")),
            "organ_or_system": clean_str(r.get("organ_or_system")),
            "toxicity": clean_str(r.get("toxicity")),
            "evidence_sentence": ev,
            "negated": r.get("negated") in (True, "true", "True", "yes"),
            "evidence_verified": bool(ev) and evidence_verified(ev, abstract),
        })
    return out


def call_llm(cfg, messages):
    headers = {"Content-Type": "application/json"}
    key = os.environ.get(cfg["api_key_env"], "") if cfg.get("api_key_env") else ""
    if key:
        headers["Authorization"] = f"Bearer {key}"
    payload = {"model": cfg["model"], "messages": messages,
               "temperature": cfg["temperature"], "max_tokens": cfg["max_tokens"]}
    if cfg["json_mode"]:
        payload["response_format"] = {"type": "json_object"}
    last = None
    for attempt in range(4):
        try:
            r = requests.post(cfg["base_url"].rstrip("/") + "/chat/completions",
                              headers=headers, json=payload, timeout=cfg["timeout"])
            if r.status_code in (429, 500, 502, 503, 504):
                raise RuntimeError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        except Exception as e:  # noqa
            last = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"LLM call failed: {last}")


def process(paper, cfg):
    title, abstract = paper.get("title", ""), paper["abstract"]
    msgs = build_messages(title, abstract)
    res = {"pmid": paper["pmid"], "model": cfg["model"], "records": [], "parse_ok": False, "error": None}
    for attempt in range(2):
        try:
            text = call_llm(cfg, msgs)
            res["records"] = validate(extract_json(text), abstract)
            res["parse_ok"] = True
            res["error"] = None
            return res
        except Exception as e:  # noqa
            res["error"] = str(e)[:300]
            msgs = msgs + [{"role": "user", "content": "Your last reply was not valid JSON in the required "
                                                        "format. Reply with ONLY the JSON object."}]
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="abstracts JSONL (pmid,title,abstract)")
    ap.add_argument("--output", required=True, help="predictions JSONL")
    ap.add_argument("--base-url", default="http://localhost:11434/v1")
    ap.add_argument("--model", required=True)
    ap.add_argument("--api-key-env", default=None, help="name of env var holding the API key, if any")
    ap.add_argument("--workers", type=int, default=1, help="parallel requests (use 8-32 with vLLM)")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--split", default=None, help="data/split.json; use with --subset")
    ap.add_argument("--subset", choices=["dev", "test"], default=None)
    ap.add_argument("--prefilter", action="store_true", help="skip abstracts with no liver+mechanism terms")
    ap.add_argument("--json-mode", action="store_true", help="send response_format=json_object")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--max-tokens", type=int, default=900)
    ap.add_argument("--timeout", type=int, default=300)
    a = ap.parse_args()
    cfg = {"base_url": a.base_url, "model": a.model, "api_key_env": a.api_key_env, "json_mode": a.json_mode,
           "temperature": a.temperature, "max_tokens": a.max_tokens, "timeout": a.timeout}

    papers = [json.loads(l) for l in open(a.input, encoding="utf-8") if l.strip()]
    if a.subset:
        keep = set(json.load(open(a.split or "data/split.json"))[a.subset])
        papers = [p for p in papers if p["pmid"] in keep]
    done = set()
    if os.path.exists(a.output):
        done = {json.loads(l)["pmid"] for l in open(a.output, encoding="utf-8") if l.strip()}
    todo = [p for p in papers if p["pmid"] not in done and p.get("abstract")]
    if a.prefilter:
        todo = [p for p in todo if LIVER_RX.search(p["abstract"]) and MECH_RX.search(p["abstract"])]
    if a.limit:
        todo = todo[: a.limit]
    print(f"{len(papers)} papers | {len(done)} already done | {len(todo)} to process | model {a.model}")

    lock, n, bad = threading.Lock(), 0, 0
    t0 = time.time()
    out_dir = os.path.dirname(a.output)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(a.output, "a", encoding="utf-8") as f, ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(process, p, cfg) for p in todo]
        for fut in as_completed(futs):
            res = fut.result()
            with lock:
                f.write(json.dumps(res, ensure_ascii=False) + "\n")
                f.flush()
                n += 1
                bad += (not res["parse_ok"])
                if n % 25 == 0 or n == len(todo):
                    rate = n / (time.time() - t0)
                    print(f"  {n}/{len(todo)} | parse failures {bad} | {rate:.2f} abstracts/s "
                          f"| ETA {(len(todo) - n) / max(rate, 1e-9) / 60:.0f} min", file=sys.stderr)


if __name__ == "__main__":
    main()
