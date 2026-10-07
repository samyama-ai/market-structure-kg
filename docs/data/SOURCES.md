# Where the data comes from

This demo uses **two kinds of data**:

1. **Real public data**: free to download, and its owner allows reuse.
2. **Synthetic (made-up) data**: used only where no free, reusable source exists.

Every item in the graph says which kind it is. Synthetic items carry `synthetic: true`.

**Totals:** 45,227 items (nodes) and 71,640 links (relationships).
**Real:** 44,638 items (98.7%). **Synthetic:** 589 items (1.3%).

> The licences below were re-checked on the owners' websites on **25 September 2026**. This page explains
> what we found. It is **not legal advice**. Ask a lawyer before sending any data file to anyone.

---

## Part 1 — Real public data we use

| # | Dataset | Who publishes it | What we take from it | Licence, in plain words | OK for the demo? |
|--:|---|---|---|---|:-:|
| 1 | **Form N-PORT** (fund holdings) | US SEC | What the 10 largest ETFs hold, and who issued each holding | Public information. Anyone may copy and share it without asking. The SEC asks to be credited as the source. | ✅ Yes |
| 2 | **Form N-CEN** (fund census) | US SEC | 1,764 ETFs that the market maker helps create, where they trade, and the market maker's role in each | Same as N-PORT | ✅ Yes |
| 3 | **LEI records** (legal entities) | GLEIF | The market maker's 42 companies and how they own each other | CC0: free for any use, no credit needed. Only rule: do not suggest GLEIF endorses the demo. | ✅ Yes |
| 4 | **ISIN-to-LEI file** (which company issued which security) | GLEIF, with ANNA | Finds the issuer for 443 holdings that the SEC file leaves blank | Free and open. The file's own page names no specific licence; it falls under GLEIF's open-data terms. | ✅ Yes |
| 5 | **MIC list** (ISO 10383, trading venue codes) | ISO / SWIFT | 15 venues (NYSE, Nasdaq, Cboe, the market maker's own platforms) and who runs them | Free to use. **But** you may not republish the whole list, or most of it. | ✅ Yes, **15 venues only** out of about 2,800 |

### Facts we typed in by hand, each with its source

These are a few official facts, copied from official pages and cited. They are not bulk downloads.

| Fact | Source |
|---|---|
| 6 licences held by market-maker companies (e.g. SEC broker-dealer 8-52275, FCA 486546) | SEC, FCA (UK), AFM (NL), SFC (HK) public registers |
| NSCC clears US stock trades and settles them at DTC; 2 market-maker companies are NSCC members | DTCC's own pages |
| The US moved to T+1 settlement on 28 May 2024 | SEC Release 34-96930 |
| Fannie Mae, Freddie Mac and Ginnie Mae are the issuers behind 7,715 mortgage pools | Each agency's GLEIF record |

Each hand-typed fact carries `checked_on`: the date it was last checked.

### One thing we deliberately do NOT keep: CUSIP numbers

- **What a CUSIP is:** the standard ID for US and Canadian securities.
- **Who owns it:** a private company, CUSIP Global Services, licenses CUSIPs and does not allow sharing them.
- **Where it hides:** a US or Canadian ISIN contains the CUSIP inside it (`US` + CUSIP + one check digit).
- **What we do:** we use those ISINs only while loading, to find the issuer, and then drop them.
  - 21,038 US and Canadian securities have no ISIN in the graph. They get a scrambled ID instead (`inst:h:…`).
  - ISINs from other countries (8,556) are kept.

---

## Part 2 — Synthetic (made-up) data we use

We make data up **only** where no free, reusable source exists. Three rules keep it honest:

1. **Never the market maker.** No synthetic fact is about the market maker or its companies.
2. **Never a real company as a suspect.** Made-up firms are clearly fake: **"Fictional Broker A"** to **"Fictional Broker H"**.
3. **Never a fake event about a real company.** Anything that would touch a real company or exchange (a downgrade, a system failure) is written as a **question**, "What if …?", with no date.

| # | What is made up | Real source it replaces | Why we can't use the real one | How it's kept safe | Items |
|--:|---|---|---|---|--:|
| 1 | **Option chains** | OCC options listing | OCC needs written permission to share it | Codes are fake (`SYNOPT0001`…); the name says "Synthetic option chain" | 400 |
| 2 | **"What if" scenarios** (30 downgrades, 8 system failures) | Credit ratings (Moody's, S&P, Fitch), and outage history | Moody's forbids reuse; outage history is private | Written as questions, e.g. "What if NVIDIA were downgraded 2 notches?" No agency, no date | 38 |
| 3 | **Clearing members** | DTCC / NSCC member list | DTCC forbids building a database from it | Only Fictional Broker A–H | 8 firms |
| 4 | **Lead market makers** | Cboe's market-maker list | Cboe allows personal, non-commercial use only | Only fictional brokers | 40 links |
| 5 | **Trading and guarantees between firms** | none; this is private | Firms never publish this | Only fictional brokers | 22 links |
| 6 | **Market systems** (matching engines, clearing systems) | none; this is private | Exchanges don't publish their internals | Shows only which system each venue depends on | 12 |
| 7 | **Surveillance**: accounts, money transfers, 2 alerts | none; this is private | Surveillance data is always confidential | Accounts belong only to fictional brokers | 124 |

The 7 synthetic source records (`Dataset` nodes) each say "synthetic — generated, not real data".

---

## Part 3 — Data we looked at and do NOT use

| Dataset | Why not |
|---|---|
| ETF issuers' own daily holdings (iShares, SPDR, Vanguard, Invesco) | Their terms forbid reuse. The SEC's N-PORT covers holdings instead. |
| Nasdaq symbol directory | Internal, non-commercial use only. The SEC's N-CEN covers listings instead. |
| FINRA TRACE (bond trades), FINRA BrokerCheck | Non-commercial use only, or no marketing use |
| Kaggle trading-competition data | Competition use only |
| The market maker's own 13F filing | Public, but left out on purpose: we don't show a firm its own positions |
| Full DTCC, Eurex and LCH member lists | Their terms forbid building a database from them |

---

## Part 4 — Rules we follow

1. Downloaded files go in `data/` (git-ignored). **Raw data is never committed.**
2. `.sgsnap` exports are kept outside every repo, in the workspace's `data/marketstructure/`.
3. From the ISO MIC list, only the venues the graph uses are kept.
4. The SEC is credited as a source. SEC requests carry a contact email and stay under 10 per second.
5. Anything made up is marked `synthetic: true`, and should be called synthetic when shown on screen.
6. Before sending **any data file** outside Samyama, ask a lawyer. A live demo is lower-risk than sending files.
7. The graph names no company. The market maker's group and venues are loaded as "Market Maker …" with
   neutral MIC codes (`MMKR`, `MMES`, `MMAT`, `MMFI`, `MMNL`); keep that in every question, caption and subtitle.

More detail: [`../schema.md`](../schema.md) (the graph's structure) · [`../REFERENCE.md`](../REFERENCE.md) (everything, listed in full).
