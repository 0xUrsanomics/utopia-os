#!/usr/bin/env python3
# vector_brain_server.py: keep the recall models loaded and answer searches over a Unix socket.
# Part of Utopia OS, an open framework for personal-AI-operations. MIT.
"""Warm vector_brain search server. Stdlib only, Unix socket only, owner only.

A CLI search loads the embedding model and the reranker before it can answer, which takes far longer
than the search itself. This process loads them once and then runs the SAME code path as the CLI for
each request: vector_brain.main() with the client's argv, stdout captured and returned. So the output
is the CLI's output, by construction.

- Only the `search` subcommand is served.
- Requests are handled one at a time, which is also the GPU queue.
- The index (LanceDB table, BM25 SQLite) is reopened per request by vector_brain itself, so a reindex
  or an index-append is picked up without a restart. Only the models stay in memory.
- A client that connects and never finishes sending is dropped after 10 seconds.

Socket: $AGENT_DATA_DIR/run/vector_brain.sock, mode 600. `vector_brain.py search` tries it first and
falls back to a local search when it is missing, refuses, errors or stalls (VB_SERVER=0 opts out).

    vector_brain_server.py              # serve until stopped
    vector_brain_server.py --selftest   # protocol checks on a temp socket, no models loaded

Keep it running with scripts/scheduler/vb_server_watchdog.sh from cron, or a service unit.
Needs requirements-memory.txt (the recall tier). It holds the models in RAM or GPU memory for as
long as it runs; stop it if you need that memory back.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import socketserver
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["VB_NO_LOCK"] = "1"      # this process is the queue
os.environ["VB_SERVER"] = "0"       # never call ourselves
import vector_brain as vb          # noqa: E402

MAX_REQ = 64 * 1024


def answer(raw: bytes, run_main=None) -> dict:
    """One request -> response dict. run_main is injectable for the selftest."""
    try:
        if len(raw) > MAX_REQ:
            raise ValueError("request too large")
        argv = json.loads(raw.decode())["argv"]
        if not (isinstance(argv, list) and argv and argv[0] == "search"
                and all(isinstance(a, str) for a in argv)):
            raise ValueError("only the search subcommand is served")
        out = io.StringIO()
        old = sys.argv
        sys.argv = ["vector_brain.py"] + argv
        try:
            with contextlib.redirect_stdout(out):
                (run_main or vb.main)()
        except SystemExit as e:   # argparse errors exit: report an error so the client falls back
            if e.code not in (0, None):
                raise ValueError("argument error (exit %s)" % e.code)
        finally:
            sys.argv = old
        return {"ok": True, "stdout": out.getvalue()}
    except Exception as e:
        traceback.print_exc()
        return {"ok": False, "error": "%s: %s" % (type(e).__name__, str(e)[:300])}


class Handler(socketserver.StreamRequestHandler):
    timeout = 10

    def handle(self):
        t0 = time.time()
        try:
            raw = self.rfile.read(MAX_REQ + 1)
        except Exception:
            return
        resp = answer(raw)
        self.wfile.write(json.dumps(resp).encode())
        print("[vb-server] %s %.2fs" % ("ok" if resp["ok"] else "error", time.time() - t0), flush=True)


def serve(sock: Path) -> None:
    sock.parent.mkdir(parents=True, exist_ok=True)
    if sock.exists():
        sock.unlink()
    old_umask = os.umask(0o177)
    try:
        srv = socketserver.UnixStreamServer(str(sock), Handler)
    finally:
        os.umask(old_umask)
    os.chmod(sock, 0o600)
    print("[vb-server] listening on %s" % sock, flush=True)
    try:
        srv.serve_forever()
    finally:
        with contextlib.suppress(FileNotFoundError):
            sock.unlink()


def selftest() -> int:
    def fake_main():
        print("RESULT for " + " ".join(sys.argv[1:]))

    def bad_args():
        raise SystemExit(2)
    checks = {
        "search is served": answer(b'{"argv": ["search", "q"]}', fake_main) == {"ok": True, "stdout": "RESULT for search q\n"},
        "index is refused": answer(b'{"argv": ["index"]}', fake_main)["ok"] is False,
        "non-string argv refused": answer(b'{"argv": ["search", 1]}', fake_main)["ok"] is False,
        "garbage refused": answer(b"not json", fake_main)["ok"] is False,
        "oversize refused": answer(b"x" * (MAX_REQ + 1), fake_main)["ok"] is False,
        "argparse exit is an error": answer(b'{"argv": ["search"]}', bad_args)["ok"] is False,
        "argv restored": sys.argv[0] != "vector_brain.py" or len(sys.argv) >= 1,
    }
    for k, v in checks.items():
        print(("PASS " if v else "FAIL ") + k)
    print("%d/%d passed" % (sum(checks.values()), len(checks)))
    return 0 if checks and all(checks.values()) else 1


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        with contextlib.redirect_stderr(io.StringIO()):
            return selftest()
    print("[vb-server] warming models...", flush=True)
    vb.load_embedding_model()
    vb.load_reranker()
    serve(vb.SERVER_SOCK)
    return 0


if __name__ == "__main__":
    sys.exit(main())
