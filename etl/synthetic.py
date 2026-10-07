"""SYNTHETIC part of the graph — made-up data for every source that cannot be licensed.

Step 1, generate_csvs(): write data/synthetic_csv/*.csv. Where a real source exists but cannot be
licensed, the file keeps that source's fields, so a licensed copy can be dropped in later.

Three rules keep synthetic data from reading as a false fact about a real party:
  - facts about firms (market making, trading, guarantees, clearing membership, accounts, alerts) use
    obviously fictional firms only ("Fictional Broker A" ...), never the market maker or any real name;
  - events that would touch a real issuer or a real venue (a downgrade, a halt) are hypothetical
    Scenario nodes ("what if ..."), with no agency, no rating history and no dates;
  - synthetic option chains carry fictional roots (SYNOPT...) and say "synthetic" in their name.

  file                          replaces                                  why
  occ_option_series.csv         OCC listing download (OS, US, SN, EXCH)   needs OCC written consent
  stress_scenarios.csv          (replaces NRSRO 17g-7 ratings and outage  ratings: Moody's forbids reuse; outage
                                history) hypothetical what-ifs            history is private
  clearing_members.csv          DTCC / NSCC member directory              terms forbid compiling a database
  cboe_lmm.csv                  Cboe BZX lead-market-maker list           personal, non-commercial use only
  counterparty_trades.csv       (no public source)                        bilateral trading is private
  counterparty_guarantees.csv   (no public source)                        private
  infrastructure.csv            (no public source)                        venues' internal systems
  accounts.csv, transactions.csv, alerts.csv, alert_links.csv
                                (no public source)                        surveillance data is private

Step 2, build_synthetic(): read the CSVs into nodes and edges, every one marked synthetic: true.
"""
import collections
import csv
import pathlib
import random
import string

CSV_DIR = pathlib.Path(__file__).resolve().parent.parent / "data" / "synthetic_csv"
AS_OF = "2026-09-23"
# Obviously fictional: an earlier set of plausible names ("Northgate Securities", "Harbor Point Trading")
# turned out to belong to real firms, which a synthetic surveillance alert must never name.
FIRMS = [f"Fictional Broker {c}" for c in "ABCDEFGH"]
DATASETS = {
    "ds:synthetic-occ": ("Synthetic option chains (OCC listing layout)", "occ_option_series.csv"),
    "ds:synthetic-scenarios": ("Hypothetical stress scenarios (what-if downgrades and outages)", "stress_scenarios.csv"),
    "ds:synthetic-clearing-members": ("Synthetic NSCC members (fictional firms)", "clearing_members.csv"),
    "ds:synthetic-lmm": ("Synthetic lead market makers (Cboe BZX LMM layout)", "cboe_lmm.csv"),
    "ds:synthetic-counterparty": ("Synthetic bilateral trading and guarantees", "counterparty_trades.csv, counterparty_guarantees.csv"),
    "ds:synthetic-infra": ("Synthetic market infrastructure (dependencies)", "infrastructure.csv"),
    "ds:synthetic-surveillance": ("Synthetic accounts, transactions and alerts", "accounts.csv, transactions.csv, alerts.csv, alert_links.csv"),
}


def _write(name, rows):
    CSV_DIR.mkdir(parents=True, exist_ok=True)
    with open(CSV_DIR / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"  {name:28} {len(rows):>5} rows")


def _read(name):
    with open(CSV_DIR / name, encoding="utf-8") as f: return list(csv.DictReader(f))


