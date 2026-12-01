# The ontology layer

Recall finds text. It does not know that "the backup job" in one file and "nightly copy" in another are
the same thing, or that a term you defined in March now means something else. The ontology layer is the
small, checked vocabulary on top of the knowledge files: which things a domain talks about, how they
connect, and where each one is defined, tied to exact text so that drift fails a check instead of
passing unnoticed.

It is three files and two scripts. No model is involved in any of them.

| Piece | Where | Role |
|---|---|---|
| Domain ontology | `knowledge/<domain>/ontology.json` | classes, relations and mapped instances for one domain |
| Index | `knowledge/ontology-index.md` | which domains have an ontology, shared classes, what is left out on purpose |
| Checker | `scripts/memory/check_ontology.py` | mechanical checks on every ontology file |
| Sync check | `scripts/memory/ontology_sync_check.py` | nightly: did new knowledge reach this layer? |
| Example | `knowledge/example-homelab/` | a fabricated domain, small enough to read whole |

## The ontology file

Plain JSON, so the core stays free of third-party parsers.

```json
{
  "meta": {
    "name": "example_homelab_ontology", "version": "1.0", "as_of": "2026-01-15",
    "scope": "what this domain covers, in one sentence",
    "start_here": ["knowledge/example-homelab/00-index.md"],
    "imports": [{"from": "knowledge/<other>/ontology.json", "classes": ["Source"], "relations": []}]
  },
  "classes":   [{"id": "Service", "definition": "..."},
                {"id": "ScheduledService", "parent": "Service", "definition": "..."}],
  "relations": [{"id": "depends_on", "domain": "Service", "range": "Service", "definition": "..."}],
  "instances": [{"id": "backup_job", "class": "ScheduledService",
                 "defined_in": "knowledge/example-homelab/01-services.md",
                 "anchors": ["an exact string copied from that file"]}]
}
```

- **Classes** are UpperCamelCase and carry a one-sentence definition. A `parent` must resolve.
- **Relations** are snake_case, with a `domain` and a `range` that are known classes.
- **Instances** are the few named things worth pinning down. Each says which file defines it
  (`defined_in`) and gives one or more **anchors**: short exact strings from that file.
- **Imports** let a second domain use a class the first one owns. A file may not define a name it
  imports, or a name another ontology file already defines. One name, one owner.

## Why anchors

"X is defined in file Y" is the kind of statement that is true when written and silently false a month
later. An anchor makes it checkable: if the string is no longer in the file, the check fails, and
someone either updates the ontology or notices that the definition changed. The status of a mapping is
then read from the text, not from memory.

Keep anchors short and distinctive: the sentence that carries the definition, not a heading that will
be reworded.

## What the checker checks

`python3 scripts/memory/check_ontology.py` loads every `knowledge/*/ontology.json` and fails on: a
missing meta field, a malformed or duplicate id, an unknown parent, a relation end that is not a
class, an import that does not resolve, a redefined name, a `defined_in` path that does not exist, an
anchor that is not in its file, a missing `start_here` path, and an import cycle. Finding no ontology
file at all is exit 2: a check that checked nothing does not report a pass.

`--selftest` builds a good two-file fixture and twelve broken twins on a temp directory, and passes
only if the good one passes and every broken one fails.

## The sync check

Indexing a new file for recall can be automatic. Deciding what a new domain's terms are cannot. The
sync check covers the gap between the two. Run it nightly:

```
30 2 * * *  python3 /path/to/repo/scripts/memory/ontology_sync_check.py
```

It reports, and exits 1, when a folder under `knowledge/` has three or more Markdown files but neither
an `ontology.json` nor a mention in `knowledge/ontology-index.md`, or when the checker fails. Naming a
folder in the index is how you say "this one has no ontology by design" (imported reference material,
raw intake such as `knowledge/research-wire`). Set `ONTOLOGY_SYNC_NOTIFY` to an executable to be told
when it fails; a clean run stays silent.

## How it fits the rest

- **Recall** (`scripts/memory/vector_brain.py`) indexes the knowledge files, including the ontology
  index. The ontology does not change ranking; it tells the reader which file is authoritative for a
  term once recall has found candidates.
- **The glossary** (`knowledge/glossary.example.md`) fixes one meaning per operational term in prose.
  The ontology is the same discipline for a domain's entities, with a checker behind it.
- **A typed knowledge graph** can use the classes and relations as its schema. Extraction of graph
  edges from free text needs a model and a budget, so it is not part of this layer and is not shipped
  here.

## Starting a knowledge base

If the domain does not exist yet, start from `knowledge/templates/kb-skeleton/`: an index, a topic file
with a fixed section order (verdicts first, dated changes, sources), a review log, worked examples and an
ontology template. `knowledge/templates/crypto-finance-kb/` is the same frame laid out for one subject,
with headings and no content. The skeleton's README lists the rules it encodes.

## Adding a domain

1. Write the domain's files as usual. Add a `00-index.md` that says what each file holds.
2. List the nouns the files keep using. Those are the classes. Write one sentence for each.
3. Add relations only where you will actually ask the question ("what depends on X?").
4. Map the handful of instances that other work refers to by name, with anchors.
5. Run the checker. Add the domain to `knowledge/ontology-index.md`.
6. If the domain needs a class another domain owns, import it and record the shared class in the index.

Start small. An ontology with eight classes that passes its check is worth more than one with eighty
that nobody re-runs.
