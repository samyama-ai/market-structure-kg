# Getting Started — Market Structure Knowledge Graph

From `git clone` to your first answer. The graph is small (45,227 nodes), so a laptop engine is enough.

## 1. Prerequisites

- **Python ≥ 3.10**
- **git**
- **Docker**, to run the Samyama engine (HTTP `:8080`, RESP `:6379`)
- Optional: **Ollama** with `all-minilm`, for Vector Search (`ollama pull all-minilm`)

## 2. Install

```bash
git clone <this repository's URL> marketstructure-kg
cd marketstructure-kg
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'          # the ETL itself needs only the standard library
export SAMYAMA_URL=http://localhost:8080 SAMYAMA_GRAPH=marketstructure   # read by every command below
```

## 3. Run the engine

```bash
docker run -d --name sg-marketstructure -p 8080:8080 -p 6379:6379 \
  -v "$PWD/../data/engines/marketstructure/store:/data/store" samyama:1.7.1-internal-licensed \
  --host 0.0.0.0 --port 6379 --http-port 8080 --data-path /data/store
```

Any licensed Samyama engine ≥ 1.7.1 works; the demo used the image above. Start it with `--data-path`, not `--ephemeral`: without persistence the indexer does not run, and
relationships created by id lookup are silently dropped (engine 1.7.1). A tenant survives a restart
only if it was imported from a snapshot, so export before restarting.

> Check what owns `:8080` first (`lsof -nP -iTCP:8080 -sTCP:LISTEN`); an SSH tunnel to a remote
> engine often does.

## 4. Load the graph

### Option A — from the snapshot (fastest)

```bash
curl -X POST $SAMYAMA_URL/api/tenants -H 'Content-Type: application/json' \
  -d '{"id":"marketstructure","name":"marketstructure"}'
curl -X POST $SAMYAMA_URL/api/tenants/marketstructure/snapshot/import \
  -F "file=@../data/marketstructure/marketstructure_embedded.sgsnap"
```

The snapshot lives in the workspace's `data/` folder, outside every repo.

### Option B — build from the public sources (~5 minutes plus the download)

```bash
SEC_USER_AGENT="Samyama.ai <name>@samyama.ai" python -m etl.download_data   # ~500 MB, once
python -m etl.loader
python -m etl.embed                                                          # optional, needs Ollama
```

The loader prints node and relationship counts by type and stops with `CHECK FAILED` if anything
built did not reach the graph. Expect `nodes 45,227 · edges 71,640`.

## 5. First answers

```bash
python -m benchmarks.run
```

It prints `ok` or `FAIL` per question and exits 1 if any answer differs from the expected one.

Or in Samyama Insight's Query Console, on tenant `marketstructure`:

```cypher
MATCH (e:LegalEntity) WHERE e.market_maker_group = true
OPTIONAL MATCH (e)-[r1:SUBSIDIARY_OF]->(p:LegalEntity)
OPTIONAL MATCH (e)-[r2:REGULATED_BY]->(g:Regulator)
RETURN e, r1, p, r2, g
```

## 6. MCP server (optional)

```bash
pip install -e '.[mcp]'
python -m mcp_server.server
```

Tools: `run_cypher`, `group_entities`, `issuer_exposure`, `venue_funds`. `run_cypher` refuses any query
containing a write clause (`CREATE`, `MERGE`, `SET`, `DELETE`, `REMOVE`, `DROP`, `LOAD`, `FOREACH`) or
`CALL`, so procedures such as vector search are not available through it. For a hard read-only
guarantee, point `SAMYAMA_URL` at the engine's read-only gateway.

## 7. Tests

```bash
pytest            # 72 unit tests; no engine, network or data download needed
ruff check .
```

## Next

- The 45-minute demo on this graph: [`demo/README.md`](demo/README.md)
- What every node and relationship means: [`docs/schema.md`](docs/schema.md), [`docs/REFERENCE.md`](docs/REFERENCE.md)
- Licences: [`DATA-LICENSES.md`](DATA-LICENSES.md)
