# Ontology index

One page that says which knowledge domains have an ontology, where it is, and how the domains connect.
`scripts/memory/ontology_sync_check.py` reads this file: a folder under `knowledge/` with three or more
Markdown files must either hold an `ontology.json` or be named on this page, or the check reports it.

## 1. Domains with an ontology

| Domain | File | Covers | Reading guide |
|---|---|---|---|
| Example home lab (fabricated) | knowledge/example-homelab/ontology.json | services, dependencies, incidents | knowledge/example-homelab/00-index.md |

## 2. Shared classes and cross-domain relations

None yet: there is one domain. When a second domain needs a class the first one owns, it imports the
class by name (`meta.imports`) instead of defining it again. The checker fails a file that redefines a
name another ontology owns. Record each shared class here with the one file that owns it.

## 3. Reference material, no ontology by design

These folders hold imported reference documents, not a domain of our own with its own terms:
knowledge/browser-skills, knowledge/mcp-builder-reference, knowledge/seo-aeo-audit, knowledge/waza-skills.

knowledge/templates holds empty frames (the knowledge base skeleton and the crypto-finance skeleton).
They have headings and no content, so there is nothing to type yet. A copy you fill in becomes a domain
and needs its own row in section 1.

## 4. Raw intake that is indexed but not typed

knowledge/research-wire holds keyword-filtered feed text written by `scripts/pipeline/research_wire.py`.
It has no ontology on purpose. An item there is a lead, never a source: before one supports a claim,
open the original, write a digest in the matching domain folder, and only that digest enters an ontology.

## 5. Freshness rule

A mapped instance says "this name is defined in this file, by this exact text" as of the ontology's
`as_of` date. After editing a target file, re-run `scripts/memory/check_ontology.py`: an anchor that is
no longer in the file fails the check, which is the point.
