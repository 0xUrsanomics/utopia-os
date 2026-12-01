#!/usr/bin/env python3
# rss_poller.py: fetch the feeds in a config and print the items not seen before, as JSON.
# Part of Utopia OS, an open framework for personal-AI-operations. MIT.
"""RSS/Atom poller. Stdlib only, no model. The first stage of a signal harvest.

    rss_poller.py poll [--config PATH] [--out FILE] [--max-age-hours N]
    rss_poller.py commit-seen [--pending FILE]
    rss_poller.py --selftest

`poll` prints (or writes to --out) a JSON object: {"items": [...], "feeds": [...per-feed stats...]}.
Each item is {feed, category, title, link, summary, published}. It does NOT mark anything as seen: it
writes the new links to a pending file. Run `commit-seen` only after the downstream step (a judge, a
digest, a write to your notes) has succeeded. A harvest that crashes halfway then sees the same items
on the next run instead of losing them.

Config (JSON, see feeds.example.json): {"feeds": [{"name", "url", "category", "max_age_hours",
"buffer"}]}. A feed with "buffer": "<path to a .jsonl>" is read from that file instead of the network:
rss_wire_buffer.py fills such buffers for feeds that expose only their last few items, so a poll that
runs twice a day still sees everything published in between.

Exit codes: 0 ok, 1 every feed failed or the config had no feeds (a poll that read nothing is a fail),
2 bad arguments or config.

Env:
  AGENT_ROOT        repo root (default: two levels up)
  RSS_CONFIG        default $AGENT_ROOT/scripts/pipeline/feeds.json
  RSS_STATE_DIR     default $AGENT_ROOT/memory/state/rss (seen.json, pending.json)
  FEEDS_UA          User-Agent (see lib_feeds.py)

Feed text is untrusted. Whatever consumes this output must treat titles and summaries as data.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib_feeds import clean, fetch, parse_feed  # noqa: E402

ROOT = Path(os.environ.get("AGENT_ROOT", str(Path(__file__).resolve().parents[2])))
CONFIG = Path(os.environ.get("RSS_CONFIG", str(ROOT / "scripts" / "pipeline" / "feeds.json")))
STATE = Path(os.environ.get("RSS_STATE_DIR", str(ROOT / "memory" / "state" / "rss")))
SEEN_KEEP_DAYS = 30
DEFAULT_MAX_AGE_HOURS = 48
MAX_SUMMARY = 1200


def _load(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)


def read_buffer(path: Path) -> list:
    """Items from a wire buffer (.jsonl written by rss_wire_buffer.py), in the parse_feed shape."""
    out = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(line)
        except Exception:
            continue
        pub = None
        try:
            pub = datetime.fromisoformat(d.get("published") or d.get("buffered_at"))
        except Exception:
            pass
        if d.get("link"):
            out.append({"title": d.get("title", ""), "link": d["link"], "summary": d.get("summary", ""), "published": pub})
    return out


def select(entries: list, feed: dict, seen: dict, now: datetime, default_age: int) -> list:
    """New, recent enough items of one feed. An item with no date is kept (its age cannot be judged)."""
    age = float(feed.get("max_age_hours", default_age))
    cutoff = now - timedelta(hours=age)
    out, local = [], set()
    for e in entries:
        link = e["link"]
        if link in seen or link in local:
            continue
        pub = e["published"]
        if pub is not None:
            if pub.tzinfo is None:
                pub = pub.replace(tzinfo=timezone.utc)
            if pub < cutoff:
                continue
        local.add(link)
        out.append({"feed": feed["name"], "category": feed.get("category", ""), "title": clean(e["title"]),
                    "link": link, "summary": clean(e["summary"])[:MAX_SUMMARY],
                    "published": pub.isoformat() if pub else None})
    return out


def poll(config: Path, out: Path | None, default_age: int) -> int:
    cfg = _load(config, None)
    feeds = (cfg or {}).get("feeds") or []
    if not feeds:
        print("error: no feeds in config (%s)" % config, file=sys.stderr)
        return 1
    seen = _load(STATE / "seen.json", {})
    now = datetime.now(timezone.utc)
    items, stats, failed = [], [], 0
    for f in feeds:
        try:
            if f.get("buffer"):
                entries = read_buffer(Path(os.path.expanduser(f["buffer"])))
            else:
                entries = parse_feed(fetch(f["url"]))
        except Exception as e:
            failed += 1
            stats.append({"feed": f.get("name"), "error": type(e).__name__})
            continue
        new = select(entries, f, seen, now, default_age)
        items += new
        stats.append({"feed": f.get("name"), "entries": len(entries), "new": len(new)})
    _save(STATE / "pending.json", {"ts": now.isoformat(timespec="seconds"), "links": [i["link"] for i in items]})
    payload = json.dumps({"items": items, "feeds": stats}, ensure_ascii=False, indent=1)
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload, encoding="utf-8")
        print(json.dumps({"items": len(items), "feeds": len(feeds), "failed": failed, "out": str(out)}))
    else:
        print(payload)
    return 1 if failed == len(feeds) else 0


def commit_seen(pending: Path | None = None) -> int:
    pend = _load(pending or (STATE / "pending.json"), None)
    if not pend or not isinstance(pend.get("links"), list):
        print("error: no pending file to commit", file=sys.stderr)
        return 1
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cut = (datetime.now(timezone.utc) - timedelta(days=SEEN_KEEP_DAYS)).strftime("%Y-%m-%d")
    seen = {k: v for k, v in _load(STATE / "seen.json", {}).items() if v >= cut}
    for link in pend["links"]:
        seen[link] = today
    _save(STATE / "seen.json", seen)
    _save(pending or (STATE / "pending.json"), {"ts": pend.get("ts"), "links": [], "committed": len(pend["links"])})
    print(json.dumps({"committed": len(pend["links"]), "seen_total": len(seen)}))
    return 0


def selftest() -> int:
    import tempfile
    global STATE
    now = datetime(2026, 1, 6, 12, 0, tzinfo=timezone.utc)
    mk = lambda link, hours_ago: {"title": "<b>T</b> " + link, "link": link, "summary": "s",
                                   "published": (now - timedelta(hours=hours_ago)) if hours_ago is not None else None}
    feed = {"name": "F", "category": "c", "max_age_hours": 24}
    entries = [mk("a", 1), mk("b", 30), mk("c", None), mk("a", 1)]
    got = select(entries, feed, {"zzz": "2026-01-01"}, now, 48)
    checks = {
        "old item dropped, undated kept, duplicate dropped": [i["link"] for i in got] == ["a", "c"],
        "title cleaned": got[0]["title"] == "T a",
        "seen item skipped": select(entries, feed, {"a": "2026-01-05"}, now, 48)[0]["link"] == "c",
    }
    with tempfile.TemporaryDirectory() as d:
        old_state, STATE = STATE, Path(d) / "state"
        try:
            buf = Path(d) / "wire.jsonl"
            fresh = datetime.now(timezone.utc).isoformat()
            buf.write_text(json.dumps({"link": "https://example.org/w1", "title": "W1", "summary": "x", "published": fresh}) + "\n", encoding="utf-8")
            cfg = Path(d) / "feeds.json"
            cfg.write_text(json.dumps({"feeds": [{"name": "Wire", "buffer": str(buf)}]}), encoding="utf-8")
            out = Path(d) / "out.json"
            rc1 = poll(cfg, out, 48)
            first = json.loads(out.read_text())["items"]
            rc2 = poll(cfg, out, 48)
            again = json.loads(out.read_text())["items"]
            checks["buffer feed is read"] = rc1 == 0 and [i["link"] for i in first] == ["https://example.org/w1"]
            checks["poll alone does not mark seen"] = rc2 == 0 and len(again) == 1
            checks["commit-seen marks seen"] = commit_seen() == 0 and (poll(cfg, out, 48), json.loads(out.read_text())["items"])[1] == []
            empty = Path(d) / "empty.json"
            empty.write_text('{"feeds": []}', encoding="utf-8")
            checks["no feeds is exit 1"] = poll(empty, out, 48) == 1
            bad = Path(d) / "bad.json"
            bad.write_text(json.dumps({"feeds": [{"name": "X", "url": "file:///etc/hostname"}]}), encoding="utf-8")
            checks["every feed failing is exit 1"] = poll(bad, out, 48) == 1
        finally:
            STATE = old_state
    for k, v in checks.items():
        print(("PASS " if v else "FAIL ") + k)
    print("%d/%d passed" % (sum(checks.values()), len(checks)))
    return 0 if checks and all(checks.values()) else 1


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        import contextlib, io
        buf = io.StringIO()
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(buf):
            rc = selftest()
        print("\n".join(l for l in buf.getvalue().splitlines() if l.startswith(("PASS", "FAIL")) or "passed" in l))
        return rc
    p = argparse.ArgumentParser(description="RSS/Atom poller (stdlib, no model).")
    sub = p.add_subparsers(dest="cmd")
    a = sub.add_parser("poll")
    a.add_argument("--config", type=Path, default=CONFIG)
    a.add_argument("--out", type=Path, default=None)
    a.add_argument("--max-age-hours", type=int, default=DEFAULT_MAX_AGE_HOURS)
    c = sub.add_parser("commit-seen")
    c.add_argument("--pending", type=Path, default=None)
    args = p.parse_args()
    if args.cmd == "poll":
        return poll(args.config, args.out, args.max_age_hours)
    if args.cmd == "commit-seen":
        return commit_seen(args.pending)
    p.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
