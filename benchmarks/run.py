"""Run benchmarks/queries.cypher against a loaded tenant, compare each answer with its expected rows.

    python -m benchmarks.run --url $SAMYAMA_URL --graph marketstructure

Prints every answer with its time, and exits 1 if any answer differs from its "// expect:" line or a
query fails. Expected answers are also tabled in benchmarks/README.md.
"""
import argparse
import json
import pathlib
import sys
import time
from dataclasses import dataclass

from etl.config import ENGINE_URL, GRAPH
from etl.helpers import Engine

QUERIES = pathlib.Path(__file__).parent / "queries.cypher"
EXPECT = "// expect: "


@dataclass
class Benchmark:
    title: str        # "B1 · Size of the market maker's group …"
    cypher: str
    expected: list    # rows, as the engine returns them


def load(path=QUERIES):
    """Parse the benchmark file into Benchmarks. File comments before the first "// B" block are skipped."""
    out = []
    for block in path.read_text().strip().split("\n\n"):
        lines = block.splitlines()
        if not lines[0].startswith("// B"):
            continue
        expects = [l for l in lines if l.startswith(EXPECT)]
        if len(expects) != 1:
            raise ValueError(f"{lines[0]}: needs exactly one '{EXPECT.strip()}' line")
        cypher = " ".join(l.strip() for l in lines if not l.startswith("//")).rstrip(";")
        out.append(Benchmark(lines[0][3:], cypher, json.loads(expects[0][len(EXPECT):])))
    return out


def run(db, benchmarks):
    """Run each benchmark; returns the number that failed (wrong answer or engine error)."""
    failed = 0
    for b in benchmarks:
        t0 = time.time()
        try:
            rows = db.q(b.cypher)
        except RuntimeError as e:
            failed += 1
            print(f"FAIL {b.title}\n    error: {e}")
            continue
        ok = rows == b.expected
        failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {b.title}  ({(time.time() - t0) * 1000:.0f} ms)")
        if not ok:
            print(f"    expected {b.expected}\n    got      {rows}")
    return failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=ENGINE_URL, help="engine HTTP API (env SAMYAMA_URL)")
    ap.add_argument("--graph", default=GRAPH, help="tenant (env SAMYAMA_GRAPH)")
    a = ap.parse_args()
    benchmarks = load()
    failed = run(Engine(a.url, a.graph), benchmarks)
    print(f"\n{len(benchmarks) - failed}/{len(benchmarks)} answers as expected")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
