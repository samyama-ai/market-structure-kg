"""etl/config.py: defaults, and every setting overridable from the environment."""
import importlib

from etl import config


def test_defaults(monkeypatch):
    for k in ("SAMYAMA_URL", "SAMYAMA_GRAPH", "OLLAMA_URL", "ENGINE_OLLAMA_URL", "EMBED_MODEL", "EMBED_DIMS"):
        monkeypatch.delenv(k, raising=False)
    c = importlib.reload(config)
    assert (c.ENGINE_URL, c.GRAPH, c.EMBED_MODEL, c.EMBED_DIMS) == ("http://localhost:8080", "marketstructure", "all-minilm", 384)


def test_environment_overrides(monkeypatch):
    monkeypatch.setenv("SAMYAMA_URL", "http://engine:9000")
    monkeypatch.setenv("SAMYAMA_GRAPH", "other")
    monkeypatch.setenv("EMBED_DIMS", "768")
    c = importlib.reload(config)
    assert (c.ENGINE_URL, c.GRAPH, c.EMBED_DIMS) == ("http://engine:9000", "other", 768)
    monkeypatch.undo()
    importlib.reload(config)
