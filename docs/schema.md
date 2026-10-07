# Market Structure KG — schema

**v2.3 · 7 October 2026 · engine v1.7.1**
Cypher: [`schema/marketstructure_kg.cypher`](../schema/marketstructure_kg.cypher) ·
Everything listed in full (every entity, venue, count): [`REFERENCE.md`](REFERENCE.md) ·
Sources and licences: [`data/SOURCES.md`](data/SOURCES.md)

The graph is a map centred on one market maker, **Market Maker Group, LLC** (a neutral name; see the README):
its entities, venues, regulators and clearing,
the ETFs it creates units for, what those ETFs hold, and who issued it.

It holds two kinds of data, and every node and relationship says which:

| | What it is | How to tell |
|---|---|---|
| **Public** | Real data from licensed public sources (GLEIF, SEC, ISO) and hand-cited official facts | `source` is a public `Dataset`; no `synthetic` property. Hand-typed facts also carry `checked_on` |
| **Synthetic** | Made up, for every source that cannot be licensed | `synthetic: true`; `source` is a `ds:synthetic-*` Dataset |

## Totals

| | Total | Public | Synthetic |
|---|--:|--:|--:|
| **Nodes** | **45,227** | 44,638 | 589 |
| **Relationships** | **71,640** | 69,773 | 1,867 |
| Node labels | 21 | 15 used | 9 used |
| Relationship types | 28 | 15 | 13 (`LISTED_ON`, `MEMBER_OF` carry both) |

Snapshot: `../data/marketstructure/marketstructure.sgsnap` (outside the repo, 3.2 MB).

---

## Ontology: 1

| | Count |
|---|--:|
| Classes (base labels) | **14** — 8 public, 6 synthetic |
| Sub-classes (extra labels) | **7** — Issuer, Counterparty, ClearingHouse, Depository, Equity, Bond, ETF |
| Node labels in all | **21** |
| Relationship types | **28** — 15 public, 13 synthetic |

### Classes

| Class | Sub-class | Key properties | Public | Synthetic |
|---|---|---|--:|--:|
| **LegalEntity** | — | id, lei, name, country_code, status, `market_maker_group`, `parent_exception`, ultimate_parent_lei | 42 | |
| | Issuer | + issuer_kind. No `lei` when none exists (id `le:name:…`) | 13,188 | |
| | Counterparty | + counterparty_kind | 2 | 8 |
| | ClearingHouse | + ccp_code | 1 | |
| | Depository | + csd_code | 1 | |
| **Instrument** | — | id, isin (non-US/CA only), ticker, name, asset_class, instrument_type, currency | 4 | |
| | Equity | | 12,227 | |
| | Bond | + coupon, maturity_date | 17,363 | |
| | ETF | + series_id, net_assets_usd, holdings_as_of | 1,764 | |
| **Venue** | | mic, operating_mic, name, kind, country_code | 15 | |
| **Country** | | iso2, name | 14 | |
| **Regulator** | | name, country_code, url | 4 | |
| **Document** | | title, url, publisher | 2 | |
| **Convention** | | kind, market, value, effective_from | 1 | |
| **Dataset** | | name, publisher, url, license, retrieved_at | 10 | 7 |
| **OptionChain** | | root_symbol, underlying_symbol, name, as_of | | 400 |
| **Scenario** | | kind, name, severity, notches, `hypothetical: true` — a what-if, never an event | | 38 |
| **Infrastructure** | | kind, name | | 12 |
| **Account** | | kind, opened_at | | 24 |
| **Transaction** | | kind, amount, currency, qty, price, ts | | 98 |
| **Alert** | | pattern, score, created_at, status | | 2 |

### Relationships

| # | Relationship | From → To | Properties | Public | Synthetic |
|--:|---|---|---|--:|--:|
| 1 | SUBSIDIARY_OF | LegalEntity → LegalEntity | | 35 | |
| 2 | DOMICILED_IN | LegalEntity → Country | | 42 | |
| 3 | REGULATED_BY | LegalEntity → Regulator | licence, register_id, since | 6 | |
| 4 | ISSUES | Issuer → Instrument | `match` | 29,592 | |
| 5 | HOLDS | ETF → Instrument | as_of, weight, value_usd, balance | 36,520 | |
| 6 | AUTHORIZED_PARTICIPANT_FOR | Counterparty → ETF | period, purchase_value_usd, redeem_value_usd | 1,768 | |
| 7 | LISTED_ON | ETF / OptionChain → Venue | ticker, primary | 1,763 | 1,014 |
| 8 | OPERATED_BY | Venue → LegalEntity | | 15 | |
| 9 | LOCATED_IN | Venue → Country | | 15 | |
| 10 | SEGMENT_OF | Venue → Venue | | 5 | |
| 11 | CLEARS_VIA | Venue → ClearingHouse | asset_class | 7 | |
| 12 | SETTLES_AT | ClearingHouse → Depository | asset_class | 1 | |
| 13 | MEMBER_OF | Counterparty → ClearingHouse | membership_type | 2 | 8 |
| 14 | APPLIES_TO | Convention → Country | | 1 | |
| 15 | SOURCED_FROM | Convention → Document | quote | 1 | |
| 16 | REFERENCES | OptionChain → ETF | as_of | | 400 |
| 17 | AFFECTS | Scenario → Issuer / Infrastructure | | | 38 |
| 18 | MARKET_MAKER_FOR | Counterparty → ETF | venue_mic, role | | 40 |
| 19 | TRANSACTS_WITH | Counterparty → Counterparty | period, trade_count, gross_notional_usd | | 17 |
| 20 | GUARANTEES | Counterparty → Counterparty | amount, currency | | 5 |
| 21 | DEPENDS_ON | Venue / ClearingHouse / Depository → Infrastructure | criticality | | 10 |
| 22 | HELD_BY | Account → Counterparty | | | 24 |
| 23 | FROM_ACCOUNT | Transaction → Account | | | 98 |
| 24 | TO_ACCOUNT | Transaction → Account | | | 98 |
| 25 | OF_INSTRUMENT | Transaction → Instrument | | | 49 |
| 26 | EXECUTED_ON | Transaction → Venue | | | 49 |
| 27 | INVOLVES | Alert → Account | role | | 9 |
| 28 | EVIDENCE | Alert → Transaction | seq | | 8 |
| | **Total** | | | **69,773** | **1,867** |

