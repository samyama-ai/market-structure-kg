"""etl/helpers.py and etl/download_data.py: statement parsing, batching, literals, error paths."""
import urllib.error

from etl import download_data
from etl.helpers import create_edges, create_nodes, lei_ok, lit, num, statements
from tests.fakes import FakeEngine


def test_statements_skip_comments_and_split_on_semicolons(tmp_path):
    f = tmp_path / "s.cypher"
    f.write_text("// header\nCREATE INDEX ON :A(x);\n\n// note\nCREATE INDEX ON :B(y);\n")
    assert statements(f) == ["CREATE INDEX ON :A(x)", "CREATE INDEX ON :B(y)"]


def test_lit_escapes_backslash_before_quote():
    assert lit("a\\'b") == "'a\\\\\\'b'"


def test_num_and_lei_ok():
    assert num("1.5") == 1.5 and num("") is None and num(None) is None
    assert lei_ok("5493002N1IVX6KHGYO08") and not lei_ok("short") and not lei_ok(None)


def test_create_nodes_batches_and_drops_empty_properties():
    db = FakeEngine()
    create_nodes(db, "Venue", [{"id": f"v{i}", "name": "", "x": None} for i in range(5)], batch=2)
    assert len(db.queries) == 3 and "name" not in db.queries[0] and "x:" not in db.queries[0]


def test_create_edges_batches():
    db = FakeEngine()
    create_edges(db, "R", [("A", f"a{i}", "B", f"b{i}", {}) for i in range(3)], batch=2)
    assert len(db.queries) == 2 and db.queries[0].count("-[:R") == 2


def test_gleif_or_none_on_404(monkeypatch):
    def not_found(path):
        raise urllib.error.HTTPError(path, 404, "Not Found", {}, None)
    monkeypatch.setattr(download_data, "gleif", not_found)
    assert download_data.gleif_or_none("lei-records/X/direct-parent") is None


def test_gleif_or_none_lets_programming_errors_through(monkeypatch):
    def broken(path):
        raise TypeError("bug")
    monkeypatch.setattr(download_data, "gleif", broken)
    try:
        download_data.gleif_or_none("x")
    except TypeError:
        pass
    else:
        raise AssertionError("TypeError was swallowed")
