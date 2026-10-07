"""demo/demo.py: the narrated demo runs end to end on canned answers, without an engine or pauses."""
import datetime

from demo import demo
from tests.fakes import FakeEngine


def test_demo_runs_and_shows_every_answer(monkeypatch, capsys):
    monkeypatch.setattr(demo, "PAUSE_S", 0)
    monkeypatch.setattr(demo, "COLOUR", False)
    db = FakeEngine([[5, 62228.0]], [["JPMorgan Chase & Co.", 69]], [["Intercontinental Exchange, Inc.", ["ARCX", "XNYS"], 14624.0]],
                    [["ARCX", 792]], [[["NYSE ARCA", "NSCC", "DTC"]]], [[7, "NSCC", "DTC"]],
                    [["United States Treasury Note/Bond", 31, 20873.0]], [["circular_flow", 0.91, ["Fictional Broker A"]]])
    demo.main(db, today=datetime.date(2026, 10, 7))
    out = capsys.readouterr().out
    assert len(db.queries) == 8
    assert "5 · 62,228" in out and "ARCX, XNYS" in out and "NYSE ARCA, NSCC, DTC" in out and "\033[" not in out
    assert "'2026-10-07'" in db.queries[6] and "'2027-10-07'" in db.queries[6]     # twelve months from today
    assert out.count("Q ") == 7
    assert all(len(line) <= demo.WIDTH for line in out.splitlines() if line.startswith(" "))


def test_fmt():
    assert demo.fmt(1234) == "1,234" and demo.fmt(2.5) == "2.50" and demo.fmt(3.0) == "3" and demo.fmt("x") == "x" and demo.fmt(["a", 1]) == "a, 1"
