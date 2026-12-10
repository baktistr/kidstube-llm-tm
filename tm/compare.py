"""Compare an LLM threat table against your manual one, then score after you adjudicate.

Step 1  python -m tm compare --manual inputs/my_threats.csv --llm outputs/llm_threats_structured.csv
        -> outputs/adjudication.csv  (one row per threat, auto-matched where possible)
Step 2  open adjudication.csv and fill the `label` column for every row (see LABELS below)
Step 3  python -m tm score outputs/adjudication.csv
"""
from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

LABELS = {
    # rows that appear in BOTH tables (auto-matched or matched by you)
    "match": "same threat in both tables",
    # rows only in the LLM table
    "valid_new": "LLM found a real threat you missed",
    "wrong_node": "real concern, but mapped to the wrong LINDDUN node/category",
    "generic": "true in general but not specific to KidsTube / not grounded in the docs",
    "hallucinated": "relies on a feature, flow, or fact that KidsTube does not have",
    "duplicate": "repeats another LLM row",
    # rows only in your manual table
    "llm_missed": "a real threat the LLM did not find",
    "my_error": "on reflection, your manual threat was not valid",
}


def norm_id(x: str) -> str:
    x = (x or "").strip().upper().replace(" ", "")
    return re.sub(r"[^A-Z0-9.]", "", x)


def norm_pos(x: str) -> str:
    x = (x or "").strip().upper()
    return {"SOURCE": "S", "DATAFLOW": "DF", "DATA FLOW": "DF", "DESTINATION": "D"}.get(x, x)


def norm_inter(x: str) -> str:
    return re.sub(r"\s+", "", str(x or "")).lower()


def prefix(node: str, depth: int) -> str:
    return ".".join(node.split(".")[:depth])


def read(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def compare(manual_path: str, llm_path: str, out_path: str = "outputs/adjudication.csv", depth: int = 3) -> Path:
    """Auto-match = same interaction + originator, and node IDs equal, one an ancestor of the other
    (L.1 vs L.1.1), or siblings sharing the first `depth` levels (L.2.1.1 vs L.2.1.3 at depth 3)."""
    manual, llm = read(manual_path), read(llm_path)
    used: set[int] = set()
    out = []
    for m in manual:
        key = (norm_inter(m.get("Interaction")), norm_pos(m.get("Originator")))
        mid = norm_id(m.get("ID"))
        hit = None
        for j, l in enumerate(llm):
            if j in used:
                continue
            if (norm_inter(l.get("Interaction")), norm_pos(l.get("Originator"))) != key:
                continue
            lid = norm_id(l.get("ID"))
            if mid and lid and (lid == mid or lid.startswith(mid + ".") or mid.startswith(lid + ".")
                                or (depth and prefix(lid, depth) == prefix(mid, depth) and lid.count(".") >= depth - 1)):
                hit = j
                break
        if hit is not None:
            used.add(hit)
            l = llm[hit]
            out.append(_row("both", m, l, "match"))
        else:
            out.append(_row("manual_only", m, None, ""))
    for j, l in enumerate(llm):
        if j not in used:
            out.append(_row("llm_only", None, l, ""))

    out_p = Path(out_path)
    out_p.parent.mkdir(exist_ok=True)
    fields = ["status", "label", "note", "interaction", "originator",
              "manual_#", "manual_id", "manual_title", "llm_#", "llm_id", "llm_title", "llm_description",
              "llm_assumptions", "llm_evidence"]
    with open(out_p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(out)
    c = Counter(r["status"] for r in out)
    print(f"Manual threats: {len(manual)}   LLM threats: {len(llm)}")
    print(f"Auto-matched: {c['both']}   manual only: {c['manual_only']}   LLM only: {c['llm_only']}")
    print(f"Wrote {out_p}. Fill in the `label` column, then run: python -m tm score {out_p}")
    print("Auto-matching is only a first pass (same interaction + originator + related node). Expect to re-label some rows"
          " as `match` by hand when the same threat was given a different node.")
    return out_p


def _row(status, m, l, label):
    m, l = m or {}, l or {}
    return {
        "status": status, "label": label, "note": "",
        "interaction": m.get("Interaction") or l.get("Interaction", ""),
        "originator": m.get("Originator") or l.get("Originator", ""),
        "manual_#": m.get("#", ""), "manual_id": m.get("ID", ""), "manual_title": m.get("Threat Title", ""),
        "llm_#": l.get("#", ""), "llm_id": l.get("ID", ""), "llm_title": l.get("Threat Title", ""),
        "llm_description": l.get("Description", ""), "llm_assumptions": l.get("Assumptions", ""),
        "llm_evidence": l.get("Evidence", ""),
    }


def score(adjudication_path: str) -> dict:
    rows = read(adjudication_path)
    missing = [r for r in rows if not (r.get("label") or "").strip()]
    unknown = [r for r in rows if (r.get("label") or "").strip() and r["label"].strip() not in LABELS]
    if missing or unknown:
        print(f"{len(missing)} row(s) have no label and {len(unknown)} have an unknown label.")
        print("Valid labels: " + ", ".join(LABELS))
        if unknown:
            print("Unknown:", sorted({r['label'] for r in unknown}))
    lab = Counter((r.get("label") or "").strip() for r in rows)
    llm_total = sum(1 for r in rows if r["status"] in ("both", "llm_only"))
    manual_valid = lab["match"] + lab["llm_missed"]
    truth = manual_valid + lab["valid_new"]          # consolidated ground truth
    llm_correct = lab["match"] + lab["valid_new"]
    s = {
        "llm_threats": llm_total,
        "consolidated_ground_truth": truth,
        "llm_precision": round(llm_correct / llm_total, 3) if llm_total else None,
        "llm_recall_vs_consolidated": round(llm_correct / truth, 3) if truth else None,
        "your_recall_vs_consolidated": round(manual_valid / truth, 3) if truth else None,
        "hallucination_rate": round(lab["hallucinated"] / llm_total, 3) if llm_total else None,
        "generic_rate": round(lab["generic"] / llm_total, 3) if llm_total else None,
        "label_counts": dict(lab),
    }
    for k, v in s.items():
        print(f"{k:>30}: {v}")
    return s
