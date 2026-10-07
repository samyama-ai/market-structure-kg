"""Step 3 (optional) — embed node names for Vector Search, with a local Ollama model.

    python -m etl.embed --url $SAMYAMA_URL --graph marketstructure

Sets the tenant's embed config (Ollama all-minilm, 384-dim — the size schema/marketstructure_kg.cypher
indexes), writes n.embedding on every ETF, Issuer, Venue and market-maker entity, creates a vector
index per label and rebuilds them. The engine embeds the search text with the same config, so a
query and the nodes it is compared with always come from the same model.

Text embedded per node (names only: that is what a user searches with):
  ETF          "<name> (ticker <T>), exchange-traded fund"
  Issuer       "<name>, <issuer_kind> issuer"
  Venue        "<name> (<MIC>), <kind>, <country>"
  LegalEntity  "<name>, <country>" for the market maker's own entities
"""
import argparse
import json
import time
import urllib.request

from etl.config import (
    EMBED_DIMS,
    EMBED_MODEL,
    ENGINE_OLLAMA_URL,
    ENGINE_URL,
    GRAPH,
    OLLAMA_URL,
)
from etl.helpers import ADMIN_TIMEOUT_S, EXPORT_TIMEOUT_S, QUERY_TIMEOUT_S, Engine, lit

LABELS = ("ETF", "Issuer", "Venue", "LegalEntity")
EMBED_BATCH = 128      # texts per Ollama request
SET_BATCH = 16         # nodes per SET statement (each carries a full vector literal)
CHUNK_SIZE, CHUNK_OVERLAP = 512, 50    # tenant embed config; names are far shorter, so unused in practice


def ollama(url, model, texts):
    req = urllib.request.Request(url.rstrip("/") + "/api/embed", data=json.dumps({"model": model, "input": texts}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=QUERY_TIMEOUT_S) as r:
        return json.loads(r.read())["embeddings"]


def texts(db):
    tick = {}
    for eid, t in db.q("MATCH (e:ETF)-[l:LISTED_ON]->(:Venue) RETURN e.id, l.ticker"):
        tick.setdefault(eid, t)
    yield "ETF", [(i, f"{n} (ticker {tick.get(i, '')}), exchange-traded fund") for i, n in db.q("MATCH (e:ETF) RETURN e.id, e.name")]
    yield "Issuer", [(i, f"{n}, {k} issuer") for i, n, k in db.q("MATCH (i:Issuer) RETURN i.id, i.name, i.issuer_kind")]
    yield "Venue", [(i, f"{n} ({m}), {k.replace('_', ' ')}, {c}") for i, n, m, k, c in
                    db.q("MATCH (v:Venue) RETURN v.id, v.name, v.mic, v.kind, v.country_code")]
    yield "LegalEntity", [(i, f"{n}, {c}") for i, n, c in
                          db.q("MATCH (e:LegalEntity {market_maker_group: true}) RETURN e.id, e.name, e.country_code")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=ENGINE_URL, help="engine HTTP API (env SAMYAMA_URL)")
    ap.add_argument("--graph", default=GRAPH, help="tenant (env SAMYAMA_GRAPH)")
    ap.add_argument("--ollama", default=OLLAMA_URL, help="Ollama as seen from this machine (env OLLAMA_URL)")
    ap.add_argument("--engine-ollama", default=ENGINE_OLLAMA_URL, help="Ollama as seen from the engine (env ENGINE_OLLAMA_URL)")
    ap.add_argument("--model", default=EMBED_MODEL)
    ap.add_argument("--dims", type=int, default=EMBED_DIMS)
    a = ap.parse_args()
    db, t0 = Engine(a.url, a.graph), time.time()
    req = urllib.request.Request(f"{db.base}/api/tenants/{a.graph}", method="PATCH", headers={"Content-Type": "application/json"},
                                 data=json.dumps({"embed_config": {
                                     "provider": "Ollama", "embedding_model": a.model, "api_key": None, "api_base_url": a.engine_ollama,
                                     "chunk_size": CHUNK_SIZE, "chunk_overlap": CHUNK_OVERLAP, "vector_dimension": a.dims,
                                     "embedding_policies": {l: ["name"] for l in LABELS}, "embedding_property": "embedding"}}).encode())
    urllib.request.urlopen(req, timeout=ADMIN_TIMEOUT_S).read()
    for label in LABELS:
        db.q(f"CREATE VECTOR INDEX {label.lower()}_embedding FOR (n:{label}) ON (n.embedding) "
             f"OPTIONS {{dimensions: {a.dims}, similarity: 'cosine'}}")
    total = 0
    for label, rows in texts(db):
        for i in range(0, len(rows), EMBED_BATCH):
            chunk = rows[i:i + EMBED_BATCH]
            vecs = ollama(a.ollama, a.model, [t for _, t in chunk])
            for j in range(0, len(chunk), SET_BATCH):
                part = list(zip(chunk[j:j + SET_BATCH], vecs[j:j + SET_BATCH]))
                m = ", ".join(f"(n{k}:{label})" for k in range(len(part)))
                w = " AND ".join(f"n{k}.id = {lit(nid)}" for k, ((nid, _), _) in enumerate(part))
                s = ", ".join(f"n{k}.embedding = {json.dumps([round(x, 6) for x in v])}" for k, (_, v) in enumerate(part))
                db.q(f"MATCH {m} WHERE {w} SET {s}")
        total += len(rows)
        print(f"  {label:12} {len(rows):>6} embedded ({time.time() - t0:.0f}s)")
    rebuilt = json.loads(urllib.request.urlopen(urllib.request.Request(
        f"{db.base}/api/tenants/{a.graph}/vector-index/rebuild", data=b"{}", headers={"Content-Type": "application/json"}),
        timeout=EXPORT_TIMEOUT_S).read())
    print(f"{total:,} nodes embedded with {a.model} ({a.dims}-dim); indexes rebuilt: {rebuilt.get('indices_rebuilt')}")


if __name__ == "__main__":
    main()
