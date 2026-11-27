#!/usr/bin/env python3
# external_slop_gate.py: transcript-free HARD/WARN anti-AI-slop gate for external-facing artifacts.
# Part of Utopia OS, an open framework for personal-AI-operations. MIT.
"""
external_slop_gate.py . universal, register-agnostic anti-AI-slop gate for ANY
external-facing artifact (CV / cover letter / outreach email / deck copy / memo /
caption / published doc).

WHY THIS EXISTS (the gap it closes). A voice-fidelity gate needs an operator
interview transcript and scores "does this sound like the operator's personal
voice". That fits social posts and thought-leadership. It does NOT fit a formal
client deck, an outreach email, or a CV: those are professional register on
purpose, and most have no transcript to anchor against. Skills that only carry
anti-slop as PROSE advice ("apply the filter") never enforce it. This is the
enforced scan: transcript-free, voice-neutral, and it only flags
machine-generated TELLS, not professional word choice.

WHAT IT IS NOT. Not a voice gate. Not an AI-detector to game (never inject noise
to beat it; fix the actual tell). Not a design gate for visual slop.

PRECISION SPLIT (deliberate, so it does not false-block legit formal docs):
  HARD  = unambiguous AI tells + em/en dash + assistant openers + CV passion-filler
          + retracted claims + rejected phrases. A hit exits 1 (block). These are
          almost never legitimate in external output.
  WARN  = words that are context-legit in a formal register (robust, comprehensive,
          leverage...) + structural tells. Printed for review, do NOT change the
          exit code. This is what keeps a real professional deck from tripping.
  STRUCTURAL. Line-numbered, partly HARD:
    antithesis "X, not Y" family: BLOCK when a slogan-length (<=12 words), digit-free
              hit sits in a headline, TL;DR bullet, first sentence of a paragraph or
              last sentence of a section; WARN elsewhere.
    staccato  3+ consecutive sentences of <=6 words in one paragraph: BLOCK
              (tweets: WARN, via --tweet or '1/ 2/' numbering).
    opinion   "my bet/guess/take/... is", "I read this as": BLOCK when count >
              max(1, prose_words/1500) or 2+ in one section; a single one WARNs.
    Owner-verbatim escape: '>' lines in the text, or sentences found in '>' lines of
    --verbatim FILE (auto: verbatim-approved.md / interview-quotes.md / interview.md beside
    --file). Lines the owner approves in chat go in verbatim-approved.md, not
    interview-quotes.md, so they do not feed a voice gate's anchor score.
  COPY-EDIT. See copyedit():
    aphorism  3+ ## sections ending on a two-sentence kicker: BLOCK (1-2, or tweets: WARN).
    unused    "which I will call X" / "(X from here)", marked X never used again: BLOCK.
    WARN only: forward reference "(same report)" with no source earlier in its section,
              1-3 stray contractions in a 1,500+ word uncontracted text, one word spelled
              two ways (start-up/startup, tokenised/tokenized), hedge drift ("about 72%"
              in one place, "72%" in another).
  SHEEN. See sheen(). Essay-level tells that pass every word list. Line-numbered, also in
    --json "sheen". The statistical rules run on essays only (600+ body-prose words, not tweet
    register; else sheen.active = false with the reason). Two phrase-level rules run on any text
    and are HARD (res["sheen_block"], in hard_hit and hard_reasons): connector_glue idioms and
    self_narration. --structural-warn does NOT downgrade those two. The rest only WARN:
    punct_vacuum       ; : ? ! under 3/1k AND <= 2 contractions AND "do not / it is" pairs >= 6/1k
    section_modules    60%+ of ## sections end on a one-sentence closer of <= 18 words (or 70%
                       also open on a flat, anchorless first sentence), min 3 sections
    antithesis_ext     mirror pairs ("Code can be rolled back. A contract cannot be rolled back."),
                       "For a X, ... For a Y" splits, parallel "In churn, / In inertia," openers;
                       >= 1/1k and >= 3; sentences the "X, not Y" check caught are not recounted
    rule_of_three      lowercase triads >= 4.5/1k AND >= 70% of lists (min 6 lists)
    caveat_stack       scope caveats ("it does not test whether", "that count covers X only",
                       "speaking only for myself") >= 1.5/1k and >= 3
    length_uniformity  any 8-sentence window with length CV (stdev/mean) under 0.20
    verb_repetition    one utility verb (set, move, hold, sit ...) 4+ times in 150 words, or
                       10+ uses at 3+/1k (lemmas in the H1 title exempt)
    connector_glue     HARD: "and it does so", "as when it", "in doing so, it", "thereby X-ing";
                       WARN: 2+ ", so ..., and ..." splices in 30+ word sentences at 1.5/1k
    self_narration     HARD: "Here are four", "I watch three signals", "My answer starts with",
                       "The record supports", "this piece argues", "let me explain"
    absence_disclaimer 2+ "I could not find a ..." / "there is no published figure" lines
  TWEET CLOSER. See tweet_closer().
    tweet_aphorism_closer  BLOCK, tweet register only (--tweet or '1/ 2/' numbering). Reads the
               last two sentences of every tweet (TWEET_CLOSER_SCOPE "every"; "last" reads only
               the last tweet). Tweets split at '1/', '[1/4]', a 'T1' line or '## T1'; a single
               post is its own last tweet. Both <= 8 words, no digit, no parenthetical or quote,
               not a question, and a two-beat shape: ellipsis ("X won't be. Y will."), negflip
               ("... too. just not to zero."), echo (a shared word in the first 3 words of both,
               or the second opens on the first's last word), mirror (same function-word
               skeleton, "ads brought the crowd. subscriptions pay the bills."). Exempt: '>'
               lines, and pairs found in a '>' line of the verbatim files above. In
               hard_reasons(), --json "tweet_closer"; --structural-warn downgrades it like the
               other structural blocks.

USAGE
  external_slop_gate.py --file <path>          # scan a file
  external_slop_gate.py --stdin                # scan stdin
  external_slop_gate.py --file X --json        # machine-readable
  external_slop_gate.py --cv                   # add CV/cover-letter filler to HARD
  external_slop_gate.py --tweet                # tweet register (staccato and aphorism warn; tweet closer runs)
  external_slop_gate.py --verbatim FILE        # extra owner-verbatim '>' lines (repeatable)
  external_slop_gate.py --structural-warn      # structural and copy-edit hits never block
  external_slop_gate.py --selftest             # offline self-check, no file needed
  exit 0 = clean (no HARD hit) | 1 = HARD hit (block, fix before ship) | 2 = usage/error

RETRACTED CLAIMS. A correction recorded only as a prose lesson has to be remembered at copy time,
and stale drafts get copied anyway. So a JSON registry of retracted claims is a HARD block:
  {"claims": [{"id": "...", "pattern": "<regex>", "scope": "all" | "cv", "replacement": "..."}]}
Path: $AGENT_RETRACTED_CLAIMS, default $AGENT_ROOT/knowledge/retracted-claims.json (start from
knowledge/retracted-claims.example.json). Missing or
broken registry = no retracted-claim checks (it never blocks on its own).

REJECTED PHRASES. Phrases the owner has rejected in their written voice ("needless to say",
...). ANY occurrence is a HARD block with no quota, so this overrides the opinion quota above for
the listed phrases. Exempt only: '>' lines in the text, and sentences found in '>' lines of
verbatim-approved.md (beside --file, or passed as --verbatim). interview.md and
interview-quotes.md do NOT exempt them. --structural-warn does not downgrade them.
  {"phrases": [{"phrase": "...", "source": "...", "added": "YYYY-MM-DD"},
               {"regex": "<case-insensitive Python regex>", "note": "...", "source": "...", "added": "..."}]}
A row may carry "regex" instead of "phrase" for a shape-level tell a fixed phrase cannot catch
("By X I mean", "In a word, X"). Regex rows are not word-bounded for you: add \\b yourself.
Path: $AGENT_REJECTED_PHRASES, default $AGENT_ROOT/knowledge/rejected-phrases.json (start from
knowledge/rejected-phrases.example.json). No file = the check is off (printed as a note). A file
that exists but is unreadable or lists no phrase is a HARD block: a check that ran nothing is
not a pass.
"""
import sys, os, re, argparse, json

# -- HARD: unambiguous machine tells. A hit blocks. High precision on purpose. --
HARD_WORDS = [
    "delve", "tapestry", "treasure trove", "ever-evolving", "ever evolving",
    "underscores", "underscore the", "a testament to", "testament to",
    "it is important to note", "it's worth noting", "at the end of the day",
    "let's dive in", "let's dive into", "let me unpack", "let's unpack",
    "without further ado", "buckle up", "here's the thing", "here's the kicker",
    "let that sink in", "make no mistake", "needle in a haystack",
    "in today's fast-paced", "in today's ever", "in the world of",
    "speaks volumes", "at the heart of", "when it comes to",
    "navigating the", "the realm of", "in this article", "in conclusion,",
]
# -- HARD: assistant / AI-cliche OPENERS (only flagged at the very start). --
HARD_OPENERS = [
    "sure!", "sure,", "of course!", "of course,", "i'd be happy to",
    "i would be happy to", "absolutely!", "great question", "let me help",
    "certainly!", "here's a", "here is a", "as an ai", "in today's",
]
# -- HARD: CV / cover-letter passion-filler (only added under --cv). --
CV_FILLER = [
    "i am excited to", "i'm excited to", "i am thrilled", "i'm thrilled",
    "i am passionate about", "i'm passionate about", "excited about the opportunity",
    "proven track record", "results-driven", "results driven", "detail-oriented",
    "detail oriented", "team player", "go-getter", "hit the ground running",
    "wearing many hats", "wear many hats", "think outside the box",
    "outside the box", "hard-working", "self-starter", "fast-paced environment",
    "dynamic environment", "value add", "value-add", "i believe my", "my passion for",
]
# -- WARN: context-legit in a formal register. Printed, never blocks. --
WARN_WORDS = [
    "leverage", "streamline", "unlock", "comprehensive", "holistic", "seamless",
    "robust", "crucial", "pivotal", "foster", "elevate", "unleash", "synergy",
    "spearheaded", "landscape", "cutting-edge", "state-of-the-art", "game-changer",
    "game changer", "revolutionize", "empower", "bandwidth", "circle back",
    "boasts", "nestled", "realm", "stark contrast", "genuinely",
]

def _read(args):
    if args.stdin:
        return sys.stdin.read()
    if args.file:
        with open(args.file, encoding="utf-8", errors="replace") as f:
            return f.read()
    return None

def _strip_md(md):
    md = re.sub(r"^---\n.*?\n---\n", "", md, flags=re.S)   # frontmatter
    md = re.sub(r"`{1,3}[^`]*`{1,3}", " ", md)             # code spans
    return md

def _first_sentence(text):
    t = re.sub(r"\s+", " ", _strip_md(text)).strip().lower()
    m = re.split(r"(?<=[.?!])\s+", t)
    return m[0] if m else ""

def _find(text, phrases):
    """Case-insensitive hits. Single tokens are word-boundaried; multiword
    phrases match as substrings (already specific enough to not false-fire)."""
    low = text.lower()
    hits = []
    for p in phrases:
        if " " in p or "-" in p or "," in p:
            if p in low:
                hits.append(p)
        else:
            if re.search(r"\b" + re.escape(p) + r"\b", low):
                hits.append(p)
    return hits

DASH = re.compile("[\u2014\u2013]")  # em dash, en dash

