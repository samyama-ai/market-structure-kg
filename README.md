# Market Structure Knowledge Graph

**45,227 nodes. 71,640 relationships. One market maker's companies, venues, regulators and clearing,
the 1,764 ETFs it creates units for, and what the largest of them hold — from public data, with
synthetic data where no licence exists.**

> Part of the **Samyama** ecosystem — loaded into and queried via the Samyama graph engine.

![Terminal walkthrough of the Market Structure KG answering seven risk questions](demo/marketstructure.gif)

<a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache_2.0-blue" alt="License"></a>

| | Nodes | Relationships |
|---|--:|--:|
| Public (GLEIF, SEC N-CEN / N-PORT, ISO MIC, cited official facts) | 44,638 | 69,773 |
| Synthetic (`synthetic: true`) | 589 | 1,867 |

**Names.** The graph names no company. The market maker's group and its venues are loaded under a
neutral name: entities read "MARKET MAKER …" / "Market Maker …", its venues have the MIC codes `MMKR`,
`MMES`, `MMAT`, `MMFI` and `MMNL`, and its entities carry `market_maker_group: true`. `etl/public.py`
does this at build time. Their LEIs and register numbers are real, so they still identify the firm
if looked up.

| Start here | |
|---|---|
| [`GETTING_STARTED.md`](GETTING_STARTED.md) | From clone to first answer |
| [`DATASET_CARD.md`](DATASET_CARD.md) | What the dataset is, in one page |
| [`DATA-LICENSES.md`](DATA-LICENSES.md) | Each source's licence, and what that means for the built graph |
| [`docs/schema.md`](docs/schema.md) · [`docs/REFERENCE.md`](docs/REFERENCE.md) | Schema in plain English · every class, taxonomy and count |
| [`docs/data/SOURCES.md`](docs/data/SOURCES.md) | Where each dataset comes from, and why each synthetic layer is synthetic |
| [`demo/`](demo/README.md) | The 45-minute recorded demo built on this graph |
| [`benchmarks/`](benchmarks/README.md) | Ten questions with known answers |

## Schema

<!-- schema:begin -->
The schema has 56 relationships, too many to read inline: see [docs/schema.md](docs/schema.md).
<!-- schema:end -->

## Quick start — fresh load

```bash
python -m venv .venv && source .venv/bin/activate && pip install -e '.[dev]'
export SAMYAMA_URL=http://localhost:8080 SAMYAMA_GRAPH=marketstructure    # engine and tenant (etl/config.py)

# 1. download the public files into data/raw/ (~500 MB, once)
SEC_USER_AGENT="Samyama.ai <name>@samyama.ai" python -m etl.download_data

# 2. build public + synthetic, load, check counts, export the snapshot
python -m etl.loader

# 3. optional: embed names for Vector Search (local Ollama, all-minilm 384-dim)
python -m etl.embed
```

Step 2 creates the tenant if missing (and refuses if it already holds data), applies
`schema/marketstructure_kg.cypher`, writes the synthetic CSVs to `data/synthetic_csv/`, loads everything,
checks every node and relationship type against what was built, and exports
`../data/marketstructure/marketstructure.sgsnap`. About 2–3 minutes.

**Load from the snapshot instead** (no download, no build):

```bash
curl -X POST $SAMYAMA_URL/api/tenants -H 'Content-Type: application/json' -d '{"id":"marketstructure","name":"marketstructure"}'
curl -X POST $SAMYAMA_URL/api/tenants/marketstructure/snapshot/import -F "file=@../data/marketstructure/marketstructure_embedded.sgsnap"
```

Settings (engine URL, tenant, Ollama, embedding model) are read from the environment; see
[`etl/config.py`](etl/config.py). `--url` and `--graph` override them per run.

Options: `--etfs N` (holdings for the N largest ETFs, default 10) · `--keep-csv` (reuse the synthetic
CSVs) · `--snapshot PATH` · `--no-snapshot`.

## Example

*"A company is in trouble tonight. Which ETFs that the market maker creates units for hold it?"*

```cypher
MATCH (i:Issuer {name: 'NVIDIA Corp.'})-[:ISSUES]->(:Instrument)<-[h:HOLDS]-(e:ETF)
      <-[:AUTHORIZED_PARTICIPANT_FOR]-(:Counterparty {name: 'MARKET MAKER CAPITAL, LLC'})
RETURN e.name, round(h.weight * 10000) / 100 AS pct
ORDER BY pct DESC LIMIT 5
```

## Structure

```
etl/download_data.py   step 1: public files -> data/raw/
etl/public.py          public graph from data/raw/ (neutral names applied here)
etl/synthetic.py       synthetic CSVs -> data/synthetic_csv/, and graph from them
etl/loader.py          step 2: schema, load, check, snapshot
etl/embed.py           step 3: embeddings for Vector Search (Ollama)
etl/helpers.py         engine client, batched Cypher
etl/config.py          settings, each overridable from the environment
schema/                marketstructure_kg.cypher (run before), marketstructure_post_load.cypher (after)
mcp_server/            MCP server (server.py) and its tools (tools.py): read-only Cypher plus three questions
benchmarks/            ten questions with expected answers, and a runner
demo/                  terminal walkthrough (demo.py, marketstructure.gif) and the 45-minute demo
docs/                  schema.md, REFERENCE.md, data/SOURCES.md
tests/                 pytest: 72 unit tests, no engine or network needed
```

## Licence

Code: Apache 2.0 ([`LICENSE`](LICENSE)). Data: each source's own terms — public SEC data, GLEIF CC0,
an ISO MIC subset, and synthetic data generated here. See [`DATA-LICENSES.md`](DATA-LICENSES.md).
