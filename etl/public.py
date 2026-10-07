"""PUBLIC part of the graph — real data from licensed public sources, plus hand-cited official facts.

  GLEIF        the market maker's group and every subsidiary, with direct-parent links CC0
  GLEIF        ISIN-to-LEI mapping, to find the issuer of a holding                    CC0
  ISO MIC      the group's venues, the venues its ETFs list on, and their operators    free use; subset only
  SEC N-CEN    ETFs the group is authorised participant for, tickers, exchanges        public, redistributable
  SEC N-PORT   what the N largest of those ETFs hold, and who issued it                public, redistributable
  Typed in     regulators, NSCC/DTC clearing, the US T+1 rule, exchange codes,       official publications
               agency pool issuers, country names — each cited, checked_on CHECKED_ON
Reads data/raw/ (etl.download_data). Nothing here is made up.

The graph names no company: the group and its venues are loaded under a neutral name, "Market Maker"
(see neutral_name). Their LEIs and register numbers are real, so they still identify the firm if looked up.
"""
import collections
import csv
import hashlib
import io
import json
import pathlib
import re
import time
import zipfile

from etl.helpers import lei_ok, num, sec_date, tsv

RAW = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw"
GROUP_LEI = "5493002N1IVX6KHGYO08"
NEUTRAL_BRAND = "Market Maker"
# GLEIF gives these two entities a legal name in their local script only; neutral English names instead.
NEUTRAL_NAMES = {"254900EV40Z179CZNM83": "MARKET MAKER TRADING (SHANGHAI) CO., LTD.",
                 "254900SNXXNIBYY2AY62": "MARKET MAKER KOREA LLC"}
# The group's own venues get neutral MIC codes (their ISO codes spell the firm), keyed by neutral venue name.
NEUTRAL_MICS = {"MARKET MAKER CAPITAL, LLC": "MMKR", "MARKET MAKER EXECUTION SERVICES LLC": "MMES",
                "MARKET MAKER ATS": "MMAT", "MARKET MAKER FINANCIAL LTD": "MMFI", "MARKET MAKER NETHERLANDS B.V.": "MMNL"}
GENERIC_ACRONYM = "ATS"     # replaces a venue acronym of the group's own that is a product name, not its initials
# Entities the typed-in facts below are about, by LEI.
CAPITAL, OPTIONS, EXECUTION = "549300ZM16HMPEPNV857", "54930037TBFYG2SCBF25", "549300HXJLXCPDWAH070"
FINANCIAL, NETHERLANDS, HONG_KONG = "549300ZHEHX8M31RP142", "549300AE0DWETJDYFB29", "2549005H6FQFNNMWKR02"

DATASETS = {
    "ds:gleif-mm-tree": ("GLEIF market maker group tree", "GLEIF", f"https://api.gleif.org/api/v1/lei-records/{GROUP_LEI}", "CC0"),
    "ds:iso-mic": ("ISO 10383 MIC list (subset)", "ISO / SWIFT", "https://www.iso20022.org/sites/default/files/ISO10383_MIC/ISO10383_MIC.csv", "free use; no full republication"),
    "ds:sec-ncen-2026q1": ("SEC Form N-CEN data set 2026 Q1", "SEC", "https://www.sec.gov/data-research/sec-markets-data/form-n-cen-data-sets", "public, may be redistributed"),
    "ds:sec-ncen-2026q2": ("SEC Form N-CEN data set 2026 Q2", "SEC", "https://www.sec.gov/data-research/sec-markets-data/form-n-cen-data-sets", "public, may be redistributed"),
    "ds:sec-nport-2026q2": ("SEC Form N-PORT data set 2026 Q2", "SEC", "https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets", "public, may be redistributed"),
    "ds:typed-regulators": ("Regulator registrations, typed from official registers", "SEC, FCA, AFM, SFC", "https://register.fca.org.uk/s/", "facts cited from public registers"),
    "ds:typed-clearing": ("Clearing structure and membership, typed from DTCC", "DTCC", "https://www.dtcc.com/support/nscc-directories", "facts cited; directories not bulk-loaded"),
    "ds:typed-rules": ("Settlement rules and market maker disclosures", "SEC, the market maker", "https://www.sec.gov/files/rules/final/2023/34-96930.pdf", "official publications, cited"),
    "ds:gleif-isin-lei": ("GLEIF ISIN-to-LEI mapping", "GLEIF", "https://mapping.gleif.org/api/v2/isin-lei/latest", "CC0"),
    "ds:typed-agencies": ("Agency mortgage pools mapped to their issuers' GLEIF records", "GLEIF", "https://api.gleif.org/api/v1/lei-records", "facts cited from GLEIF records"),
}
CHECKED_ON = "2026-09-23"

