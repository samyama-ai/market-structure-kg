"""mcp_server/tools.py: the read-only guard, input checks, and injection-safe literals."""
import pytest

from mcp_server import tools
from tests.fakes import FakeEngine


@pytest.mark.parametrize("q", ["MATCH (n) DETACH DELETE n", "create (n:X)", "MATCH (n) SET n.x = 1",
                               "MERGE (n:X {id: 1})", "MATCH (n) REMOVE n.x", "DROP INDEX x",
                               "LOAD CSV FROM 'file:///etc/passwd' AS r RETURN r",
                               "UNWIND [1] AS x FOREACH (i IN [1] | CREATE (:X))", "CALL db.labels()"])
def test_write_clauses_are_refused(q):
    db = FakeEngine()
    with pytest.raises(ValueError, match="read-only"):
        tools.run_cypher(db, q)
    assert db.queries == []


@pytest.mark.parametrize("q", ["", "   ", "MATCH (n) RETURN n " * 1000])
def test_empty_or_huge_queries_are_refused(q):
    with pytest.raises(ValueError):
        tools.check_read_only(q)


def test_reads_pass_through():
    db = FakeEngine([[15]])
    assert tools.run_cypher(db, "MATCH (v:Venue) RETURN count(v)") == [[15]]
    assert tools.run_cypher(FakeEngine([]), "MATCH (n {name: 'settlement'}) RETURN n") == []   # 'set' inside a word


@pytest.mark.parametrize("given, want", [(10, 10), (0, 1), (-5, 1), (10_000, tools.MAX_LIMIT)])
def test_clamp_limit(given, want):
    assert tools.clamp_limit(given) == want


@pytest.mark.parametrize("bad", ["10", 2.5, True, None])
def test_clamp_limit_rejects_non_integers(bad):
    with pytest.raises(TypeError):
        tools.clamp_limit(bad)


def test_issuer_exposure_escapes_the_name():
    db = FakeEngine()
    tools.issuer_exposure(db, "x'}) DETACH DELETE (i) //", 5)
    assert "'x\\'}) DETACH DELETE (i) //'" in db.queries[0] and db.queries[0].endswith("LIMIT 5")


def test_issuer_exposure_needs_a_name():
    with pytest.raises(ValueError):
        tools.issuer_exposure(FakeEngine(), "  ")


@pytest.mark.parametrize("bad", ["", "ARC", "ARCXX", "AR'X", None])
def test_venue_funds_validates_the_mic(bad):
    with pytest.raises(ValueError):
        tools.venue_funds(FakeEngine(), bad)


def test_venue_funds_upper_cases():
    db = FakeEngine([[792, 792]])
    assert tools.venue_funds(db, " arcx ") == [[792, 792]] and "{mic: 'ARCX'}" in db.queries[0]


def test_group_entities_filters_on_the_flag():
    db = FakeEngine()
    tools.group_entities(db)
    assert "market_maker_group = true" in db.queries[0]
