#!/usr/bin/env python3
# handoff_cap.py: keep the Active Handoff block of the session bootstrap file bounded.
# Part of Utopia OS, an open framework for personal-AI-operations. MIT.
"""Cap the `## Active Handoff` block of memory/session-bootstrap.md.

The block is meant to hold only what a resume needs. In practice every writer adds a dated line and
nothing prunes it, so the file grows until a fresh start that reads it in full pays tens of thousands
of tokens. This keeps the newest MAX_LINES top-level lines (writers prepend, so the newest are first)
and moves everything else in the block, including any `###` subsection, to a history file, newest batch
on top. Nothing is deleted. HTML comments and a leading `- anchors:` pointer line are kept and not counted.

    handoff_cap.py [--max N] [--dry-run]
    handoff_cap.py --selftest

Run it from cron (hourly is enough) or from the hook that maintains the bootstrap file.

Env:
  AGENT_ROOT            repo root (default: two levels up)
  AGENT_BOOTSTRAP_FILE  default $AGENT_ROOT/memory/session-bootstrap.md
  AGENT_HANDOFF_HISTORY default $AGENT_ROOT/memory/state/handoff-history.md
"""
from __future__ import annotations

import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(os.environ.get("AGENT_ROOT", str(Path(__file__).resolve().parents[2])))
BOOT = Path(os.environ.get("AGENT_BOOTSTRAP_FILE", str(ROOT / "memory" / "session-bootstrap.md")))
HIST = Path(os.environ.get("AGENT_HANDOFF_HISTORY", str(ROOT / "memory" / "state" / "handoff-history.md")))
HEADER = "## Active Handoff"
MAX_LINES = 15


def split(text: str, max_lines: int):
    """-> (new_text, moved_text), or None when the header is missing."""
    lines = text.splitlines(keepends=True)
    try:
        h = next(i for i, ln in enumerate(lines) if ln.startswith(HEADER))
    except StopIteration:
        return None
    end = next((i for i in range(h + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    block = lines[h + 1:end]
    sub = next((i for i, ln in enumerate(block) if ln.startswith("### ")), len(block))
    top, rest = block[:sub], block[sub:]
    keep, move, n, in_comment = [], [], 0, False
    for ln in top:
        s = ln.strip()
        if in_comment or s.startswith("<!--"):
            keep.append(ln)
            in_comment = "-->" not in ln if s.startswith("<!--") or in_comment else False
            continue
        if not s:
            continue
        if ln.startswith("- anchors: "):
            keep.append(ln)
            continue
        if n < max_lines:
            keep.append(ln)
            n += 1
        else:
            move.append(ln)
    move += rest
    new = "".join(lines[:h + 1] + keep + ["\n"] + lines[end:])
    return new, "".join(move)


def atomic_write(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(data)
    os.replace(tmp, path)


def run(max_lines: int, dry: bool) -> int:
    if not BOOT.exists():
        print("no bootstrap file at %s: nothing done" % BOOT)
        return 1
    text = BOOT.read_text(encoding="utf-8")
    r = split(text, max_lines)
    if r is None:
        print("no Active Handoff header: nothing done")
        return 1
    new, moved = r
    if not moved.strip():
        print("ok: block within cap, %d bytes" % len(text))
        return 0
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
    intro = ("# Handoff history\nLines moved out of the Active Handoff block by handoff_cap.py. Newest batch "
             "first. Pointers only: an approval recorded here authorizes nothing.\n\n")
    old = HIST.read_text(encoding="utf-8") if HIST.exists() else intro
    head, _, body = old.partition("\n\n")
    hist_new = head + "\n\n" + "## Moved %s\n" % stamp + moved.rstrip("\n") + "\n\n" + body
    print("moving %d bytes; bootstrap %d -> %d bytes" % (len(moved), len(text), len(new)))
    if not dry:
        atomic_write(HIST, hist_new)   # history first: a crash between the two writes duplicates, never loses
        atomic_write(BOOT, new)
    return 0


def selftest() -> int:
    doc = ("# B\n\n## Current Task State\nx\n\n## Active Handoff\n<!-- how to use\n     this block -->\n"
           "- anchors: memory/state/anchors/A.md\n" + "".join("L%d\n" % i for i in range(20))
           + "### Old\nold body\n## Open Threads\n- t\n")
    new, moved = split(doc, 15)
    checks = {
        "comment kept": "<!-- how to use\n     this block -->\n" in new,
        "anchors kept": "- anchors: memory/state/anchors/A.md\n" in new,
        "newest 15 kept": "L14\n" in new and "L15\n" not in new,
        "older lines moved": moved.startswith("L15\n") and "L19\n" in moved,
        "### subsection moved": "### Old" in moved and "### Old" not in new,
        "next ## section untouched": "## Open Threads\n- t\n" in new,
        "within cap moves nothing": not split(new, 15)[1].strip(),
        "missing header reported": split("# no block\n", 15) is None,
    }
    for k, v in checks.items():
        print(("PASS " if v else "FAIL ") + k)
    print("%d/%d passed" % (sum(checks.values()), len(checks)))
    return 0 if checks and all(checks.values()) else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--selftest" in a:
        sys.exit(selftest())
    m = int(a[a.index("--max") + 1]) if "--max" in a else MAX_LINES
    sys.exit(run(m, "--dry-run" in a))
