"""Stage B through a chat app (DARE), which has no API: write one message per interaction, read the answers back.

export()          writes <out_dir>/chat/system_prompt.txt and chat/messages/interaction_<id>.md, plus an empty
                  chat/answers/interaction_<id>.md for each. You paste each message into a NEW chat and save the
                  model's whole answer in the matching answers file.
import_answers()  checks the answers and writes the same files as the API pipeline (pipeline.run).

Retrieval is the same as in the API pipeline. The difference is granularity: one message covers all categories
and positions of an interaction, where the API pipeline makes one call for each.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from . import pipeline
from .pipeline import ROOT, POSITION_MEANING

MOCK = "[MOCK]"


def _name(interaction_id) -> str:
    return f"interaction_{re.sub(r'[^A-Za-z0-9_-]+', '_', str(interaction_id))}.md"


def _tree_context(by_category: dict, mapping: dict) -> str:
    """Excerpts grouped by category; one that several categories retrieved is printed only once."""
    seen, parts = set(), []
    for code, chunks in by_category.items():
        parts.append(f"### {code}: {mapping['categories'][code]['name']}")
        if not chunks:
            parts.append("(none retrieved)")
        for c in chunks:
            parts.append(f"[{c.ref}] (shown above)" if c.ref in seen else f"[{c.ref}]\n{c.text}")
            seen.add(c.ref)
    return "\n\n".join(parts)


def _mock_answer(it: dict, mapping: dict) -> str:
    threats = [{"interaction_id": str(it["id"]), "category": code, "originator": cat["positions"][0],
                "node_id": f"{code}.1", "node_title": f"{MOCK} placeholder node",
                "description": f"{MOCK} canned answer, not a real threat", "assumptions": f"{MOCK} none",
                "evidence": [MOCK], "confidence": "low"}
               for code, cat in mapping["categories"].items() if cat["positions"]]
    return "```json\n" + json.dumps({"threats": threats}, indent=1) + "\n```\n"


def export(config_path: str = "config.yaml", only: str | None = None, overrides: dict | None = None) -> Path:
    """Write the messages to paste. Answers you already saved are never overwritten (mock ones are)."""
    cfg = pipeline._merge(pipeline.load_config(config_path), overrides or {})
    dfd, mapping = pipeline.load_model(cfg)
    r = cfg["retrieval"]
    chat_dir = ROOT / cfg["run"]["out_dir"] / "chat"
    (chat_dir / "messages").mkdir(parents=True, exist_ok=True)
    (chat_dir / "answers").mkdir(exist_ok=True)
    elements = {e["id"]: e for e in dfd["elements"]}
    sys_index, tree_index = pipeline.build_indexes(cfg)
    system_prompt = (ROOT / "prompts/stage_b_dare_system.md").read_text(encoding="utf-8")
    template = (ROOT / "prompts/stage_b_dare_message.md").read_text(encoding="utf-8")
    (chat_dir / "system_prompt.txt").write_text(system_prompt, encoding="utf-8")

    mock = cfg["llm"]["provider"] == "mock"
    manifest, outdated = [], []
    wanted = set(only.split(",")) if only else None
    for it in dfd["interactions"]:
        if wanted and str(it["id"]) not in wanted:
            continue
        src, dst = elements[it["source"]], elements[it["destination"]]
        sys_ctx = pipeline.retrieve_system(sys_index, it, elements, r["top_k_system"])
        trees = {code: pipeline.retrieve_trees(tree_index, it, code, mapping, r["top_k_trees"])
                 for code, cat in mapping["categories"].items() if cat["positions"]}
        message = template.format(
            system=dfd.get("system", "KidsTube"), interaction_id=it["id"],
            source_name=src["name"], source_type=src["type"],
            destination_name=dst["name"], destination_type=dst["type"],
            data=it.get("data", ""), notes=it.get("notes", "none"),
            positions="\n".join(f"- {p}: {m}" for p, m in POSITION_MEANING.items()),
            categories="\n".join(f"- {code} ({mapping['categories'][code]['name']}) at "
                                 f"{', '.join(mapping['categories'][code]['positions'])}: "
                                 f"{mapping['definitions'][code]}" for code in trees),
            tree_context=_tree_context(trees, mapping), system_context=pipeline.fmt_chunks(sys_ctx))

        msg_path, ans_path = chat_dir / "messages" / _name(it["id"]), chat_dir / "answers" / _name(it["id"])
        saved = ans_path.read_text(encoding="utf-8") if ans_path.exists() else ""
        if MOCK in saved:
            saved = ""
        if saved.strip():
            if msg_path.exists() and msg_path.read_text(encoding="utf-8") != message:
                outdated.append(ans_path.name)
        else:
            ans_path.write_text(_mock_answer(it, mapping) if mock else "", encoding="utf-8")
        msg_path.write_text(message, encoding="utf-8")
        manifest.append({"interaction": str(it["id"]), "file": _name(it["id"]),
                         "tokens_estimate": (len(system_prompt) + len(message)) // 4,
                         "retrieved_system": [c.ref for c in sys_ctx],
                         "retrieved_trees": sorted({c.ref for cs in trees.values() for c in cs})})
    if not manifest:
        raise SystemExit(f"No interaction matches {only!r}. Check the ids in your DFD.")
    # the settings the messages were built with; import_answers() reads them back
    (chat_dir / "manifest.json").write_text(json.dumps({"config": cfg, "messages": manifest}, indent=2),
                                            encoding="utf-8")
    total = sum(m["tokens_estimate"] for m in manifest)
    print(f"\n{len(manifest)} message(s), about {total:,} input tokens in total "
          f"({total // len(manifest):,} per message)")
    print(f"System prompt: {(chat_dir / 'system_prompt.txt').relative_to(ROOT)}")
    print(f"Messages:      {(chat_dir / 'messages').relative_to(ROOT)}/")
    print(f"Save answers:  {(chat_dir / 'answers').relative_to(ROOT)}/  (same file name as the message)")
    if mock:
        print("provider is mock: the answer files were filled with canned answers.")
    if outdated:
        print(f"WARNING: these messages changed after you saved an answer, so ask them again: {', '.join(outdated)}")
    return chat_dir


def _parse(text: str) -> list | None:
    """The `threats` list, or None if the answer is not valid JSON (an empty list is a valid answer)."""
    m = re.search(r"\{.*\}", text, re.S)
    try:
        data = json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None
    threats = data.get("threats") if isinstance(data, dict) else None
    return threats if isinstance(threats, list) and all(isinstance(t, dict) for t in threats) else None


def import_answers(config_path: str = "config.yaml", overrides: dict | None = None,
                   usage: dict | None = None) -> Path:
    """Turn the saved answers into llm_threats_structured.csv, structured_log.jsonl and run_stats.json.

    `usage` holds what DARE's usage page shows: input_tokens, output_tokens, cost_usd (each optional).
    """
    current = pipeline._merge(pipeline.load_config(config_path), overrides or {})
    out_dir = ROOT / current["run"]["out_dir"]
    chat_dir = out_dir / "chat"
    if not (chat_dir / "manifest.json").exists():
        raise SystemExit("No messages found. Run the export step first.")
    manifest = json.loads((chat_dir / "manifest.json").read_text(encoding="utf-8"))
    # retrieval settings come from the export; the model may have been filled in afterwards
    cfg = {**manifest["config"], "llm": current["llm"]}
    mapping = pipeline.load_yaml(ROOT / cfg["inputs"]["mapping"])

    rows, log, missing, problems, notes, est_in, est_out = [], [], [], [], [], 0, 0
    for m in manifest["messages"]:
        path, iid = chat_dir / "answers" / m["file"], m["interaction"]
        raw = path.read_text(encoding="utf-8") if path.exists() else ""
        if not raw.strip():
            missing.append(iid)
            continue
        if MOCK in raw and cfg["llm"]["provider"] != "mock":
            problems.append(f"interaction {iid}: this is a mock answer. Export again, then paste the real one")
            continue
        threats = _parse(raw)
        if threats is None:
            problems.append(f"interaction {iid}: not valid JSON. Copy the whole code block; if it was cut off, raise "
                            f"the output limit and ask again in a new chat ({path.relative_to(ROOT)})")
            continue
        other = {str(t.get("interaction_id")) for t in threats if t.get("interaction_id")} - {iid}
        if other:
            problems.append(f"interaction {iid}: the answer is about interaction {', '.join(sorted(other))}. "
                            f"Was it pasted into the wrong file?")
            continue
        known = set(m["retrieved_system"]) | set(m["retrieved_trees"])
        for t in threats:
            code, pos = str(t.get("category", "")), str(t.get("originator", ""))
            if pos not in mapping["categories"].get(code, {}).get("positions", []):
                notes.append(f"interaction {iid}: {t.get('node_id')!r} has category {code!r} at position {pos!r}, "
                             f"which you did not ask for (kept)")
            row = pipeline.threat_row(t, iid, code, pos)
            rows.append(row)
            if cfg["llm"]["provider"] != "mock" and not any(ref in row["Evidence"] for ref in known):
                notes.append(f"interaction {iid}: {t.get('node_id')!r} cites no excerpt from the message (kept)")
        est_in += m["tokens_estimate"]
        est_out += len(raw) // 4
        log.append({"interaction": iid, "category": "all", "position": "all",
                    "retrieved_system": m["retrieved_system"], "retrieved_trees": m["retrieved_trees"],
                    "raw": raw, "parsed": len(threats)})
        print(f"  interaction {iid:>3} -> {len(threats)} threat(s)")

    for title, items in (("FIX THESE (not imported)", problems), ("CHECK BY HAND", notes)):
        if items:
            print(f"\n{title}:\n  " + "\n  ".join(items))
    if missing:
        print(f"\nNo answer saved yet for interaction(s): {', '.join(missing)}")
    if not log:
        raise SystemExit(f"\nNothing to import. Save the answers in {(chat_dir / 'answers').relative_to(ROOT)}/ first.")

    (out_dir / "config_used.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    with open(out_dir / "structured_log.jsonl", "w", encoding="utf-8") as f:
        f.writelines(json.dumps(entry) + "\n" for entry in log)
    out_csv = pipeline.write_csv(rows, out_dir)
    usage = {k: v for k, v in (usage or {}).items() if v is not None}
    stats = {"path": "chat", "calls": len(log), "messages_planned": len(manifest["messages"]), "threats": len(rows),
             "input_tokens": usage.get("input_tokens", est_in), "output_tokens": usage.get("output_tokens", est_out),
             "tokens_estimated": not {"input_tokens", "output_tokens"} <= set(usage),
             "cost_usd": usage.get("cost_usd"), "llm_seconds": None,
             **pipeline.settings_stats(cfg, config_path)}
    (out_dir / "run_stats.json").write_text(json.dumps(stats, indent=2))
    print(f"\nWrote {len(rows)} threats from {len(log)} of {len(manifest['messages'])} interactions "
          f"to {out_csv.relative_to(ROOT)}")
    return out_csv