# US and Canadian ISINs are built from a CUSIP ("US" + 9-character CUSIP + check digit), and CUSIPs are
# licensed by CUSIP Global Services. They are used only while loading (to find the issuer) and never
# stored: those instruments get an id hashed from the ISIN and no isin property.
CUSIP_ISIN_PREFIXES = ("US", "CA")
HASHED_ID_LEN = 16       # hex characters of SHA-256 kept in inst:h:<hash>


def instrument_id(isin):
    if isin.startswith(CUSIP_ISIN_PREFIXES):
        return "inst:h:" + hashlib.sha256(isin.encode()).hexdigest()[:HASHED_ID_LEN], None
    return f"inst:isin:{isin}", isin      # when the typed facts below were last checked against their sources

# N-PORT names agency mortgage pools ("Fannie Mae Pool") without an issuer LEI. Each agency's LEI and
# legal name were looked up in GLEIF (api.gleif.org lei-records, legal-name filter) on CHECKED_ON.
AGENCY_POOLS = [("FANNIE MAE", "B1V7KEBTPIMZEU4LTD58", "FEDERAL NATIONAL MORTGAGE ASSOCIATION"),
                ("FREDDIE MAC", "S6XOOCT0IEG5ABCC6L87", "Federal Home Loan Mortgage Corporation"),
                ("GINNIE MAE", "549300M8ZYFG0OCMTT87", "GOVERNMENT NATIONAL MORTGAGE ASSOCIATION")]

# Venues the ISO list files under category NSPD ("not specified") although they are exchanges:
# SEC-registered US national securities exchanges, and NSE India. Typed, not guessed.
EXCHANGE_MICS = {"XNYS", "ARCX", "XASE", "XCIS", "XCHI", "XNAS", "XNMS", "XNCM", "XNGS", "XBOS", "XPHL",
                 "BATS", "BATY", "EDGA", "EDGX", "XCBO", "CBSX", "IEXG", "MEMX", "EPRL", "LTSE", "XNSE"}

# ISO 3166-1 alpha-2 short names for the countries that can appear.
COUNTRY_NAMES = {"AE": "United Arab Emirates", "AU": "Australia", "BR": "Brazil", "CA": "Canada", "CH": "Switzerland",
                 "CN": "China", "DE": "Germany", "FR": "France", "GB": "United Kingdom", "HK": "Hong Kong", "IE": "Ireland",
                 "IN": "India", "JP": "Japan", "KR": "Korea, Republic of", "KY": "Cayman Islands", "LU": "Luxembourg",
                 "MU": "Mauritius", "NL": "Netherlands", "SG": "Singapore", "US": "United States",
                 "VG": "Virgin Islands (British)"}

# US equity exchanges whose trades NSCC clears (DTCC: "virtually all broker-to-broker equity ...
# transactions"), typed by hand rather than guessed from MIC category codes.
NSCC_EQUITY_MICS = {"XNYS", "ARCX", "XASE", "XNAS", "XNMS", "XNCM", "XNGS", "BATS", "BATY", "EDGA", "EDGX",
                    "CBSX", "XCBO", "IEXG", "MEMX", "EPRL", "XCHI", "XPHL", "XBOS", "LTSE"}
ISSUER_KIND = {"CORP": "corporate", "USGA": "agency", "USGSE": "agency", "UST": "sovereign", "NUSS": "sovereign",
               "MUN": "municipal", "RF": "fund", "PF": "fund"}
