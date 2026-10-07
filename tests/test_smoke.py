import csv

from etl import synthetic
from etl.helpers import lit, norm_id, props, sec_date


def test_norm_id():
    assert norm_id("node", "Some Value") == "node:some_value"


def test_cypher_literals():
    assert lit("O'Neil") == "'O\\'Neil'"
    assert lit(True) == "true"
    assert props({"a": 1, "b": None, "c": ""}) == "{a: 1}"


def test_sec_date():
    assert sec_date("31-DEC-2025") == "2025-12-31"


def test_synthetic_roundtrip(tmp_path, monkeypatch):
    """Generate CSVs from a tiny public graph, read them back: everything synthetic, fictional firms only."""
    monkeypatch.setattr(synthetic, "CSV_DIR", tmp_path)
    nodes = {"Instrument:ETF": {"inst:etf:S1": {"name": "Fund One"}},
             "Instrument:Equity": {"inst:h:1": {}},
             "LegalEntity:Issuer": {"le:ISSUER0000000000001": {"name": "Issuer Co", "lei": "ISSUER0000000000001", "issuer_kind": "corporate"}},
             "Venue": {"mic:XNYS": {"mic": "XNYS", "country_code": "US", "kind": "exchange"},
                       "mic:XNAS": {"mic": "XNAS", "country_code": "US", "kind": "exchange"}}}
    edges = {"LISTED_ON": [("Instrument", "inst:etf:S1", "Venue", "mic:XNYS", {"ticker": "ONE"})],
             "ISSUES": [("LegalEntity", "le:ISSUER0000000000001", "Instrument", "inst:h:1", {})],
             "HOLDS": [("Instrument", "inst:etf:S1", "Instrument", "inst:h:1", {"value_usd": 1.0})]}
    synthetic.generate_csvs(nodes, edges)
    with open(tmp_path / "occ_option_series.csv") as f:
        assert csv.DictReader(f).fieldnames == ["OS", "US", "SN", "EXCH"]
    n, e = synthetic.build_synthetic({"ONE": "inst:etf:S1"}, set(nodes["Venue"]))
    assert all(p.get("synthetic") for rows in n.values() for p in rows.values())
    assert all(x[4].get("synthetic") for es in e.values() for x in es)
    assert all(p["lei"].startswith("SYN0") for p in n["LegalEntity:Counterparty"].values())


def test_schema_documents_every_relationship():
    """Every relationship type the ETL creates is listed in schema/marketstructure_kg.cypher."""
    import pathlib
    import re
    root = pathlib.Path(__file__).resolve().parent.parent
    schema = (root / "schema" / "marketstructure_kg.cypher").read_text()
    code = (root / "etl" / "public.py").read_text() + (root / "etl" / "synthetic.py").read_text()
    used = set(re.findall(r'edges\["([A-Z_]+)"\]', code)) | set(re.findall(r'edge\("([A-Z_]+)"', code))
    assert len(used) == 28
    assert all(f":{rel}" in schema for rel in used), sorted(r for r in used if f":{r}" not in schema)


def test_one_issuer_per_instrument_prefers_strongest_match():
    from etl.public import MATCH_RANK
    assert sorted(MATCH_RANK, key=MATCH_RANK.get) == ["nport_lei", "gleif_isin", "nport_name", "agency_pool", "name_only"]


def test_cusip_based_isins_are_not_stored():
    from etl.public import instrument_id
    assert instrument_id("US0378331005") == (instrument_id("US0378331005")[0], None)
    assert instrument_id("US0378331005")[0].startswith("inst:h:") and "0378331005" not in instrument_id("US0378331005")[0]
    assert instrument_id("CA0679011084")[1] is None
    assert instrument_id("JP3633400001") == ("inst:isin:JP3633400001", "JP3633400001")


def test_synthetic_parties_are_obviously_fictional():
    assert all(f.startswith("Fictional Broker ") for f in synthetic.FIRMS)


def test_scenarios_are_hypothetical(tmp_path, monkeypatch):
    monkeypatch.setattr(synthetic, "CSV_DIR", tmp_path)
    nodes = {"Instrument:ETF": {"inst:etf:S1": {"name": "Fund One"}}, "Instrument:Equity": {"inst:h:1": {}},
             "LegalEntity:Issuer": {"le:ISSUER0000000000001": {"name": "Issuer Co", "lei": "ISSUER0000000000001", "issuer_kind": "corporate"}},
             "Venue": {"mic:XNYS": {"mic": "XNYS", "country_code": "US", "kind": "exchange"}}}
    edges = {"LISTED_ON": [("Instrument", "inst:etf:S1", "Venue", "mic:XNYS", {"ticker": "ONE"})],
             "ISSUES": [("LegalEntity", "le:ISSUER0000000000001", "Instrument", "inst:h:1", {})],
             "HOLDS": [("Instrument", "inst:etf:S1", "Instrument", "inst:h:1", {"value_usd": 1.0})]}
    synthetic.generate_csvs(nodes, edges)
    n, _ = synthetic.build_synthetic({"ONE": "inst:etf:S1"}, set(nodes["Venue"]))
    assert n["Scenario"] and all(s["hypothetical"] and s["kind"].startswith("hypothetical_") and s["name"].startswith("What if")
                                 for s in n["Scenario"].values())
    assert all(o["root_symbol"].startswith("SYNOPT") for o in n["OptionChain"].values())


def test_schema_file_parses_and_indexes_the_group_flag():
    import pathlib

    from etl.helpers import statements
    root = pathlib.Path(__file__).resolve().parent.parent
    stmts = statements(root / "schema" / "marketstructure_kg.cypher")
    assert stmts and all(s.startswith("CREATE ") for s in stmts)
    assert "CREATE INDEX ON :LegalEntity(market_maker_group)" in stmts
    assert statements(root / "schema" / "marketstructure_post_load.cypher") == [
        "CREATE HIERARCHY INDEX corporate_tree ON ()-[:SUBSIDIARY_OF]->()"]
