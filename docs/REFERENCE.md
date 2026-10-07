# Ontology, taxonomies, standards and coding systems

How the market-structure knowledge graph is modelled, what it classifies, which market
standards and reference codes it carries, and the rules for changing any of it. Everything in the graph
is listed here in full.

This document adds to the others and repeats as little of them as it can:

| Document | Covers |
|---|---|
| [`schema.md`](schema.md) | The schema in plain English: classes, properties, totals, the rules. |
| [`data/SOURCES.md`](data/SOURCES.md) | Where each dataset comes from, its licence, and why each synthetic layer is synthetic. |
| [`../schema/marketstructure_kg.cypher`](../schema/marketstructure_kg.cypher) | The schema as Cypher: constraints and indexes, run before loading. |
| **this file** | Which node types each relationship connects, the taxonomy trees, the standards catalogue, the coding systems, and every member of the small layers (the 42 entities, the 15 venues, the 10 ETFs). |

**Counts here were queried on 25 September 2026** from tenant `marketstructure` on engine v1.7.1, built
from commit `26f4962` and matching `../data/marketstructure/marketstructure.sgsnap`. Where a count also appears in
`schema.md`, keep the two in step: `tests/test_smoke.py` checks the relationship list in the Cypher
schema, and nothing checks the figures in either document.

---

## 1. Ontology

An **ontology** defines which kinds of thing exist and which relationships may connect them. An ETF can
hold an instrument; an instrument cannot hold an ETF. A **taxonomy** sorts things into nested groups.
This graph has one ontology, and four taxonomies sit inside it (§2).

The ontology is what makes a multi-hop question possible: *"which ETFs that Market Maker Capital is
authorised participant for hold bonds from an issuer in a hypothetical downgrade scenario, and which
clearing house clears the venue they list on"* is five hops across five relationship types.

### 1.1 Node labels

21 labels: 14 base labels, and 7 sub-labels that a node carries on top of its base label (for example
`:LegalEntity:Issuer`). Each id is a fixed prefix plus a stable key. A sub-label uses its base label's
prefix.

| Group | Label | Id prefix | Count | Provenance |
|---|---|---|--:|---|
| Organisations | `LegalEntity` (plain) | `le:<LEI>` | 42 | real: 40 market-maker entities, 2 venue operators |
| | `Issuer` | `le:<LEI>` · `le:name:<slug>` when no LEI exists | 13,188 | real |
| | `Counterparty` | `le:<LEI>` · `le:SYN0…` for fictional firms | 10 | 2 real, 8 synthetic |
| | `ClearingHouse` | `ent:` | 1 | real (NSCC) |
| | `Depository` | `ent:` | 1 | real (DTC) |
| | `Regulator` | `reg:` | 4 | real |
| Securities | `Instrument` (plain) | `inst:isin:<ISIN>` · `inst:h:<hash>` for US/CA | 4 | real |
| | `Equity` | same | 12,227 | real |
| | `Bond` | same | 17,363 | real |
| | `ETF` | `inst:etf:<SEC series id>` | 1,764 | real |
| Market places | `Venue` | `mic:<MIC>` | 15 | real |
| | `Country` | `country:<ISO 3166 alpha-2>` | 14 | real |
| Rules | `Convention` | `conv:` | 1 | real |
| | `Document` | `doc:` | 2 | real |
| Provenance | `Dataset` | `ds:` · `ds:typed-*` · `ds:synthetic-*` | 17 | 10 real, 7 synthetic |
| Synthetic only | `OptionChain` | `opt:SYNOPT…` | 400 | synthetic |
| | `Scenario` | `scn:dg-` downgrade · `scn:out-` outage | 38 | synthetic |
| | `Infrastructure` | `infra:` | 12 | synthetic |
| | `Account` | `acct:` | 24 | synthetic |
| | `Transaction` | `txn:` | 98 | synthetic |
| | `Alert` | `alert:` | 2 | synthetic |

**Total: 45,227 nodes.** `LegalEntity` is the only base label with two prefixes. `le:` is keyed by an
LEI (or, for an issuer with none, by its name). `ent:` is used for NSCC and DTC, which the graph loads
by name, without an LEI. Instruments are keyed by ISIN only when the ISIN is not a CUSIP (§4.6).

### 1.2 Relationships and what they connect

28 relationship types are in use: 15 carry real data, 13 are synthetic only, and 2 (`LISTED_ON`,
`MEMBER_OF`) carry both. **The From → To pairs below were measured from the loaded graph**, not taken
from the schema comments. Where a relationship reaches more than one sub-label, the split is given.

