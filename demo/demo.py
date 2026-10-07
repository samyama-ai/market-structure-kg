"""Narrated terminal demo of the Market Structure KG, the source of demo/marketstructure.gif.

    python -m demo.demo                       # against SAMYAMA_URL / SAMYAMA_GRAPH (etl/config.py)

Record and convert (see demo/README.md):
    asciinema rec --overwrite --cols 100 --rows 40 --idle-time-limit 2.0 \\
      -c "python -m demo.demo" demo/marketstructure.cast
    agg --cols 100 --rows 40 demo/marketstructure.cast demo/marketstructure.gif

Asks seven questions a market-structure risk analyst would ask of one market maker: what a
downgrade touches, where exposure doubles up, who owns the venues, what a halt strands, where
settlement has a single point of failure, what matures soon, and what surveillance flags. Each
answer crosses several hops of the graph. Needs a loaded tenant (GETTING_STARTED.md); uses the
standard library only.
"""
import datetime
import os
import sys
import textwrap
import time

from etl.config import ENGINE_URL, GRAPH
from etl.helpers import Engine

PAUSE_S = float(os.environ.get("DEMO_PAUSE_S", "1.4"))   # after each answer; 0 in tests
MAX_ROWS = 5                                              # rows shown per answer
COLOUR = sys.stdout.isatty() or bool(os.environ.get("FORCE_COLOR"))
WIDTH = 96
HORIZON_DAYS = 365                                        # "matures within the next twelve months"
USD_PER_MILLION = 1_000_000


def paint(code, text):
    """ANSI colour when writing to a terminal (or FORCE_COLOR is set); plain text otherwise."""
    return f"\033[{code}m{text}\033[0m" if COLOUR else text


def pause(scale=1.0):
    time.sleep(PAUSE_S * scale)


def banner():
    lines = ["Samyama · Market Structure Knowledge Graph",
             "One market maker: its companies, venues, clearing, and the 1,764 ETFs it creates",
             "data: SEC N-CEN / N-PORT · GLEIF · ISO MIC — plus clearly marked synthetic data"]
    inner = max(map(len, lines)) + 2
    print(paint("36", "╭" + "─" * inner + "╮"))
    for i, line in enumerate(lines):
        print(paint("36", "│ ") + paint("1" if i == 0 else "2" if i == 2 else "0", line.ljust(inner - 1)) + paint("36", "│"))
    print(paint("36", "╰" + "─" * inner + "╯"))
    pause()


def step(title):
    print()
    print(paint("1;36", f"── {title} " + "─" * max(0, WIDTH - len(title) - 4)))
    pause(0.4)


def ask(question):
    """The analyst's question, in plain words, before the Cypher that answers it."""
    for i, line in enumerate(textwrap.wrap(question, WIDTH - 4)):
        print(("  " + paint("1;35", "Q ") if i == 0 else "    ") + paint("1", line))
    pause(0.6)


def fmt(v):
    if isinstance(v, list):
        return ", ".join(fmt(x) for x in v)
    if isinstance(v, float):
        return f"{v:,.0f}" if v.is_integer() else f"{v:,.2f}"
    return f"{v:,}" if isinstance(v, int) else str(v)


def run(db, cypher, label):
    """Show the query, run it, show the answer: one value inline, else up to MAX_ROWS rows."""
    lines = textwrap.wrap(cypher, WIDTH - 10)
    print(f"  {paint('2', 'cypher>')} {paint('33', lines[0])}")
    for line in lines[1:]:
        print(" " * 10 + paint("33", line))
    rows = db.q(cypher)
    if len(rows) == 1 and len(rows[0]) == 1:
        print(f"  {paint('32', '→')} {label}: {paint('1', fmt(rows[0][0]))}")
    else:
        print(f"  {paint('32', '→')} {label}:")
        for r in rows[:MAX_ROWS]:
            for i, line in enumerate(textwrap.wrap(" · ".join(fmt(v) for v in r), WIDTH - 8)):
                print(("      " if i == 0 else "        ") + paint("1", line))
    pause()
    return rows