def generate_csvs(nodes, edges, seed=20260923):
    """nodes/edges: the public graph from etl.public.build_public — used only to pick real anchors."""
    rng = random.Random(seed)
    fake_lei = lambda: "SYN0" + "".join(rng.choices(string.ascii_uppercase + string.digits, k=14)) + f"{rng.randint(10, 99)}"
    etf_names = {k: v["name"] for k, v in nodes["Instrument:ETF"].items()}
    tickers = sorted({(e[4]["ticker"], etf_names[e[1]]) for e in edges["LISTED_ON"] if e[1] in etf_names})
    issuer_of = {e[3]: e[1] for e in edges["ISSUES"]}
    value = collections.Counter()
    for e in edges["HOLDS"]:
        if e[3] in issuer_of: value[issuer_of[e[3]]] += e[4]["value_usd"]
    corp = nodes["LegalEntity:Issuer"]
    issuers = [corp[k] for k, _ in value.most_common() if corp[k]["issuer_kind"] == "corporate" and corp[k].get("lei")][:60]
    us_venues = sorted(v["mic"] for v in nodes["Venue"].values() if v["country_code"] == "US" and v["kind"] in ("exchange", "other"))
    held_equities = sorted({e[3] for e in edges["HOLDS"] if e[3] in nodes["Instrument:Equity"]})[:40]

    # OCC: option root -> underlying -> name -> exchanges (MICs)
    _write("occ_option_series.csv", [{"OS": f"SYNOPT{i:04d}", "US": t, "SN": f"Synthetic option chain on {n}",
                                      "EXCH": " ".join(sorted(rng.sample(us_venues, rng.randint(1, min(4, len(us_venues))))))}
                                     for i, (t, n) in enumerate(rng.sample(tickers, min(400, len(tickers))), 1)])
    # hypothetical downgrade scenarios on the most-held real issuers: "what if", never "happened"
    scenarios = [{"id": f"scn:dg-{i:02d}", "kind": "hypothetical_downgrade", "target_id": f"le:{iss['lei']}",
                  "name": f"What if {iss['name']} were downgraded {n} notch{'es' if n > 1 else ''}", "notches": n,
                  "severity": "high" if n > 1 else "medium"}
                 for i, (iss, n) in enumerate(((iss, rng.choice([1, 1, 2, 3])) for iss in issuers[:30]), 1)]
    # NSCC member directory — fictional firms
    members = [{"clearing_house": "NSCC", "participant_number": str(9000 + i), "participant_name": f, "lei": fake_lei(),
                "membership_type": rng.choice(["full", "full", "correspondent"])} for i, f in enumerate(FIRMS)]
    _write("clearing_members.csv", members)
    # Cboe BZX LMM list
    _write("cboe_lmm.csv", [{"issuer": n.split(" ")[0].title(), "symbol": t, "security_name": n,
                             "lmm": rng.choice(FIRMS[:4]), "asset_class": "ETP"} for t, n in rng.sample(tickers, min(40, len(tickers)))])
    # bilateral trading and guarantees between fictional firms
    parties = [(m["participant_name"], m["lei"]) for m in members]
    pairs = sorted({tuple(rng.sample(parties, 2)) for _ in range(20)})
    _write("counterparty_trades.csv", [{"from_lei": a[1], "from_name": a[0], "to_lei": b[1], "to_name": b[0], "period": "2026-Q2",
                                        "trade_count": rng.randint(50, 5000), "gross_notional_usd": float(rng.randint(10, 900)) * 1e6} for a, b in pairs])
    _write("counterparty_guarantees.csv", [{"guarantor_lei": a[1], "guarantor_name": a[0], "beneficiary_lei": b[1], "beneficiary_name": b[0],
                                            "amount": float(rng.randint(5, 200)) * 1e6, "currency": "USD"} for a, b in pairs[:5]])
    # market infrastructure and what depends on it
    infra = [{"id": f"infra:{m.lower()}-me", "kind": "matching_engine", "name": f"{m} matching engine", "used_by": f"mic:{m}", "criticality": "high"} for m in us_venues]
    infra += [{"id": "infra:nscc-cns", "kind": "clearing_system", "name": "NSCC netting system", "used_by": "ent:nscc", "criticality": "high"},
              {"id": "infra:dtc-settle", "kind": "settlement_system", "name": "DTC settlement system", "used_by": "ent:dtc", "criticality": "high"},
              {"id": "infra:sip-feed", "kind": "market_data_feed", "name": "Consolidated market data feed", "used_by": "", "criticality": "medium"},
              {"id": "infra:nj-dc", "kind": "data_centre", "name": "New Jersey data centre", "used_by": "", "criticality": "high"}]
    _write("infrastructure.csv", infra)
    kinds = {"matching_engine": "hypothetical_venue_halt", "clearing_system": "hypothetical_ccp_disruption",
             "settlement_system": "hypothetical_settlement_delay", "market_data_feed": "hypothetical_feed_outage",
             "data_centre": "hypothetical_site_outage"}
    for i, x in enumerate(rng.sample(infra, min(8, len(infra))), 1):
        scenarios.append({"id": f"scn:out-{i:02d}", "kind": kinds[x["kind"]], "target_id": x["id"],
                          "name": f"What if the {x['name']} went down", "notches": "", "severity": rng.choice(["medium", "high"])})
    _write("stress_scenarios.csv", scenarios)

    # surveillance: accounts at fictional firms, two planted patterns plus background activity
    accounts = [{"id": f"acct:{i:02d}", "kind": "trading", "opened_at": "2025-06-01", "held_by_lei": members[(i - 1) % len(members)]["lei"]} for i in range(1, 25)]
    _write("accounts.csv", accounts)
    acct = [a["id"] for a in accounts]
    txns = []
    def txn(src, dst, amount, day, kind="transfer", inst="", venue=""):
        t = {"id": f"txn:{len(txns) + 1:03d}", "kind": kind, "from_account": src, "to_account": dst, "amount": float(amount), "currency": "USD",
             "qty": float(rng.randrange(100, 900)) if kind == "trade" else "", "price": round(rng.uniform(20, 300), 2) if kind == "trade" else "",
             "instrument": inst, "venue": venue, "ts": f"2026-09-{day:02d}T1{len(txns) % 9}:00:00Z"}
        txns.append(t); return t["id"]
    circle = [txn(acct[i], acct[(i + 1) % 4], 4_000_000 - i * 25_000, 3 + i) for i in range(4)]
    chain = acct[6:11]
    layering = [txn(chain[i], chain[i + 1], 2_500_000 / (i + 1), 6 + i) for i in range(4)]
    for _ in range(90):
        a, b = rng.sample(acct, 2)
        kind = rng.choice(["transfer", "trade"])
        txn(a, b, rng.randrange(50_000, 900_000), rng.randrange(1, 20), kind,
            rng.choice(held_equities) if kind == "trade" and held_equities else "", f"mic:{rng.choice(us_venues)}" if kind == "trade" else "")
    _write("transactions.csv", txns)
    _write("alerts.csv", [{"id": "alert:1", "pattern": "circular_flow", "score": 0.91, "created_at": "2026-09-20T09:00:00Z", "status": "open"},
                          {"id": "alert:2", "pattern": "layering", "score": 0.78, "created_at": "2026-09-20T09:05:00Z", "status": "open"}])
    links = [{"alert": "alert:1", "link": "EVIDENCE", "target": t, "value": n} for n, t in enumerate(circle, 1)]
    links += [{"alert": "alert:2", "link": "EVIDENCE", "target": t, "value": n} for n, t in enumerate(layering, 1)]
    links += [{"alert": "alert:1", "link": "INVOLVES", "target": a, "value": "origin" if n == 0 else "intermediary"} for n, a in enumerate(acct[:4])]
    links += [{"alert": "alert:2", "link": "INVOLVES", "target": a, "value": "origin" if n == 0 else "sink" if n == len(chain) - 1 else "intermediary"}
              for n, a in enumerate(chain)]
    _write("alert_links.csv", links)


