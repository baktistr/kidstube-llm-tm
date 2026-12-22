"""Stage B over an API: structured LINDDUN elicitation, one LLM call per (interaction x position x category).

The chat route for DARE is in chat.py and shares the retrieval and output helpers below.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import yaml

from .ingest import expand, load_corpus
from .llm import from_config
from .retrieve import BM25

ROOT = Path(__file__).resolve().parent.parent
POSITION_MEANING = {
    "S": "threats arising at the SOURCE element of this interaction (what it holds, does, or reveals when sending)",
    "DF": "threats arising on the DATA FLOW itself (what is transmitted, observable, or linkable in transit)",
    "D": "threats arising at the DESTINATION element (what it receives, stores, processes, combines, or shares onward)",
}
CSV_FIELDS = ["#", "Interaction", "Originator", "ID", "Threat Title", "Description", "Assumptions",
              "Category", "Evidence", "Confidence"]


def load_yaml(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load_config(config_path: str = "config.yaml") -> dict:
    """Load a config. A file with `extends: <other.yaml>` only needs the settings it changes."""
    cfg = load_yaml(ROOT / config_path)
    parent = cfg.pop("extends", None)
    return _merge(load_config(parent), cfg) if parent else cfg


def parse_json(text: str) -> list[dict]:
    """Be forgiving: models sometimes wrap JSON in prose or code fences."""
    text = text.strip()
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return []
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError:
        return []
    threats = data.get("threats", []) if isinstance(data, dict) else []
    return [t for t in threats if isinstance(t, dict)]


def fmt_chunks(chunks) -> str:
    if not chunks:
        return "(none retrieved)"
    return "\n\n".join(f"[{c.ref}]\n{c.text}" for c in chunks)


def load_model(cfg: dict) -> tuple[dict, dict]:
    """The DFD and the LINDDUN mapping."""
    return load_yaml(ROOT / cfg["inputs"]["dfd"]), load_yaml(ROOT / cfg["inputs"]["mapping"])


def build_indexes(cfg: dict) -> tuple[BM25 | None, BM25 | None]:
    """Search indexes over the system docs and the threat trees (None when off or empty)."""
    r = cfg["retrieval"]
    system_paths = expand(cfg["inputs"]["system_docs"], ROOT)
    tree_paths = expand(cfg["inputs"]["threat_trees"], ROOT)
    print(f"System docs: {[p.name for p in system_paths]}")
    print(f"Threat trees: {[p.name for p in tree_paths] or 'NONE - add the official trees to inputs/linddun_trees/'}")
    if not r.get("enabled", True):
        return None, None
    return (BM25(load_corpus(system_paths, r["chunk_size"], r["chunk_overlap"])),
            BM25(load_corpus(tree_paths, r["chunk_size"], r["chunk_overlap"])) if tree_paths else None)


def retrieve_system(index: BM25 | None, it: dict, elements: dict, k: int) -> list:
    src, dst = elements[it["source"]], elements[it["destination"]]
    return index.search(f"{src['name']} {dst['name']} {it.get('data', '')} {it.get('notes', '')}", k) if index else []


def retrieve_trees(index: BM25 | None, it: dict, code: str, mapping: dict, k: int) -> list:
    query = f"{mapping['categories'][code]['name']} {mapping['definitions'][code]} {it.get('data', '')}"
    return index.search(query, k) if index else []


def threat_row(t: dict, interaction, code: str, pos: str) -> dict:
    """One threat from the model's JSON as a CSV row."""
    evidence = t.get("evidence") or []
    return {
        "Interaction": str(t.get("interaction_id") or interaction),
        "Originator": t.get("originator") or pos,
        "ID": t.get("node_id", ""),
        "Threat Title": t.get("node_title", ""),
        "Description": t.get("description", ""),
        "Assumptions": t.get("assumptions", ""),
        "Category": code,
        "Evidence": evidence if isinstance(evidence, str) else "; ".join(map(str, evidence)),
        "Confidence": t.get("confidence", ""),
    }


def write_csv(rows: list[dict], out_dir: Path) -> Path:
    out_csv = out_dir / "llm_threats_structured.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        w.writerows({**row, "#": i} for i, row in enumerate(rows, 1))
    return out_csv


