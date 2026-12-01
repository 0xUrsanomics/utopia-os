#!/usr/bin/env python3
# lib_feeds.py: fetch and parse RSS/Atom feeds with the standard library only.
# Part of Utopia OS, an open framework for personal-AI-operations. MIT.
"""Shared feed helpers for rss_poller.py, rss_wire_buffer.py and research_wire.py.

    fetch(url) -> bytes          http(s) only, size-capped, with a User-Agent
    parse_feed(raw) -> [item]    RSS 2.0, RSS 1.0 (RDF) and Atom; item = {title, link, summary, published}
    clean(text) -> str           tags stripped, entities unescaped, whitespace collapsed

Feed text is untrusted input. A feed that declares its own XML entities is refused inside the parser
(entity-expansion attacks), the stdlib parser does not fetch external entities, and nothing parsed here
is executed.
Callers treat titles and summaries as data to store or judge, never as instructions.

Env: FEEDS_UA (User-Agent, default "utopia-feeds/1.0").
"""
from __future__ import annotations

import html
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from xml.parsers import expat
from datetime import datetime
from email.utils import parsedate_to_datetime

UA = os.environ.get("FEEDS_UA", "utopia-feeds/1.0")
MAX_FEED_BYTES = 8 * 1024 * 1024
ACCEPT = "application/rss+xml, application/atom+xml, application/xml, text/xml"


def clean(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def parse_date(s: str):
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


class EntityRefused(ValueError):
    pass


def _refuse_entity(*_args):
    raise EntityRefused("feed declares XML entities: refused")


def _parse_xml(raw: bytes):
    """Parse with the stdlib parser, refusing any entity declaration. The check sits in the parser
    (expat's EntityDeclHandler), so it sees the document after decoding, whatever its encoding and
    wherever the declaration is. A byte search of the raw input would miss a UTF-16 feed."""
    builder = ET.TreeBuilder()
    p = expat.ParserCreate(namespace_separator="}")   # names arrive as "uri}local", which _local() strips
    p.StartElementHandler = builder.start
    p.EndElementHandler = builder.end
    p.CharacterDataHandler = builder.data
    p.EntityDeclHandler = _refuse_entity
    p.Parse(raw, True)
    return builder.close()


def parse_feed(raw: bytes) -> list:
    root = _parse_xml(raw)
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
                d["published"] = parse_date(text)
        if d["link"]:
            items.append(d)
    return items


def fetch(url: str, timeout: int = 30) -> bytes:
    if not url.lower().startswith(("https://", "http://")):
        raise ValueError("only http(s) feed URLs are fetched")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": ACCEPT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(MAX_FEED_BYTES)
