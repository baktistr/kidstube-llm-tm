# kidstube-llm-tm

A deliberately small LLM-assisted LINDDUN threat modelling pipeline for KidsTube, continuing the threat modelling work from HW2.
About 650 lines of Python you can read in one sitting, driven from three Jupyter notebooks. It is a teaching tool,
not a product: the point is to see *where* an LLM helps and *where* it fails compared to the threat model you built by hand.

```
Stage A  one naive prompt, one request                notebooks/stage_a_naive.ipynb
Stage B  structured pipeline, one call per             notebooks/stage_b_structured.ipynb
         (interaction x position x LINDDUN category)
         with retrieval over KidsTube docs + threat trees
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
6. `python -m tm check` validates your DFD and tells you how many LLM calls Stage B will make. It costs nothing.
7. Run all three notebooks once with `provider: mock` before spending anything.

## Choosing an LLM

Edit `config.yaml`:

| provider | what you need |
|---|---|
| `mock` | nothing; returns fake answers. Use it to test your setup first. |
| `cmu` | `export CMU_AI_GATEWAY_KEY=...`, a virtual key from the CMU AI Gateway, and a model id from `python -m tm models` |
| `anthropic` | `export ANTHROPIC_API_KEY=...` and a Claude model name |
| `openai` | `export OPENAI_API_KEY=...` and a model name |
| `gemini` | `export GEMINI_API_KEY=...` (free key from aistudio.google.com) and a Gemini model name, e.g. `gemini-3.5-flash-lite`. Uses the `openai` package |
| `openai` + `base_url` | a local model via Ollama/LM Studio, e.g. `base_url: http://localhost:11434/v1`, `OPENAI_API_KEY=ollama` |

### CMU options: AI Gateway and DARE

**CMU AI Gateway** (`provider: cmu`) is CMU Computing Services' LiteLLM proxy at
`https://ai-gateway.andrew.cmu.edu`. It is OpenAI-compatible, and CMU's contract terms mean your data is not used
to train models. Keys belong to a *team* that a faculty or staff member requests and that pays per token. Once
you are on the course's team, log in at `https://ai-gateway.andrew.cmu.edu/ui` (Andrew ID + Duo), go to
**Virtual Keys -> Create New Key**, and copy the key; it is shown only once. Then:

```bash
export CMU_AI_GATEWAY_KEY=sk-...       # never put it in config.yaml or a notebook cell you submit
python -m tm models                    # model ids your key may use -> put one in llm.model
```

**DARE** (`dare.cmu.edu`, Dietrich College) is a multi-model **chat web app**, not a model API: its REST API
uses login sessions and is meant for its own frontend, so the pipeline cannot call it. Use it for:

* **Stage A, chat path:** new conversation, memory off, attach `outputs/stageA/kidstube_redacted.txt`, send the
  prompt, and paste the answer into the Stage A notebook.
* **Stage B, chat version** (`prompts/stage_b_chat.md`) if you cannot run the notebook.

DARE can bill chats to a CMU AI Gateway key (a "LiteLLM wallet"), so the same key covers both.

### LLM settings

| Setting in `config.yaml` | What it does |
|---|---|
| `llm.model` | which model to call |
| `llm.temperature` | sampling randomness (default 0.2). Set to `null` for models that reject it |
| `llm.max_tokens` | cap on each answer's length (Stage A raises it to 16000 for its single call) |
| `llm.params` | any other provider parameter, passed through unchanged, e.g. `{top_p: 0.9}` or `{seed: 42}` (OpenAI-compatible) |
| `retrieval.enabled`, `top_k_system`, `top_k_trees` | whether, and how much, context is retrieved per call |
| `run.out_dir` | where Stage B results go |

Gemini models think before answering, and that thinking counts against `llm.max_tokens`. If
answers come back empty or cut off, raise `max_tokens` (e.g. 8000) or set `params: {reasoning_effort: low}`.

Every Stage B run writes `config_used.yaml` and `run_stats.json` into its output folder, so you can always tell
which settings produced which results.

A 10-interaction DFD with the default mapping is 210 calls (roughly 400k input tokens). Use a small/cheap
model, or trim the mapping. `run.max_calls` stops you from accidentally running more than you meant to.

## The notebooks

| Notebook | Writes |
|---|---|
| `stage_a_naive.ipynb` | `outputs/stageA/`: `kidstube_redacted.txt`, `transcript.md`, `run_info.json`, `stageA_threats_raw.csv`, `stageA_threats.csv` (mapped to your DFD) |
| `stage_b_structured.ipynb` | `outputs/stageB_trial/` (one interaction), then `outputs/baseline/`: `llm_threats_structured.csv`, `structured_log.jsonl`, `config_used.yaml`, `run_stats.json` |
| `stage_c_evaluation.ipynb` | `outputs/stageC/`: your evidence sheets and `metrics.csv` |

The command line still works for everything the notebooks do:

```bash
python -m tm structured [--only 1]            # Stage B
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
`tm/pipeline.py` loops over interactions x positions x categories, retrieves the top doc and threat-tree
chunks for each, fills `prompts/structured_user.md`, and parses the JSON answer. Every prompt's retrieved
chunks and raw answer are logged in `structured_log.jsonl`, which is the first place to look when
a threat looks wrong. `tm/llm.py` is the provider layer.

## Data handling

You are sending a system description to a third-party service. Stage A sends the whole redacted document;
Stage B sends retrieved chunks of it hundreds of times. Only send redacted material
(`python -m tm redact <file>` shows exactly what will be sent). Never add the VM credentials, `.env` files,
or database exports. Check your provider's data-retention settings; the CMU AI Gateway and a local model are the
safest choices.

## For instructors

`handout/build_handout.py` regenerates both PDFs (`HW - LLM-Assisted Threat Modeling.pdf` and
`HW - Grading Rubric.pdf`) with reportlab: `pip install reportlab && python handout/build_handout.py`.
