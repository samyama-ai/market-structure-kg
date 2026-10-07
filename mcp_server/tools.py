"""The MCP server's tools as plain functions, so they can be tested without an MCP runtime.

Every function takes the engine client first; mcp_server/server.py binds it and registers the tools.
"""
import re

from etl.helpers import lit

# Clauses that change the graph or reach outside it. run_cypher refuses any query containing one as a
# word, even inside a string; a false refusal is cheaper than a write. Defence in depth only: for a
# hard guarantee, point SAMYAMA_URL at the engine's read-only gateway.
WRITE_CLAUSES = re.compile(r"\b(CREATE|MERGE|SET|DELETE|DETACH|REMOVE|DROP|LOAD|FOREACH|CALL)\b", re.IGNORECASE)
MAX_QUERY_CHARS = 5_000
MAX_LIMIT = 100           # most rows a ready-made question returns
USD_PER_MILLION = 1_000_000


def check_read_only(query):
    """Raise ValueError unless the query is non-empty, of sane length, and free of WRITE_CLAUSES."""
    if not query or not query.strip():
        raise ValueError("empty query")
    if len(query) > MAX_QUERY_CHARS:
        raise ValueError(f"query longer than {MAX_QUERY_CHARS} characters")
    found = WRITE_CLAUSES.search(query)
    if found:
        raise ValueError(f"read-only: {found.group().upper()} is not allowed")


def clamp_limit(limit):
    """A row limit between 1 and MAX_LIMIT; raises TypeError for anything that is not a whole number."""
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise TypeError("limit must be a whole number")
    return max(1, min(limit, MAX_LIMIT))


def run_cypher(db, query):
    check_read_only(query)
    return db.q(query)


def group_entities(db):
    return db.q("MATCH (e:LegalEntity) WHERE e.market_maker_group = true "
                "OPTIONAL MATCH (e)-[r:REGULATED_BY]->(g:Regulator) "
                "RETURN e.name, e.lei, e.country_code, g.name, r.register_id ORDER BY e.name")


def issuer_exposure(db, issuer_name, limit=10):
    if not issuer_name or not issuer_name.strip():
        raise ValueError("issuer_name is required")
    return db.q(f"MATCH (i:Issuer {{name: {lit(issuer_name.strip())}}})-[:ISSUES]->(:Instrument)<-[h:HOLDS]-(e:ETF) "
                f"RETURN e.name, round(sum(h.value_usd) / {USD_PER_MILLION}) AS usd_mn "
                f"ORDER BY usd_mn DESC LIMIT {clamp_limit(limit)}")


def venue_funds(db, mic):
    if not mic or not re.fullmatch(r"[A-Za-z0-9]{4}", mic.strip()):
        raise ValueError("mic must be a 4-character ISO 10383 code, e.g. ARCX")
    return db.q(f"MATCH (e:ETF)-[:LISTED_ON]->(:Venue {{mic: {lit(mic.strip().upper())}}}) "
                "MATCH (e)-[:LISTED_ON]->(w:Venue) WITH e, count(w) AS n "
                "RETURN count(e) AS funds, sum(CASE WHEN n = 1 THEN 1 ELSE 0 END) AS only_here")