---

## Taxonomies: 4

A taxonomy is a tree: every member has one parent.

| # | Taxonomy | Built from | Members | Levels |
|--:|---|---|---|--:|
| 1 | **Entity types** | labels | LegalEntity → Issuer · Counterparty · ClearingHouse · Depository | 2 |
| 2 | **Instrument types** | labels | Instrument → Equity · Bond · ETF | 2 |
| 3 | **Market-maker corporate tree** | `SUBSIDIARY_OF` (GLEIF) | 42 entities: 35 in the tree, 7 outside with GLEIF's reason in `parent_exception` | 3 below the group |
| 4 | **Venue segments** | `SEGMENT_OF` (ISO MIC) | 5 segments under 3 operating venues: ARCX → XNYS; BATS, CBSX → XCBO; NASD, XNMS → XNAS | 2 |

The corporate tree has a hierarchy index (`corporate_tree`, `schema/marketstructure_post_load.cypher`).
Count the whole group with `market_maker_group: true` (42), not by walking the tree (35).

### Code lists (flat, not trees)

| Property | Values in the graph |
|---|---|
| `Issuer.issuer_kind` | corporate 13,035 · municipal 110 · sovereign 33 · agency 7 · fund 3 |
| `ISSUES.match` | nport_lei 16,214 · agency_pool 7,715 · name_only 5,220 · gleif_isin 443 |
| `Instrument.asset_class` | fixed_income 17,363 · equity 13,991 · other 4 |
| `Venue.kind` | exchange 9 · single_dealer_platform 3 · systematic_internaliser 2 · mtf 1 |
| `LegalEntity.parent_exception` | NO_LEI 5 · NON_PUBLIC 1 |
| `Counterparty.counterparty_kind` | broker_dealer 8 (synthetic) · market_maker 2 |
| `Scenario.kind` | hypothetical_downgrade 30 · hypothetical_venue_halt 5 · hypothetical_settlement_delay · hypothetical_site_outage · hypothetical_feed_outage |
| `Infrastructure.kind` | matching_engine 8 · clearing_system · settlement_system · market_data_feed · data_centre |
| `Transaction.kind` | transfer 49 · trade 49 |
| `Alert.pattern` | circular_flow · layering |

---

## Rules

- `id` is unique and prefixed: `le:` `inst:` `mic:` `country:` `reg:` `ent:` `doc:` `conv:` `ds:` (public);
  `opt:` `scn:` `infra:` `acct:` `txn:` `alert:` (synthetic). An issuer with no LEI is `le:name:<slug>`.
- `source` on every node and edge is the id of the `Dataset` it came from.
- Hand-typed facts (`source` `ds:typed-*`) carry `checked_on`, the date they were last checked.
- One issuer per instrument: when funds report a security differently, the strongest `match` wins
  (nport_lei › gleif_isin › nport_name › agency_pool › name_only).
- Dates are `YYYY-MM-DD`; timestamps `YYYY-MM-DDTHH:MM:SSZ` (UTC). `weight` is a fraction (5% = 0.05).
- No CUSIP is stored, directly or inside an ISIN: US and Canadian ISINs embed a CUSIP (licensed by CUSIP
  Global Services), so those instruments carry no `isin` and get the id `inst:h:<hash>`. ISINs are used
  only while loading, to find the issuer. Only the venues the graph uses are taken from the ISO MIC list.
- Synthetic facts about firms use **obviously fictional firms only** ("Fictional Broker A" … "H", LEIs
  starting `SYN0`), never the market maker or any real name.
- Anything that would touch a real issuer or a real venue — a downgrade, a halt — is a hypothetical
  `Scenario` ("What if … were downgraded 2 notches"), with no agency, no rating history and no date.
- Synthetic option chains have fictional roots (`SYNOPT0001` …) and say "Synthetic option chain" in their name.
- Holdings are loaded for the **10 largest ETFs** (`--etfs`); all 1,764 ETFs have listings and AP links.

## Changes

| Version | Date | Change |
|---|---|---|
| v2.3 | 2026-10-07 | Neutral names. The group's entities read "MARKET MAKER …", its venues have MIC codes `MMKR`, `MMES`, `MMAT`, `MMFI`, `MMNL`, the group flag is `market_maker_group`, and its dataset is `ds:gleif-mm-tree`. Node and relationship counts and ids are otherwise unchanged. |
| v2.2 | 2026-09-25 | Synthetic data that cannot be read as fact about a real party; no stored CUSIP-based ISINs. |

**Upgrading a v2.2 tenant.** Don't migrate it in place: the flag, the venue ids and the names all
changed. Load into a new tenant (`python -m etl.loader --graph <new>`, which refuses a non-empty one)
or import `../data/marketstructure/marketstructure_embedded.sgsnap`, which is already v2.3.

