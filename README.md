# kidstube-llm-tm

A deliberately small LLM-assisted LINDDUN threat modelling pipeline for KidsTube, continuing the threat modelling work from HW2.
About 500 lines of Python you can read in one sitting. It is a teaching tool, not a product: the point is
to see *where* an LLM helps and *where* it fails compared to the threat model you built by hand.

```
Stage A  one naive prompt in a chat LLM               prompts/stage_a_naive.md
Stage B  structured pipeline, one call per             python -m tm structured
         (interaction x position x LINDDUN category)
         with retrieval over KidsTube docs + threat trees
Compare  your manual table vs. the LLM tables          python -m tm compare / score
```

## Setup (10 minutes)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

1. Put the KidsTube documentation PDF in `inputs/` (see `inputs/README.md`).
2. Download the official LINDDUN threat trees from linddun.org into `inputs/linddun_trees/`.
3. Write your Part 1 DFD as `inputs/my_dfd.yaml` (format: `examples/example_dfd.yaml`).
4. Export your Part 2 threat table as `inputs/my_threats.csv` (format: `examples/example_manual_threats.csv`).
5. Edit `linddun_mapping.yaml` to match the mapping table you used.
6. `python -m tm check` validates your DFD and tells you how many LLM calls Stage B will make. It costs nothing.

## Choosing an LLM

Edit `config.yaml`:

| provider | what you need |
|---|---|
| `mock` | nothing; returns fake answers. Use it to test your setup first. |
| `anthropic` | `export ANTHROPIC_API_KEY=...` and a Claude model name |
| `openai` | `export OPENAI_API_KEY=...` and a model name |
| `gemini` | `export GEMINI_API_KEY=...` (free key from aistudio.google.com) and a Gemini model name, e.g. `gemini-3.5-flash-lite`. Uses the `openai` package |
| `openai` + `base_url` | a local model via Ollama/LM Studio, e.g. `base_url: http://localhost:11434/v1`, `OPENAI_API_KEY=ollama` |

### LLM settings

| Setting in `config.yaml` | What it does |
|---|---|
| `llm.model` | which model to call |
| `llm.temperature` | sampling randomness (default 0.2). Set to `null` for models that reject it |
| `llm.max_tokens` | cap on each answer's length |
| `llm.params` | any other provider parameter, passed through unchanged, e.g. `{top_p: 0.9}` or `{seed: 42}` (OpenAI-compatible) |
| `retrieval.enabled`, `top_k_system`, `top_k_trees` | whether, and how much, context is retrieved per call |
| `run.out_dir` | where results go; one folder per experiment |

Gemini models think before answering, and that thinking counts against `llm.max_tokens`. If
answers come back empty or cut off, raise `max_tokens` (e.g. 8000) or set `params: {reasoning_effort: low}`.

Every run writes `config_used.yaml` and `run_stats.json` into its output folder, so you can always tell which settings produced which results.

A 10-interaction DFD with the default mapping is 210 calls (roughly 400k input tokens). Use a small/cheap
model, or trim the mapping. `run.max_calls` stops you from accidentally running more than you meant to.
Try `python -m tm structured --only 1` on a single interaction first.

## Running

```bash
python -m tm structured                       # -> outputs/baseline/llm_threats_structured.csv, run_stats.json, structured_log.jsonl, config_used.yaml
python -m tm compare --manual inputs/my_threats.csv --llm outputs/baseline/llm_threats_structured.csv --out outputs/baseline/adjudication.csv
# open outputs/adjudication.csv, fill the `label` column for every row
python -m tm score outputs/baseline/adjudication.csv
```

For Stage A, convert the chat answer into the same CSV columns (`#,Interaction,Originator,ID,Threat Title,Description,Assumptions`),
using your DFD's interaction numbers, and run `compare`/`score` on it too (use `--out outputs/adjudication_stageA.csv`).

### Labels for adjudication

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

`score` reports LLM precision, LLM recall and *your* recall against the consolidated ground truth
(your valid threats + the LLM's `valid_new`), plus hallucination and generic rates.

## Experiments you can run (Stage D)

Each file in `configs/` starts from `config.yaml` (`extends: config.yaml`) and changes one thing,
writing to its own folder:

| Config | Changes | Output folder |
|---|---|---|
| `configs/no_rag.yaml` | retrieval off | `outputs/no_rag` |
| `configs/more_context.yaml` | twice the retrieved chunks | `outputs/more_context` |
| `configs/temp_high.yaml` | temperature 0.2 to 1.0 | `outputs/temp_high` |
| `configs/repeat_run.yaml` | nothing (stability check) | `outputs/repeat_run` |
| `configs/local_small.yaml` | small local model via Ollama | `outputs/local_small` |

```bash
python -m tm check --config configs/no_rag.yaml        # call count, no cost
python -m tm structured --config configs/no_rag.yaml
```

To write your own, copy one of these and change one setting and `run.out_dir`. Prompt experiments are
the exception: edit `prompts/structured_system.md`, and keep a copy of the original.

## How it works

`tm/ingest.py` loads PDFs/text, **redacts secrets** (test passwords, six-digit codes, VM hostnames and
usernames, bcrypt hashes, connection strings), and chunks them. `tm/retrieve.py` is a 40-line BM25.
`tm/pipeline.py` loops over interactions x positions x categories, retrieves the top doc and threat-tree
chunks for each, fills `prompts/structured_user.md`, and parses the JSON answer. Every prompt's retrieved
chunks and raw answer are logged in `outputs/structured_log.jsonl`, which is the first place to look when
a threat looks wrong.

## Data handling

You are sending a system description to a third-party service. Only send redacted material
(`python -m tm redact <file>` shows exactly what will be sent). Never add the VM credentials, `.env` files,
or database exports. Check your provider's data-retention settings; a local model avoids the question entirely.
