#!/usr/bin/env python3
# research_wire.py: keyword-filtered intake of high-volume research feeds, with no LLM in the loop.
# Part of Utopia OS, an open framework for personal-AI-operations. MIT.
"""Research wire: high-volume RSS/Atom feeds into knowledge/research-wire/, filtered by keyword.

Preprint servers and science news sites publish hundreds of items a day, mostly outside any one
operator's domains. Feeding them to an LLM judge wastes its budget on noise. This lane uses no model:
it fetches each feed in the config, keeps only items whose title or abstract matches a keyword of a
topic that feed is scoped to, and appends title + abstract to one Markdown file per day,
knowledge/research-wire/YYYY-MM/YYYY-MM-DD.md. The recall index then makes them searchable.

An item here is a lead, never a source: it is unreviewed feed text. Before one supports a claim, open
the paper and write a digest of your own.

    research_wire.py [--config PATH] [--dry-run]
    research_wire.py --selftest          # parser, filter and dedupe checks, no network

Config (JSON, see research-wire.example.json):
  topics   {"<topic>": ["keyword", "prefix*", ...]}   whole words, case-insensitive; trailing * = prefix
  feeds    [{"name", "slug", "url", "topics": ["<topic>", ...]}]
  max_abstract_chars (default 1500), max_kept_per_feed_per_run (default 40)

Exit codes: 0 ok, 1 nothing fetched from any feed (a run that read nothing is a fail), 2 bad config.

Env:
  AGENT_ROOT           repo root (default: two levels up)
  RESEARCH_WIRE_CONFIG default $AGENT_ROOT/scripts/pipeline/research-wire.json
  RESEARCH_WIRE_OUT    default $AGENT_ROOT/knowledge/research-wire
  RESEARCH_WIRE_STATE  default $AGENT_ROOT/memory/state/research-wire (seen links, feed health, run log)
  RESEARCH_WIRE_UA     User-Agent sent to feeds (default "research-wire/1.0")

State kept: seen links for 60 days (so an item is written once), and per feed the last day it had any
items. A feed with no items for 4 days is listed under "stale" in the run summary: announcement lists
are legitimately empty on some days, so one empty day is not an error.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(os.environ.get("AGENT_ROOT", str(Path(__file__).resolve().parents[2])))
CONFIG = Path(os.environ.get("RESEARCH_WIRE_CONFIG", str(ROOT / "scripts" / "pipeline" / "research-wire.json")))
OUT = Path(os.environ.get("RESEARCH_WIRE_OUT", str(ROOT / "knowledge" / "research-wire")))
STATE = Path(os.environ.get("RESEARCH_WIRE_STATE", str(ROOT / "memory" / "state" / "research-wire")))
UA = os.environ.get("RESEARCH_WIRE_UA", "research-wire/1.0")
SEEN_KEEP_DAYS = 60
STALE_DAYS = 4
MAX_FEED_BYTES = 8 * 1024 * 1024


def clean(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def compile_topics(topics: dict) -> dict:
    out = {}
    for name, words in topics.items():
        parts = []
        for w in words:
            w = w.strip().lower()
            if not w:
                continue
            parts.append(r"\b" + re.escape(w[:-1]) if w.endswith("*") else r"\b" + re.escape(w) + r"\b")
        if parts:
            out[name] = re.compile("|".join(parts), re.I)
    return out


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _date(s: str):
    s = (s or "").strip()
    if not s:
        return None
    try:
        return parsedate_to_datetime(s)
    except Exception:
        pass
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def parse_feed(raw: bytes) -> list:
    """RSS 2.0, RSS 1.0 (RDF) and Atom -> [{title, link, summary, published}]. Feed text is untrusted:
    a feed that declares its own XML entities is refused (entity-expansion attacks), the stdlib parser
    does not fetch external entities, and nothing here is executed."""
    if b"<!ENTITY" in raw[:65536] or b"<!entity" in raw[:65536]:
        raise ValueError("feed declares XML entities: refused")   # entity-expansion bombs; feeds do not need them
    root = ET.fromstring(raw)
    items = []
    for el in root.iter():
        if _local(el.tag) not in ("item", "entry"):
            continue
        d = {"title": "", "link": "", "summary": "", "published": None}
        for ch in el:
            t = _local(ch.tag)
            text = ch.text or ""
            if t == "title":
                d["title"] = text
            elif t == "link":
                href = ch.attrib.get("href")
                if href and ch.attrib.get("rel", "alternate") == "alternate":
                    d["link"] = d["link"] or href
                elif text.strip():
                    d["link"] = d["link"] or text.strip()
            elif t in ("description", "summary", "abstract"):
                d["summary"] = d["summary"] or text
            elif t in ("encoded", "content") and not d["summary"]:
                d["summary"] = text
            elif t in ("pubdate", "published", "updated", "date") and d["published"] is None:
                d["published"] = _date(text)
        if d["link"]:
            items.append(d)
    return items


def fetch(url: str) -> bytes:
    if not url.lower().startswith(("https://", "http://")):
        raise ValueError("only http(s) feed URLs are fetched")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read(MAX_FEED_BYTES)


def select(entries: list, feed: dict, rx: dict, seen: dict, today: str, max_abs: int, cap: int):
    """-> (blocks, stats). Marks every new link as seen, kept or not, so it is judged once."""
    blocks, new, kept, over = [], 0, 0, 0
    for e in entries:
        link = e["link"]
        if link in seen:
            continue
        new += 1
        seen[link] = today
        title, abstract = clean(e["title"]), clean(e["summary"])
        hit = [t for t in feed.get("topics", []) if t in rx and rx[t].search(title + " " + abstract)]
        if not hit:
            continue
        if kept >= cap:
            over += 1
            continue
        kept += 1
        if len(abstract) > max_abs:
            abstract = abstract[:max_abs].rsplit(" ", 1)[0] + " [cut]"
        pub = e["published"].date().isoformat() if e["published"] else "unknown"
        blocks.append(f"### {title}\n- source: {feed['name']}\n- topics: {', '.join(hit)}\n"
                      f"- published: {pub}\n- link: {link}\n\n{abstract}\n")
    return blocks, {"feed": feed["slug"], "entries": len(entries), "new": new, "kept": kept, "over_cap": over}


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


def run(config: Path, dry: bool = False) -> int:
    cfg = _load(config, None)
    if not cfg or not cfg.get("feeds") or not cfg.get("topics"):
        print("error: config needs feeds and topics (%s)" % config, file=sys.stderr)
        return 2
    rx = compile_topics(cfg["topics"])
    max_abs = int(cfg.get("max_abstract_chars", 1500))
    cap = int(cfg.get("max_kept_per_feed_per_run", 40))
    now = datetime.now(timezone.utc)
    today = datetime.now().astimezone().strftime("%Y-%m-%d")
    seen = _load(STATE / "seen.json", {})
    health = _load(STATE / "health.json", {})
    fetched, all_blocks, stats, failed = 0, [], [], 0
    for f in cfg["feeds"]:
        try:
            entries = parse_feed(fetch(f["url"]))
        except Exception as e:
            print(f"WARN {f['slug']}: {type(e).__name__}", file=sys.stderr)
            failed += 1
            stats.append({"feed": f["slug"], "error": type(e).__name__})
            continue
        fetched += len(entries)
        if entries:
            health.setdefault(f["slug"], {})["last_nonzero"] = today
        blocks, st = select(entries, f, rx, seen, today, max_abs, cap)
        all_blocks += blocks
        stats.append(st)
        print(f"{f['slug']}: {st['entries']} entries, {st['new']} new, {st['kept']} kept"
              + (f", {st['over_cap']} over cap" if st["over_cap"] else ""))
    stale = []
    for f in cfg["feeds"]:
        h = health.setdefault(f["slug"], {})
        h.setdefault("first_seen", today)
        last = h.get("last_nonzero") or h["first_seen"]
        age = (datetime.strptime(today, "%Y-%m-%d") - datetime.strptime(last, "%Y-%m-%d")).days
        if age >= STALE_DAYS:
            stale.append(f"{f['slug']} ({age} days without items)")
    if not dry:
        if all_blocks:
            path = OUT / today[:7] / (today + ".md")
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                path.write_text(f"---\ntype: research-wire\ndate: {today}\nstatus: raw\n"
                                "note: keyword-filtered feed text, not reviewed, not claims we hold\n---\n\n"
                                f"# Research wire {today}\n\n", encoding="utf-8")
            with path.open("a", encoding="utf-8") as fh:
                fh.write("\n".join(all_blocks) + "\n")
        cut = (now - timedelta(days=SEEN_KEEP_DAYS)).strftime("%Y-%m-%d")
        _save(STATE / "seen.json", {k: v for k, v in seen.items() if v >= cut})
        _save(STATE / "health.json", health)
        with (STATE / "runs.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": now.isoformat(timespec="seconds"), "stats": stats}) + "\n")
    print(json.dumps({"fetched": fetched, "kept": len(all_blocks), "failed_feeds": failed, "stale": stale}))
    if fetched == 0:
        print("error: no entries from any feed", file=sys.stderr)
        return 1
    return 0


def selftest() -> int:
    rss = b"""<?xml version='1.0'?><rss version='2.0'><channel><title>t</title>