MATCH_RANK = {"nport_lei": 0, "gleif_isin": 1, "nport_name": 2, "agency_pool": 3, "name_only": 4}
VENUE_KIND = {"RMKT": "exchange", "MLTF": "mtf", "OTFS": "otf", "SINT": "systematic_internaliser", "ATSS": "ats"}


def neutral_namer(group_name):
    """Returns neutral(text): the group's brand (its GLEIF name less "GROUP, LLC") becomes NEUTRAL_BRAND in the
    same case, and names that start with the brand's initials (an "XY" in "XYCT HOLDINGS") start with "MM"."""
    brand = re.sub(r"\s*\bGROUP\b.*$", "", group_name, flags=re.IGNORECASE).strip()
    if not brand:
        raise ValueError(f"cannot derive a brand from the group's name {group_name!r}")
    initials = "".join(w[0] for w in brand.split()).upper()
    words = re.compile(re.escape(brand), re.IGNORECASE)
    caps = re.compile(rf"\b{re.escape(initials)}(?=[A-Z0-9]*\b)")
    swap = lambda m: NEUTRAL_BRAND.upper() if m.group().isupper() else NEUTRAL_BRAND
    return lambda text: caps.sub("MM", words.sub(swap, text)) if text else text


def neutral_venue(row, neutral, group_leis):
    """(mic, name, acronym) for one ISO MIC row. Other venues pass through unchanged; the group's own get a
    neutral name, its acronym through neutral() (or GENERIC_ACRONYM if that leaves it unchanged), and the
    NEUTRAL_MICS code for that name. Raises KeyError for a group venue NEUTRAL_MICS does not cover, so a new
    venue in a later MIC list can never be loaded under its real code."""
    mic, name, acr = row["MIC"], row["MARKET NAME-INSTITUTION DESCRIPTION"], row["ACRONYM"]
    if row["LEI"] not in group_leis:
        return mic, name, acr
    new_acr = neutral(acr)
    if acr and new_acr == acr:
        new_acr = GENERIC_ACRONYM
    name = neutral(name)
    if acr:
        name = re.sub(rf"\b{re.escape(acr)}\b", new_acr, name)
    if name not in NEUTRAL_MICS:
        raise KeyError(f"no neutral MIC code for the group's venue {name!r}: add it to NEUTRAL_MICS")
    return NEUTRAL_MICS[name], name, new_acr


