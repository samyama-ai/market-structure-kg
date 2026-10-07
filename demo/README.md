# Demo

![Terminal walkthrough of the Market Structure KG answering seven risk questions: downgrade exposure, double exposure, exchange owners held in the funds, a venue halt, the settlement route, the refinancing wall, and a synthetic surveillance alert](marketstructure.gif)

## Terminal walkthrough (the GIF)

A narrated run of seven questions a market-structure risk analyst would ask, each answered by one or two
multi-hop Cypher queries on a loaded tenant, in [`demo.py`](demo.py):

| # | Question | Answer on the demo tenant |
|--:|---|---|
| 1 | If JPMorgan were downgraded tonight, which funds we create units for hold it, and how much? | 5 funds, USD 62.2 bn |
| 2 | Where is one company both an equity and a credit position? | JPMorgan 69 bond lines, UnitedHealth 59, Bank of America 52 |
| 3 | Which exchange operators are held inside the funds? | ICE (ARCX, XNYS) 14.6 bn, Nasdaq 12.7 bn, Cboe 8.9 bn |
| 4 | If one exchange halts, how many funds lose their only listing? | NYSE Arca 792, Cboe 367, Nasdaq 309 |
| 5 | How does a trade on NYSE Arca reach final settlement? | Arca → NSCC → DTC, the one route all 7 US exchanges share |
| 6 | Which bonds in the funds mature within twelve months? | US Treasury 31 bonds, 20.9 bn; Freddie Mac 75; KfW 3 |
| 7 | Which accounts show circular flows or layering? | 2 alerts, fictional brokers only (synthetic) |

The twelve-month window in question 6 starts on the day the demo runs.

```bash
python -m demo.demo                 # engine and tenant from SAMYAMA_URL / SAMYAMA_GRAPH
```

Re-record the GIF after the data changes (needs `asciinema` and `agg`; `FORCE_COLOR=1` keeps the
colours when recording):

```bash
FORCE_COLOR=1 asciinema rec --overwrite --cols 100 --rows 40 --idle-time-limit 2.0 \
  -c "python -m demo.demo" demo/marketstructure.cast
agg --cols 100 --rows 40 demo/marketstructure.cast demo/marketstructure.gif
```

`DEMO_PAUSE_S` sets the pause after each answer (default 1.4 s). The `.cast` file is git-ignored;
only the GIF is committed.

## The 45-minute recorded demo

The graph is shown in a **45-minute recorded demo** in Samyama Insight: seven segments on the
`marketstructure` tenant. The question sets, captions and recording scripts live in
**samyama-graph-demo-ops**, not here:

| What | Where (samyama-graph-demo-ops) |
|---|---|
| Question set: 15 Query Console questions | [`demo/scripts/marketstructure/queries.cypher`](https://git.samyama.ai/Samyama.ai/samyama-graph-demo-ops/src/branch/main/demo/scripts/marketstructure/queries.cypher) |
| 8 Vector Search searches | [`demo/scripts/marketstructure/vectors.md`](https://git.samyama.ai/Samyama.ai/samyama-graph-demo-ops/src/branch/main/demo/scripts/marketstructure/vectors.md) |
| 10 Natural Language questions, and the tenant's NLQ prompt | [`demo/scripts/marketstructure/nlq.md`](https://git.samyama.ai/Samyama.ai/samyama-graph-demo-ops/src/branch/main/demo/scripts/marketstructure/nlq.md) |
| 7 graph-algorithm steps | [`demo/scripts/marketstructure/algorithms.md`](https://git.samyama.ai/Samyama.ai/samyama-graph-demo-ops/src/branch/main/demo/scripts/marketstructure/algorithms.md) |
| Optimization segment | [`demo/scripts/marketstructure/optimization.md`](https://git.samyama.ai/Samyama.ai/samyama-graph-demo-ops/src/branch/main/demo/scripts/marketstructure/optimization.md) |
| Title cards | [`demo/scripts/marketstructure/captions.txt`](https://git.samyama.ai/Samyama.ai/samyama-graph-demo-ops/src/branch/main/demo/scripts/marketstructure/captions.txt) |
| Subtitles of the 45-minute take (110 cues, 45:06) | [`demo/scripts/videos/exports/marketstructure_kg_45min.srt`](https://git.samyama.ai/Samyama.ai/samyama-graph-demo-ops/src/branch/main/demo/scripts/videos/exports/marketstructure_kg_45min.srt) |

## Segments

| # | Segment | What it shows |
|--:|---|---|
| 1 | Intro | A market maker's world in one graph: 45,227 nodes from GLEIF, SEC and ISO, plus clearly marked synthetic data |
| 2 | Query Console | 15 questions — a bank downgrade, double exposure, concentration, venue and clearing dependency, surveillance — every answer as a graph |
| 3 | Vector Search | Semantic search over 1,764 ETFs, 13,188 issuers, venues and the market maker's own platforms |
| 4 | Natural Language | Questions in plain English, translated to Cypher by Claude and run |
| 5 | Graph algorithms | PageRank, shortest paths, components and max flow: the market's single points of failure |
| 6 | Optimization | Metaheuristic solvers for allocation and scheduling problems |
| 7 | Close | Recap: six features, one graph engine |

## The data on screen

Everything shown comes from this repository's build (`etl/loader.py`, then `etl/embed.py` for
Vector Search). Its sources and licences are in [`../DATA-LICENSES.md`](../DATA-LICENSES.md) and
[`../docs/data/SOURCES.md`](../docs/data/SOURCES.md). When showing it:

- **The demo names no company.** The market maker appears as "Market Maker …" and its venues as
  `MMKR`, `MMES`, `MMAT`, `MMFI`, `MMNL`. Keep it that way in any new question, caption or subtitle.
- Call synthetic data synthetic: the fictional brokers, option chains, "what if" scenarios,
  infrastructure and surveillance data all carry `synthetic: true`.
- Credit the SEC as the source of the fund data (N-CEN, N-PORT).
- A live demo is lower-risk than sending files. Ask a lawyer before any data file leaves Samyama.

## Re-recording

Load the tenant (see [`../GETTING_STARTED.md`](../GETTING_STARTED.md)), embed it, set the NLQ config from
`nlq.md`, then follow the recording procedure in samyama-graph-demo-ops (`GRAPH=marketstructure`).
Counts typed in the captions (69 bonds, 792 funds, 7 venues) go stale if the graph is rebuilt from
newer SEC quarters: re-check them with [`../benchmarks/`](../benchmarks/README.md) first.
