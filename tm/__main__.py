"""CLI:  python -m tm <command>

  check [--config C]            validate your DFD, list inputs, count planned messages and LLM calls (no API calls)
  chat-export [--only 1,2] [--config C]  Stage B with DARE: write one message per interaction to paste
  chat-import [--config C]      Stage B with DARE: check the saved answers and write the threat CSV
  structured [--only 1,2] [--config C]   Stage B over an API: one call per interaction x position x category
  compare --manual M --llm L    build outputs/adjudication.csv
  score ADJUDICATION_CSV        compute precision / recall / hallucination rate after labelling
  redact FILE                   print a file with secrets redacted (use before pasting into a chat LLM)
  models [--config C]           list the model ids your provider/key can use (one free API request)
"""
import argparse
import sys
from pathlib import Path

from . import chat
from . import compare as cmp
from . import pipeline
from .ingest import read_any, redact


def check_dfd(config_path="config.yaml"):
    cfg = pipeline.load_config(config_path)
    dfd = pipeline.load_yaml(pipeline.ROOT / cfg["inputs"]["dfd"])
    ids = {e["id"] for e in dfd["elements"]}
    ok_types = {"external_entity", "process", "data_store"}
    problems = []
    for e in dfd["elements"]:
        if e.get("type") not in ok_types:
            problems.append(f"element {e['id']}: type must be one of {sorted(ok_types)}")
    for it in dfd["interactions"]:
        for end in ("source", "destination"):
            if it.get(end) not in ids:
                problems.append(f"interaction {it.get('id')}: unknown {end} '{it.get(end)}'")
        if not it.get("data"):
            problems.append(f"interaction {it.get('id')}: describe the personal data in `data`")
    print("\n".join(problems) if problems else f"DFD OK: {len(ids)} elements, {len(dfd['interactions'])} interactions")
    print(f"DARE route: {len(dfd['interactions'])} messages, one per interaction. API route:")
    pipeline.run(config_path, dry_run=True)
    return not problems


def main(argv=None):
    p = argparse.ArgumentParser(prog="tm", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    ck = sub.add_parser("check")
    ck.add_argument("--config", default="config.yaml")
    s = sub.add_parser("structured")
    s.add_argument("--only", help="comma-separated interaction ids")
    s.add_argument("--config", default="config.yaml")
    ce = sub.add_parser("chat-export")
    ce.add_argument("--only", help="comma-separated interaction ids")
    ce.add_argument("--config", default="config.yaml")
    ci = sub.add_parser("chat-import")
    ci.add_argument("--config", default="config.yaml")
    c = sub.add_parser("compare")
    c.add_argument("--manual", required=True)
    c.add_argument("--llm", required=True)
    c.add_argument("--out", default="outputs/adjudication.csv")
    c.add_argument("--depth", type=int, default=3, help="node-ID prefix depth that counts as a match")
    sc = sub.add_parser("score")
    sc.add_argument("path")
    r = sub.add_parser("redact")
    r.add_argument("path")
    mo = sub.add_parser("models")
    mo.add_argument("--config", default="config.yaml")
    a = p.parse_args(argv)

    if a.cmd == "check":
        sys.exit(0 if check_dfd(a.config) else 1)
    if a.cmd == "structured":
        pipeline.run(a.config, only=a.only)
    elif a.cmd == "chat-export":
        chat.export(a.config, only=a.only)
    elif a.cmd == "chat-import":
        chat.import_answers(a.config)
    elif a.cmd == "compare":
        cmp.compare(a.manual, a.llm, a.out, a.depth)
    elif a.cmd == "score":
        cmp.score(a.path)
    elif a.cmd == "models":
        from .llm import from_config
        print("\n".join(from_config(pipeline.load_config(a.config)).list_models()))
    elif a.cmd == "redact":
        text, n = redact(read_any(Path(a.path)))
        print(text)
        print(f"\n[{n} secret(s) redacted]", file=sys.stderr)


if __name__ == "__main__":
    main()
