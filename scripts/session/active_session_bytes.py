#!/usr/bin/env python3
# active_session_bytes.py: bytes since the last compaction of a transcript, read incrementally.
# Part of Utopia OS, an open framework for personal-AI-operations. MIT.
"""Bytes since the last compact_boundary and context bytes of a Claude Code transcript, incrementally.

Prints "<since> <total>": since = bytes after the last compact_boundary row, total = the whole file, both
without api-request rows (they are never reloaded into context). Same numbers as the full scan that
lib_active_session.sh used to run on every prompt, but only the bytes appended since the last call are
read: the transcript is append-only and reaches hundreds of MB, and this runs on every prompt.

State: $AGENT_ROOT/memory/state/active_session_scan.json (or $ACTIVE_SESSION_SCAN_STATE), one entry per transcript path (inode, offset of the last
complete line, since, total). A different inode, a shrunken file or a bad state entry falls back to a
full scan. Usage: active_session_bytes.py <transcript.jsonl> [--full] [--selftest]
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("AGENT_ROOT", str(Path(__file__).resolve().parents[2])))
STATE = os.environ.get("ACTIVE_SESSION_SCAN_STATE", str(ROOT / "memory" / "state" / "active_session_scan.json"))
API = b'{"type":"api-request'


def scan(f, since, total):
    """Consume complete lines from the current position. -> (since, total, bytes_consumed)"""
    used = 0
    for line in f:
        if not line.endswith(b"\n"):
            break               # partial last line: a writer is mid-append, read it next time
        used += len(line)
        if line.startswith(API):
            continue            # first: a logged request body can quote compact_boundary and must not reset
        if b"compact_boundary" in line:
            since = 0
        since += len(line)
        total += len(line)
    return since, total, used


def measure(path, state_path=STATE, full=False):
    st = os.stat(path)
    try:
        state = json.load(open(state_path))
        if not isinstance(state, dict):
            state = {}
    except Exception:
        state = {}
    e = state.get(path) or {}
    ok = (not full and e.get("ino") == st.st_ino and isinstance(e.get("off"), int)
          and 0 <= e["off"] <= st.st_size and isinstance(e.get("since"), int) and isinstance(e.get("total"), int))
    off, since, total = (e["off"], e["since"], e["total"]) if ok else (0, 0, 0)
    with open(path, "rb") as f:
        f.seek(off)
        since, total, used = scan(f, since, total)
    # the unconsumed partial line still counts toward both numbers, as it did in the full scan
    extra = st.st_size - (off + used)
    state = {k: v for k, v in state.items() if os.path.exists(k)}
    state[path] = {"ino": st.st_ino, "off": off + used, "since": since, "total": total}
    try:
        d = os.path.dirname(state_path)
        os.makedirs(d, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=d, prefix=".scan-")
        with os.fdopen(fd, "w") as fh:
            json.dump(state, fh)
        os.replace(tmp, state_path)
    except Exception:
        pass
    return since + max(extra, 0), total + max(extra, 0)


def old(path):
    since = total = 0
    with open(path, "rb") as f:
        for line in f:
            if line.startswith(API):
                continue
            if b"compact_boundary" in line:
                since = 0
            since += len(line)
            total += len(line)
    return since, total


def selftest():
    d = tempfile.mkdtemp()
    p, s = os.path.join(d, "t.jsonl"), os.path.join(d, "state.json")
    rows = [b'{"type":"user","x":1}\n', b'{"type":"api-request-blob","big":"' + b"z" * 500 + b'"}\n',
            b'{"type":"system","subtype":"compact_boundary"}\n', b'{"type":"assistant","y":2}\n']
    open(p, "wb").write(b"".join(rows))
    checks = {"first call equals full scan": measure(p, s) == old(p)}
    open(p, "ab").write(b'{"type":"user","x":3}\n' + b'{"type":"api-request-shape"}\n')
    checks["incremental equals full scan"] = measure(p, s) == old(p)
    checks["only new bytes were read"] = json.load(open(s))[p]["off"] == os.path.getsize(p)
    open(p, "ab").write(b'{"type":"system","subtype":"compact_boundary"}\n{"type":"user"}\n')
    checks["new compact boundary resets since"] = measure(p, s) == old(p) and measure(p, s)[0] < measure(p, s)[1]
    open(p, "ab").write(b'{"type":"user","partial":')
    checks["partial last line equals full scan"] = measure(p, s) == old(p)
    open(p, "ab").write(b'1}\n')
    checks["completed line equals full scan"] = measure(p, s) == old(p)
    open(p, "wb").write(rows[0])
    checks["shrunken file falls back to full scan"] = measure(p, s) == old(p)
    open(s, "w").write("not json")
    checks["bad state falls back to full scan"] = measure(p, s) == old(p)
    for k, v in checks.items():
        print(("PASS " if v else "FAIL ") + k)
    print("%d/%d passed" % (sum(checks.values()), len(checks)))
    return 0 if checks and all(checks.values()) else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--selftest" in a:
        sys.exit(selftest())
    try:
        s_, t_ = measure(a[0], full="--full" in a)
        print(s_, t_)
    except Exception:
        sys.exit(1)
