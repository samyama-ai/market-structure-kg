---
license: other
pretty_name: Market Structure Knowledge Graph
tags:
  - knowledge-graph
  - samyama
  - property-graph
  - finance
  - market-structure
language:
  - en
size_categories:
  - 10K<n<100K
---

# Dataset Card for the Market Structure KG

**45,227 nodes. 71,640 relationships. One market maker, its venues and clearing, the 1,764 ETFs it
creates units for, and what the ten largest of them hold.**

> Part of the **Samyama** ecosystem. This card describes the dataset; the repository holds the
> loader, and [`docs/REFERENCE.md`](docs/REFERENCE.md) lists everything in it.

## Structure

**21 node labels** (14 base + 7 sub-labels) — LegalEntity (with Issuer, Counterparty, ClearingHouse,
Depository), Instrument (with Equity, Bond, ETF), Venue, Country, Regulator, Document, Convention,
Dataset; synthetic: OptionChain, Scenario, Infrastructure, Account, Transaction, Alert.

**28 relationship types** — 15 public (SUBSIDIARY_OF, ISSUES, HOLDS, AUTHORIZED_PARTICIPANT_FOR,
LISTED_ON, OPERATED_BY, CLEARS_VIA, SETTLES_AT, MEMBER_OF, REGULATED_BY …) and 13 synthetic
(MARKET_MAKER_FOR, TRANSACTS_WITH, DEPENDS_ON, AFFECTS, EVIDENCE …).

| | Nodes | Relationships |
|---|--:|--:|
| Public | 44,638 | 69,773 |
| Synthetic (`synthetic: true`) | 589 | 1,867 |

**Data sources** — SEC Form N-CEN and N-PORT, GLEIF LEI records and ISIN-to-LEI mapping, a 15-venue
subset of the ISO 10383 MIC list, and a few cited official facts. Synthetic data replaces every
source that cannot be licensed.

## Names

The dataset names no company. The market maker's group and venues are loaded as "Market Maker …"
with MIC codes `MMKR`, `MMES`, `MMAT`, `MMFI`, `MMNL`, and its entities carry
`market_maker_group: true`. LEIs and register numbers are real.

## Provenance and licence

Apache 2.0 covers the code and the synthetic data. The public data keeps its sources' terms: SEC data
is public and redistributable with credit, GLEIF data is CC0, and the MIC list may be used but not
republished whole. Source by source: [`DATA-LICENSES.md`](DATA-LICENSES.md).

## Intended use

Demonstrating the Samyama graph engine on market-structure questions: exposure through funds,
concentration, venue and clearing dependency, corporate trees, surveillance patterns. It is the data
behind the 45-minute demo in [`demo/`](demo/README.md). **Not** for investment, trading or compliance
decisions: holdings are one quarter old, and the synthetic layers are made up.

## Freshness

**Data as of:** SEC N-CEN 2026 Q1 and Q2, N-PORT 2026 Q2 (holdings dated March–April 2026); GLEIF
and ISO MIC retrieved 2026-09-23; typed facts checked 2026-09-23.
**Refresh:** the SEC publishes N-CEN and N-PORT data sets quarterly. Point `SEC_FILES` in
`etl/download_data.py` at newer quarters, run `--refresh`, rebuild, and re-check the counts in
[`benchmarks/`](benchmarks/README.md).

## Reproducing

`etl/download_data.py` fetches the sources into `data/raw/` (git-ignored, ~500 MB); `etl/loader.py`
builds, loads, checks every count and exports a snapshot; `etl/embed.py` adds 384-dim embeddings.
A rebuild on 2026-10-07 produced the same 45,227 node ids and 71,640 relationships as the demo tenant.
See [`GETTING_STARTED.md`](GETTING_STARTED.md).

## Known limitations

- Holdings for the **10 largest** ETFs only (`--etfs N` loads more).
- 5,220 issuers have no LEI anywhere and are keyed by name only.
- US and Canadian instruments have no ISIN (CUSIP licensing); they are matched by hashed id.
- Hand-typed facts go stale; each carries `checked_on`.