| Relationship | From → To | Count | Meaning |
|---|---|--:|---|
| **organisations** | | | |
| `SUBSIDIARY_OF` | LegalEntity → LegalEntity | 35 | direct parent, from GLEIF |
| `DOMICILED_IN` | LegalEntity → Country | 42 | market-maker entities only |
| `REGULATED_BY` | LegalEntity → Regulator | 6 | carries `licence`, `register_id`, `since` |
| `OPERATED_BY` | Venue → LegalEntity | 15 | 8 of the operators are also `Issuer`s, 1 is a `Counterparty` |
| **funds and securities** | | | |
| `AUTHORIZED_PARTICIPANT_FOR` | Counterparty → ETF | 1,768 | creates and redeems the ETF's units; carries `period` |
| `HOLDS` | ETF → Instrument | 36,520 | Equity 19,151 · Bond 17,363 · other 6; carries `weight`, `value_usd`, `as_of` |
| `ISSUES` | Issuer → Instrument | 29,592 | Bond 17,363 · Equity 12,227 · other 2; carries `match` (§2.6) |
| `LISTED_ON` | ETF → Venue | 1,763 | real; carries `ticker`, `primary` |
| | OptionChain → Venue | 1,014 | *synthetic* |
| **venues** | | | |
| `LOCATED_IN` | Venue → Country | 15 | |
| `SEGMENT_OF` | Venue → Venue | 5 | segment MIC → operating MIC |
| `CLEARS_VIA` | Venue → ClearingHouse | 7 | carries `asset_class` |
| **post-trade** | | | |
| `SETTLES_AT` | ClearingHouse → Depository | 1 | NSCC → DTC |
| `MEMBER_OF` | Counterparty → ClearingHouse | 10 | 2 real (the market maker), 8 synthetic (fictional firms) |
| **rules** | | | |
| `APPLIES_TO` | Convention → Country | 1 | T+1 → United States |
| `SOURCED_FROM` | Convention → Document | 1 | carries the `quote` |
| **synthetic** *(every edge `synthetic: true`)* | | | |
| `REFERENCES` | OptionChain → ETF | 400 | the option chain's underlying |
| `MARKET_MAKER_FOR` | Counterparty → ETF | 40 | lead market maker on BATS |
| `TRANSACTS_WITH` | Counterparty → Counterparty | 17 | carries `trade_count`, `gross_notional_usd` |
| `GUARANTEES` | Counterparty → Counterparty | 5 | carries `amount` |
| `AFFECTS` | Scenario → Issuer | 30 | hypothetical downgrade |
| | Scenario → Infrastructure | 8 | hypothetical outage |
| `DEPENDS_ON` | Venue → Infrastructure | 8 | matching engines |
| | ClearingHouse → Infrastructure | 1 | |
| | Depository → Infrastructure | 1 | |
| `HELD_BY` | Account → Counterparty | 24 | |
| `FROM_ACCOUNT` | Transaction → Account | 98 | |
| `TO_ACCOUNT` | Transaction → Account | 98 | |
| `OF_INSTRUMENT` | Transaction → Equity | 49 | trades only |
| `EXECUTED_ON` | Transaction → Venue | 49 | trades only |
| `INVOLVES` | Alert → Account | 9 | carries `role`: origin, intermediary, sink |
| `EVIDENCE` | Alert → Transaction | 8 | carries `seq` |

**Total: 71,640 relationships.** Three types connect more than one pair of base labels: `LISTED_ON`,
`AFFECTS` and `DEPENDS_ON`. See §6, item 1.

### 1.3 Modelling rules

- **Direction carries meaning.** An ETF `HOLDS` an instrument; an issuer `ISSUES` it. Every relationship
  reads from its source to its target, as in the table above.
- **What a thing does in the market is a sub-label, not a new class.** An issuer, a counterparty and a
  clearing house are all `LegalEntity`, so one LEI can be several of them at once. Cboe, for example, is
  both a venue operator and an issuer that ETFs hold.
- **One issuer per instrument.** When funds report one security differently, the strongest match wins
  (§2.6).
- **Provenance is on every node and every edge.** `source` is the id of the `Dataset` it came from.
  Synthetic items also carry `synthetic: true`, and hand-typed facts carry `checked_on`.
- **Nothing synthetic touches the market maker.** The 42 market-maker entities have 0 synthetic relationships
  (§5.3).

### 1.4 What this ontology is not

It is a property-graph schema, not a formal ontology. There is no OWL or RDF version, no reasoner, and no
mapping to an outside vocabulary. If formal alignment is ever needed, **FIBO** (the EDM Council's
Financial Industry Business Ontology) is the obvious anchor. It models legal entities, securities and
markets, which is what `LegalEntity`, `Instrument` and `Venue` model here.

---

## 2. Taxonomies

A taxonomy is a tree: every member has one parent.

| # | Taxonomy | Built from | Levels |
|--:|---|---|--:|
| 1 | Entity types | labels | 2 |
| 2 | Instrument types | labels, set by SEC N-PORT's `ASSET_CAT` | 2 |
| 3 | market-maker corporate tree | `SUBSIDIARY_OF` (GLEIF) | 3 below the group |
| 4 | Venue segments | `SEGMENT_OF` (ISO 10383) | 2 |

§2.5 and §2.6 are flat code lists, not trees.

### 2.1 Entity types — legal entity → role

```
LegalEntity ─┬─ Issuer          issues instruments that ETFs hold
             ├─ Counterparty    trades with others
             ├─ ClearingHouse   clears trades
             └─ Depository      holds securities and settles
```

| Sub-label | Count | Members |
|---|--:|---|
| (none) | 42 | 40 market-maker entities, plus 2 venue operators (Cboe Europe, NSE India) |
| Issuer | 13,188 | corporate 13,035 · municipal 110 · sovereign 33 · agency 7 · fund 3 |
| Counterparty | 10 | Market Maker Capital, LLC and Market Maker Execution Services, LLC (real, `market_maker`); Fictional Broker A–H (`broker_dealer`) |
| ClearingHouse | 1 | National Securities Clearing Corporation (NSCC) |
| Depository | 1 | The Depository Trust Company (DTC) |

**13,242 legal entities in all.** Of the 13,188 issuers, 8,578 carry an LEI and 4,610 are name-only.
The market maker's own 42 entities all carry `market_maker_group: true`, whatever their sub-label.

### 2.2 Instrument types — instrument → asset class

```
Instrument ─┬─ Equity   EC common, EP preferred
            ├─ Bond     DBT debt, ABS-* asset-backed
            └─ ETF      the funds themselves
```

| Sub-label | N-PORT code | Meaning | Count |
|---|---|---|--:|
| Equity | EC | Common equity | 12,171 |
| Equity | EP | Preferred equity | 56 |
| Bond | DBT | Debt | 8,726 |
| Bond | ABS-MBS | Mortgage-backed | 8,262 |
| Bond | ABS-CBDO | Collateralised bond or debt obligation | 375 |
| ETF | — | Exchange-traded fund | 1,764 |
| (none) | STIV | Short-term investment vehicle | 2 |
| (none) | DE | Derivative, equity (two index futures) | 2 |