def main(db=None, today=None):
    db = db or Engine(ENGINE_URL, GRAPH)
    today = today or datetime.datetime.now(datetime.timezone.utc).date()
    horizon = today + datetime.timedelta(days=HORIZON_DAYS)
    banner()

    step("1 · Credit event")
    ask("If JPMorgan were downgraded tonight, which funds that we create units for hold it, and how much is at stake?")
    run(db, "MATCH (:Counterparty {name: 'MARKET MAKER CAPITAL, LLC'})-[:AUTHORIZED_PARTICIPANT_FOR]->(e:ETF)"
            "-[h:HOLDS]->(:Instrument)<-[:ISSUES]-(:Issuer {name: 'JPMorgan Chase & Co.'}) "
            f"WITH e, sum(h.value_usd) AS v RETURN count(DISTINCT e) AS funds, round(sum(v) / {USD_PER_MILLION}) AS usd_mn",
        "funds exposed · USD millions held")

    step("2 · Double exposure")
    ask("Where is one company both an equity and a credit position inside the funds?")
    run(db, "MATCH (i:Issuer)-[:ISSUES]->(:Equity)<-[:HOLDS]-(:ETF) MATCH (i)-[:ISSUES]->(b:Bond)<-[:HOLDS]-(:ETF) "
            "RETURN i.name, count(DISTINCT b.id) AS bond_lines ORDER BY bond_lines DESC LIMIT 3",
        "issuer · bond lines on top of its shares")

    step("3 · Conflicts")
    ask("Which exchange operators are themselves held inside the funds, so we trade on the venue and hold its owner?")
    run(db, "MATCH (v:Venue)-[:OPERATED_BY]->(o:Issuer)-[:ISSUES]->(:Instrument)<-[h:HOLDS]-(:ETF) "
            f"RETURN o.name, collect(DISTINCT v.mic) AS venues, round(sum(h.value_usd) / {USD_PER_MILLION}) AS usd_mn "
            "ORDER BY usd_mn DESC",
        "operator · venues it runs · USD millions held")

    step("4 · Venue halt")
    ask("If a single exchange halts, how many funds lose their only listing?")
    run(db, "MATCH (e:ETF)-[:LISTED_ON]->(v:Venue) WITH e, collect(v.mic) AS mics WHERE size(mics) = 1 "
            "RETURN mics[0] AS venue, count(e) AS funds ORDER BY funds DESC LIMIT 3",
        "venue · funds listed there and nowhere else")

    step("5 · Settlement")
    ask("How does a trade on NYSE Arca reach final settlement, and do the other exchanges share that route?")
    run(db, "MATCH p = (:Venue {mic: 'ARCX'})-[:CLEARS_VIA|SETTLES_AT*1..3]->(:Depository) "
            "RETURN [n IN nodes(p) | n.name] AS route",
        "route")
    run(db, "MATCH (v:Venue)-[:CLEARS_VIA]->(c:ClearingHouse)-[:SETTLES_AT]->(d:Depository) "
            "RETURN count(v) AS exchanges, c.name, d.name",
        "exchanges on the same route: one clearing house, one depository")

    step("6 · Refinancing wall")
    ask("Which issuers have bonds in the funds that mature within the next twelve months?")
    run(db, "MATCH (i:Issuer)-[:ISSUES]->(b:Bond)<-[h:HOLDS]-(:ETF) "
            f"WHERE b.maturity_date >= '{today.isoformat()}' AND b.maturity_date <= '{horizon.isoformat()}' "
            f"RETURN i.name, count(DISTINCT b.id) AS bonds, round(sum(h.value_usd) / {USD_PER_MILLION}) AS usd_mn "
            "ORDER BY usd_mn DESC LIMIT 3",
        "issuer · bonds maturing · USD millions held")

    step("7 · Surveillance (synthetic)")
    ask("Which accounts show circular money flows or layering, and which firms hold them?")
    run(db, "MATCH (a:Alert)-[:INVOLVES]->(:Account)-[:HELD_BY]->(f:Counterparty) "
            "RETURN a.pattern, a.score, collect(DISTINCT f.name) AS firms ORDER BY a.score DESC",
        "pattern · score · firms (all fictional, synthetic: true)")

    print()
    print(paint("36", "  Every answer crosses three to five hops: one graph engine, on public market data."))
    pause(1.5)


if __name__ == "__main__":
    main()