def build_synthetic(etf_by_ticker, venue_ids):
    """Read the CSVs. etf_by_ticker: ticker -> ETF node id; venue_ids: set of Venue ids in the public graph."""
    nodes, edges = collections.defaultdict(dict), collections.defaultdict(list)
    S = {"synthetic": True}
    node = lambda labels, p: nodes[labels].__setitem__(p["id"], {**p, **S})
    edge = lambda rel, fl, fi, tl, ti, p: edges[rel].append((fl, fi, tl, ti, {**p, **S}))
    for did, (name, files) in DATASETS.items():
        node("Dataset", {"id": did, "name": name, "publisher": "Samyama (generated)", "url": f"data/synthetic_csv/{files}",
                         "license": "synthetic — generated, not real data", "retrieved_at": AS_OF})

    for r in _read("occ_option_series.csv"):
        oid, src = f"opt:{r['OS']}", "ds:synthetic-occ"
        node("OptionChain", {"id": oid, "root_symbol": r["OS"], "underlying_symbol": r["US"], "name": r["SN"], "as_of": AS_OF, "source": src})
        if r["US"] in etf_by_ticker:
            edge("REFERENCES", "OptionChain", oid, "Instrument", etf_by_ticker[r["US"]], {"as_of": AS_OF, "source": src})
        for m in r["EXCH"].split():
            if f"mic:{m}" in venue_ids:
                edge("LISTED_ON", "OptionChain", oid, "Venue", f"mic:{m}", {"ticker": r["OS"], "as_of": AS_OF, "source": src})

    for r in _read("stress_scenarios.csv"):
        src = "ds:synthetic-scenarios"
        node("Scenario", {"id": r["id"], "kind": r["kind"], "name": r["name"], "severity": r["severity"],
                          "notches": int(r["notches"]) if r["notches"] else None, "hypothetical": True, "source": src})
        target_label = "Infrastructure" if r["target_id"].startswith("infra:") else "LegalEntity"
        edge("AFFECTS", "Scenario", r["id"], target_label, r["target_id"], {"source": src})

    firm_id = {}
    for r in _read("clearing_members.csv"):
        le, src = f"le:{r['lei']}", "ds:synthetic-clearing-members"
        firm_id[r["participant_name"]] = le
        node("LegalEntity:Counterparty", {"id": le, "lei": r["lei"], "name": r["participant_name"], "country_code": "US",
                                          "counterparty_kind": "broker_dealer", "source": src})
        edge("MEMBER_OF", "LegalEntity", le, "LegalEntity", "ent:nscc",
             {"membership_type": r["membership_type"], "participant_number": r["participant_number"], "source": src})
    for r in _read("cboe_lmm.csv"):
        if r["symbol"] in etf_by_ticker and r["lmm"] in firm_id:
            edge("MARKET_MAKER_FOR", "LegalEntity", firm_id[r["lmm"]], "Instrument", etf_by_ticker[r["symbol"]],
                 {"venue_mic": "BATS", "role": "lead_market_maker", "as_of": AS_OF, "source": "ds:synthetic-lmm"})
    for r in _read("counterparty_trades.csv"):
        edge("TRANSACTS_WITH", "LegalEntity", f"le:{r['from_lei']}", "LegalEntity", f"le:{r['to_lei']}",
             {"period": r["period"], "trade_count": int(r["trade_count"]), "gross_notional_usd": float(r["gross_notional_usd"]), "source": "ds:synthetic-counterparty"})
    for r in _read("counterparty_guarantees.csv"):
        edge("GUARANTEES", "LegalEntity", f"le:{r['guarantor_lei']}", "LegalEntity", f"le:{r['beneficiary_lei']}",
             {"amount": float(r["amount"]), "currency": r["currency"], "source": "ds:synthetic-counterparty"})

    for r in _read("infrastructure.csv"):
        node("Infrastructure", {"id": r["id"], "kind": r["kind"], "name": r["name"], "source": "ds:synthetic-infra"})
        if r["used_by"]:
            edge("DEPENDS_ON", "Venue" if r["used_by"].startswith("mic:") else "LegalEntity", r["used_by"], "Infrastructure", r["id"],
                 {"criticality": r["criticality"], "source": "ds:synthetic-infra"})

    src = "ds:synthetic-surveillance"
    for r in _read("accounts.csv"):
        node("Account", {"id": r["id"], "kind": r["kind"], "opened_at": r["opened_at"], "source": src})
        edge("HELD_BY", "Account", r["id"], "LegalEntity", f"le:{r['held_by_lei']}", {"source": src})
    for r in _read("transactions.csv"):
        node("Transaction", {"id": r["id"], "kind": r["kind"], "amount": float(r["amount"]), "currency": r["currency"],
                             "qty": float(r["qty"]) if r["qty"] else None, "price": float(r["price"]) if r["price"] else None, "ts": r["ts"], "source": src})
        edge("FROM_ACCOUNT", "Transaction", r["id"], "Account", r["from_account"], {"source": src})
        edge("TO_ACCOUNT", "Transaction", r["id"], "Account", r["to_account"], {"source": src})
        if r["instrument"]: edge("OF_INSTRUMENT", "Transaction", r["id"], "Instrument", r["instrument"], {"source": src})
        if r["venue"]: edge("EXECUTED_ON", "Transaction", r["id"], "Venue", r["venue"], {"source": src})
    for r in _read("alerts.csv"):
        node("Alert", {"id": r["id"], "pattern": r["pattern"], "score": float(r["score"]), "created_at": r["created_at"], "status": r["status"], "source": src})
    for r in _read("alert_links.csv"):
        if r["link"] == "EVIDENCE":
            edge("EVIDENCE", "Alert", r["alert"], "Transaction", r["target"], {"seq": int(r["value"]), "source": src})
        else:
            edge("INVOLVES", "Alert", r["alert"], "Account", r["target"], {"role": r["value"], "source": src})
    return nodes, edges