**31,358 instruments in all.** The N-PORT code is kept in `instrument_type`.

### 2.3 The market-maker corporate tree — group → subsidiaries

Built from GLEIF's direct-parent relationships (CC0). **42 entities and 35 parent links, 3 levels below
the group.** 35 entities sit in one tree under the market maker's group. 7 sit outside it because GLEIF records
no direct parent with an LEI; for each one, the graph stores GLEIF's reason in `parent_exception`.

```
MARKET MAKER GROUP, LLC (US)
├── MARKET MAKER ASIA CAPITAL LTD (MU)
├── MARKET MAKER AUSTRALIA PTY. LTD. (AU)
├── MARKET MAKER CAPITAL, LLC (US)
│   └── MMCC LIMITED (KY)
├── MARKET MAKER DERIVATIVES DEALER, LLC (US)
├── MARKET MAKER EUROPE LIMITED (GB)
│   ├── MMI INVESTMENTS PRIVATE LIMITED (IN)
│   │   └── MMI2 INVESTMENTS PRIVATE LIMITED (IN)
│   └── MARKET MAKER KOREA LLC (KR)
├── MARKET MAKER FINANCIAL LIMITED (GB)
├── MARKET MAKER INTERNATIONAL TRADING LTD (GB)
├── MARKET MAKER MENA LIMITED (AE)
├── MARKET MAKER NETHERLANDS B.V. (NL)
├── MARKET MAKER SINGAPORE PTE. LIMITED (SG)
│   └── Market Maker Energy Europe B.V. (NL)
├── MMCT HOLDINGS, LLC (US)
│   ├── MMCT CAYMAN (KY)
│   ├── MMCT Hong Kong Limited (HK)
│   └── MMCT, LLC (US)
├── MMGC HOLDING, LLC (US)
│   ├── MMCT INTERNATIONAL HOLDINGS LIMITED (GB)
│   └── MMGC LIMITED (KY)
├── MMPE LIMITED (KY)
├── MMQF LIMITED (KY)
├── MMQM LIMITED (KY)
│   └── MMQC Limited (HK)
├── Market Maker Asia Limited (HK)
│   ├── MARKET MAKER HONG KONG LIMITED (HK)
│   ├── Market Maker Asia Pacific Limited (HK)
│   ├── Market Maker Asia Trading Limited (HK)
│   └── MARKET MAKER TRADING (SHANGHAI) CO., LTD. (CN)
├── Market Maker Asset Management, LLC (US)
├── Market Maker Energy Marketing, LLC (US)
└── Leonard Street Holdings GP, LLC (US)
```

**Outside the tree.** GLEIF has no direct parent with an LEI for these:

| Entity | Country | GLEIF reason | Ultimate parent in GLEIF |
|---|---|---|---|
| Market Maker Brazil Trading, LLC | US | `NON_PUBLIC`: parent not disclosed | the market maker's group |
| Market Maker Canada Markets, ULC | CA | `NO_LEI`: parent has no LEI | the market maker's group |
| MMOIN (BVI), Ltd. | VG | `NO_LEI` | the market maker's group |
| MMCT ON-EXCHANGE LIMITED | GB | `NO_LEI` | the market maker's group |
| └ MMCT INTERNATIONAL CAYMAN LIMITED | KY | (parent: MMCT On-Exchange) | the market maker's group |
| MARKET MAKER OPTIONS, LLC | US | `NO_LEI` | none recorded |
| MARKET MAKER EXECUTION SERVICES, LLC | US | `NO_LEI` | none recorded |

The last two are not in GLEIF's list of the group's children at all. They are loaded by LEI because they
are SEC-registered broker-dealers under the group's name (§3.3).

| Level | Entities |
|---|--:|
| 0: the group | 1 |
| 1: direct subsidiaries | 19 |
| 2 | 14 |
| 3 | 1 |
| outside the tree | 7 |
| **Total** | **42** |

**How to count the group:** `MATCH (e:LegalEntity {market_maker_group: true}) RETURN count(e)` gives 42.
Walking `SUBSIDIARY_OF` from the group gives 35, so use a walk only when the parent chain itself matters.
The tree has a hierarchy index, `corporate_tree` (`schema/marketstructure_post_load.cypher`).

**Where they are domiciled: 14 countries.** United States 12 · Cayman Islands 7 · Hong Kong 6 ·
United Kingdom 5 · India 2 · Netherlands 2 · 1 each in United Arab Emirates, Australia, Canada, China,
Korea, Mauritius, Singapore and the British Virgin Islands. All 42 entities are `ACTIVE` in GLEIF.

### 2.4 Venue segments — operating venue → segment

Built from the ISO 10383 MIC list. **Only the venues the graph uses are loaded**, because the full list
may not be republished.

```
XNYS  New York Stock Exchange ── ARCX  NYSE Arca
XCBO  Cboe Global Markets     ─┬ BATS  Cboe BZX U.S. Equities Exchange
                               └ CBSX  Cboe Stock Exchange
XNAS  Nasdaq – All Markets    ─┬ NASD  Nsdq Dark
                               └ XNMS  Nasdaq Global Market
```

