"""Build the market-structure graph — public + synthetic — load it, check it, and export a .sgsnap.

    SEC_USER_AGENT="Samyama.ai <name>@samyama.ai" python -m etl.download_data     # step 1, once
    python -m etl.loader --url $SAMYAMA_URL --graph marketstructure                     # step 2

Step 2 does, in order:
  1. create the tenant if it does not exist; refuse if it already holds data
  2. apply schema/marketstructure_kg.cypher
  3. build the PUBLIC graph from data/raw/                    (etl.public)
  4. write the SYNTHETIC CSVs to data/synthetic_csv/          (etl.synthetic; --keep-csv reuses them)
  5. load public nodes, synthetic nodes, then all edges
  6. apply schema/marketstructure_post_load.cypher (hierarchy index)
  7. check node and edge counts per type against what was built
  8. export the tenant to a .sgsnap (default ../data/marketstructure/marketstructure.sgsnap, outside the repo)
"""
import argparse
import collections
import pathlib
import sys
import time

from etl.config import ENGINE_URL, GRAPH
from etl.helpers import Engine, create_edges, create_nodes, statements
from etl.public import build_public
from etl.synthetic import CSV_DIR, build_synthetic, generate_csvs

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "schema" / "marketstructure_kg.cypher"
POST_LOAD = ROOT / "schema" / "marketstructure_post_load.cypher"
SNAPSHOT = ROOT.parent / "data" / "marketstructure" / "marketstructure.sgsnap"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=ENGINE_URL, help="engine HTTP API (env SAMYAMA_URL)")
    ap.add_argument("--graph", default=GRAPH, help="tenant to load into; created if missing (env SAMYAMA_GRAPH)")
    ap.add_argument("--etfs", type=int, default=10, help="how many of the largest ETFs get their holdings loaded")
    ap.add_argument("--keep-csv", action="store_true", help="reuse data/synthetic_csv/ instead of regenerating it")
    ap.add_argument("--snapshot", type=pathlib.Path, default=SNAPSHOT, help="where to write the .sgsnap")
    ap.add_argument("--no-snapshot", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    log = lambda msg: print(f"[{time.time() - t0:6.1f}s] {msg}", flush=True)

    db = Engine(a.url, a.graph)
    if a.graph not in db.tenants():
        db.create_tenant(); log(f"created tenant '{a.graph}'")
    if db.q("MATCH (n) RETURN count(n)")[0][0]:
        sys.exit(f"Tenant '{a.graph}' is not empty — refusing to load. Use a new --graph name or clear it first.")
    for s in statements(SCHEMA): db.q(s)
    log("schema applied")

    pub_n, pub_e, stats = build_public(a.etfs)
    log("public graph built from data/raw/")
    if not (a.keep_csv and (CSV_DIR / "occ_option_series.csv").exists()):
        print(f"writing synthetic CSVs to {CSV_DIR.relative_to(ROOT)}/")
        generate_csvs(pub_n, pub_e)
    etf_by_ticker = {}
    for e in pub_e["LISTED_ON"]:
        etf_by_ticker.setdefault(e[4]["ticker"], e[1])
    syn_n, syn_e = build_synthetic(etf_by_ticker, set(pub_n["Venue"]))
    log("synthetic graph built from data/synthetic_csv/")

    for group in (pub_n, syn_n):
        for labels, rows in group.items():
            create_nodes(db, labels, list(rows.values()))
    log("nodes loaded")
    for group in (pub_e, syn_e):
        for rel, es in group.items():
            create_edges(db, rel, es)
    log("edges loaded")
    for s in statements(POST_LOAD): db.q(s)
    log("post-load done")

    # ---- checks: per label and per relationship type, public vs synthetic
    want_n = collections.Counter()
    for group in (pub_n, syn_n):
        for labels, rows in group.items(): want_n[labels.split(":")[-1]] += len(rows)
    want_e = collections.Counter()
    for group in (pub_e, syn_e):
        for rel, es in group.items(): want_e[rel] += len(es)
    got_n = {r[0][-1] if len(r[0]) == 1 else min(r[0], key=lambda l: l in ("LegalEntity", "Instrument")): r[1]
             for r in db.q("MATCH (n) RETURN labels(n), count(n)")}
    got_e = dict(db.q("MATCH ()-[r]->() RETURN type(r), count(r)"))
    bad = [f"{k}: built {v}, in graph {got_n.get(k, 0)}" for k, v in want_n.items() if got_n.get(k, 0) != v]
    bad += [f"{k}: built {v}, in graph {got_e.get(k, 0)}" for k, v in want_e.items() if got_e.get(k, 0) != v]
    total_n, total_e = sum(want_n.values()), sum(want_e.values())
    syn_nodes = db.q("MATCH (n) WHERE n.synthetic = true RETURN count(n)")[0][0]
    syn_edges = db.q("MATCH ()-[r]->() WHERE r.synthetic = true RETURN count(r)")[0][0]
    print(f"\nnodes  {total_n:>7,}  public {total_n - syn_nodes:>7,}  synthetic {syn_nodes:>5,}")
    print(f"edges  {total_e:>7,}  public {total_e - syn_edges:>7,}  synthetic {syn_edges:>5,}")
    print(f"types  {len(want_n)} node labels (base labels counted once), {len(want_e)} relationship types")
    print("notes:", dict(stats))
    if bad:
        print("\nCHECK FAILED:\n  " + "\n  ".join(bad)); sys.exit(1)
    print("CHECK OK — every node and edge built is in the graph")

    if not a.no_snapshot:
        size = db.export_snapshot(a.snapshot)
        log(f"snapshot written: {a.snapshot} ({size:,} bytes)")


if __name__ == "__main__":
    main()
