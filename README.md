# kidstube-llm-tm

A deliberately small LLM-assisted LINDDUN threat modelling pipeline for KidsTube, continuing the threat modelling work from HW2.
About 850 lines of Python you can read in one sitting, driven from three Jupyter notebooks. It is a teaching tool,
not a product: the point is to see *where* an LLM helps and *where* it fails compared to the threat model you built by hand.

```
Stage A  one naive prompt, one request                notebooks/stage_a_naive.ipynb
Stage B  structured prompting, one DFD interaction     notebooks/stage_b_structured.ipynb
         at a time, with retrieval over KidsTube docs
         + threat trees
Stage C  evaluate A and B with metrics you choose      notebooks/stage_c_evaluation.ipynb
```

## Setup (10 minutes)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
jupyter notebook          # or open the notebooks in VS Code
```

1. Put the KidsTube documentation PDF in `inputs/` (see `inputs/README.md`).
2. Download the official LINDDUN threat trees from linddun.org into `inputs/linddun_trees/`.
3. Write your HW2 DFD as `inputs/my_dfd.yaml` (format: `examples/example_dfd.yaml`).
4. Export your HW2 threat table as `inputs/my_threats.csv` (format: `examples/example_manual_threats.csv`).
5. Edit `linddun_mapping.yaml` to match the mapping table you used.
6. `python -m tm check` validates your DFD and tells you how many messages (DARE) or calls (API) Stage B will need. It costs nothing.
7. Run all three notebooks once with `provider: mock` before spending anything.

## Choosing an LLM

Edit `config.yaml`:

| provider | what you need |
|---|---|
| `mock` | nothing; returns fake answers. Use it to test your setup first. |
| `dare` | **the default for this course.** A DARE login (`dare.cmu.edu`) and the model name as DARE shows it. No key: you paste messages into DARE and the notebooks read the answers back |
| `anthropic` | `export ANTHROPIC_API_KEY=...` and a Claude model name |
| `openai` | `export OPENAI_API_KEY=...` and a model name |
| `gemini` | `export GEMINI_API_KEY=...` (free key from aistudio.google.com) and a Gemini model name, e.g. `gemini-3.5-flash-lite`. Uses the `openai` package |
| `openai` + `base_url` | a local model via Ollama/LM Studio, e.g. `base_url: http://localhost:11434/v1`, `OPENAI_API_KEY=ollama` |

### Using DARE

**DARE** (`dare.cmu.edu`, Dietrich College) is CMU's multi-model chat platform. It has no API, so the notebooks
prepare what you send and process what you paste back. Set `provider: dare` and `model: <name in DARE>` in
`config.yaml`, and use these settings in every conversation:

* a **single model**, the same for Stages A and B, at the temperature in `config.yaml`;
* memory, web search, and all tools and MCP servers off;
* a **new** conversation for every message.

| | Stage A | Stage B |
|---|---|---|
| System prompt | none | `chat/system_prompt.txt`, saved once in DARE's prompt library |
| You send | the Stage A prompt, with `outputs/stageA/kidstube_redacted.txt` attached as a **full file**, not embeddings | one message per interaction from `chat/messages/` |
| Answer goes to | `PASTED_RESPONSE` in the notebook | the same file name in `chat/answers/` |

Student wallets are small (typically about $5), so check the cost of one Stage B message before you send the rest.

DARE also has a visual **workflow builder** that can run prompts in batches and might replace the pasting in Stage B.
It is untested for this homework; the Stage B notebook lists the rules for using it.

### LLM settings

| Setting in `config.yaml` | What it does |
|---|---|
| `llm.model` | which model to call, or the one you picked in DARE |
| `llm.temperature` | sampling randomness (default 0.2). Set to `null` for models that reject it |
| `llm.max_tokens` | cap on each answer's length (Stage A raises it to 16000 for its single call) |
| `llm.params` | any other provider parameter, passed through unchanged, e.g. `{top_p: 0.9}` or `{seed: 42}` (OpenAI-compatible) |
| `retrieval.enabled`, `top_k_system`, `top_k_trees` | whether, and how much, context is retrieved per call |
| `run.out_dir` | where Stage B results go |