`kind` comes from the ISO market category (§4). ISO files NYSE, Cboe and NSE India under `NSPD` ("not
specified"). A typed list of SEC-registered exchanges, plus NSE, sets those to `exchange`.

**All 15 venues:**

| MIC | Name | Kind | Country | Segment of | Operated by | Clears via | ETFs listed |
|---|---|---|---|---|---|---|--:|
| ARCX | NYSE Arca | exchange | US | XNYS | Intercontinental Exchange, Inc. | NSCC | 792 |
| CBSX | Cboe Stock Exchange | exchange | US | XCBO | CBOE Global Markets, Inc. | NSCC | 367 |
| XNAS | Nasdaq – All Markets | exchange | US | — | Nasdaq, Inc. | NSCC | 310 |
| BATS | Cboe BZX U.S. Equities Exchange | exchange | US | XCBO | CBOE Global Markets, Inc. | NSCC | 114 |
| XNYS | New York Stock Exchange, Inc. | exchange | US | — | Intercontinental Exchange, Inc. | NSCC | 83 |
| XNMS | Nasdaq Global Market | exchange | US | XNAS | Nasdaq, Inc. | NSCC | 45 |
| XCBO | Cboe Global Markets Inc. | exchange | US | — | CBOE Global Markets, Inc. | NSCC | 42 |
| NASD | Nsdq Dark | exchange | US | XNAS | Nasdaq, Inc. | — | 7 |
| BCXE | Cboe Europe Equities | mtf | GB | — | Cboe Europe Limited | — | 1 |
| XNSE | National Stock Exchange of India | exchange | IN | — | National Stock Exchange of India | — | 1 |
| MMKR | Market Maker Capital, LLC | single_dealer_platform | US | — | Market Maker Capital, LLC | — | 0 |
| MMES | Market Maker Execution Services LLC | single_dealer_platform | US | — | Market Maker Group, LLC | — | 0 |
| MMAT | Market Maker ATS | single_dealer_platform | US | — | Market Maker Group, LLC | — | 0 |
| MMFI | Market Maker Financial Ltd | systematic_internaliser | GB | — | Market Maker Financial Limited | — | 0 |
| MMNL | Market Maker Netherlands B.V. | systematic_internaliser | NL | — | Market Maker Netherlands B.V. | — | 0 |

Kinds: exchange 9 · single_dealer_platform 3 · systematic_internaliser 2 · mtf 1. 5 of the 15 venues are
the market maker's own.

### 2.5 Code lists (flat)

| Property | Values in the graph |
|---|---|
| `Issuer.issuer_kind` | corporate 13,035 · municipal 110 · sovereign 33 · agency 7 · fund 3 |
| `Instrument.asset_class` | fixed_income 17,363 · equity 13,991 · other 4 |
| `Venue.kind` | exchange 9 · single_dealer_platform 3 · systematic_internaliser 2 · mtf 1 |
| `LegalEntity.parent_exception` | NO_LEI 5 · NON_PUBLIC 1 |
| `Counterparty.counterparty_kind` | market_maker 2 · broker_dealer 8 (synthetic) |
| `Scenario.kind` | hypothetical_downgrade 30 · hypothetical_venue_halt 5 · hypothetical_settlement_delay 1 · hypothetical_site_outage 1 · hypothetical_feed_outage 1 |
| `Infrastructure.kind` | matching_engine 8 · clearing_system · settlement_system · market_data_feed · data_centre |
| `Transaction.kind` | transfer 49 · trade 49 |
| `Alert.pattern` | circular_flow · layering |

### 2.6 How each holding's issuer was found — `ISSUES.match`

Every held instrument except two index futures has exactly one issuer. The steps are tried in this order,
and the first that matches wins:

| `match` | How the issuer was found | Instruments | Source |
|---|---|--:|---|
| `nport_lei` | the LEI that N-PORT reports | 16,214 | SEC N-PORT |
| `gleif_isin` | the holding's ISIN in GLEIF's ISIN-to-LEI file | 443 | GLEIF (CC0) |
| `nport_name` | the same issuer name carries one LEI elsewhere in the filings | 0 | SEC N-PORT |
| `agency_pool` | a Fannie Mae, Freddie Mac or Ginnie Mae pool, mapped to the agency's GLEIF LEI | 7,715 | typed from GLEIF |
| `name_only` | no LEI anywhere; the issuer is keyed by N-PORT's name and has no `lei` | 5,220 | SEC N-PORT |
| — | no issuer: the FTSE 100 and EURO STOXX 50 index futures | 2 | — |
| **Total** | | **29,594** | |

The agencies, as recorded in GLEIF: Federal National Mortgage Association `B1V7KEBTPIMZEU4LTD58` ·
Federal Home Loan Mortgage Corporation `S6XOOCT0IEG5ABCC6L87` · Government National Mortgage
Association `549300M8ZYFG0OCMTT87`.

---

## 3. Market standards catalogue

**Only standards the graph actually uses are listed here**, with what it takes from each. §3.1 covers
the reference-data standards that give things their identity. §3.2 covers the regulatory filings the
data is read from. §3.3 covers the rules, registrations and post-trade structure, which were typed by
hand and cited.

### 3.1 Reference-data standards

| Standard | What it defines | Published by | How the graph uses it |
|---|---|---|---|
| **ISO 17442** — LEI | a 20-character id for a legal entity | ISO; data from GLEIF (CC0) | `LegalEntity.lei` and the `le:<LEI>` id; the corporate tree; the ISIN-to-LEI match |
| **ISO 6166** — ISIN | a 12-character id for a security | ISO; allocated by national numbering agencies | used to match instruments while loading; stored only for non-US, non-Canadian instruments (§4.6) |
| **ISO 10383** — MIC | a 4-character code for a trading venue, with operating and segment levels | ISO; list kept by SWIFT | `Venue.mic`, `operating_mic`, `market_category`; the venue tree (§2.4). Subset only |
| **ISO 3166-1** | 2-letter country codes | ISO | `Country.iso2`; `country_code` on entities, venues and instruments |
| **ISO 4217** | 3-letter currency codes | ISO | `Instrument.currency` (40 codes; USD 20,946), `Transaction.currency` |
| **ISO 20275** — ELF | codes for legal forms, such as US LLC | ISO; list kept by GLEIF | `LegalEntity.legal_form` on the 42 market-maker entities (15 codes) |

### 3.2 Regulatory filings the data is read from

| Filing | Filed by | Period | What the graph takes |
|---|---|---|---|
| **SEC Form N-CEN** (annual fund census) | registered funds | 2026 Q1, 2026 Q2 | the 1,764 ETFs a market-maker entity is authorised participant for, their SEC series id and LEI, and exchange listings with tickers |
| **SEC Form N-PORT** (monthly portfolio holdings) | registered funds | 2026 Q2 | what the 10 largest of those ETFs hold, and who issued each holding |

N-PORT publishes only the third month of each fund's fiscal quarter, 60 days after that quarter ends, so
holdings are 3–6 months old. Say so on screen.

**The 10 ETFs whose holdings are loaded:**

| Ticker | Fund | Net assets (USD bn) | As of | Holdings |
|---|---|--:|---|--:|
| VTI | Vanguard Total Stock Market Index Fund | 1,991.7 | 2026-03-31 | 3,479 |
| VOO | Vanguard 500 Index Fund | 1,421.3 | 2026-03-31 | 503 |
| IVV | iShares Core S&P 500 ETF | 720.5 | 2026-03-31 | 505 |
| VXUS | Vanguard Total International Stock Index Fund | 629.1 | 2026-04-30 | 8,728 |
| BND | Vanguard Total Bond Market Index Fund | 386.8 | 2026-03-31 | 17,360 |
| VUG | Vanguard Growth Index Fund | 317.9 | 2026-03-31 | 152 |
| VEA | Vanguard Developed Markets Index Fund | 282.1 | 2026-03-31 | 3,882 |
| VTV | Vanguard Value Index Fund | 225.7 | 2026-03-31 | 311 |
| VO | Vanguard Mid-Cap Index Fund | 198.3 | 2026-03-31 | 289 |
| VB | Vanguard Small-Cap Index Fund | 164.6 | 2026-03-31 | 1,311 |

**36,520 holdings in total.** Market Maker Capital is authorised participant for 1,763 of the 1,764 ETFs
(1,767 links across reporting periods), and Market Maker Execution Services for 1.

### 3.3 Rules, registrations and post-trade structure

Typed by hand from official pages, each cited, each carrying `checked_on: 2026-09-23` (12 nodes, 7,733
relationships, including the agency-pool `ISSUES` edges).

#### Regulator registrations — 6

| Entity | Regulator | Licence | Register id | Since |
|---|---|---|---|---|
| Market Maker Capital, LLC | US SEC | broker-dealer | 8-52275 | — |
| Market Maker Options, LLC | US SEC | broker-dealer | 8-66813 | — |
| Market Maker Execution Services, LLC | US SEC | broker-dealer | 8-69254 | — |
| Market Maker Financial Limited | FCA (UK) | investment firm | 486546 | 2009-05-01 |
| Market Maker Netherlands B.V. | AFM (NL) | dealing on own account | — | 2019-03-25 |
| Market Maker Hong Kong Limited | SFC (HK) | Type 1 and 2 | BAL548 | 2013-07-26 |

#### Clearing and settlement

- 7 US venues **clear via NSCC** (equities): ARCX, BATS, CBSX, XCBO, XNAS, XNMS, XNYS.
- **NSCC settles at DTC** (equities).
- **Market Maker Capital and Market Maker Execution Services are members of NSCC**, cited from DTCC's
  directory. The member directories themselves are not bulk-loaded, because their terms forbid it.

#### Settlement convention — 1

**US: T+1**, effective **2024-05-28**, applies to the United States. Source: SEC Release 34-96930
(*"compliance date of May 28, 2024"*).

**Not in the graph** (checked, then left out; reasons in `data/SOURCES.md`, Part 3): full DTCC, Eurex
and LCH member lists; OCC option listings; NRSRO rating actions; Cboe's lead-market-maker list; FINRA
TRACE; ETF issuers' own holdings files; the market maker's own 13F.

---

## 4. Coding systems

**Two different things are called coding systems, and this section covers both.**

**The published codes the graph carries.** These are identifiers that somebody else maintains, so they
mean the same thing in any graph that uses them. This part is comparable outside this repo; a tag we
invent is not.

| Code system | Maintained by | Where it lives | Example | In the graph |
|---|---|---|---|--:|
| LEI (ISO 17442) | GLEIF | `LegalEntity.lei`, id `le:<LEI>` | `5493002N1IVX6KHGYO08`, the market maker's group | 8,622 real (+ 8 fictional `SYN0…`) |
| ISIN (ISO 6166) | national numbering agencies | `Instrument.isin`, id `inst:isin:<ISIN>` | `IE00B4BNMY34` | 8,556 (non-US/CA only) |
| MIC (ISO 10383) | SWIFT, for ISO | `Venue.mic`, `operating_mic` | `ARCX` → `XNYS` | 15 |
| MIC market category | SWIFT, for ISO | `Venue.market_category` | `RMKT` 4 · `NSPD` 8 · `SINT` 2 · `MLTF` 1 | 15 |
| Country (ISO 3166-1 alpha-2) | ISO | `Country.iso2`, `country_code` | `KY` | 14 countries; 63 codes on instruments |
| Currency (ISO 4217) | ISO | `Instrument.currency` | `USD`, `JPY` | 40 |
| Entity legal form (ISO 20275) | GLEIF, for ISO | `LegalEntity.legal_form` | `HZEH` (US LLC) | 15 codes on 42 entities |
| GLEIF parent exception | GLEIF | `LegalEntity.parent_exception` | `NO_LEI`, `NON_PUBLIC` | 6 |
| SEC series id | SEC | `ETF.series_id`, id `inst:etf:<series>` | `S000081715` | 1,764 |
| N-PORT asset category | SEC | `Instrument.instrument_type` | `EC`, `DBT`, `ABS-MBS` | 7 codes (§2.2) |
| N-PORT issuer type | SEC | mapped into `Issuer.issuer_kind` | `CORP` → corporate, `UST` → sovereign | §2.5 |
| SEC broker-dealer file number | SEC | `REGULATED_BY.register_id` | `8-52275` | 3 |
| FCA firm reference number | FCA | `REGULATED_BY.register_id` | `486546` | 1 |
| SFC CE number | SFC | `REGULATED_BY.register_id` | `BAL548` | 1 |
| Ticker | the listing exchange | `LISTED_ON.ticker` | `VTI` | 2,777 edges |

**CUSIP is deliberately absent.** CUSIP Global Services licenses CUSIPs, and every US and Canadian ISIN
contains one (`US` + 9-character CUSIP + check digit). So those 21,038 instruments carry no `isin`
(§4.6).

The rule the repo follows: **carry the published code wherever one exists and may be reused; where the
code is licensed, use it only while loading and do not store it; invent a tag only where no code system
exists.** The invented tags are the lower-case code lists in §2.5, the `ISSUES.match` steps in §2.6 and
the synthetic ids.

**The conventions this repo's own code follows** are the rest of this section. They are written down
so that reviews can cite them. The relevant test is named wherever one exists; where none is named,
nothing checks the rule automatically.

### 4.1 Nodes and edges are built in two places

- **Real data is built in `etl/public.py` (`build_public`) and synthetic data in `etl/synthetic.py`
  (`build_synthetic`).** Nothing else creates nodes or edges. Both return the same shape:
  `labels → id → properties`, and `rel → [(from_label, from_id, to_label, to_id, properties)]`.
- **Every node and every edge carries `source`**, the id of its `Dataset`.
- **Synthetic items are stamped when they are built.** `build_synthetic` creates everything through two
  local helpers, `node()` and `edge()`, which add `synthetic: true`, so no synthetic code path can leave
  it off. *Test:* `test_synthetic_roundtrip`.
- Synthetic data goes through CSV files first (`data/synthetic_csv/`). Where a real source exists but
  cannot be licensed, the CSV keeps that source's own column layout (OCC's `OS, US, SN, EXCH`), so a
  licensed copy can replace it later.

