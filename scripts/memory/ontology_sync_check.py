#!/usr/bin/env python3
# ontology_sync_check.py: nightly check that new knowledge reached the ontology layer.
# Part of Utopia OS, an open framework for personal-AI-operations. MIT.
"""Ontology sync check. No LLM, stdlib only, read-only except its own report.

Indexing new files for recall can be automatic. Deciding what a new domain's terms are cannot. This
script covers the gap between the two, so a folder of new digests does not sit outside the ontology
layer unnoticed:

  1. every folder under knowledge/ with MIN_FILES or more Markdown files has an ontology.json or is
     named in knowledge/ontology-index.md
  2. check_ontology.py passes on every ontology file (and found at least one)

Writes $ONTOLOGY_SYNC_REPORT_DIR/<date>.json. Exit 0 ok, 1 when something needs a person. With
ONTOLOGY_SYNC_NOTIFY set to an executable, that program is called with one argument (a short plain-text
summary) when the check fails; it is not called on a clean run.

    ontology_sync_check.py [--no-notify]
    ontology_sync_check.py --selftest

Env: AGENT_ROOT (default: two levels up), AGENT_KNOWLEDGE_DIR (default $AGENT_ROOT/knowledge),
ONTOLOGY_SYNC_REPORT_DIR (default $AGENT_ROOT/memory/state/ontology-sync), ONTOLOGY_SYNC_NOTIFY.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(os.environ.get("AGENT_ROOT", str(Path(__file__).resolve().parents[2])))
KNOWLEDGE = Path(os.environ.get("AGENT_KNOWLEDGE_DIR", str(ROOT / "knowledge")))
REPORT_DIR = Path(os.environ.get("ONTOLOGY_SYNC_REPORT_DIR", str(ROOT / "memory" / "state" / "ontology-sync")))
CHECKER = Path(__file__).resolve().parent / "check_ontology.py"
MIN_FILES = 3


def uncovered_dirs(knowledge: Path) -> list:
    index_file = knowledge / "ontology-index.md"
    index = index_file.read_text(encoding="utf-8") if index_file.exists() else ""
    gaps = []
    for d in sorted(p for p in knowledge.iterdir() if p.is_dir()):
        n = sum(1 for _ in d.rglob("*.md"))
        if n < MIN_FILES:
            continue
        if (d / "ontology.json").exists() or ("knowledge/" + d.name) in index:
            continue
        gaps.append({"dir": "knowledge/" + d.name, "files": n})
    return gaps


def run_checker(root: Path, knowledge: Path) -> dict:
    env = dict(os.environ, AGENT_ROOT=str(root), AGENT_KNOWLEDGE_DIR=str(knowledge))
    try:
        p = subprocess.run([sys.executable, str(CHECKER)], capture_output=True, text=True, timeout=300, env=env)
        return {"rc": p.returncode, "tail": (p.stdout + p.stderr).strip()[-400:]}
    except Exception as e:   # a checker that cannot run is a failure, not a pass
        return {"rc": 99, "tail": type(e).__name__}


def build_report(root: Path, knowledge: Path) -> dict:
    gaps, chk = uncovered_dirs(knowledge), run_checker(root, knowledge)
    return {"ts": datetime.now().astimezone().isoformat(timespec="seconds"), "uncovered_dirs": gaps,
            "checker": chk, "ok": not gaps and chk["rc"] == 0}


def summary(rep: dict) -> str:
    lines = ["Ontology sync check needs attention:"]
    lines += ["- knowledge folder without ontology or index entry: %s (%d files)" % (g["dir"], g["files"])
              for g in rep["uncovered_dirs"]]
    if rep["checker"]["rc"] == 2:
        lines.append("- no ontology file was found, so nothing was checked")
    elif rep["checker"]["rc"] != 0:
        lines.append("- check_ontology.py failed (exit %s)" % rep["checker"]["rc"])
    return "\n".join(lines)


def selftest() -> int:
    checks = {}
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        k = root / "knowledge"
        (k / "notes").mkdir(parents=True)
        for i in range(3):
            (k / "notes" / f"{i}.md").write_text("x\n", encoding="utf-8")
        (k / "tiny").mkdir()
        (k / "tiny" / "a.md").write_text("x\n", encoding="utf-8")
        checks["3 files and no ontology is a gap"] = [g["dir"] for g in uncovered_dirs(k)] == ["knowledge/notes"]
        (k / "ontology-index.md").write_text("reference only: knowledge/notes\n", encoding="utf-8")
        checks["named in the index is covered"] = uncovered_dirs(k) == []
        rep = build_report(root, k)
        checks["no ontology file anywhere is not ok"] = rep["ok"] is False and rep["checker"]["rc"] == 2
        (k / "notes" / "ontology.json").write_text(json.dumps(
            {"meta": {"name": "n", "version": "1", "as_of": "2026-01-05", "scope": "s"},
             "classes": [{"id": "Note", "definition": "A note."}], "relations": [],
             "instances": [{"id": "n0", "class": "Note", "defined_in": "knowledge/notes/0.md", "anchors": ["x"]}]}),
            encoding="utf-8")
        checks["a passing ontology is ok"] = build_report(root, k)["ok"] is True
        (k / "notes" / "0.md").write_text("changed\n", encoding="utf-8")
        bad = build_report(root, k)
        checks["a broken anchor is not ok"] = bad["ok"] is False and bad["checker"]["rc"] == 1
        checks["summary names the failure"] = "check_ontology.py failed" in summary(bad)
    for name, v in checks.items():
        print(("PASS " if v else "FAIL ") + name)
    print("%d/%d passed" % (sum(checks.values()), len(checks)))
    return 0 if checks and all(checks.values()) else 1


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        return selftest()
    rep = build_report(ROOT, KNOWLEDGE)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORT_DIR / (datetime.now().astimezone().strftime("%Y-%m-%d") + ".json")
    path.write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps({"ok": rep["ok"], "uncovered": len(rep["uncovered_dirs"]), "checker_rc": rep["checker"]["rc"]}))
    if not rep["ok"]:
        print(summary(rep))
        notify = os.environ.get("ONTOLOGY_SYNC_NOTIFY")
        if notify and "--no-notify" not in sys.argv[1:]:
            try:
                subprocess.run([notify, summary(rep)], timeout=30)
            except Exception as e:
                print("notify failed: " + type(e).__name__, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
