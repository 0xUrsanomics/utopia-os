#!/usr/bin/env python3
# rss_wire_buffer.py: accumulate short-window wire feeds into local buffers between harvests.
# Part of Utopia OS, an open framework for personal-AI-operations. MIT.
"""Wire buffer. Stdlib only, no model. Run it from cron more often than the harvest.

Some feeds expose only their last ten or twenty items, which on a busy wire is a few hours of news. A
harvest that polls twice a day misses most of it. This script fetches each feed in the wire config and
appends the items it has not stored yet to that feed's buffer file (.jsonl, one item per line).
rss_poller.py then reads the buffer for any feeds.json entry that carries "buffer": "<same path>", so
the harvest digests the buffered items together with everything else. Buffers keep KEEP_DAYS days.

    rss_wire_buffer.py [--config PATH] [--dry-run]
    rss_wire_buffer.py --selftest

Config (JSON, see wire-feeds.example.json): {"feeds": [{"name", "url", "buffer"}]}

Exit codes: 0 ok, 1 every feed failed or the config had no feeds, 2 bad config.
Env: AGENT_ROOT (default: two levels up), RSS_WIRE_CONFIG (default
$AGENT_ROOT/scripts/pipeline/wire-feeds.json), FEEDS_UA (see lib_feeds.py).

Pick the interval from the feed: if it holds N items and publishes M an hour, run at least every
N / M hours, with margin. Respect the publisher's terms; this reads the feed they publish and nothing else.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib_feeds import fetch, parse_feed  # noqa: E402

ROOT = Path(os.environ.get("AGENT_ROOT", str(Path(__file__).resolve().parents[2])))
CONFIG = Path(os.environ.get("RSS_WIRE_CONFIG", str(ROOT / "scripts" / "pipeline" / "wire-feeds.json")))
KEEP_DAYS = 7


def load_buffer(path: Path) -> list:
    out = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def write_buffer(path: Path, items: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items), encoding="utf-8")
    os.replace(tmp, path)


def merge(items: list, entries: list, now: datetime) -> tuple:
    """-> (items with the unseen entries appended and old ones dropped, number added)."""
    items = list(items)   # never mutate the caller's list
    known = {i.get("link") for i in items}
    added = 0
    for e in entries:
        if e["link"] in known:
            continue
        pub = e["published"]
        if pub is not None and pub.tzinfo is None:
            pub = pub.replace(tzinfo=timezone.utc)
        items.append({"link": e["link"], "title": (e["title"] or "").strip(), "summary": e["summary"] or "",
                      "published": pub.isoformat() if pub else None, "buffered_at": now.isoformat()})
        known.add(e["link"])
        added += 1
    cutoff = now - timedelta(days=KEEP_DAYS)

    def ts(i):
        try:
            t = datetime.fromisoformat(i.get("published") or i.get("buffered_at"))
            return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
        except Exception:
            return now
    return [i for i in items if ts(i) >= cutoff], added


def run(config: Path, dry: bool = False) -> int:
    try:
        feeds = json.loads(config.read_text(encoding="utf-8")).get("feeds", [])
    except Exception:
        print("error: cannot read config %s" % config, file=sys.stderr)
        return 2
    if not feeds:
        print("error: no feeds in config", file=sys.stderr)
        return 1
    now = datetime.now(timezone.utc)
    failed = 0
    for f in feeds:
        buf = Path(os.path.expanduser(f["buffer"]))
        try:
            entries = parse_feed(fetch(f["url"]))
        except Exception as e:
            print(f"WARN {f.get('name')}: {type(e).__name__}", file=sys.stderr)
            failed += 1
            continue
        items, added = merge(load_buffer(buf), entries, now)
        if not dry:
            write_buffer(buf, items)
        print(f"{f.get('name')}: +{added} new, {len(items)} in buffer")
    return 1 if failed == len(feeds) else 0


def selftest() -> int:
    import tempfile
    now = datetime(2026, 1, 6, 12, 0, tzinfo=timezone.utc)
    e = lambda link, days_ago: {"link": link, "title": " T ", "summary": "s", "published": now - timedelta(days=days_ago)}
    items, added = merge([], [e("a", 0), e("b", 1)], now)
    items2, added2 = merge(items, [e("b", 1), e("c", 0)], now)
    items3, _ = merge(items2, [e("old", 9)], now)
    checks = {
        "new entries appended": added == 2 and [i["link"] for i in items] == ["a", "b"],
        "known link not duplicated": added2 == 1 and [i["link"] for i in items2] == ["a", "b", "c"],
        "older than the window dropped": "old" not in [i["link"] for i in items3],
        "title trimmed": items[0]["title"] == "T",
    }
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "sub" / "w.jsonl"
        write_buffer(p, items2)
        checks["buffer round-trips"] = load_buffer(p) == items2
        cfg = Path(d) / "c.json"
        cfg.write_text('{"feeds": []}', encoding="utf-8")
        checks["no feeds is exit 1"] = run(cfg) == 1
        checks["missing config is exit 2"] = run(Path(d) / "none.json") == 2
    for k, v in checks.items():
        print(("PASS " if v else "FAIL ") + k)
    print("%d/%d passed" % (sum(checks.values()), len(checks)))
    return 0 if checks and all(checks.values()) else 1


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        import contextlib, io
        with contextlib.redirect_stderr(io.StringIO()):
            return selftest()
    p = argparse.ArgumentParser(description="Accumulate wire feeds into local buffers.")
    p.add_argument("--config", type=Path, default=CONFIG)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    return run(a.config, a.dry_run)


if __name__ == "__main__":
    sys.exit(main())