### 4.2 Ids

- Ids are **deterministic and stable**, and use the label's prefix from §1.1. Never mint a new prefix
  for an existing label.
- Real ids come from a published code: `le:<LEI>`, `mic:<MIC>`, `country:<ISO2>`,
  `inst:etf:<series id>`, `inst:isin:<ISIN>`. An issuer with no LEI is `le:name:<slug>`.
- A US or Canadian instrument is `inst:h:` + the first 16 hex characters of the SHA-256 of its ISIN.
  The hash is repeatable, so a reload gives the same id, but it does not reveal the CUSIP.
- Fictional firms get LEI-shaped ids starting `SYN0`, so they can be told apart at a glance (see §6,
  item 4).
- Uniqueness constraints are declared for all 14 base labels in `schema/marketstructure_kg.cypher`. The
  loader's per-type count check (§4.7) is what catches a node or edge that went missing.

### 4.3 `checked_on` means read off the official page

- Every node and edge from a `ds:typed-*` dataset carries `checked_on`, the date its fact was last read
  off the cited page. It is set from `CHECKED_ON` in `etl/public.py` (now `2026-09-23`).
- Change `CHECKED_ON` only after re-reading every typed fact. It is one date for all of them, so it must
  not move when only some were checked.
- The licence notes in `data/SOURCES.md` were re-checked separately, on 2026-09-25. That date covers the
  licences, not the typed facts.

