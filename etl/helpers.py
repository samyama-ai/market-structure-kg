"""Shared ETL helpers: engine client, Cypher literals, batched node/edge creation, file parsing."""
import collections
import csv
import io
import json
import re
import time
import urllib.error
import urllib.request

LEI_RE = re.compile(r"^[A-Z0-9]{18}[0-9]{2}$")
csv.field_size_limit(1 << 30)          # SEC tables have very long free-text fields
QUERY_TIMEOUT_S = 300                   # one Cypher statement (a batch of up to NODE_BATCH nodes)
ADMIN_TIMEOUT_S = 30                    # tenant list / create / config
EXPORT_TIMEOUT_S = 900                  # snapshot export of the whole tenant
NODE_BATCH, EDGE_BATCH = 200, 100       # rows per CREATE statement; edges carry two MATCH anchors each


def norm_id(prefix: str, value: str) -> str:
    return f"{prefix}:{value.strip().lower().replace(' ', '_')}"


class Engine:
    """Minimal client for the Samyama HTTP API."""

    def __init__(self, url, graph="default"):
        self.base = url.rstrip("/")
        self.graph = graph
        self.calls = 0

    def _post(self, path, body, timeout=QUERY_TIMEOUT_S, raw=False):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
                return data if raw else json.loads(data or b"{}")
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{path}: {e.code} {e.read().decode()[:300]}")

    def q(self, cypher, timeout=QUERY_TIMEOUT_S):
        self.calls += 1
        try:
            return self._post("/api/query", {"query": cypher, "graph": self.graph}, timeout).get("records", [])
        except RuntimeError as e:
            raise RuntimeError(f"{e}\n  in: {cypher[:300]}")

    def tenants(self):
        with urllib.request.urlopen(self.base + "/api/tenants", timeout=ADMIN_TIMEOUT_S) as r:
            return [t["id"] for t in json.loads(r.read())["tenants"]]

    def create_tenant(self):
        self._post("/api/tenants", {"id": self.graph, "name": self.graph})

    def export_snapshot(self, dest):
        data = self._post(f"/api/tenants/{self.graph}/snapshot/export", {}, timeout=EXPORT_TIMEOUT_S, raw=True)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return len(data)


def lit(v):
    if isinstance(v, bool): return "true" if v else "false"
    if isinstance(v, (int, float)): return repr(v)
    return "'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'"


def props(d):
    return "{" + ", ".join(f"{k}: {lit(v)}" for k, v in d.items() if v not in (None, "")) + "}"


def create_nodes(db, labels, rows, batch=NODE_BATCH):
    """rows: property dicts, each with 'id'. Grouped by key set so no null properties are written."""
    groups = collections.defaultdict(list)
    for r in rows:
        clean = {k: v for k, v in r.items() if v not in (None, "")}
        groups[tuple(sorted(clean))].append(clean)
    # "CREATE (:L {..}), (:L {..}), ..." — engine 1.7.1 rejects the UNWIND form as read-only
    for rs in groups.values():
        for i in range(0, len(rs), batch):
            db.q("CREATE " + ", ".join(f"(:{labels} {props(r)})" for r in rs[i:i + batch]))


def create_edges(db, rel, edges, batch=EDGE_BATCH):
    """edges: (from_label, from_id, to_label, to_id, props). Index-anchored batched MATCH ... CREATE."""
    for i in range(0, len(edges), batch):
        chunk = edges[i:i + batch]
        m = ", ".join(f"(a{j}:{e[0]}), (b{j}:{e[2]})" for j, e in enumerate(chunk))
        w = " AND ".join(f"a{j}.id = {lit(e[1])} AND b{j}.id = {lit(e[3])}" for j, e in enumerate(chunk))
        c = ", ".join(f"(a{j})-[:{rel} {props(e[4])}]->(b{j})" for j, e in enumerate(chunk))
        db.q(f"MATCH {m} WHERE {w} CREATE {c}")


def statements(path):
    text = "\n".join(l for l in path.read_text().splitlines() if not l.strip().startswith("//"))
    return [s.strip() for s in text.split(";") if s.strip()]


def tsv(zf, table, keep=None):
    name = next(n for n in zf.namelist() if n.upper().split("/")[-1].startswith(table))
    with zf.open(name) as fh:
        for row in csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8", errors="replace"), delimiter="\t"):
            if keep is None or keep(row):
                yield row


def num(s):
    try: return float(s)
    except (TypeError, ValueError): return None


def lei_ok(s):
    return bool(s) and bool(LEI_RE.match(s))


def sec_date(s):
    """SEC files write 31-DEC-2025; the graph stores 2025-12-31 so dates sort correctly."""
    if not s: return None
    try: return time.strftime("%Y-%m-%d", time.strptime(s.strip(), "%d-%b-%Y"))
    except ValueError: return s.strip()