# Claims a correction retracted. A match in scope is a HARD block (see the docstring).
_ROOT = os.environ.get("AGENT_ROOT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
RETRACTED = os.environ.get("AGENT_RETRACTED_CLAIMS") or os.path.join(_ROOT, "knowledge", "retracted-claims.json")

def _retracted(body, cv):
    try:
        rows = json.load(open(RETRACTED, encoding="utf-8")).get("claims", [])
    except Exception:
        return []  # a missing or broken registry never blocks a ship on its own
    flat = re.sub(r"\s+", " ", body)
    # Paraphrase net: a row may also carry "concept", a list of regex groups. It matches when
    # every group appears in ONE sentence, so a reworded copy of a retracted claim is caught,
    # not only the exact old wording.
    sentences = re.split(r"(?<=[.!?])\s+|\n+", body)
    def _concept(r):
        groups = r.get("concept") or []
        return bool(groups) and any(all(re.search(g, sen, re.I) for g in groups) for sen in sentences)
    return [r for r in rows if (r.get("scope") == "all" or (cv and r.get("scope") == "cv"))
            and (re.search(r["pattern"], flat, re.I) or _concept(r))]

# ---------------------------------------------------------------------------
# STRUCTURAL CHECKS:
#   ANTITHESIS  the "X, not Y" family ("tickets, not rides", "not X but Y",
#               "isn't X. It's Y", "less X, more Y").
#   STACCATO    3+ consecutive very short sentences inside one paragraph.
#   OPINION     "my bet is / my guess is / my take is ..." marker overuse.
# Each hit carries a line number. Blocking rules were calibrated on a small
# corpus of published long-form pieces, drafts, tweet drafts, a CV, a cover
# letter and daily briefings (see docs/content-gates.md). Owner-verbatim text is exempt: a
# blockquote line ('>') in the scanned text, or a sentence that appears in a
# '>' line of a verbatim file (interview.md / interview-quotes.md, the same
# convention a voice gate reads). Caller overrides apply unchanged because
# these feed hard_hit like every other HARD check.
# Reuse: the single-sentence "not X, it Y" / "not X but Y" regexes come from
# structure_repetition.py (_R1, _R3). Its two-sentence rule has no contractions
# ("isn't") and nothing catches the ", not Y" tail, so those are added here.
# ---------------------------------------------------------------------------
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import structure_repetition as _sr  # noqa: E402

STACCATO_MAX_WORDS = 6        # a sentence this short or shorter counts toward a run
STACCATO_MIN_RUN = 3          # run length that blocks (prose); tweets only warn
SLOGAN_MAX_WORDS = 12         # an antithesis this short reads as a slogan
OPINION_WORDS_PER_MARKER = 1500  # allowed markers = max(1, prose_words / 1500)
OPINION_MAX_PER_SECTION = 1
PROMINENT = ("headline", "tldr", "first-sentence", "closing")

_NEG_SKIP = r"(?!only\b|just\b|least\b|yet\b|until\b|because\b|even\b|always\b|necessarily\b|so\b|to\b|that\b|all\b|every\b|enough\b|counting\b|including\b)"
_A_TAIL = re.compile(r",\s+not\s+" + _NEG_SKIP + r"[^,;:!?]{1,60}[.!?]?\s*$", re.I)
_A_LESSMORE = re.compile(r"\b(?:less|fewer|more)\s+[\w$-]+(?:\s+[\w$-]+){0,3},\s+(?:more|less|fewer)\s+\w", re.I)
_NEG_AUX = re.compile(r"\b(?:isn't|aren't|wasn't|weren't|doesn't|don't|didn't|won't|can't|is not|are not|was not|"
                      r"were not|does not|do not|did not|will not|cannot|has not|have not|hasn't|haven't|never)\b", re.I)
_A_NEXT = re.compile(r"^(?:It|It's|It is|They|They're|They are)\b", re.I)
# "not a barrier but a moat" counts; a comma before "but" is a concession ("not signed yet, but the
# draft is public") and does not. structure_repetition._R1 counts both, so only its _R3 is reused.
_A_NOTBUT = re.compile(r"\bnot\b(?!\s+only\b)[^.!?,;:]{1,40}?\s+but\b(?!\s+also\b)", re.I)
_A_NOTSTART = re.compile(r"^Not\b", re.I)
_OPINION = re.compile(
    r"\bmy\s+(?:own\s+|honest\s+|working\s+)?(?:reading|read|view|opinion|bet|guess|take|pick)\b"
    r"(?:\s+(?:here|now|today|of\s+\w+(?:\s+\w+)?))?\s*(?:is|was|:)"
    r"|\bI\s+read\s+(?:this|that|it|these|those|them)\s+as\b", re.I)
_WORDRX = re.compile(r"[A-Za-z0-9$%][\w$%.,'/-]*")
_QUOTED = re.compile(r"\"[^\"\n]{1,300}\"|“[^”\n]{1,300}”")
_NOT_FOR_POSTING = re.compile(r"<!--\s*not for posting", re.I)
_TWEET_NUM = re.compile(r"^\s*\d{1,2}/\s", re.M)


def _nwords(s):
    return len(_WORDRX.findall(s))


def _norm(s):
    return " ".join(re.findall(r"[a-z0-9]+", s.lower()))


def load_verbatim(path):
    """Operator-verbatim lines = markdown blockquote lines ('>') of an interview
    file."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return [_norm(l.lstrip()[1:]) for l in f if l.lstrip().startswith(">") and l.strip() != ">"]
    except OSError:
        return []


_VB_TWEET_MARK = re.compile(r"^\s*(?:\d{1,2}/(?:\d{1,2})?|\[\d{1,2}/\d{1,2}\]|T\d{1,2}[.:)]?)\s+")


def _is_verbatim(s, verbatim):
    # a thread's "1/ " numbering is not part of the owner's words
    n = _norm(_VB_TWEET_MARK.sub("", s))
    return len(n.split()) >= 3 and any(f" {n} " in f" {v} " for v in verbatim)


def _mask(s):
    """Hide what is not the writer's own claim: tweet numbering, inline html,
    quoted spans and parentheticals (a "(accounts, not people)" gloss)."""
    s = re.sub(r"^\d+/\s*", "", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = _QUOTED.sub(lambda m: "Q" * len(m.group(0)), s)
    return re.sub(r"\([^()]*\)", lambda m: "Q" * len(m.group(0)), s)


def _clean_inline(s):
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"`[^`]*`", " ", s)
    return re.sub(r"[*_]{1,3}", "", s)


def _units(text):
    """Split into (kind, section, [(line, text)]) units with ORIGINAL 1-based line
    numbers. kind = heading | item | para | quote. Drops frontmatter, fences,
    tables, html comments and anything below a 'not for posting' marker."""
    text = re.sub(r"<!--(?!\s*not for posting)(.*?)-->", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S | re.I)
    lines = text.split("\n")
    i0 = 0
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                i0 = j + 1
                break
    units, cur, section, fence = [], [], 0, False

    def flush():
        nonlocal cur
        if cur:
            units.append(("para", section, cur))
            cur = []

    for idx in range(i0, len(lines)):
        ln, st = idx + 1, lines[idx].strip()
        if _NOT_FOR_POSTING.search(st):
            break
        if st.startswith("```"):
            fence = not fence
            flush()
            continue
        if fence:
            continue
        if not st or st.startswith("|"):
            flush()
            continue
        if st.startswith("#"):
            flush()
            section += 1
            units.append(("heading", section, [(ln, st.lstrip("#").strip())]))
            continue
        if st.startswith(">"):
            flush()
            units.append(("quote", section, [(ln, st.lstrip("> ").strip())]))
            continue
        mi = re.match(r"^(?:[-*+•]|\d+[.)])\s+(.*)$", st)
        if mi:
            flush()
            units.append(("item", section, [(ln, mi.group(1))]))
            continue
        cur.append((ln, st))
    flush()
    return units


def _sentences(unit_lines):
    out = []
    for ln, t in unit_lines:
        t = re.sub(r"\b(e\.g|i\.e|vs|etc|Mr|Ms|Dr|U\.S|No|approx)\.", lambda m: m.group(0).replace(".", "․"), _clean_inline(t))
        for p in re.split(r"(?<=[.!?])[\"”')\]]?\s+(?=[\"“(\[]?[A-Za-z0-9$])", t):
            p = p.replace("․", ".").strip()
            if not p:
                continue
            if out and not re.search(r"[.!?:][\"”')\]]?$", out[-1][1]):
                out[-1][1] += " " + p      # soft-wrapped sentence continues on the next line
            else:
                out.append([ln, p])
    return [(ln, p) for ln, p in out]


def _antithesis_form(s, nxt):
    m = _mask(s)
    if _A_TAIL.search(m):
        return "X, not Y"
    if _sr._R3.search(m):
        return "not X, it's Y"
    if _A_NOTBUT.search(m):
        return "not X but Y"
    if _A_LESSMORE.search(m):
        return "less X, more Y"
    if nxt is not None and _nwords(m) <= 10 and _nwords(nxt) <= 10:
        if _NEG_AUX.search(m) and _A_NEXT.match(_mask(nxt)):
            return "isn't X. It's Y (2 sentences)"
        if _A_NOTSTART.match(m) and _nwords(m) <= 8:
            return "Not X. Y (2 sentences)"
    return None


def structural(text, verbatim=(), tweet=None):
    """ANTITHESIS / STACCATO / OPINION hits with line numbers and a block list.
    tweet=None autodetects a numbered thread ('1/ ... 2/ ...')."""
    if tweet is None:
        tweet = len(_TWEET_NUM.findall(text)) >= 2
    units = _units(text)
    tldr_secs = {sec for k, sec, ul in units if k == "heading" and re.match(r"tl;?dr\b", ul[0][1], re.I)}
    split, last_in_sec = [], {}
    for kind, sec, ul in units:
        sents = [(ul[0][0], _clean_inline(ul[0][1]))] if kind == "heading" else _sentences(ul)
        split.append((kind, sec, sents))
        if kind in ("para", "item") and sents:
            last_in_sec[sec] = sents[-1]
    words, anti, stacc, opin, exempt = 0, [], [], [], []
    for kind, sec, sents in split:
        if kind == "quote":
            continue                      # blockquote = quoted or operator-verbatim text
        words += sum(_nwords(s) for _, s in sents)
        for k, (ln, s) in enumerate(sents):
            if _is_verbatim(s, verbatim):
                exempt.append({"line": ln, "sentence": s})
                continue
            form = _antithesis_form(s, sents[k + 1][1] if k + 1 < len(sents) else None)
            if form:
                if kind == "heading":
                    pos = "headline"
                elif kind == "item" and (sec in tldr_secs or re.match(r"tl;?dr", s, re.I)):
                    pos = "tldr"
                elif last_in_sec.get(sec) == (ln, s):
                    pos = "closing"
                elif k == 0:
                    pos = "first-sentence"
                else:
                    pos = "body"
                ms = _mask(s)
                factual = bool(re.search(r"\d", ms))
                slogan = _nwords(ms) <= SLOGAN_MAX_WORDS
                blocks = (pos in PROMINENT and slogan and not factual and not form.startswith("Not X")
                          and not (tweet and "2 sentences" in form))
                anti.append({"line": ln, "form": form, "position": pos, "sentence": s, "block": blocks})
            for mo in _OPINION.finditer(_mask(s)):
                opin.append({"line": ln, "section": sec, "marker": mo.group(0), "sentence": s})
        if kind in ("para", "item"):
            # a short sentence is owner-verbatim when it sits inside a window of up to 4
            # neighbouring sentences that appears in a '>' line; verbatim sentences break a run
            vb = set()
            if verbatim:
                for i in range(len(sents)):
                    for j in range(max(0, i - 3), i + 1):
                        for k in range(i, min(len(sents), j + 4)):
                            if _is_verbatim(" ".join(x[1] for x in sents[j:k + 1]), verbatim):
                                vb.add(i)
            run, vrun = [], []
            for i, (ln, s) in enumerate(sents + [(None, None)]):
                if s is not None and i in vb and _nwords(s) <= STACCATO_MAX_WORDS:
                    vrun.append(s)
                if s is not None and i not in vb and _nwords(s) <= STACCATO_MAX_WORDS and not re.search(r"\d", _mask(s)):
                    run.append((ln, s))
                    continue
                if len(run) >= STACCATO_MIN_RUN:
                    stacc.append({"line": run[0][0], "length": len(run), "sentences": [x[1] for x in run],
                                  "block": not tweet})
                run = []
            if len(vrun) >= STACCATO_MIN_RUN:
                exempt.append({"line": sents[0][0], "sentence": " ".join(vrun)})
    allowed = round(max(1.0, words / OPINION_WORDS_PER_MARKER), 1)   # "more than once per ~1,500 words" blocks
    per_sec = {}
    for o in opin:
        per_sec[o["section"]] = per_sec.get(o["section"], 0) + 1
    crowded = sorted(s for s, n in per_sec.items() if n > OPINION_MAX_PER_SECTION)
    opin_block = len(opin) > allowed or bool(crowded)
    block = [f"antithesis L{a['line']} {a['position']}: {a['sentence'][:70]}" for a in anti if a["block"]]
    block += [f"staccato L{s['line']} x{s['length']}: {' '.join(s['sentences'])[:70]}" for s in stacc if s["block"]]
    if opin_block:
        block.append(f"opinion markers x{len(opin)} (allowed {allowed} for {words} prose words"
                     + (f"; 2+ in one section at L{', L'.join(str(o['line']) for o in opin if o['section'] in crowded)}" if crowded else "")
                     + ")")
    return {"words": words, "tweet": tweet, "antithesis": anti, "staccato": stacc, "opinion": opin,
            "opinion_allowed": allowed, "opinion_block": opin_block, "verbatim_exempt": exempt, "block": block}


# ---------------------------------------------------------------------------
# COPY-EDIT CHECKS, added after a second-model copy-edit review of a long-form
# draft caught these after the gate had passed it.
#   APHORISM     a ## section whose last paragraph is two short sentences with a turn
#                (negation, pivot word, comparative, or equal-length pair). BLOCK at
#                3+ sections in one piece (prose); WARN for 1-2, or in tweet register.
#   FORWARD REF  "(same report)" / "same source" / "the report above" with no named
#                source (parenthetical citation, link, "according to", "via X")
#                earlier in its section ("above": earlier in the text). WARN.
#   UNUSED TERM  "which I will call X" / "I will call it X" / "(X from here)" where a
#                capitalised, quoted or emphasised X never appears again. BLOCK.
#   CONSISTENCY  1 to 3 contractions in an otherwise uncontracted text of 1,500+
#                words; the same word spelled two ways (start-up/startup,
#                on-chain/onchain, tokenised/tokenized). Both WARN.
#   HEDGE DRIFT  the same percentage with "about/around/roughly..." in one place
#                and bare in another. Ranges ("3% to 5%") are skipped. WARN.
# Spelling and hedge drift stay WARN because a wider run over cover letters, CVs,
# tweets and briefings found legit pairs (presale vs pre-sales) and the same
# figure used for two different quantities.
# ---------------------------------------------------------------------------
APHORISM_MAX_WORDS = 8         # both closing sentences this short or shorter
APHORISM_BLOCK_SECTIONS = 3    # this many sections ending in one blocks (prose)
CONTRACTION_LONG_WORDS = 1500  # contraction drift only checked on texts this long
CONTRACTION_MAX_STRAY = 3      # 1..this many contractions = stray, warn
_CE_NEG = re.compile(r"\b(?:not|no|never|nothing|nobody|none|without|missing)\b|n['’]t\b", re.I)
_CE_PIVOT = re.compile(r"\b(?:but|yet|still|instead|only|later|first|then|now|today|tomorrow|again|until)\b", re.I)
_CE_COMPAR = re.compile(r"\b(?:more|less|fewer|bigger|smaller|better|worse|larger|cheaper|harder|easier)\b", re.I)
_CE_CONTRACTION = re.compile(r"\b[A-Za-z]+(?:n['’]t|['’]re|['’]ve|['’]ll|['’]d|['’]m)\b"
                             r"|\b(?:it|that|there|what|here|who|where|let|he|she)['’]s\b", re.I)
_CE_SAMEREF = re.compile(r"\((?:same|ditto)\s+(?:report|source|study|survey|data|dataset|filing|paper|article|count)\)"
                         r"|\b(?:the\s+)?same\s+(?:source|report|study|survey|dataset|filing|paper)\b"
                         r"|\bthe\s+(?:report|source|study|survey|paper|article|data)\s+(?:cited\s+|quoted\s+)?above\b|\bibid\b", re.I)
_CE_CITE_PAREN = re.compile(r"\((?!\s*(?:same|ditto)\b)[^()]*(?:[A-Z][a-z]|[A-Z]{2,}|\b(?:19|20)\d\d\b)[^()]*\)")
_CE_CITE_OTHER = re.compile(r"\[[^\]]+\]\([^)]+\)|\b[Aa]ccording to\b|\bvia\s+[A-Z]")
_CE_TERM = r"[\"“*_]{0,2}[A-Za-z][\w-]*(?:\s+[A-Z][\w-]*){0,2}[\"”*_]{0,2}"
_CE_HERE = r"(?i:from\s+here(?:\s+on)?|for\s+short|hereafter|below)"
# a definitional cue is required: "which/what I call X", "I call it/them/this X", or a trailing "from here"
_CE_CALL = r"\bI(?:\s+(?i:will|shall)|['’]ll)?\s+(?i:call)\s+"
_CE_DEFINE = re.compile(r"\b(?i:which|what)\s+" + _CE_CALL + r"(?:(?i:it|them|this)\s+)?(?:(?i:the|a|an)\s+)?(?P<t1>" + _CE_TERM + r")"
                        r"|" + _CE_CALL + r"(?i:it|them|this)\s+(?:(?i:the|a|an)\s+)?(?P<t3>" + _CE_TERM + r")"
                        r"|" + _CE_CALL + r"(?P<t4>" + _CE_TERM + r")\s+" + _CE_HERE +
                        r"|\((?:(?i:the|a|an)\s+)?(?P<t2>" + _CE_TERM + r")\s+" + _CE_HERE + r"\)")
_CE_PCT = re.compile(r"(?:(?P<h>\b(?:about|around|roughly|approximately|nearly|almost|some|circa|close\s+to)|~)\s*)?"
                     r"(?<![\d.])(?P<v>\d+(?:\.\d+)?)\s?(?:%|percent\b|per\s+cent\b)", re.I)
_CE_RANGE = re.compile(r"^\s*(?:to|-|and)\s*\d")
_CE_SKIP_SPELL = {"resign", "recover", "recreate", "recreation", "reform", "release", "repress", "coop",
                  "relay", "reserve", "resort", "resent", "recount", "redress"}


def _ce_turn(a, b):
    """What makes two short closing sentences read as a kicker. None = plain pair."""
    if _CE_NEG.search(a) or _CE_NEG.search(b):
        return "negation"
    if _CE_PIVOT.search(a) or _CE_PIVOT.search(b):
        return "pivot"
    if _CE_COMPAR.search(b):
        return "comparative"
    na, nb = _nwords(a), _nwords(b)
    if abs(na - nb) <= 1 and max(na, nb) <= 6:
        return "parallel"
    return None


def copyedit(text, verbatim=(), tweet=None):
    """Copy-edit tells a copy-edit review caught that the slop lists miss. Same unit
    split as structural(): quotes ('>'), tables, code and frontmatter are out."""
    if tweet is None:
        tweet = len(_TWEET_NUM.findall(text)) >= 2
    units = _units(text)
    headed = {sec for k, sec, ul in units if k == "heading"}
    prose, last = [], {}
    for kind, sec, ul in units:
        if kind == "quote":
            continue
        if sec in headed and kind in ("para", "item"):
            last[sec] = (kind, ul)
        sents = [(ul[0][0], _clean_inline(ul[0][1]))] if kind == "heading" else _sentences(ul)
        prose += [(kind, sec, ln, s) for ln, s in sents]
    # 1. section-closing aphorism
    aph = []
    for sec, (kind, ul) in sorted(last.items()):
        s = _sentences(ul) if kind == "para" else []
        if len(s) != 2:
            continue
        (ln, a), (_, b) = s
        if max(_nwords(a), _nwords(b)) > APHORISM_MAX_WORDS or re.search(r"\d", a + b):
            continue
        turn = _ce_turn(_mask(a), _mask(b))
        if turn:
            ex = _is_verbatim(a + " " + b, verbatim) or (_is_verbatim(a, verbatim) and _is_verbatim(b, verbatim))
            aph.append({"line": ln, "turn": turn, "text": f"{a} {b}", "exempt": ex})
    n_aph = sum(1 for a in aph if not a["exempt"])
    aph_block = n_aph >= APHORISM_BLOCK_SECTIONS and not tweet
    # 2. back-pointer to a source with nothing named before it
    lines = text.split("\n")
    fwd, cited_secs, cited_any = [], set(), False
    for kind, sec, ln, s in prose:
        for m in _CE_SAMEREF.finditer(s):
            before = s[:m.start()]
            if _CE_CITE_PAREN.search(before) or _CE_CITE_OTHER.search(before):
                continue
            if (cited_any if "above" in m.group(0).lower() else sec in cited_secs):
                continue
            fwd.append({"line": ln, "phrase": m.group(0), "sentence": s})
        raw = lines[ln - 1] if 0 < ln <= len(lines) else s
        if _CE_CITE_PAREN.search(_CE_SAMEREF.sub(" ", s)) or _CE_CITE_OTHER.search(raw):
            cited_secs.add(sec)
            cited_any = True
    # 3. defined but never used (read on raw lines, so *emphasis* and quotes still mark the term)
    raw_prose = [(ln, t) for kind, sec, ul in units if kind != "quote" for ln, t in ul]
    unused = []
    for i, (ln, t) in enumerate(raw_prose):
        for m in _CE_DEFINE.finditer(t):
            raw_term = (m.group("t1") or m.group("t2") or m.group("t3") or m.group("t4") or "").strip()
            term = raw_term.strip("\"“”*_ ")
            if not term or not (raw_term != term or term[0].isupper()):
                continue                  # an unmarked lowercase capture is usually "I'll call you"
            rest = _clean_inline(t[m.end():] + " " + " ".join(x for _, x in raw_prose[i + 1:]))
            if not re.search(r"(?<![\w-])" + re.escape(term) + r"(?:['’]?s)?(?![\w-])", rest):
                unused.append({"line": ln, "term": term, "block": True})
    # 4. consistency: stray contractions, one word spelled two ways
    words = sum(_nwords(s) for *_, s in prose)
    clean = [(ln, _QUOTED.sub(" ", re.sub(r"https?://\S+", " ", s))) for *_, ln, s in prose]
    contr = [{"line": ln, "word": m.group(0)} for ln, s in clean for m in _CE_CONTRACTION.finditer(s)]
    contr_warn = words >= CONTRACTION_LONG_WORDS and 1 <= len(contr) <= CONTRACTION_MAX_STRAY
    forms = {}
    for ln, s in clean:
        for w in re.findall(r"\b[A-Za-z]+(?:-[A-Za-z]+)*\b", s):
            lw = w.lower()
            k = lw.replace("-", "")
            if len(k) > 6:
                k = re.sub(r"is(e|ed|es|ing|ation|ations|er|ers)$", r"iz\1", k)
            k = k[:-1] if k.endswith("s") and len(k) > 4 else k
            if k not in _CE_SKIP_SPELL:
                forms.setdefault(k, {}).setdefault(lw, []).append(ln)
    spell = []
    for k, f in forms.items():
        if len(f) < 2:
            continue
        hy = {w for w in f if "-" in w}
        sz = {("s" if re.search(r"is(?:e|ed|es|ing|ation|ations|er|ers)s?$", w) else "z")
              for w in f if "-" not in w and re.search(r"i[sz](?:e|ed|es|ing|ation|ations|er|ers)s?$", w)}
        if (hy and set(f) - hy) or len(sz) > 1:
            spell.append({"forms": {w: l[:3] for w, l in f.items()}})
    # 5. hedge drift on percentages
    pct = {}
    for ln, s in clean:
        for m in _CE_PCT.finditer(s):
            if _CE_RANGE.match(s[m.end():]) or re.search(r"\d\s*%?\s*(?:to|-|and)\s*$", s[:m.start("v")]):
                continue                  # one end of a range is approximate by construction
            d = pct.setdefault(m.group("v"), {"hedged": [], "bare": []})
            d["hedged" if m.group("h") else "bare"].append(ln)
    drift = [{"value": v + "%", **d} for v, d in pct.items() if d["hedged"] and d["bare"]]
    block = []
    if aph_block:
        block.append(f"aphorism closers x{n_aph} (sections end on a two-sentence kicker at L"
                     + ", L".join(str(a["line"]) for a in aph if not a["exempt"]) + ")")
    block += [f"unused term L{u['line']}: '{u['term']}' is defined and never used" for u in unused if u["block"]]
    return {"aphorism": aph, "aphorism_count": n_aph, "aphorism_block": aph_block, "forward_ref": fwd,
            "unused_term": unused, "contractions": contr, "contraction_warn": contr_warn, "words": words,
            "spelling": spell, "hedge_drift": drift, "block": block}

# ---------------------------------------------------------------------------
# TWEET APHORISM CLOSER. A two-beat aphorism closer is the most common AI tell at the end
# of a short post ("speed won't be the problem. hiring will.", "ads brought the crowd.
# subscriptions pay the bills."). People more often end on a shrug or a question
# ("who knows?", "we'll see").
# Tweet register only (--tweet or '1/ 2/' numbering). Looks at the last two sentences of a
# tweet (a single post is its own last tweet). BLOCK when both are short (<= 8 words, no
# digit, no parenthetical or quote, not a question) and the pair has one of these shapes:
#   ellipsis   the second beat answers the first with a bare auxiliary after a content word:
#              "X won't. Y will.", "demand is real. last year's was too." (second beat <= 4
#              words, first has an aux; "maybe it will." / "that's how it is." do not count)
#   negflip    the second beat flips the first with a negation: "... too. just not to zero."
#              (second beat <= 5 words; "not sure", "no idea", "not yet" shrugs are skipped)
#   echo       both beats share a content word in their first 3 words, at similar length (<= 2
#              words apart, 3+ words each): "Chefs pick the knife. Everyone else picks a
#              brand."; or the second beat opens on the first beat's last word:
#              "Quick fix. Fix by memo, details later."
#   mirror     same length and the same function-word skeleton: "ads brought the crowd.
#              subscriptions pay the bills." (X X the X / X X the X)
# Exempt: '>' lines (a tweet that ends on a quote line ends on the owner's own words), and
# pairs found in a '>' line of a verbatim file (interview.md / interview-quotes.md /
# verbatim-approved.md; tested as the joined pair, as copyedit() does, because one short
# beat is often under 3 words).
# TWEET_CLOSER_SCOPE "every" (default) checks the end of every tweet in a thread; "last"
# checks only the last tweet. Calibrate on your own posted text before you trust either.
# ---------------------------------------------------------------------------
TWEET_CLOSER_MAX_WORDS = 8
TWEET_CLOSER_SCOPE = "every"
_TC_MARK = re.compile(r"^(?:T\d{1,2}\b[.:)]?|\[\d{1,2}/\d{1,2}\]|\d{1,2}/(?:\d{1,2})?(?=\s|$))\s*")
_TC_HEAD_MARK = re.compile(r"^T\d{1,2}\b")
_TC_PARA_MARK = re.compile(r"^(?:T\d{1,2}[.:)]?$|\[\d{1,2}/\d{1,2}\]|\d{1,2}/(?:\s|$))")
_TC_PROP = re.compile(r"^\s*[A-Za-z_]+\s*::")
_TC_AUX = r"(?:will|would|does|did|do|can|could|is|was|are|were|has|have|had|should|must|might)"
_TC_AUX_IN = re.compile(r"\b" + _TC_AUX + r"\b|n['’]t\b|['’](?:s|re|ll|ve|d)\b", re.I)
_TC_ELLIPSIS = re.compile(r"^(?:[\w$'’-]+\s+){1,3}" + _TC_AUX + r"(?:n['’]t)?(?:\s+(?:too|not|either|again))?[.!]?$", re.I)
_TC_NEGFLIP = re.compile(r"^(?:(?:just|but|only|still|and|yet|or|maybe|probably)\s+)?(?:not|never|no)\b"
                         r"(?!\s+(?:sure|idea|clue|cap|worries|doubt|financial|really|one\s+knows|biggie|kidding|joke|shit|way|wonder|offense|lie|cap)\b)", re.I)
_TC_FUNC = set("a an the of to in on for at by with from into is are was were be been will would can could do does "
               "did has have had not no and or but so as it its this that these those their his her our your my "
               "they we you he she i what how why when where who which just also even more most very really "
               "only still then".split())


def _tc_words(s):
    return [w.lower().strip(".,;:!?\"'’“”()") for w in _WORDRX.findall(s)]


def _tc_stem(w):
    w = re.sub(r"['’]s$", "", w)
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def _tc_pair(a, b):
    """The two-beat cue two short closing sentences carry, or None (a plain pair)."""
    wa, wb = _tc_words(a), _tc_words(b)
    na, nb = len(wa), len(wb)
    # the auxiliary must answer a content word ("hiring will.", "last year's was too."), not a
    # pronoun or adverb ("maybe it will.", "that's how it is.", "it really did.")
    aux_at = next((i for i, w in enumerate(wb) if re.fullmatch(_TC_AUX + r"(?:n['’]t)?", w)), None)
    if (nb <= 4 and _TC_ELLIPSIS.match(b.strip()) and _TC_AUX_IN.search(a)
            and aux_at and wb[aux_at - 1] not in _TC_FUNC and wb[aux_at - 1] not in ("maybe", "probably", "sure")):
        return "ellipsis"
    # "not yet" / "not there yet" is a status shrug, not a flip
    if nb <= 5 and na >= 3 and _TC_NEGFLIP.match(b.strip()) and not re.search(r"\byet\W*$", b.strip(), re.I):
        return "negflip"
    # a shared content word in subject/verb position (first 3 words of both beats); a topic word
    # repeated later in the sentence ("the city got the lead. ... the city fumbled it") is plain speech
    ha = {_tc_stem(w) for w in wa[:3] if w not in _TC_FUNC and len(w) >= 3}
    hb = {_tc_stem(w) for w in wb[:3] if w not in _TC_FUNC and len(w) >= 3}
    if na >= 3 and nb >= 3 and abs(na - nb) <= 2 and ha & hb:
        return "echo"
    if wa and wb and wa[-1] not in _TC_FUNC and len(wa[-1]) >= 3 and _tc_stem(wa[-1]) == _tc_stem(wb[0]):
        return "echo"
    if na == nb and 3 <= na <= 6:
        ska = [w if w in _TC_FUNC else "X" for w in wa]
        skb = [w if w in _TC_FUNC else "X" for w in wb]
        if ska == skb and "X" in ska and ska.count("X") >= 2 and any(w != "X" for w in ska):
            return "mirror"
    return None


def _tc_tweets(units):
    """Units grouped per tweet: split at tweet markers ('1/', '[1/4]', a 'T1' line, a '## T1'
    heading). A non-tweet heading after a tweet ends it (notes, checklists). With no marker the
    whole body before the first heading is one tweet (or everything, if nothing sits above it)."""
    tweets, cur, seen = [], None, False
    for kind, sec, ul in units:
        first = ul[0][1].strip()
        if kind == "heading":
            if _TC_HEAD_MARK.match(first):
                cur = []
                tweets.append(cur)
                seen = True
            elif cur is not None:
                cur = None
            continue
        if kind in ("para", "item") and _TC_PARA_MARK.match(first):
            cur = []
            tweets.append(cur)
            seen = True
        if cur is not None:
            cur.append((kind, ul))
    if seen:
        return [t for t in tweets if t]
    head = []
    for kind, sec, ul in units:
        if kind == "heading":
            break
        head.append((kind, ul))
    body = head or [(k, ul) for k, sec, ul in units if k != "heading"]
    return [body] if body else []


def tweet_closer(text, verbatim=(), tweet=None, scope=None):
    """tweet_aphorism_closer: a two-beat aphorism ending a tweet (every tweet, or the last one with
    scope="last"). BLOCK, tweet register only."""
    if tweet is None:
        tweet = len(_TWEET_NUM.findall(text)) >= 2
    scope = scope or TWEET_CLOSER_SCOPE
    out = {"active": bool(tweet), "scope": scope, "hits": [], "block": []}
    if not tweet:
        return out
    tweets = _tc_tweets(_units(text))
    picks = list(enumerate(tweets, 1)) if scope == "every" else ([(len(tweets), tweets[-1])] if tweets else [])
    for tn, units in picks:
        sents = []
        for kind, ul in units:
            ul = [(ln, t) for ln, t in ul if not _TC_PROP.match(t) and not re.fullmatch(r"\s*[-*_]{3,}\s*", t)]
            if not ul:
                continue
            ln0, t0 = ul[0]
            m = _TC_MARK.match(t0.strip())
            if m:
                ul = [(ln0, t0.strip()[m.end():])] + ul[1:]
            ul = [(ln, t) for ln, t in ul if t.strip()]
            if kind == "quote":
                sents += [(ln, t, True) for ln, t in ul]
            else:
                sents += [(ln, s, False) for ln, s in _sentences(ul)]
        if len(sents) < 2:
            continue
        (la, a, qa), (lb, b, qb) = sents[-2], sents[-1]
        if qa or qb:
            continue                      # ends on a '>' line: the owner's own closer
        ma, mb = _mask(a), _mask(b)
        if (max(_nwords(ma), _nwords(mb)) > TWEET_CLOSER_MAX_WORDS or min(_nwords(ma), _nwords(mb)) < 2
                or re.search(r"\d", ma + mb) or a.rstrip().endswith(("?", ":")) or b.rstrip().endswith(("?", ":"))
                or re.search(r"[()\"“”]", a + b)):   # a gloss or a quote is not an aphorism beat
            continue
        cue = _tc_pair(ma, mb)
        if not cue:
            continue
        ex = _is_verbatim(a + " " + b, verbatim) or (_is_verbatim(a, verbatim) and _is_verbatim(b, verbatim))
        out["hits"].append({"line": la, "line_b": lb, "tweet": tn, "cue": cue, "a": a, "b": b,
                            "exempt": ex, "block": not ex})
    out["block"] = [f"tweet_aphorism_closer L{h['line']} [{h['cue']}]: {h['a']} | {h['b']}"[:120]
                    for h in out["hits"] if h["block"]]
    return out


# ---------------------------------------------------------------------------
# SHEEN CHECKS. Essay-level "AI sheen" tells: text that passes every word list and still
# reads machine-made. Thresholds were set on a small set of published essays and one known
# bad draft; treat them as starting points and calibrate on your own corpus.
# WARN, except two phrase-level rules that scan() promotes to HARD (res["sheen_block"]):
# connector_glue idioms and self_narration. --structural-warn does not downgrade those two.
# The statistical rules run only when body prose is SHEEN_MIN_WORDS+ words and the text is
# not in tweet register; the two phrase-level rules run on any text. Body prose = paragraphs
# and list items. Out: '>' lines, headings, tables, code, frontmatter, URLs, quoted spans
# (for the phrase and punctuation counts), image / caption / byline paragraphs, and sections
# whose whole title is Disclosure(s) / Sources / Notes / Methodology / Data / References /
# Appendix.
# Not built: template-section detection (a steelman arc, a motif callback). Those need a
# semantic read and stay with a model reviewer.
# ---------------------------------------------------------------------------
SHEEN_MIN_WORDS = 600              # body prose words before any SHEEN rule runs
SHEEN_VACUUM_PUNCT_PER_1K = 3.0    # punct_vacuum: ; : ? ! per 1,000 words below this ...
SHEEN_VACUUM_MAX_CONTRACTIONS = 2  # ... and narrator contractions at or under this ...
SHEEN_VACUUM_EXPAND_PER_1K = 6.0   # ... and expandable pairs ("do not", "it is") at or over this
SHEEN_SECTION_MIN_WORDS = 120      # section_modules: a ## section needs this many prose words to count
SHEEN_SECTION_MIN_SECTIONS = 3
SHEEN_SECTION_MEAN_WORDS = 180
SHEEN_MICDROP_MAX_WORDS = 18       # a one-sentence closing paragraph this short = mic-drop
SHEEN_FLATOPEN_MAX_WORDS = 22      # an anchorless first sentence this short = flat opener
SHEEN_MICDROP_SHARE = 0.60         # warn when this share (min 3) of sections end on a mic-drop
SHEEN_MODULE_SHARE = 0.70          # or this share (min 3) both open flat and end on a mic-drop
SHEEN_ANTI_PER_1K = 1.0            # antithesis_ext: hits per 1,000 words (and at least SHEEN_ANTI_MIN)
SHEEN_ANTI_MIN = 3
SHEEN_ANTI_MAX_WORDS = 14          # the negated half of a mirror pair is this short or shorter
SHEEN_TRIAD_PER_1K = 4.5           # rule_of_three: lowercase triads per 1,000 words ...
SHEEN_TRIAD_SHARE = 0.70           # ... and triads / (triads + 4+ item lists) ...
SHEEN_TRIAD_MIN_LISTS = 6          # ... over at least this many lists
SHEEN_CAVEAT_PER_1K = 1.5          # caveat_stack: scope caveats per 1,000 words ...
SHEEN_CAVEAT_MIN = 3               # ... and at least this many
SHEEN_CV_WINDOW = 8                # length_uniformity: sentences per sliding window
SHEEN_CV_MAX = 0.20                # a window whose length CV (stdev / mean) is under this warns
SHEEN_VERB_WINDOW = 150            # verb_repetition: words per sliding window ...
SHEEN_VERB_WINDOW_HITS = 4         # ... holding this many uses of one watched lemma
SHEEN_VERB_MIN = 10                # or this many uses in the piece ...
SHEEN_VERB_PER_1K = 3.0            # ... at this density or more
SHEEN_GLUE_SOFT_PER_1K = 1.5       # connector_glue soft chains ", so ..., and ..." per 1,000 words ...
SHEEN_GLUE_SOFT_MIN = 2            # ... and at least this many (any stitched idiom warns on its own)
SHEEN_GLUE_SOFT_MIN_WORDS = 30     # only sentences this long count as a soft chain
SHEEN_NARRATION_MIN = 1            # self_narration: any scaffolding opener warns
SHEEN_ABSENCE_MIN = 2              # absence_disclaimer: this many "I could not find a ..." lines warn

_SH_SKIP_WORD = (r"(?:disclosures?|disclaimers?|sources?|notes?|methodology|methods?|data|references|appendix|corrections?"
                 r"|changelog|footnotes?)")
# the WHOLE title must be one of these ("Sources and notes" yes; "Data centres need power" no)
_SH_SKIP_SEC = re.compile(r"^" + _SH_SKIP_WORD + r"(?:\s*(?:,|and|&)\s*" + _SH_SKIP_WORD + r")*\s*:?$", re.I)
_SH_DROP_PARA = re.compile(r"^(?:!\[|\[!\[|<img|(?:source|photo|image|chart|figure|credit)s?:)", re.I)
_SH_URL = re.compile(r"https?://\S+|\bwww\.\S+")
_SH_SECPUNCT = re.compile(r"[;:?!]")
_SH_EXPAND = re.compile(r"\b(?:do not|does not|did not|cannot|will not|is not|are not|was not|it is|that is|there is|"
                        r"I have|I am|I will|we are|they are|have not|has not)\b", re.I)
_SH_ANCHOR = re.compile(r"\d|[\"“]|\bwhen I\b|\blast (?:week|month|year)\b|\byesterday\b|\btoday\b", re.I)
_SH_STOP = set("the a an and or but of to in on at for with by from as is are was were be been it its this that these "
               "those they them their there here i my we our you your he she his her not no do does did can will would "
               "could should may might has have had than then so if when while which who what how why also only just more "
               "most less very into over under about after before".split())
_SH_PARA_OPEN = re.compile(r"^(For|In|Under|On|At|With|Without)\s+(?:a|an|the)?\s*([a-z][\w-]*(?:\s+[a-z][\w-]*){0,2}),\s")
_SH_FORSPLIT = re.compile(r"\bFor\s+(?:a|an|the)\s+[^.?!;]{2,35}[,;][^.?!]{5,90}[.;]\s+For\s+(?:a|an|the)\b")
_SH_ELLIPTIC = re.compile(r"^[A-Z][\w\s,'’-]{0,50}?\s+(?:cannot|can['’]t|does not|doesn['’]t|did not|didn['’]t|will not|won['’]t|"
                          r"is not|isn['’]t|are not|aren['’]t|do not|don['’]t|was not|wasn['’]t|never (?:was|is|did|does))"
                          r"(?:\s+(?:one|either|yet|so))?\.$")
_SH_TRIAD = re.compile(r"\b[a-z][a-z-]{2,18}(?:\s+[a-z-]{2,14}){0,2},\s+[a-z][a-z-]{2,18}(?:\s+[a-z-]{2,14}){0,2},?\s+(?:and|or)\s+[a-z][a-z-]{2,18}\b")
_SH_SERIES4 = re.compile(r"(?:[^,.;:?!]{2,40},\s+){3,}[^,.;:?!]{2,40}?,?\s+(?:and|or)\s+\w")
_SH_TRIAD_HEAD = re.compile(r"\b(?:three|3)\s+(?:parts?|checks?|signals?|reasons?|ways?|tests?|pillars?|factors?|things|questions?|lessons?)\b", re.I)
_SH_CAVEAT = re.compile(
    r"\b(?:(?:that|this|the)\s+(?:count|figure|number|sample|table|metric|list|data|measure|estimate)\s+(?:covers?|measures?|tracks?|includes?|counts?)\s+[^.?!]{1,60}?\bonly\b"
    r"|it\s+does\s+not\s+(?:test|prove|show|measure|claim|mean|establish|cover|say)\s+(?:whether|that|how|why)\b"
    r"|(?:both|they|these|it|this)\s+(?:are|is)\s+(?:made\s+up(?!\s+of\b)|hypothetical|illustrative|invented)\b"
    r"|I\s+am\s+not\s+(?:claiming|arguing|saying|suggesting)\s+that\b|this\s+does\s+not\s+mean\b"
    r"|speaking\s+only\s+for\s+myself\b|I\s+am\s+not\s+(?:even\s+)?sure\b"
    r"|(?:that|this)\s+is\s+(?:a\s+)?(?:small|thin|limited)\s+sample\b|none\s+of\s+this\s+(?:proves|means)\b)", re.I)
# single \s on purpose: a stripped inline code span leaves a run of spaces ("as `X` when the" -> "as   when the")
_SH_GLUE_HARD = re.compile(r"\b(?:and\s(?:it|they|this|that)\s(?:does|do|did)\sso\b|in\sdoing\sso,\s(?:it|they)\b"
                           r"|as\swhen\s(?:a|an|the|it|they)\b|thereby\s\w+ing\b)", re.I)
_SH_GLUE_SOFT = re.compile(r",\s+so\s+[^,.;?!]{8,60},\s+and\s+[^,.;?!]{8,60}", re.I)
_SH_NUM = r"(?:two|three|four|five|six|seven|eight|nine|ten|\d+)"
_SH_NARR = re.compile(r"\b(?:I\s+used\s+to\s+(?:frame|view|see)\s+this|the\s+record\s+supports\b|my\s+(?:answer|argument|case|reply)\s+starts\s+with\b"
                      r"|here\s+are\s+" + _SH_NUM + r"\b|I\s+(?:watch|track|use|run|apply|count)\s+" + _SH_NUM
                      + r"\s+(?:\w+\s+)?(?:signals?|tests?|checks?|metrics?|markers?|indicators?|questions?|things)\b"
                      r"|(?:this|the)\s+(?:piece|essay|issue|post)\s+(?:argues|makes\s+the\s+case|walks\s+through)\b"
                      r"|let\s+me\s+(?:explain|walk|start|be\s+clear))", re.I)
_SH_ABSENT = re.compile(r"\b(?:I\s+(?:could\s+not|couldn['’]t|have\s+not|haven['’]t|did\s+not|didn['’]t)\s+(?:find|found)\s+(?:a|any|one)\b"
                        r"|there\s+is\s+no\s+(?:published|public)\s+(?:figure|data|count|number|record)\b"
                        r"|no\s+(?:published|public)\s+(?:figure|data|count|number)\s+exists)", re.I)
# Utility verbs an LLM leans on (consult item 8). Domain verbs (build, pay, sign, test) and noun-heavy
# words (signal, lock: "locked on <date>" is a common date idiom) are left out on purpose.
_SH_VERBS = {"set": "set|sets|setting", "move": "move|moves|moved|moving", "drive": "drive|drives|drove|driven|driving",
             "frame": "frame|frames|framed|framing", "capture": "capture|captures|captured|capturing",
             "anchor": "anchor|anchors|anchored|anchoring", "shift": "shift|shifts|shifted|shifting",
             "land": "land|lands|landed|landing", "hold": "hold|holds|held|holding", "carry": "carry|carries|carried|carrying",
             "sit": "sit|sits|sat|sitting", "push": "push|pushes|pushed|pushing", "pull": "pull|pulls|pulled|pulling",
             "bite": "bite|bites|biting|bitten", "sort": "sort|sorts|sorted|sorting", "settle": "settle|settles|settled|settling",
             "fire": "fire|fires|fired|firing", "stall": "stall|stalls|stalled|stalling", "rest": "rests|rested|resting"}
_SH_VERB_RX = {k: re.compile(r"^(?:" + v + r")$") for k, v in _SH_VERBS.items()}
SHEEN_RULES = ("punct_vacuum", "section_modules", "antithesis_ext", "rule_of_three", "caveat_stack",
               "length_uniformity", "verb_repetition", "connector_glue", "self_narration", "absence_disclaimer")


def _sh_prose(text):
    """Body-prose paragraphs for the SHEEN rules: [{kind, sec, sents, qsents}], heading titles and levels.
    sents keep quoted spans (sentence length, antithesis); qsents drop them (phrase and punctuation counts)."""
    lines = text.split("\n")
    out, titles, levels = [], {}, {}
    for kind, sec, ul in _units(text):
        if kind == "heading":
            titles[sec] = ul[0][1]
            raw = lines[ul[0][0] - 1].lstrip()
            levels[sec] = len(raw) - len(raw.lstrip("#"))
            continue
        if kind == "quote" or _SH_SKIP_SEC.match(re.sub(r"[*_\"“”]", "", titles.get(sec, "")).strip()):
            continue
        if _SH_DROP_PARA.match(ul[0][1].strip()):
            continue
        ul = [(ln, _SH_URL.sub(" ", t)) for ln, t in ul]
        sents = [(ln, s) for ln, s in _sentences(ul) if _nwords(s)]
        qsents = [(ln, s) for ln, s in _sentences([(ln, _QUOTED.sub(" ", t)) for ln, t in ul]) if _nwords(s)]
        if sents:
            out.append({"kind": kind, "sec": sec, "sents": sents, "qsents": qsents})
    return out, titles, levels


def _sh_stem(w):
    return re.sub(r"(?:ing|ed|es|s)$", "", w) if len(w) > 4 else w


def _sh_bigrams(s):
    t = [_sh_stem(w) for w in re.findall(r"[a-z][a-z'’-]+", s.lower())]
    return {(t[i], t[i + 1]) for i in range(len(t) - 1)
            if t[i] not in _SH_STOP and len(t[i]) > 2
            and ((t[i + 1] not in _SH_STOP and len(t[i + 1]) > 2) or t[i + 1] in ("back", "whether", "out", "up", "down", "off"))}


def sheen(text, st=None, tweet=None):
    """SHEEN rules (all WARN). st = structural() result, so a sentence the "X, not Y" check
    already caught is not counted again by antithesis_ext. Returns active / skipped / words /
    rules {name: {warn, count, stat, threshold, hits [{line, text}]}} / warn [names]."""
    if tweet is None:
        tweet = len(_TWEET_NUM.findall(text)) >= 2
    paras, titles, levels = _sh_prose(text)
    words = sum(_nwords(s) for p in paras for _, s in p["sents"])
    res = {"active": False, "skipped": "", "words": words, "min_words": SHEEN_MIN_WORDS, "rules": {}, "warn": []}

    def _phrase_only():
        # The two phrase-level rules (glue idioms, self-narration) also run on tweets and short
        # texts. The statistical rules stay essays-only.
        Qa = [(ln, s) for p in paras for ln, s in p["qsents"]]
        gh = [(ln, f"[idiom] {m.group(0)}") for ln, s in Qa for m in _SH_GLUE_HARD.finditer(s)]
        nh = [(ln, m.group(0)) for ln, s in Qa for m in _SH_NARR.finditer(s)]
        for name, hits in (("connector_glue", gh), ("self_narration", nh)):
            res["rules"][name] = {"warn": bool(hits), "count": len(hits), "stat": f"{len(hits)} hits (phrase-level, short text)",
                                  "threshold": "any", "hits": [{"line": ln, "text": t[:140]} for ln, t in hits]}
        res["warn"] = [n for n in ("connector_glue", "self_narration") if res["rules"][n]["warn"]]
    if tweet:
        res["skipped"] = "tweet register (phrase-level rules still run)"
        _phrase_only()
        return res
    if words < SHEEN_MIN_WORDS:
        res["skipped"] = f"{words} body-prose words, under {SHEEN_MIN_WORDS} (statistical rules are essays only; phrase-level rules still run)"
        _phrase_only()
        return res
    res["active"] = True
    k = 1000.0 / words
    rules = res["rules"]

    def rule(name, warn, hits, stat, threshold):
        rules[name] = {"warn": bool(warn), "count": len(hits), "stat": stat, "threshold": threshold,
                       "hits": [{"line": ln, "text": t[:140]} for ln, t in hits]}

    S = [(p, ln, s) for p in paras for ln, s in p["sents"]]           # with quotes
    Q = [(p, ln, s) for p in paras for ln, s in p["qsents"]]          # quotes out
    first_ln = S[0][1]
    # 1. punctuation and contraction vacuum (parentheses are not counted: citations fill them here)
    punct = sum(len(_SH_SECPUNCT.findall(s)) for _, _, s in Q)
    contr = [(ln, m.group(0)) for _, ln, s in Q for m in _CE_CONTRACTION.finditer(s)]
    expand = [(ln, m.group(0)) for _, ln, s in Q for m in _SH_EXPAND.finditer(s)]
    pr, er = punct * k, len(expand) * k
    warn = pr < SHEEN_VACUUM_PUNCT_PER_1K and len(contr) <= SHEEN_VACUUM_MAX_CONTRACTIONS and er >= SHEEN_VACUUM_EXPAND_PER_1K
    rule("punct_vacuum", warn, [(first_ln, f"{punct} of ; : ? ! in {words} words")] + expand[:5] if warn else [],
         f"{pr:.1f} ; : ? ! per 1k, {len(contr)} contractions, {er:.1f} expandable pairs per 1k",
         f"punct < {SHEEN_VACUUM_PUNCT_PER_1K}/1k and contractions <= {SHEEN_VACUUM_MAX_CONTRACTIONS} "
         f"and expandable >= {SHEEN_VACUUM_EXPAND_PER_1K}/1k")
    # 2. section module repetition
    secs = {}
    for p in paras:
        if levels.get(p["sec"], 0) >= 2:
            secs.setdefault(p["sec"], []).append(p)
    elig = {sec: ps for sec, ps in secs.items() if sum(_nwords(s) for p in ps for _, s in p["sents"]) >= SHEEN_SECTION_MIN_WORDS}
    n = len(elig)
    mean = (sum(_nwords(s) for ps in elig.values() for p in ps for _, s in p["sents"]) / n) if n else 0
    mic, both = [], []
    for sec, ps in sorted(elig.items()):
        last, fp = ps[-1], next((p for p in ps if p["kind"] == "para"), None)
        is_mic = (last["kind"] == "para" and len(last["sents"]) == 1 and _nwords(last["sents"][0][1]) <= SHEEN_MICDROP_MAX_WORDS
                  and last["sents"][0][1].rstrip().endswith(".") and not _QUOTED.search(last["sents"][0][1]))
        fs = fp["sents"][0][1] if fp else ""
        is_flat = bool(fp) and _nwords(fs) <= SHEEN_FLATOPEN_MAX_WORDS and fs.rstrip().endswith(".") and not _SH_ANCHOR.search(fs)
        if is_mic:
            mic.append(last["sents"][0])
            if is_flat:
                both.append(last["sents"][0])
    ok = n >= SHEEN_SECTION_MIN_SECTIONS and mean >= SHEEN_SECTION_MEAN_WORDS
    warn = ok and ((len(mic) >= 3 and len(mic) >= SHEEN_MICDROP_SHARE * n) or (len(both) >= 3 and len(both) >= SHEEN_MODULE_SHARE * n))
    rule("section_modules", warn, mic, f"{len(mic)} of {n} sections end on a mic-drop, {len(both)} also open flat"
         + ("" if ok else f" (needs {SHEEN_SECTION_MIN_SECTIONS}+ sections averaging {SHEEN_SECTION_MEAN_WORDS}+ words)"),
         f">= {SHEEN_MICDROP_SHARE:.0%} mic-drop closers or >= {SHEEN_MODULE_SHARE:.0%} flat-opener + mic-drop, min 3")
    # 3. extended X-vs-Y antithesis (sentences the structural "X, not Y" check caught are skipped)
    seen = {(a["line"], a["sentence"]) for a in (st or {}).get("antithesis", [])}
    anti, prev_open = {}, None
    for p in paras:
        ss = p["sents"]
        joined, starts = "", []
        for ln, s in ss:
            starts.append((len(joined), ln))
            joined += _mask(s) + " "
        for mo in _SH_FORSPLIT.finditer(joined):
            second = mo.end() - 3                       # the second "For" opens the half that mirrors the first
            hit_ln = max((ln for off, ln in starts if off <= second), default=ss[0][0])
            anti.setdefault(hit_ln, ("for-split", mo.group(0)))
        opens = [_SH_PARA_OPEN.match(_mask(s)) for _, s in ss]
        for i in range(len(ss) - 1):
            (l1, a), (l2, b) = ss[i], ss[i + 1]
            if opens[i] and opens[i + 1] and opens[i].group(1) == opens[i + 1].group(1):
                anti.setdefault(l2, ("parallel openers", f"{a[:50]} | {b[:50]}"))
            if (l1, a) in seen or (l2, b) in seen:
                continue
            ma, mb = _mask(a), _mask(b)
            if _NEG_AUX.search(mb) and not _NEG_AUX.search(ma) and _nwords(mb) <= SHEEN_ANTI_MAX_WORDS:
                if _sh_bigrams(ma) & _sh_bigrams(mb):
                    anti.setdefault(l2, ("mirror", f"{a[:50]} | {b}"))
                elif _SH_ELLIPTIC.match(mb.strip()):
                    anti.setdefault(l2, ("elliptic mirror", f"{a[:50]} | {b}"))
        if opens and opens[0] and prev_open and opens[0].group(1) == prev_open.group(1) and (ss[0][0], ss[0][1]) not in seen:
            anti.setdefault(ss[0][0], ("parallel openers", ss[0][1][:90]))
        prev_open = opens[0] if (opens and p["kind"] == "para") else None
    ah = [(ln, f"[{f}] {t}") for ln, (f, t) in sorted(anti.items())]
    rule("antithesis_ext", len(ah) >= SHEEN_ANTI_MIN and len(ah) * k >= SHEEN_ANTI_PER_1K, ah,
         f"{len(ah)} hits, {len(ah) * k:.2f} per 1k (not counting {len(seen)} structural antithesis hits)",
         f">= {SHEEN_ANTI_PER_1K}/1k and >= {SHEEN_ANTI_MIN}")
    # 4. rule of three
    tri, ser4 = [], 0
    for _, ln, s in Q:
        ms = _mask(s)
        spans = [m.span() for m in _SH_SERIES4.finditer(ms)]
        ser4 += len(spans)
        tri += [(ln, m.group(0)) for m in _SH_TRIAD.finditer(ms) if not any(m.start() < e and m.end() > b for b, e in spans)]
        tri += [(ln, m.group(0)) for m in _SH_TRIAD_HEAD.finditer(ms)]
    lists = len(tri) + ser4
    share = len(tri) / lists if lists else 0.0
    rule("rule_of_three", len(tri) * k >= SHEEN_TRIAD_PER_1K and share >= SHEEN_TRIAD_SHARE and lists >= SHEEN_TRIAD_MIN_LISTS, tri,
         f"{len(tri) * k:.2f} triads per 1k, {share:.0%} of {lists} lists",
         f">= {SHEEN_TRIAD_PER_1K}/1k and >= {SHEEN_TRIAD_SHARE:.0%} of lists, min {SHEEN_TRIAD_MIN_LISTS} lists")
    # 5. caveat stacking
    cav = [(ln, m.group(0)) for _, ln, s in Q for m in _SH_CAVEAT.finditer(s)]
    rule("caveat_stack", len(cav) >= SHEEN_CAVEAT_MIN and len(cav) * k >= SHEEN_CAVEAT_PER_1K, cav,
         f"{len(cav)} scope caveats, {len(cav) * k:.2f} per 1k", f">= {SHEEN_CAVEAT_PER_1K}/1k and >= {SHEEN_CAVEAT_MIN}")
    # 6. sentence-length uniformity: CV over sliding windows of paragraph sentences (list items out)
    L = [(ln, _nwords(s)) for p in paras if p["kind"] == "para" for ln, s in p["sents"]]
    runs, cvs = [], []
    for i in range(len(L) - SHEEN_CV_WINDOW + 1):
        w = [x for _, x in L[i:i + SHEEN_CV_WINDOW]]
        mu = sum(w) / len(w)
        cv = (sum((x - mu) ** 2 for x in w) / len(w)) ** 0.5 / mu
        cvs.append(cv)
        if cv >= SHEEN_CV_MAX:
            continue
        if runs and i <= runs[-1][1]:                   # overlapping windows merge into one run
            runs[-1][1], runs[-1][2] = i + SHEEN_CV_WINDOW - 1, min(runs[-1][2], cv)
        else:
            runs.append([i, i + SHEEN_CV_WINDOW - 1, cv])
    uh = [(L[a][0], f"{b - a + 1} sentences of {', '.join(str(x) for _, x in L[a:b + 1])} words (CV {c:.2f})") for a, b, c in runs]
    rule("length_uniformity", bool(runs), uh,
         f"{len(runs)} uniform runs, lowest window CV {min(cvs):.2f}" if cvs else "too few sentences for one window",
         f"any {SHEEN_CV_WINDOW}-sentence window with CV < {SHEEN_CV_MAX}")
    # 7. lexical repetition of utility verbs (lemmas in the H1 title are exempt)
    title = " ".join(t for sec, t in titles.items() if levels.get(sec) == 1).lower()
    toks = [(ln, w.lower()) for _, ln, s in Q for w in re.findall(r"[A-Za-z][\w'’-]*", s)]
    vh, vstat = [], []
    for lem, rx in _SH_VERB_RX.items():
        if any(rx.match(w) for w in re.findall(r"[a-z][\w'-]*", title)):
            continue
        pos = [i for i, (_, w) in enumerate(toks) if rx.match(w)]
        if not pos:
            continue
        best, bi = 0, 0
        for a in range(len(pos)):
            b = a
            while b + 1 < len(pos) and pos[b + 1] - pos[a] < SHEEN_VERB_WINDOW:
                b += 1
            if b - a + 1 > best:
                best, bi = b - a + 1, a
        if best >= SHEEN_VERB_WINDOW_HITS or (len(pos) >= SHEEN_VERB_MIN and len(pos) * k >= SHEEN_VERB_PER_1K):
            vstat.append(f"{lem} x{len(pos)} ({len(pos) * k:.1f}/1k, {best} in {SHEEN_VERB_WINDOW} words)")
            shown = pos[bi:bi + best] if best >= SHEEN_VERB_WINDOW_HITS else pos   # the dense window, else every use
            vh += [(toks[i][0], f"{lem}: {toks[i][1]}") for i in shown]
    rule("verb_repetition", bool(vstat), vh, "; ".join(vstat) or "no watched verb over the limit",
         f">= {SHEEN_VERB_WINDOW_HITS} uses of one lemma in {SHEEN_VERB_WINDOW} words, or >= {SHEEN_VERB_MIN} uses at >= {SHEEN_VERB_PER_1K}/1k")
    # 8. connector glue
    gh = [(ln, f"[idiom] {m.group(0)}") for _, ln, s in Q for m in _SH_GLUE_HARD.finditer(s)]
    gs = [(ln, f"[so..., and] {m.group(0)[:80]}") for _, ln, s in Q if _nwords(s) >= SHEEN_GLUE_SOFT_MIN_WORDS for m in _SH_GLUE_SOFT.finditer(s)]
    soft = len(gs) >= SHEEN_GLUE_SOFT_MIN and len(gs) * k >= SHEEN_GLUE_SOFT_PER_1K
    rule("connector_glue", bool(gh) or soft, gh + (gs if soft else []), f"{len(gh)} stitched idioms, {len(gs)} soft chains",
         f"any idiom (and it does so, as when it, in doing so, thereby X-ing), or soft chains >= {SHEEN_GLUE_SOFT_PER_1K}/1k and >= {SHEEN_GLUE_SOFT_MIN}")
    # 9. self-narration and scaffolding openers
    nh = [(ln, m.group(0)) for _, ln, s in Q for m in _SH_NARR.finditer(s)]
    rule("self_narration", len(nh) >= SHEEN_NARRATION_MIN, nh, f"{len(nh)} scaffolding lines", f">= {SHEEN_NARRATION_MIN}")
    # 10. absence disclaimers
    ab = [(ln, m.group(0)) for _, ln, s in Q for m in _SH_ABSENT.finditer(s)]
    rule("absence_disclaimer", len(ab) >= SHEEN_ABSENCE_MIN, ab, f"{len(ab)} absence disclaimers", f">= {SHEEN_ABSENCE_MIN}")
    res["warn"] = [r for r in SHEEN_RULES if rules[r]["warn"]]
    return res


# Selftest fixture list: invented generic phrases, not anyone's real list. None of them is in
# HARD_WORDS, so a selftest block can only come from the rejected-phrases check.
_SELFTEST_REJECTED = ("it goes without saying", "needless to say", "my guess is", "all things considered",
                      "when all is said and done", "let's be clear", "the bottom line is", "it is worth noting that")

REJECTED_PHRASES = os.environ.get("AGENT_REJECTED_PHRASES") or os.path.join(_ROOT, "knowledge", "rejected-phrases.json")


def load_rejected(path=None):
    """(phrases, state). state: "ok", "off" (no file: check not configured) or "error"
    (file exists but is unreadable or lists no phrase)."""
    p = path or REJECTED_PHRASES
    if not os.path.exists(p):
        return [], "off"
    try:
        rows = json.load(open(p, encoding="utf-8")).get("phrases", [])
        out = [str(r["phrase"]).strip() for r in rows if str(r.get("phrase", "")).strip()]
        # A row may carry "regex" instead of "phrase" for shape-level tells a fixed phrase cannot
        # catch ("By X I mean", "In a word, X"). Stored with a "re:" prefix; a bad regex is a
        # broken list (state "error"), so it blocks instead of silently matching nothing.
        rx = ["re:" + str(r["regex"]).strip() for r in rows if str(r.get("regex", "")).strip()]
        for p in rx:
            re.compile(p[3:])
        out += rx
        return (out, "ok") if out else ([], "error")
    except Exception:
        return [], "error"



def _phrase_rx(p):
    if p.startswith("re:"):
        return re.compile(p[3:], re.I)
    parts = [re.escape(w).replace("'", "['’]") for w in p.lower().replace("’", "'").split()]
    return re.compile(r"(?<![\w'’])" + r"\s+".join(parts) + r"(?![\w'’])", re.I)


def rejected_phrases(text, approved=(), phrases=None):
    """(hits, error). Every listed phrase outside '>' lines and outside sentences found in
    '>' lines of verbatim-approved.md. No quota: each occurrence is a hit.
    No list configured: no hits and no error."""
    if phrases is None:
        phrases, state = load_rejected()
        if state == "off":
            return [], ""
        if state == "error":
            return [], "rejected-phrases list unreadable or empty"
    if not phrases:
        return [], "rejected-phrases list unreadable or empty"
    rxs = [(p, _phrase_rx(p)) for p in phrases]
    hits = []
    for kind, sec, ul in _units(text):
        if kind == "quote":
            continue
        sents = [(ul[0][0], ul[0][1])] if kind == "heading" else _sentences(ul)
        for ln, s in sents:
            for p, rx in rxs:
                if rx.search(s):
                    if _is_verbatim(s, approved):
                        continue
                    hits.append({"line": ln, "phrase": p, "sentence": s})
    return hits, ""


def hard_reasons(res):
    """Every HARD reason as short strings. Callers that list hits use this, so a
    new check shows up in their messages and override logs without another edit."""
    return ((["em/en dash"] if res["em_en_dash"] else []) + res["hard_slop"] + res["hard_opener"]
            + [f"retracted:{r['id']}" for r in res["retracted"]]
            + [f"rejected phrase L{h['line']}: '{h['phrase']}'" for h in res.get("rejected_phrase", [])]
            + ([res["rejected_registry_error"]] if res.get("rejected_registry_error") else [])
            + res.get("structural_block", []) + res.get("sheen_block", []))


def scan(text, cv=False, verbatim=(), tweet=None, approved=()):
    """approved = normalised '>' lines of verbatim-approved.md (load_verbatim); only these
    exempt a rejected phrase. verbatim (any interview file) still feeds the structural checks."""
    body = _strip_md(text)
    hard_words = list(HARD_WORDS) + (CV_FILLER if cv else [])
    st = structural(text, verbatim=verbatim, tweet=tweet)
    ce = copyedit(text, verbatim=verbatim, tweet=st["tweet"])
    rj, rj_err = rejected_phrases(text, approved=approved)
    sh = sheen(text, st=st, tweet=st["tweet"])
    tc = tweet_closer(text, verbatim=verbatim, tweet=st["tweet"])
    res = {
        "em_en_dash": bool(DASH.search(text)),
        "hard_slop": _find(body, hard_words),
        "hard_opener": [o for o in HARD_OPENERS if _first_sentence(text).startswith(o)],
        "warn_slop": _find(body, WARN_WORDS),
        "warn_structural": _structural(body),
        "retracted": [{"id": r["id"], "replacement": r.get("replacement", "")} for r in _retracted(body, cv)],
        "structural": st,
        "copyedit": ce,
        "tweet_closer": tc,
        "structural_block": st["block"] + ce["block"] + tc["block"],   # copy-edit + tweet-closer blocks ride the same list (hard_reasons, --structural-warn)
        "rejected_phrase": rj,
        "rejected_registry_error": rj_err,
        "rejected_list": load_rejected()[1],
        "sheen": sh,                                     # WARN, except the two rules promoted below
    }
    # connector-glue IDIOMS and self-narration openers are HARD. Every other SHEEN rule stays WARN.
    sb = []
    if sh.get("rules"):
        sb += [f"sheen connector_glue L{h['line']}: {h['text']}" for h in sh["rules"]["connector_glue"]["hits"]
               if h["text"].startswith("[idiom]")]
        sb += [f"sheen self_narration L{h['line']}: {h['text']}" for h in sh["rules"]["self_narration"]["hits"]]
    res["sheen_block"] = sb
    res["hard_hit"] = _hard_hit(res)
    return res


def _hard_hit(res):
    """The one verdict rule, shared by scan() and structural_warn() so a recompute cannot drop a list."""
    return bool(res["em_en_dash"] or res["hard_slop"] or res["hard_opener"] or res["retracted"]
                or res.get("structural_block") or res.get("rejected_phrase") or res.get("rejected_registry_error")
                or res.get("sheen_block"))


def structural_warn(res):
    """--structural-warn (internal digests sent only to the operator). Downgrades the structural
    blocks (antithesis, staccato, opinion, aphorism closers, unused terms, tweet closers) to WARN and
    recomputes hard_hit. It does NOT downgrade: rejected phrases, em/en dash, hard words, openers,
    retracted claims, and the two SHEEN rules promoted to HARD (res["sheen_block"]: connector_glue
    idioms and self_narration). Returns the number of structural blocks downgraded."""
    n = len(res.get("structural_block") or [])
    res["structural_block"] = []
    for x in res["structural"]["antithesis"] + res["structural"]["staccato"]:
        x["block"] = False
    res["structural"]["opinion_block"] = False
    res["copyedit"]["aphorism_block"] = False
    for u in res["copyedit"]["unused_term"]:
        u["block"] = False
    for h in res["tweet_closer"]["hits"]:
        h["block"] = False
    res["tweet_closer"]["block"] = []
    res["structural_warn"] = {"downgraded": n, "sheen_block_kept": len(res.get("sheen_block") or [])}
    res["hard_hit"] = _hard_hit(res)
    return n

def _structural(body):
    warns = []
    if len(re.findall(r",\s+(creating|making|allowing|ensuring|driving|helping|enabling)\s+\w+ing\b", body.lower())) >= 2:
        warns.append("participial-tail x2+ (', creating/ensuring ...ing')")
    if len(re.findall(r"\bfrom\s+\w+\s+to\s+\w+", body.lower())) >= 2:
        warns.append("'from X to Y' framing x2+")
    if len(re.findall(r"\bnot just\b[^.]{0,60}\bbut\b", body.lower())) >= 1:
        warns.append("'not just X but Y' construction")
    if len(re.findall(r"\?\s+(Because|The|That's|It's|This)\b", body)) >= 2:
        warns.append("rhetorical-Q-then-answer x2+")
    # Rules adapted from the pstack "unslop" checklist. WARN only, all three
    # have legit uses in formal docs (CV section labels, title-case deck titles).
    if len(_colon_connectors(body)) >= 3:
        warns.append("colon-as-connector x3+ (mid-sentence ':' joining two clauses; end the sentence instead)")
    restated = _restated_labels(body)
    if restated:
        warns.append(f"inline-header list restates its label: {', '.join(restated[:3])}")
    titled = _title_case_headings(body)
    if titled:
        warns.append(f"title-case heading(s), use sentence case: {', '.join(titled[:3])}")
    return warns

_SMALL = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "of", "on", "or", "the", "to", "vs", "with"}

def _colon_connectors(body):
    """Prose lines where a colon joins two clauses mid-sentence. Skips list
    items, headings, table rows, lead-ins that end in ':', times and URLs."""
    hits = []
    for line in body.splitlines():
        ls = line.strip()
        if not ls or ls[0] in "-*#|>" or re.match(r"\d+[.)]\s", ls) or ls.endswith(":"):
            continue
        ls = re.sub(r"https?://\S+|\b\d{1,2}:\d{2}\b|\*\*[^*]+:\*\*", " ", ls)
        for m in re.finditer(r"\b[a-z]\w*:\s+[a-z]\w+\s+\w+\s+\w+", ls):
            hits.append(m.group(0))
    return hits

def _restated_labels(body):
    """'**Performance:** Performance improved...' style: the line repeats the label."""
    out = []
    for m in re.finditer(r"\*\*([A-Za-z][\w ]{1,40}?):?\*\*:?\s+(\w+)", body):
        label, nxt = m.group(1).split()[0].lower(), m.group(2).lower()
        if len(label) > 3 and nxt[:5] == label[:5]:
            out.append(m.group(1))
    return out

def _title_case_headings(body):
    out = []
    for m in re.finditer(r"^#{2,6}\s+(.+)$", body, flags=re.M):
        words = [w for w in re.findall(r"[A-Za-z][\w'-]*", m.group(1))]
        content = [w for w in words[1:] if w.lower() not in _SMALL]
        if len(content) >= 3 and all(w[0].isupper() for w in content) and not all(w.isupper() for w in content):
            out.append(m.group(1).strip()[:50])
    return out

def _p(res, label):
    hardn = len(res["hard_slop"]) + len(res["hard_opener"]) + (1 if res["em_en_dash"] else 0)
    verdict = "BLOCK" if res["hard_hit"] else "CLEAN"
    print(f"== EXTERNAL-SLOP GATE . {verdict} =={(' '+label) if label else ''}")
    if res["em_en_dash"]:
        print(" XX em/en dash present (zero tolerance) . replace with . , ( ) or ->")
    if res["hard_slop"]:
        print(f" XX hard slop: {', '.join(res['hard_slop'])}")
    if res["hard_opener"]:
        print(f" XX AI opener: {', '.join(res['hard_opener'])}")
    for r in res["retracted"]:
        print(f" XX retracted claim ({r['id']}). Use instead: {r['replacement']}")
    if res.get("rejected_registry_error"):
        print(f" XX {res['rejected_registry_error']}")
    elif res.get("rejected_list") == "off":
        print(" -- note: no rejected-phrases list configured, that check is off")
    for h in res.get("rejected_phrase", []):
        print(f" XX rejected phrase L{h['line']} '{h['phrase']}' (the owner rejected it; say the claim plainly): {h['sentence'][:90]}")
    st = res["structural"]
    for a in st["antithesis"]:
        print(f" {'XX' if a['block'] else '..'} {'' if a['block'] else 'WARN '}antithesis L{a['line']} [{a['position']}, {a['form']}]: {a['sentence']}")
    for s in st["staccato"]:
        why = "" if s["block"] else "WARN "
        print(f" {'XX' if s['block'] else '..'} {why}staccato L{s['line']} x{s['length']}: {' | '.join(s['sentences'])}")
    if st["opinion"]:
        mark = "XX" if st["opinion_block"] else ".."
        print(f" {mark} {'' if st['opinion_block'] else 'WARN '}opinion markers x{len(st['opinion'])} "
              f"(allowed {st['opinion_allowed']} for {st['words']} prose words, max {OPINION_MAX_PER_SECTION} per section):")
        for o in st["opinion"]:
            print(f"      L{o['line']} (section {o['section']}): \"{o['marker']}\"")
    for e in st["verbatim_exempt"]:
        print(f" -- verbatim-exempt L{e['line']}: {e['sentence'][:100]}")
    ce = res["copyedit"]
    if ce["aphorism"]:
        mark = "XX" if ce["aphorism_block"] else ".."
        print(f" {mark} {'' if ce['aphorism_block'] else 'WARN '}aphorism closers x{ce['aphorism_count']} "
              f"(blocks at {APHORISM_BLOCK_SECTIONS}+ sections; section ends on two short sentences with a turn):")
        for a in ce["aphorism"]:
            print(f"      L{a['line']} [{a['turn']}]{' verbatim-exempt' if a['exempt'] else ''}: {a['text']}")
    for u in ce["unused_term"]:
        print(f" {'XX' if u['block'] else '..'} {'' if u['block'] else 'WARN '}unused term L{u['line']}: "
              f"'{u['term']}' is defined and never appears again (use it or cut the definition)")
    for h in res.get("tweet_closer", {}).get("hits", []):
        mark = "--" if h["exempt"] else ("XX" if h["block"] else "..")
        tag = "verbatim-exempt " if h["exempt"] else ("" if h["block"] else "WARN ")
        print(f" {mark} {tag}tweet_aphorism_closer L{h['line']} [tweet {h['tweet']}, {h['cue']}]: \"{h['a']}\" / \"{h['b']}\"")
    for f in ce["forward_ref"]:
        print(f" .. WARN forward reference L{f['line']}: '{f['phrase']}' with no named source earlier in its section")
    if ce["contraction_warn"]:
        print(f" .. WARN stray contractions x{len(ce['contractions'])} in {ce['words']} uncontracted words: "
              + ", ".join(f"L{c['line']} {c['word']}" for c in ce["contractions"]))
    for s in ce["spelling"]:
        print(" .. WARN one word, two spellings: " + " vs ".join(f"{w} (L{', L'.join(map(str, l))})" for w, l in s["forms"].items()))
    for d in ce["hedge_drift"]:
        print(f" .. WARN hedge drift {d['value']}: hedged at L{', L'.join(map(str, d['hedged']))}, "
              f"bare at L{', L'.join(map(str, d['bare']))} (pick one form)")
    sh = res.get("sheen") or {}
    if sh.get("active"):
        for name in sh["warn"]:
            r = sh["rules"][name]
            print(f" .. WARN sheen {name} ({r['stat']}; warns at {r['threshold']}):")
            for h in r["hits"][:8]:
                print(f"      L{h['line']}: {h['text'][:100]}")
            if len(r["hits"]) > 8:
                print(f"      (+{len(r['hits']) - 8} more, see --json)")
    elif sh.get("skipped") and sh.get("words", 0) >= 300:
        print(f" -- sheen not run: {sh['skipped']}")
    for b in res.get("sheen_block", []):
        print(f" XX {b[:120]}")
    sw = res.get("structural_warn")
    if sw:
        print(f" -- --structural-warn: {sw['downgraded']} structural block(s) downgraded to WARN; "
              f"{sw['sheen_block_kept']} sheen block(s) stay HARD (connector_glue idioms, self_narration)")
    if not res["hard_hit"]:
        print(" OK no hard tells")
    if res["warn_slop"]:
        print(f" .. WARN context-legit words (review, not a block): {', '.join(res['warn_slop'])}")
    if res["warn_structural"]:
        for w in res["warn_structural"]:
            print(f" .. WARN structural tell: {w}")
    if res["structural_block"]:
        print(" FIX (structure): say what it IS without the foil; join or vary short runs; keep one")
        print("      section kicker at most two; use a defined term or cut its definition;")
        print("      opinion marker where a claim could read as fact. Owner-verbatim lines go in")
        print("      verbatim-approved.md beside the draft as '>' lines (with the approving message id).")
    if any(h["block"] for h in res.get("tweet_closer", {}).get("hits", [])):
        print(" FIX (tweet closer): end each flagged tweet on the owner's own line, a shrug or a question")
        print("      (\"who knows?\", \"we'll see\"), not a two-beat aphorism. An approved owner line goes in")
        print("      verbatim-approved.md as a '>' line with the approving message id.")
    if res["hard_hit"]:
        print(" FIX: rewrite the flagged spans in plain, specific language. Do NOT")
        print("      inject noise to beat the scan; cut the tell and say the thing.")


def _selftest():
    checks = []
    clean = "We shipped the pipeline in three weeks. It cut manual review by half. The client signed."
    r = scan(clean); checks.append(("clean_passes", not r["hard_hit"]))
    r = scan("Let me help you delve into this tapestry of solutions."); checks.append(("hard_slop_blocks", r["hard_hit"]))
    r = scan("This is a report about revenue - and growth."); checks.append(("hyphen_ok", not r["em_en_dash"]))
    r = scan("This is a report \u2014 about revenue."); checks.append(("emdash_blocks", r["em_en_dash"]))
    r = scan("I am a robust, comprehensive candidate."); checks.append(("warn_no_block", not r["hard_hit"] and len(r["warn_slop"]) >= 2))
    r = scan("I am excited to apply for this role.", cv=True); checks.append(("cv_filler_blocks", r["hard_hit"]))
    r = scan("I am excited to apply for this role.", cv=False); checks.append(("cv_filler_off_by_default", not r["hard_hit"]))
    r = scan("Sure! Here is your answer."); checks.append(("opener_blocks", r["hard_hit"]))
    r = scan("## Why The Global Playbook Fails Locally\nText."); checks.append(("title_case_warns", any("title-case" in w for w in r["warn_structural"]) and not r["hard_hit"]))
    r = scan("## Why the global playbook fails locally\nText."); checks.append(("sentence_case_ok", not any("title-case" in w for w in r["warn_structural"])))
    r = scan("- **Performance:** Performance improved a lot.\n- **Cost:** down 20%."); checks.append(("restated_label_warns", any("restates" in w for w in r["warn_structural"])))
    r = scan("- **Cost:** down 20% after the switch."); checks.append(("plain_label_ok", not any("restates" in w for w in r["warn_structural"])))
    colon = "The answer is simple: you describe the conditions first. The fix was obvious: we cut the step entirely. The pattern holds: every team pays the same tax."
    r = scan(colon); checks.append(("colon_connector_warns", any("colon" in w for w in r["warn_structural"])))
    r = scan("Meeting at 15:00 today. See https://x.com/a:b for details.\nItems:\n- one"); checks.append(("colon_times_urls_ok", not any("colon" in w for w in r["warn_structural"])))
    # -- structural checks --
    sb = lambda r, kind: [b for b in r["structural_block"] if b.startswith(kind)]
    r = scan("## The scoreboard: tickets, not rides\n\nText follows here."); checks.append(("antithesis_headline_blocks", bool(sb(r, "antithesis")) and r["hard_hit"]))
    r = scan("## TL;DR\n\n- The town sells tickets, not rides.\n- More detail in the essay below this list."); checks.append(("antithesis_tldr_blocks", bool(sb(r, "antithesis"))))
    r = scan("This is a toll, not a tax. The rest of this paragraph explains the toll in plain words."); checks.append(("antithesis_first_sentence_blocks", bool(sb(r, "antithesis"))))
    r = scan("It's not about the money, it's about the rules. We checked the rules twice over the year."); checks.append(("antithesis_not_about_it_blocks", bool(sb(r, "antithesis"))))
    r = scan("Less talk, more building. The team shipped two releases this month."); checks.append(("antithesis_less_more_blocks", bool(sb(r, "antithesis"))))
    r = scan("The demand isn't gone. It moved offshore. Volumes show where it went last year in detail."); checks.append(("antithesis_isnt_its_blocks", bool(sb(r, "antithesis"))))
    r = scan("Pool flows were large this week. Per the dashboard, the $1.5B is USDC leaving the pool, not reserves. We checked it twice."); checks.append(("factual_negation_warns_only", r["structural"]["antithesis"] and not sb(r, "antithesis")))
    r = scan("The regulator counted 23.5 million accounts (accounts, not people) in September."); checks.append(("parenthetical_negation_ignored", not r["structural"]["antithesis"]))
    r = scan('He said "this is a toll, not a tax" at the hearing, and the room went quiet for a while.'); checks.append(("quoted_negation_ignored", not r["structural"]["antithesis"]))
    r = scan("The rule is not signed yet, but the draft is public. Comments close in March."); checks.append(("concessive_comma_but_ok", not sb(r, "antithesis")))
    r = scan("I do not hold the token. That is disclosed above in the note."); checks.append(("disclosure_pair_ok", not sb(r, "antithesis")))
    r = scan("- Partner mini apps: signed. Not delivered. Closed in July."); checks.append(("status_not_delivered_ok", not sb(r, "antithesis")))
    r = scan("This is not a barrier but a moat. The rest explains why in plain terms."); checks.append(("not_but_np_blocks", bool(sb(r, "antithesis"))))
    r = scan("The market grew last year and volume climbed steadily through the quarter."); checks.append(("antithesis_clean_zero", not r["structural"]["antithesis"]))
    r = scan("I looked for one. I found none. Vietnam has one. The rest of the region has more."); checks.append(("staccato_blocks", bool(sb(r, "staccato")) and r["hard_hit"]))
    r = scan("I looked for one in every registry I could reach. I found none at any real scale. Vietnam has one."); checks.append(("staccato_two_short_ok", not r["structural"]["staccato"]))
    r = scan("Unread: 69. Outside Promotions: 47. Promotions: 22."); checks.append(("staccato_numeric_readout_ok", not r["structural"]["staccato"]))
    r = scan("1/ same banks. same rails. new ledger.\n\n2/ the rest of the thread says why it matters for the local currency."); checks.append(("staccato_tweet_warns_only", r["structural"]["staccato"] and not sb(r, "staccato")))
    v = [_norm("Rain is coming. It is not quite here yet. But it will.")]
    r = scan("Prices fell. Rain is coming. It is not quite here yet. But it will.", verbatim=v); checks.append(("staccato_verbatim_exempt", not sb(r, "staccato") and r["structural"]["verbatim_exempt"]))
    r = scan("> Rain is coming. It is not quite here yet. But it will.\n\nThe piece goes on in full sentences here."); checks.append(("blockquote_verbatim_exempt", not r["structural"]["staccato"]))
    r = scan("## TL;DR\n\n- The town sells tickets, not rides.", verbatim=[_norm("the town sells tickets, not rides")]); checks.append(("antithesis_verbatim_exempt", not sb(r, "antithesis")))
    r = scan("I looked for one. I found none. Vietnam has one. The region has more.", verbatim=[_norm("thailand has two exchanges and a regulator")]); checks.append(("verbatim_loaded_nonmatch_still_blocks", bool(sb(r, "staccato"))))
    r = scan("Prices went up. It was. Not here. Then more.", verbatim=[_norm("prices went upward it wasnt")]); checks.append(("verbatim_word_boundary", not r["structural"]["verbatim_exempt"]))
    one = "My guess is that the buyers left. " + "Plain words carry the rest of the argument here. " * 60
    r = scan(one); checks.append(("opinion_single_warns_only", len(r["structural"]["opinion"]) == 1 and not r["structural"]["opinion_block"]))
    r = scan("## A\n\nMy take is that it grows. Then my bet is it stalls.\n\n## B\n\n" + "Plain words. " * 40); checks.append(("opinion_two_in_section_blocks", r["structural"]["opinion_block"] and r["hard_hit"]))
    sec = lambda n: f"## S{n}\n\nMy bet is that point {n} holds. " + "Plain words carry the rest of this part. " * 60 + "\n\n"
    r = scan(sec(1) + sec(2) + sec(3)); checks.append(("opinion_density_blocks", r["structural"]["opinion_block"] and r["structural"]["opinion_allowed"] == 1))
    r = scan(sec(1) + sec(2) + "## S3\n\n" + "Plain words carry the rest of this part. " * 300); checks.append(("opinion_under_density_ok", not r["structural"]["opinion_block"]))
    r = scan("This is a toll, not a tax. Then more words follow in this paragraph.")
    checks.append(("hard_reasons_lists_structural", any(x.startswith("antithesis") for x in hard_reasons(r))))
    # -- copy-edit checks --
    ce = lambda r: r["copyedit"]
    body = "The longer paragraph sets out the argument in plain and complete sentences for the reader.\n\n"
    kick = ["Fast tools remove the delay. They do not fix the plan.",
            "Sharing splits the cake. Baking makes a bigger one.", "Ship small first. Polish can come later.",
            "The parts exist. The budget did not cover them."]
    piece = lambda ends: "".join(f"## Part {i}\n\n{body}{e}\n\n" for i, e in enumerate(ends))
    r = scan(piece(kick[:3])); checks.append(("aphorism_3_sections_blocks", ce(r)["aphorism_block"] and ce(r)["aphorism_count"] == 3 and any(b.startswith("aphorism") for b in hard_reasons(r))))
    r = scan(piece(kick[:2])); checks.append(("aphorism_2_sections_warns", ce(r)["aphorism_count"] == 2 and not ce(r)["aphorism_block"] and not r["hard_hit"]))
    r = scan(piece(kick[:2] + ["Check the forecast. It changes before the weekend does."])); checks.append(("aphorism_plain_pair_not_counted", ce(r)["aphorism_count"] == 2))
    r = scan(piece(kick[:2] + ["We checked this against every registry we could reach, twice, and the count held."])); checks.append(("aphorism_long_closer_ok", ce(r)["aphorism_count"] == 2))
    r = scan(piece(kick[:3]), verbatim=[_norm(kick[2])]); checks.append(("aphorism_verbatim_exempt", ce(r)["aphorism_count"] == 2 and not ce(r)["aphorism_block"]))
    r = scan(piece(kick[:3]), tweet=True); checks.append(("aphorism_tweet_warns_only", ce(r)["aphorism_count"] == 3 and not ce(r)["aphorism_block"]))
    r = scan(body + kick[0] + "\n\n" + body + kick[1] + "\n\n" + body + kick[2]); checks.append(("aphorism_needs_sections", not ce(r)["aphorism"]))
    fw = "## Money\n\nTotal funding does not sort it either: Region A raised US$366 million, close to Region B's US$355.7 million (same report). In 2025 they raised US$355.7 million (Example Research, via Daily Ledger)."
    r = scan(fw); checks.append(("forward_ref_warns", len(ce(r)["forward_ref"]) == 1 and not r["hard_hit"]))
    r = scan("## Money\n\nIn 2025 they raised US$355.7 million (Example Research, via Daily Ledger). Region A raised US$366 million (same report)."); checks.append(("backward_ref_ok", not ce(r)["forward_ref"]))
    r = scan("## A\n\nPrices fell 20% (OpenRouter, November 2026).\n\n## B\n\nVolumes held (same report)."); checks.append(("same_ref_other_section_warns", len(ce(r)["forward_ref"]) == 1))
    r = scan("## A\n\nPrices fell (OpenRouter, November 2026).\n\n## B\n\nThe report above covers volume too."); checks.append(("report_above_after_source_ok", not ce(r)["forward_ref"]))
    ut = "It is known for *copy, adapt, ship*, which I will call CAS from here. Copying is the rational bet in a big home market."
    r = scan(ut); checks.append(("unused_term_blocks", [u["term"] for u in ce(r)["unused_term"]] == ["CAS"] and r["hard_hit"]))
    r = scan(ut + " The region's row is CAS under licence."); checks.append(("used_term_ok", not ce(r)["unused_term"]))
    r = scan("The licensing route (the toll from here) costs time. Nothing else follows."); checks.append(("unused_paren_lowercase_unmarked_ignored", not ce(r)["unused_term"]))
    r = scan("The licensing route (the \"toll\" from here) costs time. Nothing else follows."); checks.append(("unused_paren_quoted_blocks", [u["term"] for u in ce(r)["unused_term"]] == ["toll"]))
    r = scan("The licensing route (the *toll* from here) costs time. The toll is paid once a year."); checks.append(("used_paren_term_ok", not ce(r)["unused_term"]))
    r = scan("I'll call you tomorrow about the contract and the terms."); checks.append(("call_you_ignored", not ce(r)["unused_term"]))
    r = scan("I'll call Sarah on Monday about the contract and the terms."); checks.append(("call_named_person_ignored", not ce(r)["unused_term"]))
    r = scan("The licensing route costs time, and I will call it the Toll. Nothing else follows."); checks.append(("call_it_term_blocks", [u["term"] for u in ce(r)["unused_term"]] == ["Toll"]))
    long_plain = "The team builds the product for users abroad and ships it every week. " * 120
    r = scan("I couldn't find one. " + long_plain); checks.append(("stray_contraction_warns", ce(r)["contraction_warn"] and not r["hard_hit"]))
    r = scan("I couldn't find one. We didn't look hard. It isn't there. They're not sure. " + long_plain); checks.append(("contracted_voice_ok", not ce(r)["contraction_warn"]))
    r = scan("I couldn't find one. Short note."); checks.append(("contraction_short_text_ok", not ce(r)["contraction_warn"]))
    r = scan("Regional startups raised less money last year than in any year since the boom, and one start-up founder moved abroad. Organised clubs and organized leagues both grew over the same period."); checks.append(("spelling_variants_warn", len(ce(r)["spelling"]) == 2 and not r["hard_hit"]))
    r = scan("Start-ups raised less. One start-up moved abroad. Organised clubs grew."); checks.append(("spelling_consistent_ok", not ce(r)["spelling"]))
    r = scan("About 72% of shops closed early that year. Later, 72% of them still closed early."); checks.append(("hedge_drift_warns", [d["value"] for d in ce(r)["hedge_drift"]] == ["72%"] and not r["hard_hit"]))
    r = scan("About 72% of shops closed early. Later, about 72% of them still did."); checks.append(("hedge_consistent_ok", not ce(r)["hedge_drift"]))
    r = scan("It adds about 5% today and 3% to 5% after the change."); checks.append(("hedge_range_ok", not ce(r)["hedge_drift"]))
    # -- SHEEN checks: one hit and one non-hit per rule. Two phrase-level rules block; the rest only warn. --
    _voc = ("harbour ledger clerk weather ferry pepper market lantern copper basket rice orchard mango river kettle "
            "garden tailor printer cotton window bridge canal saddle violin pottery bakery tram village island").split()

    def _essay(n=46, vac=False, lens=(6, 21, 11, 30, 9, 16, 4, 25, 13, 19)):
        """Neutral 600+ word filler: varied lengths, a question and a contraction now and then, no watched verbs.
        vac=True drops the ? and the contractions and opens every third sentence with an expandable 'It is'."""
        out, w = [], 0
        for i in range(n):
            ws = [_voc[(w + j) % len(_voc)] for j in range(lens[i % len(lens)])]
            w += len(ws) + 3
            if i % 3 == 0:
                ws = (["it", "is", "clear", "that"] if vac else ["it's", "clear", "that"]) + ws
            s = " ".join(ws)
            out.append(s[0].upper() + s[1:] + ("?" if i % 6 == 5 and not vac else "."))
        return "\n\n".join(" ".join(out[i:i + 5]) for i in range(0, n, 5))

    shw = lambda r, name: r["sheen"]["active"] and r["sheen"]["rules"][name]["warn"]
    base = _essay()
    r = scan(base); checks.append(("sheen_base_essay_clean", r["sheen"]["active"] and r["sheen"]["words"] >= SHEEN_MIN_WORDS
                                   and not r["sheen"]["warn"] and not r["hard_hit"]))
    r = scan("We shipped the pipeline in three weeks. It is not done. It does not test whether it works. Here are four checks.")
    checks.append(("sheen_short_text_not_run", not r["sheen"]["active"] and "under" in r["sheen"]["skipped"]
                   and set(r["sheen"]["warn"]) <= {"connector_glue", "self_narration"}))
    r = scan(base, tweet=True); checks.append(("sheen_tweet_register_not_run", not r["sheen"]["active"] and r["sheen"]["skipped"].startswith("tweet register")))
    r = scan(_essay(vac=True)); checks.append(("sheen_punct_vacuum_warns", shw(r, "punct_vacuum")))
    checks.append(("sheen_punct_vacuum_ok", not shw(scan(base), "punct_vacuum")))
    secs = lambda close: "".join(f"## Part {i}\n\n{_essay(14, lens=(6 + i, 21, 11, 30, 9, 16, 4, 25, 13, 19))}\n\n{close}\n\n" for i in range(4))
    r = scan(secs("The market always collects.")); checks.append(("sheen_section_micdrops_warn", shw(r, "section_modules")))
    r = scan(secs("Whether banks hit that cap before the fourth quarter depends on refinancing speeds, which remain opaque to "
                  "outsiders. The filings say little about it, and the banks say less.")); checks.append(("sheen_section_long_closers_ok", not shw(r, "section_modules")))
    anti_hit = ("Code can be rolled back in an hour. A supply contract cannot be rolled back.\n\n"
                "For a local, it is a fight with low odds. For a foreign fund, it is an option on reform.\n\n"
                "In churn, a rule is rewritten again and again. In inertia, a rule arrives late or never.")
    anti_ok = ("Code can be rolled back in an hour, whereas unwinding a five-year supply contract triggers arbitration and penalty fees.\n\n"
               "Locals face a long fight with low odds, and foreign funds hold an option on reform.\n\n"
               "Some rules are rewritten again and again, while others arrive late or never.")
    r = scan(base + "\n\n" + anti_hit); checks.append(("sheen_antithesis_ext_warns", shw(r, "antithesis_ext") and r["sheen"]["rules"]["antithesis_ext"]["count"] == 3))
    checks.append(("sheen_antithesis_ext_ok", not shw(scan(base + "\n\n" + anti_ok), "antithesis_ext")))
    dup = base + "\n\nCode can be rolled back in an hour, not rewritten. A supply contract cannot be rolled back."
    r = scan(dup); checks.append(("sheen_antithesis_ext_skips_structural_hit", r["sheen"]["rules"]["antithesis_ext"]["count"] == 0
                                  and bool(r["structural"]["antithesis"]) and sheen(dup)["rules"]["antithesis_ext"]["count"] == 1))
    tri = ["The process rewards speed, clarity, and discipline.", "The port wants patience, money and luck.",
           "Buyers want price, depth, and trust.", "The clerk checks weight, grade and origin.",
           "The rule needs owners, dates, and budgets.", "The ferry brings rice, cotton or pepper."]
    r = scan(base + "\n\n" + " ".join(tri)); checks.append(("sheen_rule_of_three_warns", shw(r, "rule_of_three")))
    r = scan(base + "\n\n" + " ".join(re.sub(r", (\w+),? (and|or) ", r" \2 ", t) for t in tri)); checks.append(("sheen_rule_of_three_pairs_ok", not shw(r, "rule_of_three")))
    r = scan(base + "\n\nThat count covers listed firms only. It does not test whether private rivals grew faster. "
             "I am not claiming that the rule failed."); checks.append(("sheen_caveat_stack_warns", shw(r, "caveat_stack")))
    checks.append(("sheen_caveat_single_scope_note_ok", not shw(scan(base + "\n\nPublic filings show 14 exits; private deals go unreported."), "caveat_stack")))
    cav3 = ("\n\nThat count covers listed firms only. It does not test whether private rivals grew faster. "
            "I am not claiming that the rule failed.")
    checks.append(("sheen_skip_section_needs_whole_title", shw(scan(base + "\n\n## Data centres need power" + cav3), "caveat_stack")
                   and not shw(scan(base + "\n\n## Sources and notes" + cav3), "caveat_stack")))
    checks.append(("sheen_tweet_glue_blocks", scan("1/ The fee shrinks liquidity, and it does so fastest.\n\n2/ That is the point.", tweet=True)["hard_hit"]))
    checks.append(("sheen_tweet_narration_blocks", scan("Here are four signals I track.")["hard_hit"]))
    checks.append(("sheen_tweet_clean_ok", not scan("1/ The fee shrinks liquidity fastest.\n\n2/ That is the point.", tweet=True)["sheen_block"]))
    checks.append(("sheen_glue_idiom_blocks", scan(base + "\n\nThe city can coordinate fast, and it does so to hold what it has.")["hard_hit"]))
    checks.append(("sheen_narration_blocks", scan(base + "\n\nHere are four checks that matter.")["hard_hit"]))
    checks.append(("sheen_base_not_blocked_by_sheen", not scan(base)["sheen_block"]))
    checks.append(("sheen_made_up_of_not_caveat", not sheen(base + "\n\nThe plan is made up of three parts. Both are made up of steel. "
                                                              "That count covers listed firms only.")["rules"]["caveat_stack"]["warn"]))
    flat15 = " ".join(" ".join(_voc[(i * 3 + j) % len(_voc)] for j in range(15)).capitalize() + "." for i in range(9))
    r = scan(base + "\n\n" + flat15); checks.append(("sheen_length_uniform_run_warns", shw(r, "length_uniformity")))
    checks.append(("sheen_length_varied_ok", not shw(scan(base), "length_uniformity")))
    r = scan(base + "\n\nThe board set the target, set a deadline and then set the agenda. It set the tone for talks.")
    checks.append(("sheen_verb_repetition_warns", shw(r, "verb_repetition")))
    r = scan(base + "\n\nThe board picked a target, named a deadline and then wrote the agenda. It established the tone for talks.")
    checks.append(("sheen_verb_varied_ok", not shw(r, "verb_repetition")))
    r = scan(base + "\n\nThe fee shrinks liquidity, and it does so fastest as when volume drops."); checks.append(("sheen_connector_glue_warns", shw(r, "connector_glue")))
    checks.append(("sheen_connector_plain_ok", not shw(scan(base + "\n\nThe fee shrinks liquidity, especially when volume drops."), "connector_glue")))
    r = scan(base + "\n\nMy answer starts with incentives. Here are four signals I watch."); checks.append(("sheen_self_narration_warns", shw(r, "self_narration")))
    r = scan(base + "\n\nStart with incentives: churn, pricing power, renewals and support load."); checks.append(("sheen_self_narration_ok", not shw(r, "self_narration")))
    r = scan(base + "\n\nI could not find a published figure for the fee. There is no public data on the volume either.")
    checks.append(("sheen_absence_disclaimers_warn", shw(r, "absence_disclaimer")))
    r = scan(base + "\n\nI could not find a published figure for the fee."); checks.append(("sheen_single_absence_ok", not shw(r, "absence_disclaimer")))
    r = scan(secs("The market always collects.") + anti_hit + "\n\nThat count covers listed firms only. It does not test whether "
             "private rivals grew faster. I am not claiming that the rule failed.\n\nThe fee shrinks liquidity, and it does so fastest. Here are four signals.")
    # glue idioms + self-narration are HARD; every other SHEEN rule must stay WARN.
    checks.append(("sheen_only_promoted_rules_block", len(r["sheen"]["warn"]) >= 4 and r["hard_hit"]
                   and all(("connector_glue" in x or "self_narration" in x) for x in hard_reasons(r) if "sheen" in x)))
    r2 = scan(secs("The market always collects.") + anti_hit + "\n\nThat count covers listed firms only. It does not test whether "
              "private rivals grew faster. I am not claiming that the rule failed.")
    checks.append(("sheen_warn_rules_never_block", not r2["sheen_block"]))
    # -- --structural-warn keeps the promoted SHEEN blocks hard (a recompute must not drop them) --
    sw_both = "This is a toll, not a tax. The rest of the note covers the fee schedule in detail.\n\nHere are four signals I track."
    sw_struct = "This is a toll, not a tax. The rest of the note covers the fee schedule in detail."
    r = scan(sw_both); pre = (r["hard_hit"] and bool(r["structural_block"]) and bool(r["sheen_block"]))
    n = structural_warn(r)
    checks.append(("structural_warn_keeps_sheen_block_hard", pre and n >= 1 and r["hard_hit"] and not r["structural_block"]
                   and r["sheen_block"] and any("self_narration" in x for x in hard_reasons(r))
                   and r["structural_warn"]["sheen_block_kept"] == len(r["sheen_block"])))
    r = scan(sw_struct); pre = r["hard_hit"] and bool(r["structural_block"]) and not r["sheen_block"]
    structural_warn(r)
    checks.append(("structural_warn_structural_only_goes_clean", pre and not r["hard_hit"] and not hard_reasons(r)
                   and not any(a["block"] for a in r["structural"]["antithesis"])))
    r = scan("Here are four signals I track."); structural_warn(r)
    checks.append(("structural_warn_sheen_only_still_blocks", r["hard_hit"] and r["structural_warn"]["downgraded"] == 0))
    r = scan(sw_struct + "\n\nWe will delve into it."); structural_warn(r)
    checks.append(("structural_warn_keeps_hard_words", r["hard_hit"] and "delve" in " ".join(hard_reasons(r))))
    # -- tweet_aphorism_closer --
    tch = lambda r: [b for b in r["structural_block"] if b.startswith("tweet_aphorism_closer")]
    thr = "1/ the council drafted the template this week, banks hold the majority of the stake.\n\n2/ a startup can still own the biggest single block."
    r = scan(thr + "\n\nspeed won't be the problem. hiring will."); checks.append(("tweet_closer_ellipsis_blocks", bool(tch(r)) and r["hard_hit"]
        and r["tweet_closer"]["hits"][0]["cue"] == "ellipsis" and r["tweet_closer"]["hits"][0]["line"] == 5
        and any(x.startswith("tweet_aphorism_closer L5") for x in hard_reasons(r))))
    r = scan("What we proposed in Oct: paper tickets for tourists, cards for commuters.\n\nChefs pick the knife. Everyone else picks a brand.", tweet=True)
    checks.append(("tweet_closer_single_tweet_echo_blocks", bool(tch(r)) and r["tweet_closer"]["hits"][0]["cue"] == "echo"))
    r = scan("T1\nthe gap is a price problem, and both ways out are price too.\n\nT2\nmembership clubs fall less next time, their buyer is a regular.\n\nmargins shrink in a slow year too. just not to zero.", tweet=True)
    checks.append(("tweet_closer_T_markers_negflip_blocks", bool(tch(r)) and r["tweet_closer"]["hits"][0]["tweet"] == 2 and r["tweet_closer"]["hits"][0]["cue"] == "negflip"))
    r = scan("[1/2]\nthe night market is now the best-paying stall row this quarter.\n\n[2/2]\nthe fee cut on food stalls went up a lot.\n\nads brought the crowd. subscriptions pay the bills.", tweet=True)
    checks.append(("tweet_closer_bracket_markers_mirror_blocks", bool(tch(r)) and r["tweet_closer"]["hits"][0]["cue"] == "mirror"))
    mid = "1/ the rule landed this week and it reads tighter than expected.\n\nspeed won't be the problem. hiring will.\n\n2/ hype as we know it is always just short term. unless this actually changes it all. who knows?"
    r = tweet_closer(mid, scope="last")
    checks.append(("tweet_closer_scope_last_only_last_tweet", r["scope"] == "last" and not r["hits"] and not r["block"]))
    r = scan(mid)
    checks.append(("tweet_closer_scope_every_is_default", TWEET_CLOSER_SCOPE == "every" and r["tweet_closer"]["scope"] == "every"))
    checks.append(("tweet_closer_every_catches_mid_thread", bool(tch(r)) and r["tweet_closer"]["hits"][0]["tweet"] == 1
                   and r["tweet_closer"]["hits"][0]["cue"] == "ellipsis" and r["hard_hit"]))
    r = scan("1/ the council drafted the template, banks hold the majority.\n\n2/ a startup can still own the biggest block.\n\n3/ we'll see how it goes. who knows?")
    checks.append(("tweet_closer_every_plain_thread_ok", not r["tweet_closer"]["hits"]))
    r = scan(mid, verbatim=[_norm("honestly speed won't be the problem. hiring will. that's it")])
    checks.append(("tweet_closer_every_verbatim_exempt_mid_thread", r["tweet_closer"]["hits"] and r["tweet_closer"]["hits"][0]["exempt"] and not tch(r)))
    r = rejected_phrases("1/ my guess is the bank keeps it.", phrases=["my guess is"], approved=[_norm("my guess is the bank keeps it (msg 1)")])
    checks.append(("verbatim_match_ignores_tweet_numbering", not r[0]))
    r = scan("1/ the rule landed this week.\n\n2/ we'll see how the banks take it. but yeah i don't know, depends on the fees.")
    checks.append(("tweet_closer_plain_end_ok", not r["tweet_closer"]["hits"]))
    r = scan("The rule landed this week and banks hold the majority.\n\nspeed won't be the problem. hiring will.")
    checks.append(("tweet_closer_prose_not_run", not r["tweet_closer"]["active"] and not r["tweet_closer"]["hits"]))
    r = scan(thr + "\n\nspeed won't be the problem. hiring will.", verbatim=[_norm("honestly speed won't be the problem. hiring will. that's the thing")])
    checks.append(("tweet_closer_verbatim_exempt", r["tweet_closer"]["hits"] and r["tweet_closer"]["hits"][0]["exempt"] and not tch(r)))
    r = scan(thr + "\n\n> speed won't be the problem. hiring will.")
    checks.append(("tweet_closer_blockquote_exempt", not r["tweet_closer"]["hits"] and not tch(r)))
    r = scan(thr + "\n\nbrand has trust, licence carries it as well. good if both meet.")
    checks.append(("tweet_closer_uneven_pair_ok", not r["tweet_closer"]["hits"]))
    r = scan(thr + "\n\nit was never that stable from the start. no idea.")
    checks.append(("tweet_closer_shrug_negation_ok", not r["tweet_closer"]["hits"]))
    r = scan(thr + "\n\nwe'll see how it goes. maybe it will.")
    checks.append(("tweet_closer_pronoun_aux_ok", not r["tweet_closer"]["hits"]))
    r = scan(thr + "\n\nit's early days. not there yet.")
    checks.append(("tweet_closer_not_yet_ok", not r["tweet_closer"]["hits"]))
    global RETRACTED
    import tempfile
    saved = RETRACTED
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
        json.dump({"claims": [{"id": "example-led-acme-deal", "pattern": "led\\s+the\\s+acme\\s+deal",
                               "scope": "cv", "replacement": "supported the Acme deal team",
                               "concept": ["\\b(led|ran|headed|drove)\\b", "\\bacme\\b", "\\b(deal|partnership|contract)\\b"]}]}, tf)
    RETRACTED = tf.name
    try:
        r = scan("Led the Acme deal in 2024", cv=True); checks.append(("retracted_claim_blocks_cv", bool(r["retracted"]) and r["hard_hit"]))
        r = scan("Led the Acme deal in 2024"); checks.append(("retracted_scoped_to_cv", not r["retracted"]))
        r = scan("Headed the partnership with Acme from day one.", cv=True); checks.append(("retracted_paraphrase_blocks", bool(r["retracted"]) and r["hard_hit"]))
        r = scan("Supported the Acme deal team on pricing.", cv=True); checks.append(("canonical_line_passes", not r["retracted"]))
    finally:
        RETRACTED = saved
        os.unlink(tf.name)
    # -- rejected phrases (the invented _SELFTEST_REJECTED list in a temp file, so the test never reads a real list) --
    global REJECTED_PHRASES
    saved_rj = REJECTED_PHRASES
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
        json.dump({"phrases": [{"phrase": p} for p in _SELFTEST_REJECTED]}, tf)
    REJECTED_PHRASES = tf.name
    try:
        rp = lambda r: [h["phrase"] for h in r["rejected_phrase"]]
        checks.append(("rejected_list_loads", load_rejected()[1] == "ok" and len(load_rejected()[0]) == len(_SELFTEST_REJECTED)))
        r = scan(one); checks.append(("rejected_single_blocks_no_quota", rp(r) == ["my guess is"] and r["hard_hit"]
                                      and any(x.startswith("rejected phrase") for x in hard_reasons(r))))
        r = scan("Rates fell in March. Let\u2019s be clear, the data may move."); checks.append(("rejected_curly_apostrophe_blocks", rp(r) == ["let's be clear"]))
        r = scan("## Needless to say\n\nRates fell. Needless to say, nobody knows yet."); checks.append(("rejected_heading_and_body_each_count", len(rp(r)) == 2))
        r = scan("My guess isn't settled on the rates question this quarter."); checks.append(("rejected_word_boundary", not rp(r)))
        r = scan("> my guess is that the buyers left\n\nThe piece goes on in plain words here."); checks.append(("rejected_blockquote_exempt", not rp(r)))
        ap_line = [_norm("My guess is that the buyers left for the coast.")]
        r = scan("My guess is that the buyers left for the coast. More words here.", approved=ap_line); checks.append(("rejected_verbatim_approved_exempt", not rp(r)))
        r = scan("My guess is that the buyers left for the coast. More words here.", verbatim=ap_line); checks.append(("rejected_interview_verbatim_not_exempt", rp(r) == ["my guess is"]))
        hits, err = rejected_phrases("my guess is plain", phrases=[]); checks.append(("rejected_empty_list_is_error", not hits and bool(err)))
        hits, err = rejected_phrases("By stall I mean that work stops.", phrases=[r"re:\bby \w+(?: \w+)? I mean\b"]); checks.append(("rejected_regex_row_hits", len(hits) == 1 and not err))
        hits, err = rejected_phrases("I mean it.", phrases=[r"re:\bby \w+(?: \w+)? I mean\b"]); checks.append(("rejected_regex_row_no_false_hit", not hits))
        with open(tf.name, "w") as f:
            json.dump({"phrases": [{"phrase": "needless to say"}, {"regex": r"\bin (?:a|one) word,\s"},
                                   {"regex": r"^(?:here|this) is where (?:it|things) gets? interesting[.!]$"}]}, f)
        ph, state = load_rejected()
        checks.append(("rejected_regex_rows_load", state == "ok" and len(ph) == 3 and sum(p.startswith("re:") for p in ph) == 2))
        r = scan("In a word, the delay cost us trust. The rest of the note covers the fee schedule."); checks.append(("rejected_regex_row_blocks_in_scan", r["hard_hit"] and any(h["phrase"].startswith("re:") for h in r["rejected_phrase"])))
        r = scan("This is where it gets interesting.\n\nThe rest of the note covers the fee schedule in plain words."); checks.append(("rejected_regex_anchored_row_blocks", any(h["phrase"].startswith("re:^") for h in r["rejected_phrase"])))
        with open(tf.name, "w") as f:
            json.dump({"phrases": [{"phrase": "needless to say"}, {"regex": "(unclosed"}]}, f)
        checks.append(("rejected_bad_regex_is_error", load_rejected()[1] == "error"))
        with open(tf.name, "w") as f:
            json.dump({"phrases": [{"phrase": p} for p in _SELFTEST_REJECTED]}, f)
        r = scan("It is worth\nnoting that the numbers show growth in the second half."); checks.append(("rejected_multiword_any_whitespace_blocks", rp(r) == ["it is worth noting that"]))
        with open(tf.name, "w") as f:
            f.write("{not json")
        r = scan("Plain words only."); checks.append(("rejected_broken_list_blocks", r["hard_hit"] and bool(r["rejected_registry_error"])))
        REJECTED_PHRASES = tf.name + ".missing"
        r = scan("My guess is that plain words carry it."); checks.append(("rejected_no_list_is_off", not r["rejected_phrase"] and not r["rejected_registry_error"]))
    finally:
        REJECTED_PHRASES = saved_rj
        os.unlink(tf.name)
    ok = all(v for _, v in checks)
    for n, v in checks:
        print(f" {'PASS' if v else 'FAIL'}  {n}")
    print(f"== SELFTEST {'PASS' if ok else 'FAIL'} ({sum(bool(v) for _,v in checks)}/{len(checks)}) ==")
    return ok

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--stdin", action="store_true")
    ap.add_argument("--cv", action="store_true", help="also HARD-block CV/cover-letter passion-filler")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--label", default="")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--verbatim", action="append", default=[],
                    help="file whose '>' lines are owner-verbatim (repeatable). With --file, verbatim-approved.md, "
                         "interview-quotes.md and interview.md next to the file load automatically")
    ap.add_argument("--structural-warn", action="store_true",
                    help="print antithesis/staccato/opinion/aphorism/tweet-closer hits but never block on them "
                         "(internal digests sent only to the operator, such as a daily briefing). Rejected phrases "
                         "and the two HARD sheen rules still block")
    ap.add_argument("--tweet", action="store_true", help="tweet register: staccato warns instead of blocking "
                    "(also autodetected from '1/ 2/' thread numbering)")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(0 if _selftest() else 1)
    text = _read(a)
    if text is None:
        print("usage: external_slop_gate.py --file <path> | --stdin  [--cv] [--json] [--verbatim F] [--tweet]", file=sys.stderr)
        sys.exit(2)
    vfiles = list(a.verbatim)
    if a.file:
        here = os.path.dirname(os.path.abspath(a.file))
        vfiles += [p for p in (os.path.join(here, n) for n in ("verbatim-approved.md", "interview-quotes.md", "interview.md"))
                   if os.path.isfile(p) and p not in vfiles]
    verbatim = [v for p in vfiles for v in load_verbatim(p)]
    approved = [v for p in vfiles if os.path.basename(p) == "verbatim-approved.md" for v in load_verbatim(p)]
    if vfiles and not a.json:
        print(f" (verbatim source: {', '.join(os.path.relpath(p) for p in vfiles)}, {len(verbatim)} '>' lines)")
    res = scan(text, cv=a.cv, verbatim=verbatim, tweet=True if a.tweet else None, approved=approved)
    if a.structural_warn:
        structural_warn(res)
    if a.json:
        out = dict(res); out["verdict"] = "BLOCK" if res["hard_hit"] else "CLEAN"; out["label"] = a.label
        print(json.dumps(out, indent=2))
    else:
        _p(res, a.label)
    sys.exit(1 if res["hard_hit"] else 0)

if __name__ == "__main__":
    main()
