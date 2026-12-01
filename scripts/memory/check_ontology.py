#!/usr/bin/env python3
# check_ontology.py: mechanical checks for the per-domain ontology files under knowledge/.
# Part of Utopia OS, an open framework for personal-AI-operations. MIT.
"""Check every knowledge/<domain>/ontology.json. Stdlib only.

An ontology file names the things a knowledge domain talks about (classes), how they connect
(relations), and a few mapped instances that tie a name to the file and the exact text that defines
it. Prose drifts; this checker makes the drift loud. See docs/ontology-layer.md for the format.

Checks, per file:
  1. meta has name, version, as_of (YYYY-MM-DD) and scope
  2. class ids are unique and UpperCamelCase; relation ids are unique and snake_case
  3. a class parent resolves to a class of this file or an imported one
  4. relation domain and range resolve the same way
  5. every import names a real file, and every imported class or relation exists in it
  6. no class or relation redefines an imported name, or a name owned by another ontology file
  7. an instance's class resolves; its defined_in path exists; each anchor is an exact string that is
     found in that file (so "this is defined there" is tied to the text, not to memory)
  8. paths listed in start_here exist
Across files: an import cycle is reported.

    check_ontology.py                 # all ontology files under $AGENT_ROOT/knowledge
    check_ontology.py PATH [PATH...]  # only these files
    check_ontology.py --selftest      # a good fixture passes and each broken twin fails

Exit 0 pass, 1 failures, 2 nothing to check. Finding no ontology file is exit 2, never a pass.

Env: AGENT_ROOT (default: two levels up), AGENT_KNOWLEDGE_DIR (default $AGENT_ROOT/knowledge).
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("AGENT_ROOT", str(Path(__file__).resolve().parents[2])))
KNOWLEDGE = Path(os.environ.get("AGENT_KNOWLEDGE_DIR", str(ROOT / "knowledge")))
CAMEL = re.compile(r"^[A-Z][A-Za-z0-9]*$")
SNAKE = re.compile(r"^[a-z][a-z0-9_]*$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def find_files(knowledge: Path) -> list:
    return sorted(knowledge.glob("*/ontology.json"))


def _ids(items) -> list:
    return [i.get("id") for i in items or [] if isinstance(i, dict)]


def check_file(path: Path, root: Path, loaded: dict, owners: dict) -> tuple:
    """-> (failures, counts). loaded: {resolved path: parsed ontology}; owners: {name: first file that defined it}."""
    fails, counts = [], {"classes": 0, "relations": 0, "instances": 0, "anchors": 0, "imports": 0, "paths": 0}
    o = loaded[path.resolve()]
    rel = lambda p: str(p.relative_to(root)) if str(p).startswith(str(root)) else str(p)
    me = rel(path)
    meta = o.get("meta") or {}
    for k in ("name", "version", "as_of", "scope"):
        if not meta.get(k):
            fails.append(f"{me}: meta.{k} is missing")
    if meta.get("as_of") and not DATE.match(str(meta["as_of"])):
        fails.append(f"{me}: meta.as_of is not YYYY-MM-DD")
    classes, relations = o.get("classes") or [], o.get("relations") or []
    cids, rids = _ids(classes), _ids(relations)
    counts["classes"], counts["relations"] = len(cids), len(rids)
    for name, ids, rx, style in (("class", cids, CAMEL, "UpperCamelCase"), ("relation", rids, SNAKE, "snake_case")):
        for i in ids:
            if not isinstance(i, str) or not rx.match(i):
                fails.append(f"{me}: {name} id {i!r} is not {style}")
        for d in sorted({i for i in ids if ids.count(i) > 1}, key=str):
            fails.append(f"{me}: {name} id {d!r} is defined twice")
    imported_classes, imported_relations = set(), set()
    for imp in meta.get("imports") or []:
        counts["imports"] += 1
        src = (root / str(imp.get("from", ""))).resolve()
        if src not in loaded:
            fails.append(f"{me}: import from {imp.get('from')!r} is not an ontology file that was found")
            continue
        s_c, s_r = set(_ids(loaded[src].get("classes"))), set(_ids(loaded[src].get("relations")))
        for c in imp.get("classes") or []:
            (imported_classes.add(c) if c in s_c else fails.append(f"{me}: imported class {c!r} is not in {imp['from']}"))
        for r in imp.get("relations") or []:
            (imported_relations.add(r) if r in s_r else fails.append(f"{me}: imported relation {r!r} is not in {imp['from']}"))
    for i in cids + rids:
        if i in imported_classes or i in imported_relations:
            fails.append(f"{me}: {i!r} redefines a name it imports")
        elif isinstance(i, str) and owners.get(i, me) != me:
            fails.append(f"{me}: {i!r} is already defined in {owners[i]}")
        elif isinstance(i, str):
            owners.setdefault(i, me)
    known = set(cids) | imported_classes
    for c in classes:
        if c.get("parent") and c["parent"] not in known:
            fails.append(f"{me}: class {c.get('id')!r} has unknown parent {c['parent']!r}")
        if not c.get("definition"):
            fails.append(f"{me}: class {c.get('id')!r} has no definition")
    for r in relations:
        for end in ("domain", "range"):
            v = r.get(end)
            for name in (v if isinstance(v, list) else [v]):
                if name not in known:
                    fails.append(f"{me}: relation {r.get('id')!r} {end} {name!r} is not a known class")
    for inst in o.get("instances") or []:
        counts["instances"] += 1
        iid = inst.get("id")
        if inst.get("class") not in known:
            fails.append(f"{me}: instance {iid!r} has unknown class {inst.get('class')!r}")
        target = inst.get("defined_in")
        if not target:
            fails.append(f"{me}: instance {iid!r} has no defined_in")
            continue
        tp = root / target
        counts["paths"] += 1
        if not tp.is_file():
            fails.append(f"{me}: instance {iid!r} defined_in {target!r} does not exist")
            continue
        text = tp.read_text(encoding="utf-8", errors="replace")
        anchors = inst.get("anchors") or []
        if not anchors:
            fails.append(f"{me}: instance {iid!r} has no anchor (an exact string from {target})")
        for a in anchors:
            counts["anchors"] += 1
            if not a or a not in text:
                fails.append(f"{me}: instance {iid!r} anchor {a!r} is not in {target}")
    for p in meta.get("start_here") or []:
        counts["paths"] += 1
        if not (root / p).exists():
            fails.append(f"{me}: start_here path {p!r} does not exist")
    return fails, counts


def import_cycles(loaded: dict, root: Path) -> list:
    graph = {p: [(root / str(i.get("from", ""))).resolve() for i in (o.get("meta") or {}).get("imports") or []]
             for p, o in loaded.items()}
    out, state = [], {}

    def visit(n, trail):
        if state.get(n) == 2:
            return
        if state.get(n) == 1:
            out.append(" -> ".join(str(x.relative_to(root)) for x in trail[trail.index(n):] + [n]))
            return
        state[n] = 1
        for m in graph.get(n, []):
            if m in graph:
                visit(m, trail + [n])
        state[n] = 2
    for n in graph:
        visit(n, [])
    return out


def run(files: list, root: Path) -> int:
    if not files:
        print("no ontology.json found: nothing was checked (this is not a pass)")
        return 2
    loaded, fails = {}, []
    for f in files:
        try:
            loaded[f.resolve()] = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            fails.append(f"{f}: not valid JSON ({type(e).__name__})")
    # files with no imports first, so "already defined in" names the earlier owner
    order = sorted(loaded, key=lambda p: (len((loaded[p].get("meta") or {}).get("imports") or []), str(p)))
    owners, total = {}, {}
    for p in order:
        fl, counts = check_file(p, root, loaded, owners)
        fails += fl
        for k, v in counts.items():
            total[k] = total.get(k, 0) + v
    fails += ["import cycle: " + c for c in import_cycles(loaded, root)]
    print(f"ontology files: {len(loaded)}; " + "; ".join(f"{k} {v}" for k, v in sorted(total.items())))
    for f in fails:
        print("FAIL " + f)
    print("RESULT: " + ("PASS (0 failures)" if not fails else f"FAIL ({len(fails)} failures)"))
    return 1 if fails else 0


def _fixture(root: Path, mutate=None) -> list:
    (root / "knowledge" / "base").mkdir(parents=True, exist_ok=True)
    (root / "knowledge" / "shop").mkdir(parents=True, exist_ok=True)
    (root / "knowledge" / "base" / "01-sources.md").write_text("A Source is any document we cite.\n", encoding="utf-8")
    (root / "knowledge" / "shop" / "01-orders.md").write_text("An order is open until it ships.\n", encoding="utf-8")
    base = {"meta": {"name": "base", "version": "1.0", "as_of": "2026-01-05", "scope": "shared classes",
                     "start_here": ["knowledge/base/01-sources.md"]},
            "classes": [{"id": "Source", "definition": "A document we cite."}], "relations": [],
            "instances": [{"id": "S1", "class": "Source", "defined_in": "knowledge/base/01-sources.md",
                           "anchors": ["A Source is any document we cite."]}]}
    shop = {"meta": {"name": "shop", "version": "1.0", "as_of": "2026-01-05", "scope": "orders",
                     "imports": [{"from": "knowledge/base/ontology.json", "classes": ["Source"], "relations": []}]},
            "classes": [{"id": "Order", "definition": "A customer order."},
                        {"id": "OpenOrder", "parent": "Order", "definition": "An order not yet shipped."}],
            "relations": [{"id": "evidenced_by", "domain": "Order", "range": "Source"}],
            "instances": [{"id": "O1", "class": "OpenOrder", "defined_in": "knowledge/shop/01-orders.md",
                           "anchors": ["open until it ships"]}]}
    if mutate:
        mutate(base, shop)
    fb, fs = root / "knowledge" / "base" / "ontology.json", root / "knowledge" / "shop" / "ontology.json"
    fb.write_text(json.dumps(base), encoding="utf-8")
    fs.write_text(json.dumps(shop), encoding="utf-8")
    return [fb, fs]


def selftest() -> int:
    import contextlib, io
    cases = {
        "good fixture passes": (None, 0),
        "bad class id fails": (lambda b, s: s["classes"].append({"id": "bad_name", "definition": "x"}), 1),
        "unknown parent fails": (lambda b, s: s["classes"][1].update(parent="Nope"), 1),
        "unknown relation range fails": (lambda b, s: s["relations"][0].update(range="Nope"), 1),
        "missing imported class fails": (lambda b, s: s["meta"]["imports"][0].update(classes=["Ghost"]), 1),
        "redefining an imported name fails": (lambda b, s: s["classes"].append({"id": "Source", "definition": "x"}), 1),
        "redefining another file's name fails": (lambda b, s: (s["meta"].update(imports=[]), s["relations"].clear(), b["classes"].append({"id": "Order", "definition": "x"})), 1),
        "missing anchor text fails": (lambda b, s: s["instances"][0].update(anchors=["text that is not there"]), 1),
        "missing defined_in file fails": (lambda b, s: s["instances"][0].update(defined_in="knowledge/shop/none.md"), 1),
        "instance without anchors fails": (lambda b, s: s["instances"][0].update(anchors=[]), 1),
        "missing meta field fails": (lambda b, s: s["meta"].pop("as_of"), 1),
        "import cycle fails": (lambda b, s: b["meta"].update(imports=[{"from": "knowledge/shop/ontology.json", "classes": [], "relations": []}]), 1),
    }
    ok = 0
    for name, (mut, want) in cases.items():
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with contextlib.redirect_stdout(io.StringIO()):
                got = run(_fixture(root, mut), root)
        good = got == want
        ok += good
        print(("PASS " if good else "FAIL ") + name)
    with contextlib.redirect_stdout(io.StringIO()):
        empty = run([], Path("."))
    good = empty == 2
    ok += good
    print(("PASS " if good else "FAIL ") + "no ontology file is exit 2, not a pass")
    total = len(cases) + 1
    print(f"{ok}/{total} passed")
    return 0 if ok == total else 1


def main() -> int:
    args = sys.argv[1:]
    if "--selftest" in args:
        return selftest()
    files = [Path(a) for a in args] if args else find_files(KNOWLEDGE)
    return run(files, ROOT)


if __name__ == "__main__":
    sys.exit(main())