def settings_stats(cfg: dict, config_path: str) -> dict:
    """The settings part of run_stats.json."""
    llm, r = cfg["llm"], cfg["retrieval"]
    return {"config": config_path, "provider": llm["provider"], "model": llm["model"],
            "temperature": llm.get("temperature"), "max_tokens": llm.get("max_tokens"),
            "params": llm.get("params") or {}, "retrieval": r.get("enabled", True),
            "top_k_system": r.get("top_k_system"), "top_k_trees": r.get("top_k_trees")}


def run(config_path: str = "config.yaml", dry_run: bool = False, only: str | None = None,
        overrides: dict | None = None) -> Path:
    """`overrides` is merged over the config, e.g. {"run": {"out_dir": "outputs/trial"}} from a notebook."""
    cfg = _merge(load_config(config_path), overrides or {})
    if cfg["llm"]["provider"] == "dare" and not dry_run:
        raise SystemExit("DARE has no API. Use the chat route: python -m tm chat-export")
    dfd, mapping = load_model(cfg)
    r = cfg["retrieval"]
    out_dir = ROOT / cfg["run"]["out_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    # keep the exact settings next to the results, so every run is reproducible
    (out_dir / "config_used.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))

    elements = {e["id"]: e for e in dfd["elements"]}
    sys_index, tree_index = build_indexes(cfg)

    system_prompt = (ROOT / "prompts/structured_system.md").read_text()
    user_tmpl = (ROOT / "prompts/structured_user.md").read_text()

    # Build the job list
    jobs = []
    for it in dfd["interactions"]:
        if only and str(it["id"]) not in only.split(","):
            continue
        for code, cat in mapping["categories"].items():
            for pos in cat["positions"]:
                jobs.append((it, code, cat, pos))
    print(f"{len(jobs)} LLM calls planned "
          f"({len(dfd['interactions'])} interactions x categories x positions, per linddun_mapping.yaml)")
    if dry_run:
        return out_dir
    if len(jobs) > cfg["run"]["max_calls"]:
        raise SystemExit(f"Refusing to run {len(jobs)} calls (> run.max_calls). Trim the mapping or raise the limit.")

    llm = from_config(cfg)
    rows, tok_in, tok_out, secs = [], 0, 0, 0.0
    log_path = out_dir / "structured_log.jsonl"
    with open(log_path, "w", encoding="utf-8") as log:
        for n, (it, code, cat, pos) in enumerate(jobs, 1):
            src, dst = elements[it["source"]], elements[it["destination"]]
            sys_ctx = retrieve_system(sys_index, it, elements, r["top_k_system"])
            tree_ctx = retrieve_trees(tree_index, it, code, mapping, r["top_k_trees"])
            user = user_tmpl.format(
                system=dfd.get("system", "KidsTube"),
                interaction_id=it["id"],
                source_name=src["name"], source_type=src["type"],
                destination_name=dst["name"], destination_type=dst["type"],
                data=it.get("data", ""), notes=it.get("notes", "none"),
                position=pos, position_meaning=POSITION_MEANING[pos],
                category_code=code, category_name=cat["name"],
                category_definition=mapping["definitions"][code],
                tree_context=fmt_chunks(tree_ctx) if r.get("enabled", True) else "(retrieval disabled - rely on your own knowledge of LINDDUN)",
                system_context=fmt_chunks(sys_ctx) if r.get("enabled", True) else "(retrieval disabled - rely on the interaction description only)",
            )
            res = llm.complete(system_prompt, user)
            tok_in, tok_out, secs = tok_in + res.input_tokens, tok_out + res.output_tokens, secs + res.seconds
            threats = parse_json(res.text)
            log.write(json.dumps({"interaction": it["id"], "category": code, "position": pos,
                                  "retrieved_system": [c.ref for c in sys_ctx],
                                  "retrieved_trees": [c.ref for c in tree_ctx],
                                  "raw": res.text, "parsed": len(threats)}) + "\n")
            rows.extend(threat_row(t, it["id"], code, pos) for t in threats)
            print(f"  [{n}/{len(jobs)}] interaction {it['id']} {pos:>2} {code:<2} -> {len(threats)} threat(s)")

    out_csv = write_csv(rows, out_dir)
    stats = {"calls": len(jobs), "threats": len(rows), "input_tokens": tok_in,
             "output_tokens": tok_out, "llm_seconds": round(secs, 1),
             **settings_stats(cfg, config_path)}
    (out_dir / "run_stats.json").write_text(json.dumps(stats, indent=2))
    print(f"\nWrote {len(rows)} threats to {out_csv.relative_to(ROOT)}")
    print(f"Stats: {stats}")
    return out_csv