### 4.4 Real and synthetic stay apart

The full rules are in `data/SOURCES.md` (Part 2). The ones the code enforces:

- **Never the market maker.** No synthetic relationship touches a market-maker entity. Checked by query at
  build time (0), not by a test.
- **Never a real firm as a party.** Synthetic facts about firms (market making, bilateral trading,
  guarantees, clearing membership, accounts, alerts) use `Fictional Broker A` to `H` only. An earlier
  set of plausible names turned out to belong to real firms. *Test:*
  `test_synthetic_parties_are_obviously_fictional`.
- **Never a fake event about a real party.** Anything touching a real issuer or venue is a `Scenario`
  with `hypothetical: true`, a `kind` starting `hypothetical_`, and a name starting "What if". It has no
  agency, no rating history and no date. *Test:* `test_scenarios_are_hypothetical`.
- **Synthetic option chains never use a real root.** They use `SYNOPT0001…`. *Test:* same.

### 4.5 Randomness is seeded

- The synthetic data is the same every time for a given seed. The default is `20260923`
  (`generate_csvs`).
- All generators share **one** stream, `random.Random(seed)`. One extra draw early on shifts every value
  after it, so adding a generator anywhere but at the end changes all the later synthetic data. Add new
  generators at the end, or give them their own stream.
- `--keep-csv` reuses the CSVs already in `data/synthetic_csv/` instead of regenerating them.

### 4.6 Licensed codes are used, not stored

- `CUSIP_ISIN_PREFIXES = ("US", "CA")` in `etl/public.py`. `instrument_id()` returns no ISIN for these
  prefixes. *Test:* `test_cusip_based_isins_are_not_stored`.
- From the ISO MIC list, only the venues the graph uses are loaded (15 of about 2,800).
- Member directories (DTCC, Eurex, LCH) are cited for individual facts, never bulk-loaded.

### 4.7 Loading

- `python -m etl.loader` **refuses a tenant that already holds data.** Load into a new tenant or an
  empty one.