<item><title>Agents &amp; memory</title><link>https://example.org/a</link>
<description>&lt;p&gt;A study of long-term memory in LLM agents.&lt;/p&gt;</description>
<pubDate>Tue, 06 Jan 2026 10:00:00 +0000</pubDate></item>
<item><title>Crop yields</title><link>https://example.org/b</link><description>Wheat.</description></item>
</channel></rss>"""
    atom = b"""<?xml version='1.0'?><feed xmlns='http://www.w3.org/2005/Atom'>
<entry><title>Tokenizer speed</title><link rel='alternate' href='https://example.org/c'/>
<summary>Faster tokenizers.</summary><updated>2026-01-06T10:00:00Z</updated></entry></feed>"""
    r, a = parse_feed(rss), parse_feed(atom)
    rx = compile_topics({"agents": ["llm agents", "memor*"], "tokens": ["token"]})
    feed = {"name": "T", "slug": "t", "topics": ["agents", "tokens"]}
    seen = {}
    blocks, st = select(r + a, feed, rx, seen, "2026-01-06", 1500, 40)
    blocks2, st2 = select(r + a, feed, rx, seen, "2026-01-07", 1500, 40)
    capped, st3 = select(r, feed, rx, {}, "2026-01-06", 1500, 0)
    checks = {
        "rss parsed": len(r) == 2 and r[0]["link"] == "https://example.org/a" and r[0]["published"] is not None,
        "atom parsed": len(a) == 1 and a[0]["link"] == "https://example.org/c" and a[0]["published"] is not None,
        "html stripped": "<p>" not in blocks[0] and "long-term memory" in blocks[0],
        "keyword keeps the match only": st["kept"] == 1 and "Agents & memory" in blocks[0],
        "whole-word match": "Tokenizer" not in "".join(blocks),
        "prefix match": bool(rx["agents"].search("memories")),
        "seen once": st2["new"] == 0 and not blocks2,
        "cap respected": st3["kept"] == 0 and st3["over_cap"] == 1 and not capped,
        "non-http url refused": _refuses("file:///etc/hostname"),
        "entity declaration refused": _entity_refused(),
        "empty config is exit 2": run(Path("/nonexistent/research-wire.json"), dry=True) == 2,
    }
    for k, v in checks.items():
        print(("PASS " if v else "FAIL ") + k)
    print("%d/%d passed" % (sum(checks.values()), len(checks)))
    return 0 if checks and all(checks.values()) else 1


def _entity_refused() -> bool:
    bomb = b"<?xml version='1.0'?><!DOCTYPE r [<!ENTITY a 'aaaa'>]><rss><channel><item><link>x</link></item></channel></rss>"
    try:
        parse_feed(bomb)
    except ValueError:
        return True
    return False


def _refuses(url: str) -> bool:
    try:
        fetch(url)
    except ValueError:
        return True
    except Exception:
        return False
    return False


def main() -> int:
    p = argparse.ArgumentParser(description="Keyword-filtered research feed intake (no LLM).")
    p.add_argument("--config", type=Path, default=CONFIG)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    if a.selftest:
        return selftest()
    return run(a.config, a.dry_run)


if __name__ == "__main__":
    sys.exit(main())
