# Knowledge base skeleton

An empty frame for a domain knowledge base: the files, the section order inside each file, and the
rules that keep it trustworthy a year later. There is no content here. Copy the folder to
`knowledge/<your-domain>/`, rename the templates, and fill them in.

A second, larger frame built on this one is in `knowledge/templates/crypto-finance-kb/`: twelve topic
files with their section headings and nothing else.

## Files

| Template | Becomes | Holds |
|---|---|---|
| 00-index.template.md | 00-index.md | what each file covers, how to use the base, the freshness rule |
| NN-topic.template.md | 01-<topic>.md, 02-..., one per topic | the knowledge itself |
| review-log.template.md | NN-review-log.md (last number) | every critique of the topic files, and what was done about it |
| worked-examples.template.md | worked-examples.md | questions answered end to end with the base, as a usage test |
| ontology.template.json | ontology.json | the domain's classes, relations and mapped instances (see `docs/ontology-layer.md`) |

## Rules the skeleton encodes

1. **Verdicts first.** Each topic file opens with the answers a reader usually came for. Detail follows.
2. **Every number carries its date and its basis.** "As of" travels with the figure, in the same
   sentence. Two numbers on different bases are never compared or turned into a growth rate.
3. **Dated changes get their own section.** Things that will change (rules in force from a date, a
   scheduled upgrade) are listed once, with the date, so a later reader can check what has passed.
4. **Sources are listed and checked on a stated date.** A claim without a source is marked as the
   author's reading.
5. **Critique is kept, not overwritten.** A reviewer's findings go in the review log with the fix or the
   reason for no fix. The log is how the next reader knows what was already challenged.
6. **One freshness rule for the whole base**, stated in the index: how old a fact may be before it must
   be re-checked, and how to tell.
7. **Say what it is not.** If the base touches law, tax, medicine or investment, the index says in one
   line that it is reference material and not advice.
8. **Terms get an ontology** once the base has three or more files. The checker then ties each key
   definition to the exact text that states it.

## Order of work

1. Write the index first: the list of topic files and one line on each. It is the plan.
2. Fill one topic file completely before starting the next.
3. Have it reviewed by someone, or something, that did not write it. Log every finding.
4. Add worked examples: real questions, answered using only the base. Gaps show up here.
5. Add the ontology and run `python3 scripts/memory/check_ontology.py`.
6. Name the folder in `knowledge/ontology-index.md`.
