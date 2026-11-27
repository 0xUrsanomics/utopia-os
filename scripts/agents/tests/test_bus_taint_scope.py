#!/usr/bin/env python3
# test_bus_taint_scope.py: regression test for which bus rows the hub's turn hook taints.
# Part of Utopia OS, an open framework for personal-AI-operations. MIT.
"""Regression test: bus_turn_poll.py must taint the hub with exactly the rows it prints.

Bug: the hook read the inbox with a tainting `poll --agent hub`, which returns EVERY pending row,
but it prints only the rows not seen before. Each turn re-tainted the hub with rows it was not
shown, and their 6h taint timer never lapsed while they stayed pending. The hook now polls with
--no-taint and taints only the ids it prints (`taint-add --ids`, trust read from the DB).

Runs ONLY on a scratch FLEET_BUS_DB, taint dir and AGENT_ROOT (seen cursor). Never touches the
live bus. Run: python3 scripts/agents/tests/test_bus_taint_scope.py"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent          # scripts/agents/tests
AGENTS_DIR = HERE.parent                         # scripts/agents
TMP = Path(tempfile.mkdtemp(prefix="bus_taint_scope_test_"))
(TMP / "root" / "memory" / "state").mkdir(parents=True)
ENV = dict(os.environ, FLEET_BUS_DB=str(TMP / "bus.db"), FLEET_BUS_TAINT_DIR=str(TMP / "taint"),
           FLEET_BUS_TEMPLATES=str(TMP / "templates.json"), AGENT_ROOT=str(TMP / "root"),
           FLEET_HUB_AGENT="hub")
os.environ.update(ENV)
(TMP / "templates.json").write_text(json.dumps({"templates": {"answer_query": {}}}))
sys.path.insert(0, str(AGENTS_DIR))
import fleet_bus as fb  # noqa: E402
assert fb.DB.resolve() != fb.LIVE_DB.resolve() and str(fb.DB).startswith(str(TMP)), "refusing: live DB"
fb.init()

passed, failed = 0, []


def check(name, cond, info=""):
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL {name} {str(info)[:300]}")


def cli(*args):
    p = subprocess.run([sys.executable, str(AGENTS_DIR / "fleet_bus.py"), *args], env=ENV,
                       capture_output=True, text=True, timeout=30)
    try:
        return p.returncode, json.loads(p.stdout or "null")
    except Exception:
        return p.returncode, p.stdout


def hook(*args):
    p = subprocess.run([sys.executable, str(AGENTS_DIR / "bus_turn_poll.py"), *args], env=ENV,
                       capture_output=True, text=True, timeout=30)
    return p.stdout


def tainted(agent):
    return set(fb._taint_live(fb._taint_load(agent)))


# ---- 1. poll --no-taint reads without tainting; a plain CLI poll still taints
old = fb.publish("runner", "hub", "task", {"text": "OLD-ROW already surfaced"}, origin="external:web:example.com/a")
rc, rows = cli("poll", "--agent", "hub", "--no-taint")
check("no_taint.reads", rc == 0 and any(x["id"] == old["id"] for x in rows), rows)
check("no_taint.untainted", tainted("hub") == set(), tainted("hub"))
rc, _ = cli("poll", "--agent", "hub")
check("plain_poll.taints", old["id"] in tainted("hub"), tainted("hub"))
fb.taint_clear("hub")

# ---- 2. the turn hook: one row already seen, one new -> only the printed row taints the hub
out = hook("--seed")
check("seed.ran", "seeded 1" in out, out)
new = fb.publish("runner", "hub", "task", {"text": "NEW-ROW for this turn"}, origin="external:web:example.com/b")
check("hook.start_clean", tainted("hub") == set(), tainted("hub"))
out = hook()
printed = {m["id"] for m in (old, new) if f"[{m['id'][:8]}]" in out}
check("hook.prints_new", new["id"] in printed and "NEW-ROW" in out, out)
check("hook.skips_seen", old["id"] not in printed, out)
check("hook.taint_equals_printed", tainted("hub") == printed, (tainted("hub"), printed))
check("hook.taint_level", fb.taint_level("hub") == "external", fb.taint_level("hub"))

# ---- 3. a quiet turn (nothing new) adds no taint
fb.taint_clear("hub")
out = hook()
check("quiet.no_output", out.strip() == "", out)
check("quiet.no_taint", tainted("hub") == set(), tainted("hub"))

# ---- 4. taint-add --ids: trust from the DB, unknown ids skipped
rc, res = cli("taint-add", "--agent", "hub", "--ids", f"{old['id']},nosuchid0001")
check("taint_add.count", rc == 0 and isinstance(res, dict) and res.get("tainted") == 1, res)
check("taint_add.ids", tainted("hub") == {old["id"]}, tainted("hub"))
check("taint_add.trust_from_db", fb.taint_level("hub") == "external", fb.taint_level("hub"))

print(f"passed={passed} failed={len(failed)} scratch={TMP}")
sys.exit(1 if failed or passed == 0 else 0)