- Run `schema/marketstructure_kg.cypher` before loading and `schema/marketstructure_post_load.cypher` after it.
  The loader does both. After any reload, rebuild the hierarchy index: an index built earlier goes stale
  and is ignored.
- **Start the engine with `--data-path`, not `--ephemeral`.** Without persistence the indexer does not
  run, and edges created by id lookup are silently dropped (engine v1.7.1).
- Nodes are created with `CREATE (:L {…}), (:L {…}), …` in batches of 200. Engine v1.7.1 rejects the
  `UNWIND` form as read-only.
- **The loader checks every node label and relationship type** against what was built, and exits with
  an error on any difference.

### 4.8 Queries

- **Count the market maker's group by its flag** (`market_maker_group: true`, 42), not by walking the tree
  (35).
- **Do not trust `count(DISTINCT n)` on nodes** on engine v1.7.1: it over-counts. Where a pattern cannot
  repeat a node, use `count(n)`; otherwise check the `DISTINCT` result against a second query.
- Tickers are on `LISTED_ON` edges, not on `Instrument` nodes (§6, item 2).
- Name-only issuers have no `lei`. A query that joins on `lei` silently drops 4,610 issuers.

### 4.9 Documentation is checked against the build — partly

- *Test:* `test_schema_documents_every_relationship` checks that all 28 relationship types the ETL
  creates are listed in `schema/marketstructure_kg.cypher`.
- **Nothing checks the figures** in this file, `schema.md`, `SOURCES.md` or the README. After any
  rebuild, re-query them.

### 4.10 Snapshots

- The loader exports `../data/marketstructure/marketstructure.sgsnap`, **outside the repo**. Snapshots and raw
  downloads are never committed (`data/` is git-ignored).
- A snapshot is state, not a build. Re-export it whenever the ETL, the seed or `data/raw/` changes.
- The current snapshot re-imports to 45,227 nodes and 71,640 relationships.

### 4.11 Style

- The ETL uses the standard library only (`pyproject.toml`: no runtime dependencies).
- Comments explain **why**. The licence precautions (CUSIP, the MIC subset, each synthetic stand-in)
  each carry a comment naming the licence behind them.

---

## 5. Provenance: what is real, and what is not

| Provenance | Nodes | Relationships |
|---|--:|--:|
| **Real**: public, licensed sources and cited official facts | **44,638** (98.7%) | **69,773** (97.4%) |
| **Synthetic**: `synthetic: true` | **589** (1.3%) | **1,867** (2.6%) |

This is the opposite ratio to a typical demo graph: almost everything here is real, published data. The
synthetic layer exists only where no source can be licensed.

### 5.1 Where each node came from

| Dataset | Licence | Nodes | Relationships |
|---|---|--:|--:|
| SEC Form N-PORT 2026 Q2 | public, may be redistributed | 42,643 | 57,954 |
| SEC Form N-CEN 2026 Q2 | same | 1,764 | 2,275 |
| SEC Form N-CEN 2026 Q1 | same | — | 1,256 |
| GLEIF ISIN-to-LEI mapping | CC0 | 136 | 443 |
| GLEIF market maker group tree | CC0 | 42 | 77 |
| ISO 10383 MIC list (subset) | free use; no full republication | 31 | 35 |
| Typed: agency pool issuers | cited from GLEIF records | 3 | 7,715 |
| Typed: regulators | cited from public registers | 4 | 6 |
| Typed: rules | official publications, cited | 3 | 2 |
| Typed: clearing | cited; directories not bulk-loaded | 2 | 10 |
| *Synthetic: option chains* | not real data | 400 | 1,414 |
| *Synthetic: surveillance* | not real data | 124 | 335 |
| *Synthetic: hypothetical scenarios* | not real data | 38 | 38 |
| *Synthetic: infrastructure* | not real data | 12 | 10 |
| *Synthetic: clearing members* | not real data | 8 | 8 |
| *Synthetic: lead market makers* | not real data | — | 40 |
| *Synthetic: counterparty trading and guarantees* | not real data | — | 22 |
| Dataset nodes themselves (10 real, 7 synthetic) | — | 17 | — |

### 5.2 The synthetic layers, in full

| Layer | What is in it |
|---|---|
| Option chains | 400 chains with fictional roots (`SYNOPT0001` …) on real ETFs, listed on 8 US venues (XNAS 144 · XNYS 134 · BATS 128 · XCBO 128 · ARCX 124 · NASD 124 · CBSX 116 · XNMS 116) |
| Hypothetical scenarios | 38: 30 downgrades of the most-held issuers (1–3 notches), 5 venue halts, 1 settlement delay, 1 site outage, 1 feed outage |
| Clearing members | Fictional Broker A–H at NSCC: 4 full, 4 correspondent, participant numbers 9000–9007 |
| Lead market makers | 40 ETFs on BATS: Fictional Broker D 13 · C 12 · A 11 · B 4 |
| Bilateral trading | 17 pairs, 48,121 trades, USD 9.18 bn gross notional |
| Guarantees | 5, USD 421 m in total |
| Infrastructure | 12: 8 matching engines, NSCC netting, DTC settlement, a consolidated feed, a New Jersey data centre |
| Surveillance | 24 accounts (3 per fictional firm), 98 transactions (49 transfers, 49 trades), 2 alerts |
| Alerts | **circular_flow** (score 0.91): acct 01 → 02 → 03 → 04 → 01, at Fictional Brokers A–D · **layering** (0.78): acct 07 → 08 → 09 → 10 → 11 |

### 5.3 No market-maker entity carries an invented fact

The 42 market-maker entities have **0 synthetic relationships**. Everything attached to them is real and
sourced: 42 domiciles, 35 parent links, 1,768 authorised-participant links, 5 venues they operate, 6
regulator registrations and 2 NSCC memberships.