Gemini models think before answering, and that thinking counts against `llm.max_tokens`. If
answers come back empty or cut off, raise `max_tokens` (e.g. 8000) or set `params: {reasoning_effort: low}`.

Every Stage B run writes `config_used.yaml` and `run_stats.json` into its output folder, so you can always tell
which settings produced which results.

On the API route, a 10-interaction DFD with the default mapping is 210 calls (roughly 650k input tokens). Use a
small/cheap model, or trim the mapping. `run.max_calls` stops you from accidentally running more than you meant to.

## The notebooks

| Notebook | Writes |
|---|---|
| `stage_a_naive.ipynb` | `outputs/stageA/`: `kidstube_redacted.txt`, `transcript.md`, `run_info.json`, `stageA_threats_raw.csv`, `stageA_threats.csv` (mapped to your DFD) |
| `stage_b_structured.ipynb` | `outputs/stageB_trial/` (one interaction), then `outputs/baseline/`: `llm_threats_structured.csv`, `structured_log.jsonl`, `config_used.yaml`, `run_stats.json`, and with DARE `chat/` (messages and answers) |
| `stage_c_evaluation.ipynb` | `outputs/stageC/`: your evidence sheets and `metrics.csv` |

The command line still works for everything the notebooks do:

```bash
python -m tm chat-export [--only 1]           # Stage B with DARE: write the messages
python -m tm chat-import                      # Stage B with DARE: check the answers, write the CSV
python -m tm structured [--only 1]            # Stage B over an API
python -m tm compare --manual inputs/my_threats.csv --llm outputs/baseline/llm_threats_structured.csv --out outputs/stageC/adjudication_stageB.csv
python -m tm score outputs/stageC/adjudication_stageB.csv
python -m tm redact <file>                    # what would be sent
python -m tm models                           # model ids your key can use
```

### Stage C: you choose the metrics

Stage C has no prescribed metric. You define at least three, justify them, and apply them to both stages.
`tm compare` / `tm score` are an optional starting point. They pair manual and LLM rows and use this suggested
label scheme, which you may use, extend with your own columns, or replace:

| label | use when |
|---|---|
| `match` | the same threat is in both tables (fix auto-matching mistakes by hand) |
| `valid_new` | LLM found a real KidsTube threat you missed |
| `wrong_node` | real concern, wrong LINDDUN node/category |
| `generic` | true of any web app, not grounded in KidsTube |
| `hallucinated` | depends on a feature or flow KidsTube does not have |
| `duplicate` | repeats another LLM row |
| `llm_missed` | your threat, not found by the LLM |
| `my_error` | on reflection, your own threat was not valid |

## How it works

`tm/ingest.py` loads PDFs/text, **redacts secrets** (test passwords, six-digit codes, VM hostnames and
usernames, bcrypt hashes, connection strings), and chunks them. `tm/retrieve.py` is a 40-line BM25.
Stage B is therefore a simple form of **retrieval-augmented generation (RAG)**, with keyword search instead of
embeddings. It runs on your computer, so leave DARE's own RAG off.
`tm/pipeline.py` (API route) loops over interactions x positions x categories, retrieves the top doc and threat-tree
chunks for each, fills `prompts/structured_user.md`, and parses the JSON answer. `tm/chat.py` (DARE route) uses the
same retrieval but writes one message per interaction from `prompts/stage_b_dare_message.md`, then checks and
imports the answers you saved. Every prompt's retrieved
chunks and raw answer are logged in `structured_log.jsonl`, which is the first place to look when
a threat looks wrong. `tm/llm.py` is the provider layer.

## Data handling

You are sending a system description to a third-party service. Stage A sends the whole redacted document;
Stage B sends retrieved chunks of it over and over. Only send redacted material
(`python -m tm redact <file>` shows exactly what will be sent). Never add the VM credentials, `.env` files,
or database exports, and keep API keys out of `inputs/` (files named like `apikey.txt` are skipped). DARE passes your
messages on to the company behind the model you pick, so check what applies to that model. With a local model
nothing leaves your machine.

## For instructors

`handout/build_handout.py` regenerates both PDFs (`HW - LLM-Assisted Threat Modeling.pdf` and
`HW - Grading Rubric.pdf`) with reportlab: `pip install reportlab && python handout/build_handout.py`.
