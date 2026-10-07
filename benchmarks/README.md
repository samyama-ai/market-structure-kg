# Benchmarks

Ten questions with known answers, in [`queries.cypher`](queries.cypher): each block has the question,
an `// expect:` line with the rows the engine should return, and the Cypher. Run them against a loaded
tenant (engine and tenant from `SAMYAMA_URL` / `SAMYAMA_GRAPH`, or `--url` / `--graph`):

```bash
python -m benchmarks.run
```

Expected answers, from tenant `marketstructure` (45,227 nodes / 71,640 relationships, engine 1.7.1)
on 2026-10-07. Times are single runs on a laptop engine; they show order of magnitude, not a tuned figure.

| # | Question | Expected | Time |
|--:|---|---|--:|
| B1 | Size of the market maker's group | 42 entities | 120 ms (first query, cold) |
| B2 | ETFs Market Maker Capital creates units for | 1,763 | 3 ms |
| B3 | Funds holding JPMorgan instruments, largest first (USD mn) | Vanguard Total Stock Market 23,756 · Vanguard 500 19,005 · iShares Core S&P 500 10,200 | 10 ms |
| B4 | Issuers with shares and bonds in the funds, most bond lines | JPMorgan 69 · UnitedHealth 59 · Bank of America 52 | 52 ms |
| B5 | Funds listed on NYSE Arca and nowhere else | 792 | 9 ms |
| B6 | Venues clearing via NSCC, settling at DTC | 7 | 4 ms |
| B7 | Regulators licensing the group's entities | SEC 3 · AFM 1 · FCA 1 · SFC 1 | 8 ms |
| B8 | Synthetic relationships touching the group | **0** (a rule, not a statistic) | 9 ms |
| B9 | Hops from MMI2 Investments to the group parent | 3 | 7 ms |
| B10 | Nodes, and how many are synthetic | 45,227 · 589 | 24 ms |

The runner prints `ok` or `FAIL` per question and exits 1 on any difference. The numbers move when the source data is refreshed (new N-CEN / N-PORT quarters). Re-run and update
the `// expect:` lines and this table after any rebuild. B8 must stay 0 whatever the data.
