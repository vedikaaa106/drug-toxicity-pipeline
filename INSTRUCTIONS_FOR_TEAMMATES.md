# Instructions for Teammates (Running Your Shard)

Thank you for helping process our drug toxicity literature corpus! Follow these 4 quick steps to run your assigned shard on your laptop.

---

### Step 1: Install Ollama (1 minute)
1. Download Ollama from the official website: **https://ollama.com/download**
2. Run the installer (`OllamaSetup.exe` on Windows, or the Mac/Linux installer).
3. Once installed, Ollama will run in the background (you will see an icon in your taskbar).

---

### Step 2: Download the Model (Free & One-time)
Open **PowerShell** or **Command Prompt** (Terminal) and run:
```bash
ollama pull qwen2.5:7b-instruct
```
*(This downloads the free, open-source 7B parameter model, ~4.7 GB).*

---

### Step 3: Setup the Code
1. Unzip `drug-tox-pipeline-team.zip`.
2. Open terminal in the unzipped folder:
```bash
pip install -r requirements.txt
```

---

### Step 4: Run Your Assigned Shard Command

Run **ONLY** the command assigned to you:

* **Teammate 2 (Shard 2)**:
  ```bash
  python src/extract.py --input data/shards/shard_2.jsonl --output outputs/shards/pred_shard_2.jsonl --base-url http://127.0.0.1:11434/v1 --model qwen2.5:7b-instruct --workers 1
  ```

* **Teammate 3 (Shard 3)**:
  ```bash
  python src/extract.py --input data/shards/shard_3.jsonl --output outputs/shards/pred_shard_3.jsonl --base-url http://127.0.0.1:11434/v1 --model qwen2.5:7b-instruct --workers 1
  ```

* **Teammate 4 (Shard 4)**:
  ```bash
  python src/extract.py --input data/shards/shard_4.jsonl --output outputs/shards/pred_shard_4.jsonl --base-url http://127.0.0.1:11434/v1 --model qwen2.5:7b-instruct --workers 1
  ```

* **Teammate 5 (Shard 5)**:
  ```bash
  python src/extract.py --input data/shards/shard_5.jsonl --output outputs/shards/pred_shard_5.jsonl --base-url http://127.0.0.1:11434/v1 --model qwen2.5:7b-instruct --workers 1
  ```

---

### Step 5: Send Back Your Output File!
When the extraction finishes (it will say `Done`), locate your output file in:
`outputs/shards/pred_shard_X.jsonl`
(It is a small text file, ~1-2 MB). 

Email or message that file back so we can merge all shards into our final company Knowledge Graph!