def build_public(n_etfs=10):
    """Returns (nodes, edges, stats). nodes: labels -> id -> props; edges: rel -> [(from_label, from_id, to_label, to_id, props)]."""
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    nodes = collections.defaultdict(dict)
    edges = collections.defaultdict(list)
    stats = collections.Counter()
    for did, (name, pub, url, lic) in DATASETS.items():
        nodes["Dataset"][did] = {"id": did, "name": name, "publisher": pub, "url": url, "license": lic, "retrieved_at": now}

    # --- GLEIF: the market maker's group tree
    tree_file = RAW / "gleif" / "group_tree.json"
    if not tree_file.exists():
        raise FileNotFoundError(f"{tree_file} is missing: run python -m etl.download_data first")
    tree = json.loads(tree_file.read_text())
    extra, exceptions = set(tree.get("extra_leis", [])), tree.get("parent_exception", {})
    group = next((r for r in tree["records"] if r["id"] == GROUP_LEI), None)
    if group is None:
        raise ValueError(f"{tree_file} has no record for the group LEI {GROUP_LEI}: run etl.download_data --refresh")
    neutral = neutral_namer(group["attributes"]["entity"]["legalName"]["name"])
    group_leis = set()
    for rec in tree["records"]:
        lei, ent = rec["id"], rec["attributes"]["entity"]
        group_leis.add(lei)
        nodes["LegalEntity"][f"le:{lei}"] = {
            "id": f"le:{lei}", "lei": lei, "name": NEUTRAL_NAMES.get(lei) or neutral(ent["legalName"]["name"]),
            "country_code": (ent.get("legalAddress") or {}).get("country"),
            "legal_form": (ent.get("legalForm") or {}).get("id"), "entity_category": ent.get("category"),
            "status": ent.get("status"), "market_maker_group": True,
            # GLEIF lists the group as ultimate parent of its ultimate-children only; the extras report none
            "ultimate_parent_lei": None if lei == GROUP_LEI or lei in extra else GROUP_LEI,
            "parent_exception": exceptions.get(lei),        # why GLEIF has no direct parent: NO_LEI | NON_PUBLIC
            "source": "ds:gleif-mm-tree"}
    for child, parent in tree["direct_parent"].items():
        if parent in group_leis:
            edges["SUBSIDIARY_OF"].append(("LegalEntity", f"le:{child}", "LegalEntity", f"le:{parent}", {"source": "ds:gleif-mm-tree"}))
    stats["market_maker_entities"] = len(group_leis)

    # --- N-CEN: ETFs the group creates units for
    etfs, ap_rows, listings = {}, [], collections.defaultdict(set)
    for q in ("2026q1", "2026q2"):
        zf = zipfile.ZipFile(RAW / "sec" / f"{q}_ncen.zip")
        ap = [r for r in tsv(zf, "AUTHORIZED_PARTICIPANT") if r["PARTICIPANT_LEI"] in group_leis]
        fund_ids = {r["FUND_ID"] for r in ap}
        info = {r["FUND_ID"]: r for r in tsv(zf, "FUND_REPORTED_INFO", lambda r, ids=fund_ids: r["FUND_ID"] in ids)}
        subm = {r["ACCESSION_NUMBER"]: r for r in tsv(zf, "SUBMISSION")}
        for r in tsv(zf, "SECURITY_EXCHANGE", lambda r, ids=fund_ids: r["FUND_ID"] in ids):
            s = info.get(r["FUND_ID"], {}).get("SERIES_ID")
            if s and r["FUND_TICKER_SYMBOL"]:
                listings[s].add((r["FUND_EXCHANGE"].strip().upper(), r["FUND_TICKER_SYMBOL"].strip().upper()))
        for r in ap:
            f = info.get(r["FUND_ID"])
            if not f or f.get("IS_ETF") != "Y" or not f.get("SERIES_ID"):
                stats["ap_rows_not_etf_or_no_series"] += 1; continue
            period = sec_date(subm.get(f["ACCESSION_NUMBER"], {}).get("REPORT_ENDING_PERIOD", ""))
            etfs.setdefault(f["SERIES_ID"], {"name": f["FUND_NAME"], "series_lei": f.get("LEI")})
            ap_rows.append((r["PARTICIPANT_LEI"], f["SERIES_ID"], period, num(r["PURCHASE_VALUE"]), num(r["REDEEM_VALUE"]), f"ds:sec-ncen-{q}"))
    stats["etfs_market_maker_is_ap_for"] = len(etfs)

    # --- N-PORT: the N largest of those ETFs, and what they hold
    zf = zipfile.ZipFile(RAW / "sec" / "2026q2_nport.zip")
    subm = {r["ACCESSION_NUMBER"]: r["REPORT_DATE"] for r in tsv(zf, "SUBMISSION")}
    latest = {}
    for r in tsv(zf, "FUND_REPORTED_INFO", lambda r: r["SERIES_ID"] in etfs):
        d = subm.get(r["ACCESSION_NUMBER"], "")
        if r["SERIES_ID"] not in latest or d > latest[r["SERIES_ID"]][1]:
            latest[r["SERIES_ID"]] = (r["ACCESSION_NUMBER"], d, num(r["NET_ASSETS"]))
    stats["etfs_found_in_nport"] = len(latest)
    chosen = sorted(latest.items(), key=lambda kv: -(kv[1][2] or 0))[:n_etfs]
    acc_to_series = {v[0]: s for s, v in chosen}
    for s, (acc, d, na) in chosen:
        etfs[s].update({"net_assets_usd": na, "holdings_as_of": sec_date(d)})
    holdings = {r["HOLDING_ID"]: r for r in tsv(zf, "FUND_REPORTED_HOLDING", lambda r: r["ACCESSION_NUMBER"] in acc_to_series)}
    isin, ticker = {}, {}
    for r in tsv(zf, "IDENTIFIERS", lambda r: r["HOLDING_ID"] in holdings):
        if r["IDENTIFIER_ISIN"] and r["IDENTIFIER_ISIN"] != "N/A":
            isin.setdefault(r["HOLDING_ID"], r["IDENTIFIER_ISIN"].strip().upper())
        t = (r.get("IDENTIFIER_TICKER") or "").strip().upper()
        if t and t != "N/A":
            ticker.setdefault(r["HOLDING_ID"], t)
    debt = {r["HOLDING_ID"]: r for r in tsv(zf, "DEBT_SECURITY", lambda r: r["HOLDING_ID"] in holdings)}
    stats["holding_rows_read"] = len(holdings)

    # Issuer of each holding, first match wins; the ISSUES edge records which step matched:
    #   nport_lei   ISSUER_LEI in N-PORT
    #   gleif_isin  the holding's ISIN in GLEIF's ISIN-to-LEI file
    #   nport_name  the same issuer name carries one LEI elsewhere in these filings
    #   agency_pool an agency mortgage pool (AGENCY_POOLS)
    #   name_only   no LEI anywhere: an Issuer keyed by N-PORT's ISSUER_NAME, with no lei property
    want_isin = {isin[hid] for hid, h in holdings.items() if hid in isin and not lei_ok((h["ISSUER_LEI"] or "").strip().upper())}
    isin_lei = {}
    if want_isin:
        zf_map = zipfile.ZipFile(RAW / "gleif" / "isin_lei.zip")
        with zf_map.open(zf_map.namelist()[0]) as fh:
            for row in csv.reader(io.TextIOWrapper(fh, encoding="utf-8")):
                if row[1] in want_isin and lei_ok(row[0]): isin_lei[row[1]] = row[0]

    norm = lambda n: " ".join((n or "").upper().replace(",", "").replace(".", "").split())
    name_leis = collections.defaultdict(set)
    for h in holdings.values():
        lei = (h["ISSUER_LEI"] or "").strip().upper()
        if lei_ok(lei): name_leis[norm(h["ISSUER_NAME"])].add(lei)

    def resolve(h, code):
        lei = (h["ISSUER_LEI"] or "").strip().upper()
        if lei_ok(lei): return f"le:{lei}", lei, h["ISSUER_NAME"], "nport_lei", "ds:sec-nport-2026q2"
        if code in isin_lei: return f"le:{isin_lei[code]}", isin_lei[code], h["ISSUER_NAME"], "gleif_isin", "ds:gleif-isin-lei"
        name = (h["ISSUER_NAME"] or "").strip()
        if len(name_leis.get(norm(name), ())) == 1:
            lei = next(iter(name_leis[norm(name)]))
            return f"le:{lei}", lei, name, "nport_name", "ds:sec-nport-2026q2"
        for prefix, alei, aname in AGENCY_POOLS:
            if name.upper().startswith(prefix): return f"le:{alei}", alei, aname, "agency_pool", "ds:typed-agencies"
        if name and name.upper() != "N/A":
            return "le:name:" + re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_"), None, name, "name_only", "ds:sec-nport-2026q2"
        return None

    agg, issuer_of = {}, {}
    for hid, h in holdings.items():
        code = isin.get(hid)
        if not code:
            stats["holdings_skipped_no_isin"] += 1; continue
        iid, stored_isin = instrument_id(code)
        cat = (h["ASSET_CAT"] or "").upper()
        labels = "Instrument:Equity" if cat in ("EC", "EP") else "Instrument:Bond" if cat == "DBT" or cat.startswith("ABS") else "Instrument"
        dsec = debt.get(hid, {})
        rate = num(dsec.get("ANNUALIZED_RATE"))
        nodes[labels].setdefault(iid, {
            "id": iid, "isin": stored_isin, "ticker": ticker.get(hid), "name": h["ISSUER_TITLE"] or h["ISSUER_NAME"],
            "asset_class": "equity" if cat in ("EC", "EP") else "fixed_income" if labels == "Instrument:Bond" else "other",
            "instrument_type": cat, "currency": h["CURRENCY_CODE"], "country_code": h["INVESTMENT_COUNTRY"],
            "coupon": rate / 100 if rate is not None else None, "maturity_date": sec_date(dsec.get("MATURITY_DATE")),
            "source": "ds:sec-nport-2026q2"})
        series = acc_to_series[h["ACCESSION_NUMBER"]]
        a = agg.setdefault((series, iid), {"weight": 0.0, "value_usd": 0.0, "balance": 0.0})
        a["weight"] += (num(h["PERCENTAGE"]) or 0) / 100
        a["value_usd"] += num(h["CURRENCY_VALUE"]) or 0
        a["balance"] += num(h["BALANCE"]) or 0
        r = resolve(h, code)
        if not r:
            stats["holdings_no_issuer"] += 1; continue
        # funds can report one security differently; keep one issuer per instrument, the strongest match
        if iid not in issuer_of or MATCH_RANK[r[3]] < MATCH_RANK[issuer_of[iid][0][3]]:
            issuer_of[iid] = (r, (h["ISSUER_TYPE"] or "").upper())
    for iid, ((le, lei, name, how, src), itype) in issuer_of.items():
        stats[f"instruments_issuer_by:{how}"] += 1
        if le not in nodes["LegalEntity:Issuer"] and le not in nodes["LegalEntity"]:
            nodes["LegalEntity:Issuer"][le] = {"id": le, "lei": lei, "name": name,
                                               "issuer_kind": ISSUER_KIND.get(itype, "other"), "source": src}
        edges["ISSUES"].append(("LegalEntity", le, "Instrument", iid, {"match": how, "source": src}))
    for (series, iid), a in agg.items():
        edges["HOLDS"].append(("Instrument", f"inst:etf:{series}", "Instrument", iid,
                               {"as_of": etfs[series]["holdings_as_of"], "weight": round(a["weight"], 8),
                                "value_usd": round(a["value_usd"], 2), "balance": a["balance"], "source": "ds:sec-nport-2026q2"}))

    for s, e in etfs.items():
        nodes["Instrument:ETF"][f"inst:etf:{s}"] = {
            "id": f"inst:etf:{s}", "name": e["name"], "series_id": s, "series_lei": e.get("series_lei"),
            "asset_class": "equity", "instrument_type": "etf", "net_assets_usd": e.get("net_assets_usd"),
            "holdings_as_of": e.get("holdings_as_of"), "source": "ds:sec-ncen-2026q2"}
    seen = set()
    for lei, s, period, buy, sell, src in ap_rows:
        if (lei, s, period) in seen: continue
        seen.add((lei, s, period))
        edges["AUTHORIZED_PARTICIPANT_FOR"].append(("LegalEntity", f"le:{lei}", "Instrument", f"inst:etf:{s}",
                                                    {"period": period, "purchase_value_usd": buy, "redeem_value_usd": sell, "source": src}))
    ap_leis = {r[0] for r in ap_rows}

    # --- ISO MIC: only the venues the graph uses (the full list may not be republished)
    with open(RAW / "mic" / "ISO10383_MIC.csv", encoding="utf-8-sig") as fh:
        mic = {r["MIC"]: r for r in csv.DictReader(fh)}
    wanted = {m for m, r in mic.items() if r["LEI"] in group_leis}
    for s, pairs in listings.items():
        if s in etfs:
            wanted |= {m for m, _ in pairs if m in mic and mic[m]["STATUS"] != "EXPIRED"}
            stats["listing_codes_not_in_mic_list"] += sum(1 for m, _ in pairs if m not in mic)
    wanted |= {mic[m]["OPERATING MIC"] for m in list(wanted) if mic[m]["OPERATING MIC"] in mic}
    # the group's own venues are loaded under neutral codes and names (neutral_venue)
    code, venue_name, acronym = {}, {}, {}
    for m in wanted:
        code[m], venue_name[m], acronym[m] = neutral_venue(mic[m], neutral, group_leis)
    for m in sorted(wanted, key=code.get):
        r, c, op = mic[m], code[m], code.get(mic[m]["OPERATING MIC"], mic[m]["OPERATING MIC"])
        nodes["Venue"][f"mic:{c}"] = {"id": f"mic:{c}", "mic": c, "operating_mic": op,
                                      "name": venue_name[m], "acronym": acronym[m],
                                      "market_category": r["MARKET CATEGORY CODE"],
                                      "kind": "single_dealer_platform" if r["LEI"] in group_leis and r["MARKET CATEGORY CODE"] != "SINT"
                                      else "exchange" if m in EXCHANGE_MICS
                                      else VENUE_KIND.get(r["MARKET CATEGORY CODE"], "other"),
                                      "lei": r["LEI"], "country_code": r["ISO COUNTRY CODE (ISO 3166)"],
                                      "city": r["CITY"], "status": r["STATUS"], "source": "ds:iso-mic"}
        if r["OPERATING MIC"] != m and r["OPERATING MIC"] in wanted:
            edges["SEGMENT_OF"].append(("Venue", f"mic:{c}", "Venue", f"mic:{op}", {"source": "ds:iso-mic"}))
        if lei_ok(r["LEI"]):
            le = f"le:{r['LEI']}"
            if le not in nodes["LegalEntity"] and le not in nodes["LegalEntity:Issuer"]:
                nodes["LegalEntity"][le] = {"id": le, "lei": r["LEI"], "name": r["LEGAL ENTITY NAME"] or venue_name[m],
                                            "country_code": r["ISO COUNTRY CODE (ISO 3166)"], "source": "ds:iso-mic"}
            edges["OPERATED_BY"].append(("Venue", f"mic:{c}", "LegalEntity", le, {"source": "ds:iso-mic"}))
    for s, pairs in listings.items():
        if s not in etfs: continue
        for m, ticker in sorted(pairs):
            if m in code:
                edges["LISTED_ON"].append(("Instrument", f"inst:etf:{s}", "Venue", f"mic:{code[m]}",
                                           {"ticker": ticker, "primary": len(pairs) == 1, "source": "ds:sec-ncen-2026q2"}))

    # --- Countries (ISO codes as published)
    countries = {v.get("country_code") for grp in ("LegalEntity", "Venue") for v in nodes[grp].values()} - {None, ""}
    for c in sorted(countries):
        nodes["Country"][f"country:{c}"] = {"id": f"country:{c}", "iso2": c, "name": COUNTRY_NAMES.get(c, c), "source": "ds:iso-mic"}
    for k, v in nodes["LegalEntity"].items():
        if v.get("country_code") in countries and v.get("source") == "ds:gleif-mm-tree":
            edges["DOMICILED_IN"].append(("LegalEntity", k, "Country", f"country:{v['country_code']}", {"source": "ds:gleif-mm-tree"}))
    for k, v in nodes["Venue"].items():
        if v.get("country_code") in countries:
            edges["LOCATED_IN"].append(("Venue", k, "Country", f"country:{v['country_code']}", {"source": "ds:iso-mic"}))

    # --- Typed-in facts, each from an official source
    regs = {"reg:sec": ("US Securities and Exchange Commission", "US", "https://www.sec.gov/"),
            "reg:fca": ("Financial Conduct Authority", "GB", "https://register.fca.org.uk/s/"),
            "reg:afm": ("Autoriteit Financiele Markten", "NL", "https://www.afm.nl/"),
            "reg:sfc": ("Securities and Futures Commission", "HK", "https://apps.sfc.hk/publicregWeb/")}
    for rid, (n, cc, url) in regs.items():
        nodes["Regulator"][rid] = {"id": rid, "name": n, "country_code": cc, "url": url, "source": "ds:typed-regulators"}
    reg_facts = [(CAPITAL, "reg:sec", {"licence": "broker-dealer", "register_id": "8-52275"}),
                 (OPTIONS, "reg:sec", {"licence": "broker-dealer", "register_id": "8-66813"}),
                 (EXECUTION, "reg:sec", {"licence": "broker-dealer", "register_id": "8-69254"}),
                 (FINANCIAL, "reg:fca", {"licence": "investment firm", "register_id": "486546", "since": "2009-05-01"}),
                 (NETHERLANDS, "reg:afm", {"licence": "dealing on own account", "since": "2019-03-25"}),
                 (HONG_KONG, "reg:sfc", {"licence": "Type 1 and 2", "register_id": "BAL548", "since": "2013-07-26"})]
    for lei, rid, p in reg_facts:
        if lei in group_leis: edges["REGULATED_BY"].append(("LegalEntity", f"le:{lei}", "Regulator", rid, {**p, "source": "ds:typed-regulators"}))
        else: stats[f"regulator_fact_unmatched:{lei}"] += 1
    nodes["LegalEntity:ClearingHouse"]["ent:nscc"] = {"id": "ent:nscc", "name": "National Securities Clearing Corporation", "ccp_code": "NSCC", "country_code": "US", "source": "ds:typed-clearing"}
    nodes["LegalEntity:Depository"]["ent:dtc"] = {"id": "ent:dtc", "name": "The Depository Trust Company", "csd_code": "DTC", "country_code": "US", "source": "ds:typed-clearing"}
    edges["SETTLES_AT"].append(("LegalEntity", "ent:nscc", "LegalEntity", "ent:dtc", {"asset_class": "equity", "source": "ds:typed-clearing"}))
    for k, v in nodes["Venue"].items():
        if v["mic"] in NSCC_EQUITY_MICS:
            edges["CLEARS_VIA"].append(("Venue", k, "LegalEntity", "ent:nscc", {"asset_class": "equity", "source": "ds:typed-clearing"}))
    for lei in (CAPITAL, EXECUTION):
        if lei in group_leis: edges["MEMBER_OF"].append(("LegalEntity", f"le:{lei}", "LegalEntity", "ent:nscc", {"membership_type": "participant", "source": "ds:typed-clearing"}))
    nodes["Document"]["doc:sec-34-96930"] = {"id": "doc:sec-34-96930", "title": "Shortening the Securities Transaction Settlement Cycle",
                                             "url": "https://www.sec.gov/files/rules/final/2023/34-96930.pdf", "publisher": "SEC", "source": "ds:typed-rules"}
    # the group's ATS client disclosures, kept without its link (the link names the firm)
    nodes["Document"]["doc:mm-ats-client-disclosures"] = {"id": "doc:mm-ats-client-disclosures", "title": "ATS Client Disclosures",
                                                          "publisher": "The market maker", "source": "ds:typed-rules"}
    nodes["Convention"]["conv:us-settlement-cycle"] = {"id": "conv:us-settlement-cycle", "kind": "settlement_cycle", "market": "US",
                                                       "value": "T+1", "effective_from": "2024-05-28", "source": "ds:typed-rules"}
    if "country:US" in nodes["Country"]:
        edges["APPLIES_TO"].append(("Convention", "conv:us-settlement-cycle", "Country", "country:US", {"source": "ds:typed-rules"}))
    edges["SOURCED_FROM"].append(("Convention", "conv:us-settlement-cycle", "Document", "doc:sec-34-96930",
                                  {"quote": "compliance date of May 28, 2024", "source": "ds:typed-rules"}))

    # the group's entities that act as authorised participants are counterparties
    for lei in ap_leis:
        k = f"le:{lei}"
        if k in nodes["LegalEntity"]:
            nodes["LegalEntity:Counterparty"][k] = {**nodes["LegalEntity"].pop(k), "counterparty_kind": "market_maker"}
    for rows in nodes.values():
        for p in rows.values():
            if p.get("source", "").startswith("ds:typed-"): p["checked_on"] = CHECKED_ON
    for es in edges.values():
        for e in es:
            if e[4].get("source", "").startswith("ds:typed-"): e[4]["checked_on"] = CHECKED_ON
    stats["unnamed_countries"] = sum(1 for c in countries if c not in COUNTRY_NAMES)
    stats["etfs_with_holdings"] = len(chosen)
    return nodes, edges, stats
