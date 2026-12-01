#!/usr/bin/env python3
# handoff_add.py: put one dated line first in the Active Handoff block of the session bootstrap file.
# Part of Utopia OS, an open framework for personal-AI-operations. MIT.
"""Prepend one line to the `## Active Handoff` block of memory/session-bootstrap.md (newest first).

    handoff_add.py "<YYYY-MM-DD HH:MM TZ>: <task>, <status>, next: <step>, resume: <file>"

A leading HTML comment and a `- anchors:` pointer line stay above the new line. The block is kept
bounded by handoff_cap.py. A line that is already present is not added twice.

Env: AGENT_ROOT (default: two levels up), AGENT_BOOTSTRAP_FILE (default
$AGENT_ROOT/memory/session-bootstrap.md).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get("AGENT_ROOT", str(Path(__file__).resolve().parents[2])))
BOOT = Path(os.environ.get("AGENT_BOOTSTRAP_FILE", str(ROOT / "memory" / "session-bootstrap.md")))
HEADER = "## Active Handoff"


def insert(text: str, line: str):
    lines = text.splitlines(keepends=True)
    try:
        h = next(i for i, ln in enumerate(lines) if ln.startswith(HEADER))
    except StopIteration:
        return None
    j, in_comment = h + 1, False
    while j < len(lines):
        s = lines[j].strip()
        if in_comment:
            in_comment = "-->" not in lines[j]
        elif s.startswith("<!--"):
            in_comment = "-->" not in lines[j]
        elif s.startswith("- anchors: ") or not s:
            pass
        else:
            break
        j += 1
    if line.strip() in text:
        return text
    return "".join(lines[:j] + [line.strip() + "\n"] + lines[j:])


def main() -> int:
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        print(__doc__)
        return 2
    if not BOOT.exists():
        print("no bootstrap file at %s" % BOOT, file=sys.stderr)
        return 1
    new = insert(BOOT.read_text(encoding="utf-8"), sys.argv[1])
    if new is None:
        print("no Active Handoff header", file=sys.stderr)
        return 1
    BOOT.write_text(new, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