**Real issuers and venues appear only in hypothetical scenarios.** The 30 downgrade scenarios name real
issuers (NVIDIA, Apple and others) as "What if … were downgraded 2 notches": a question, with no agency,
no rating history and no date. The 8 outage scenarios name systems at real venues the same way ("What if
the ARCX matching engine went down"). Nothing synthetic states that anything happened to a real party.

### 5.4 Corrected in this version

| Was | Now | How |
|---|---|---|
| 13,380 held instruments had no issuer | **2** (both index futures, which have none) | GLEIF ISIN-to-LEI file, agency pool mapping, name-only issuers |
| 16 instruments had two issuers | **0** | one issuer per instrument, strongest match wins |
| Market Maker Options and Execution Services missing | **loaded** (42 entities) | fetched from GLEIF by LEI |
| 4 of 6 regulator facts, 1 of 2 NSCC memberships | **6 of 6, 2 of 2** | follows from the above |
| 5 entities outside the tree, reason unknown | **7 outside, each with GLEIF's reason** | `parent_exception`; `market_maker_group: true` counts all 42 |
| NYSE, Cboe, NSE India had kind `other` | **`exchange`** | typed list of exchange MICs |
| Country names were codes | **ISO 3166 names** | typed table |
| No verification state on typed facts | **`checked_on: 2026-09-23`** | on every `ds:typed-*` node and edge |
| 21,038 US/Canadian ISINs stored, each containing a licensed CUSIP | **0 stored** | used only while loading; id `inst:h:<hash>`, no `isin` |
| Synthetic firm names that belong to real firms ("Northgate Securities", "Harbor Point Trading") | **Fictional Broker A–H** | renamed; a synthetic alert must never name a real firm |
| 123 synthetic rating actions stating that real issuers were downgraded | **30 hypothetical downgrade scenarios** | "what if", no agency, no history, no date |
| 8 dated synthetic outages at real venues | **8 hypothetical outage scenarios** | no dates |
| Synthetic option chains using real ETF tickers as their root | **fictional roots `SYNOPT…`** | name says "Synthetic option chain" |

---

## 6. Open questions for review

These came up while writing this document. None has been changed, because each needs a decision rather
than a patch.

1. **Three relationship types connect more than one pair of node types.** `LISTED_ON` (ETF or
   OptionChain → Venue), `AFFECTS` (Scenario → Issuer or Infrastructure) and `DEPENDS_ON` (Venue,
   ClearingHouse or Depository → Infrastructure). A query that follows one of them cannot know what kind
   of node it will reach without a label filter. Should each pair get its own name, such as
   `OPTION_LISTED_ON`?
2. **`Instrument.ticker` is empty on all 31,358 instruments.** The schema lists it, and
   `CREATE INDEX ON :Instrument(ticker)` indexes it, but tickers only reach the graph on `LISTED_ON`
   edges (2,777). N-PORT's `IDENTIFIERS.tsv` does have an `IDENTIFIER_TICKER` column, and about 10% of
   its rows fill it in, so this looks like an ETL bug rather than missing data. Fix the read, or drop
   the property and the index?
3. **`ISSUES.match = nport_name` never fires** (0 instruments), yet it sits in the match ranking, in the
   schema and in `test_one_issuer_per_instrument_prefers_strongest_match`. Is it dead, or is it being
   masked by `name_only`?
4. **The fictional LEIs are valid in shape.** `SYN0…` passes the loader's own LEI format check
   (`lei_ok`), so `lei IS NOT NULL` counts 8,630 entities, not the 8,622 real ones. A `synthetic` filter
   is needed wherever LEIs are counted or exported.
5. **4,610 issuers are name-only.** They cannot be joined to anything else, and one company reported
   under two spellings stays two nodes.
6. **Holdings are loaded for 10 ETFs only** (`--etfs`). This is a size choice, not a gap in the data:
   the other 1,754 ETFs have listings and authorised-participant links.
7. **The licence notes are not legal clearance**, and neither is the CUSIP precaution. Have a lawyer
   review them before any data file is sent.
8. **Engine v1.7.1 defects met while building this:** `count(DISTINCT n)` over-counts nodes; Minimum
   Spanning Tree returns 0 edges; Insight's Triangle Count card reads the wrong field (fixed in
   samyama-insight, not yet deployed).

---

## Appendix — the numbers to quote

| | |
|---|--:|
| Ontologies | 1 |
| Node labels | 21 (14 base + 7 sub-labels) |
| Relationship types | 28 |
| Taxonomies | 4 |
| Nodes | 45,227 |
| Relationships | 71,640 |
| Real nodes | 44,638 (98.7%) |
| Synthetic nodes | 589 (1.3%) |
| Real relationships | 69,773 (97.4%) |
| Synthetic relationships | 1,867 (2.6%) |
| market-maker entities | 42 (35 in the tree, depth 3) |
| Countries they are domiciled in | 14 |
| Legal entities in all | 13,242 |
| Issuers | 13,188 (8,578 with an LEI) |
| ETFs the market maker is AP for | 1,764 |
| ETFs with holdings | 10 |
| Holdings | 36,520 |
| Instruments | 31,358 |
| Held instruments with an issuer | 29,592 of 29,594 |
| Venues | 15 (9 exchanges, 5 run by the market maker) |
| Venue segments | 5 |
| Regulators / registrations | 4 / 6 |
| Clearing houses / depositories | 1 / 1 |
| Datasets | 17 (10 real, 7 synthetic) |
| Published code systems carried | 15 (§4) |
| Fictional firms | 8 (Fictional Broker A–H) |
| Hypothetical scenarios | 38 |
| US/Canadian ISINs (CUSIP-based) stored | 0 |
| Synthetic facts on market-maker entities | 0 |
