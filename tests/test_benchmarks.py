"""benchmarks/run.py: parsing queries.cypher, and counting wrong answers and engine errors."""
import pytest

from benchmarks import run as bench
from tests.fakes import FakeEngine


def test_the_shipped_file_parses():
    bs = bench.load()
    assert len(bs) == 10
    assert all(b.title.startswith("B") and b.cypher.startswith("MATCH") and isinstance(b.expected, list) for b in bs)
    assert not any(b.cypher.endswith(";") or "//" in b.cypher for b in bs)


def test_missing_expect_line_is_an_error(tmp_path):
    f = tmp_path / "q.cypher"
    f.write_text("// B1 · no expectation\nMATCH (n) RETURN count(n);\n")
    with pytest.raises(ValueError, match="expect"):
        bench.load(f)


def test_run_counts_wrong_answers_and_errors(capsys):
    bs = [bench.Benchmark("B1 · right", "MATCH 1", [[1]]), bench.Benchmark("B2 · wrong", "MATCH 2", [[2]]),
          bench.Benchmark("B3 · error", "MATCH 3", [[3]])]
    assert bench.run(FakeEngine([[1]], [[9]], RuntimeError("engine down")), bs) == 2
    out = capsys.readouterr().out
    assert "ok   B1" in out and "FAIL B2" in out and "engine down" in out
