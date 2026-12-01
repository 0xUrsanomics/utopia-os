# 00. Crypto-finance knowledge base: skeleton index

This folder is a frame, not a knowledge base: twelve topic files with their section headings and
nothing under them, plus the review log and worked-examples templates from
`knowledge/templates/kb-skeleton/`. It shows one way to divide the subject so that each file can be
read alone. Nothing in it is a fact, a figure or advice.

To use it: copy the folder to `knowledge/crypto-finance/`, fill one file at a time from your own
sources, and follow the rules in `knowledge/templates/kb-skeleton/README.md`.

## What each file is meant to cover

| File | Meant to cover |
|---|---|
| 01-blockchain-fundamentals-and-infra.md | cryptographic primitives; consensus and finality; execution models; l1 landscape, and more |
| 02-crypto-markets-and-market-structure.md | market snapshot; centralized exchanges; decentralized exchanges; liquidity and order books: how to measure depth, and more |
| 03-defi.md | market snapshot; automated market makers; lending; stablecoin-adjacent defi, and more |
| 04-stablecoins.md | definitions and taxonomy; mechanics: how each type works; market size and distribution; reserves, attestations and issuer profiles, and more |
| 05-rwa-and-tokenization.md | market snapshot and how to read the numbers; core concepts: how tokenization works, step by step; legal wrappers, title and the transfer-agent role; permissioned token standards, and more |
| 06-tradfi-plumbing.md | the spine: each tradfi component and its on-chain counterpart; money and banking; capital markets plumbing; asset classes, and more |
| 07-fintech-and-payments.md | the mental model: the layers of a payment; card networks; acquiring, psps, gateways and payment facilitators; e-wallets and e-money, and more |
| 08-tokenomics-and-mechanism-design.md | decision map: quick answers; core terms and the supply stack; token roles: taxonomy; supply design, and more |
| 09-game-theory.md | foundations: players, strategies, payoffs, equilibrium; dynamic games, information, signalling and screening; repeated, evolutionary and cooperative games; bargaining; mechanism design, and more |
| 10-cryptography-and-consensus-internals.md | math foundations; signature schemes step by step; multi-party signing and aggregation; key derivation, and more |
| 11-smart-contract-engineering.md | virtual machine internals; language patterns and pitfalls; gas and cost optimisation; testing and tooling, and more |
| 12-protocol-and-infra-engineering.md | node clients and architecture; peer-to-peer networking; transaction lifecycle and fee markets; block building and mev infrastructure, and more |
| 13-review-log.md | critiques of files 01 to 12 (start from kb-skeleton/review-log.template.md) |
| worked-examples.md | questions answered end to end (start from kb-skeleton/worked-examples.template.md) |
| ontology.json | chains, protocols, tokens, venues, rails, metrics as classes (start from kb-skeleton/ontology.template.json) |

## How the files lean on each other

- 01 is the base layer; 10, 11 and 12 go deeper on parts of it.
- 02 and 03 describe the markets; 04 and 05 are the two asset families most often asked about.
- 06 and 07 are the traditional systems the others get compared with.
- 08 and 09 are design tools: how incentives are built, and how to reason about them.

## Freshness rule

<State yours. Market figures age in weeks, rules in months, structure in years. Write the as-of date
next to every figure.>

## Not advice

<Keep a line like this once the files have content: reference material, not legal, tax or investment
advice.>
