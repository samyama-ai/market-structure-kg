"""The graph names no company: neutral_namer, neutral_venue and the fixed neutral tables in etl/public.py.

Uses a fictional group, "ACME TRADING GROUP, LLC" (brand "ACME TRADING", initials "AT")."""
import pytest

from etl import public
from etl.public import NEUTRAL_MICS, NEUTRAL_NAMES, neutral_namer, neutral_venue

neutral = neutral_namer("ACME TRADING GROUP, LLC")


@pytest.mark.parametrize("given, want", [
    ("ACME TRADING CAPITAL, LLC", "MARKET MAKER CAPITAL, LLC"),          # upper case stays upper case
    ("Acme Trading Asia Limited", "Market Maker Asia Limited"),          # any other case becomes title case
    ("acme trading europe b.v.", "Market Maker europe b.v."),
    ("ATCT HOLDINGS, LLC", "MMCT HOLDINGS, LLC"),                        # initials prefix
    ("ATI2 INVESTMENTS PRIVATE LIMITED", "MMI2 INVESTMENTS PRIVATE LIMITED"),
    ("ATF", "MMF"),                                                      # an acronym made of the initials
    ("Leonard Street Holdings GP, LLC", "Leonard Street Holdings GP, LLC"),  # no brand: unchanged
    ("", ""),
    (None, None),
])
def test_neutral_namer(given, want):
    assert neutral(given) == want


def test_neutral_namer_needs_a_brand():
    with pytest.raises(ValueError):
        neutral_namer("GROUP, LLC")


def test_brand_with_regex_characters_is_matched_literally():
    n = neutral_namer("A.B. (HOLD) GROUP, LLC")
    assert n("A.B. (HOLD) CAPITAL") == "MARKET MAKER CAPITAL"
    assert n("AXB HOLD CAPITAL") == "AXB HOLD CAPITAL"


def mic_row(mic, name, acronym, lei):
    return {"MIC": mic, "MARKET NAME-INSTITUTION DESCRIPTION": name, "ACRONYM": acronym, "LEI": lei}


def test_other_venues_pass_through():
    assert neutral_venue(mic_row("XNYS", "NEW YORK STOCK EXCHANGE, INC.", "NYSE", "LEI1"), neutral, {"GROUPLEI"}) == \
        ("XNYS", "NEW YORK STOCK EXCHANGE, INC.", "NYSE")


def test_group_venues_get_neutral_code_name_and_acronym(monkeypatch):
    monkeypatch.setattr(public, "NEUTRAL_MICS", {"MARKET MAKER FINANCIAL LTD": "MMFI", "MARKET MAKER ATS": "MMAT",
                                                 "MARKET MAKER CAPITAL, LLC": "MMKR"})
    leis = {"GROUPLEI"}
    assert neutral_venue(mic_row("ATSI", "ACME TRADING FINANCIAL LTD", "ATF", "GROUPLEI"), neutral, leis) == \
        ("MMFI", "MARKET MAKER FINANCIAL LTD", "MMF")
    # a product acronym (not the initials) becomes the generic one, in the name too
    assert neutral_venue(mic_row("ATQX", "ACME TRADING QX", "QX", "GROUPLEI"), neutral, leis) == \
        ("MMAT", "MARKET MAKER ATS", public.GENERIC_ACRONYM)
    assert neutral_venue(mic_row("ACTR", "ACME TRADING CAPITAL, LLC", "", "GROUPLEI"), neutral, leis) == \
        ("MMKR", "MARKET MAKER CAPITAL, LLC", "")


def test_unknown_group_venue_is_refused_not_loaded_under_its_real_code(monkeypatch):
    monkeypatch.setattr(public, "NEUTRAL_MICS", {})
    with pytest.raises(KeyError, match="NEUTRAL_MICS"):
        neutral_venue(mic_row("ATNW", "ACME TRADING NEW VENUE", "", "GROUPLEI"), neutral, {"GROUPLEI"})


def test_neutral_tables_are_neutral():
    assert all(code.startswith("MM") and len(code) == 4 for code in NEUTRAL_MICS.values())
    assert len(set(NEUTRAL_MICS.values())) == len(NEUTRAL_MICS)
    assert all(name.startswith("MARKET MAKER") for name in [*NEUTRAL_MICS, *NEUTRAL_NAMES.values()])
    assert all(name.isascii() for name in NEUTRAL_NAMES.values())


def test_build_public_needs_the_downloaded_tree(tmp_path, monkeypatch):
    monkeypatch.setattr(public, "RAW", tmp_path)
    with pytest.raises(FileNotFoundError, match="etl.download_data"):
        public.build_public()


def test_build_public_needs_the_group_record(tmp_path, monkeypatch):
    (tmp_path / "gleif").mkdir()
    (tmp_path / "gleif" / "group_tree.json").write_text('{"records": [], "direct_parent": {}}')
    monkeypatch.setattr(public, "RAW", tmp_path)
    with pytest.raises(ValueError, match="group LEI"):
        public.build_public()


def test_hashed_instrument_id_length():
    iid, isin = public.instrument_id("US0378331005")
    assert isin is None and len(iid) == len("inst:h:") + public.HASHED_ID_LEN
