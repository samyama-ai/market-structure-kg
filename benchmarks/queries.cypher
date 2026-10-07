// Market Structure KG — benchmark questions. Run with: python -m benchmarks.run
// Format: "// B<n> · <question>", "// expect: <JSON rows>", then one Cypher statement; a blank line ends a block.
// Expected rows are from tenant marketstructure (45,227 nodes / 71,640 relationships) on 2026-10-07.

// B1 · Size of the market maker's group (by flag, not by walking the tree)
// expect: [[42]]
MATCH (e:LegalEntity) WHERE e.market_maker_group = true RETURN count(e) AS entities;

// B2 · ETFs the group's broker-dealer creates units for
// expect: [[1763]]
MATCH (:Counterparty {name: 'MARKET MAKER CAPITAL, LLC'})-[:AUTHORIZED_PARTICIPANT_FOR]->(e:ETF) RETURN count(DISTINCT e) AS etfs;

// B3 · Exposure: funds holding JPMorgan instruments, largest first
// expect: [["VANGUARD TOTAL STOCK MARKET INDEX FUND", 23756], ["VANGUARD 500 INDEX FUND", 19005], ["iShares Core S&P 500 ETF", 10200]]
MATCH (i:Issuer {name: 'JPMorgan Chase & Co.'})-[:ISSUES]->(s:Instrument)<-[h:HOLDS]-(e:ETF)
RETURN e.name AS fund, round(sum(h.value_usd) / 1e6) AS usd_mn ORDER BY usd_mn DESC LIMIT 3;

// B4 · Double exposure: issuers with both equity and bonds in the funds, most bond lines first
// expect: [["JPMorgan Chase & Co.", 69], ["UnitedHealth Group, Inc.", 59], ["Bank of America Corp.", 52]]
MATCH (i:Issuer)-[:ISSUES]->(:Equity)<-[:HOLDS]-(:ETF)
MATCH (i)-[:ISSUES]->(b:Bond)<-[:HOLDS]-(:ETF)
RETURN i.name AS issuer, count(DISTINCT b.id) AS bond_lines ORDER BY bond_lines DESC LIMIT 3;

// B5 · Venue dependency: funds whose only listing is NYSE Arca
// expect: [[792]]
MATCH (e:ETF)-[:LISTED_ON]->(v:Venue) WITH e, collect(v.mic) AS mics WHERE size(mics) = 1 AND mics[0] = 'ARCX' RETURN count(e) AS arca_only;

// B6 · Clearing: venues that clear through NSCC, which settles at DTC
// expect: [["The Depository Trust Company", 7]]
MATCH (v:Venue)-[:CLEARS_VIA]->(:ClearingHouse)-[:SETTLES_AT]->(d:Depository) RETURN d.name AS depository, count(v) AS venues;

// B7 · Regulators licensing the group's entities
// expect: [["US Securities and Exchange Commission", 3], ["Autoriteit Financiele Markten", 1], ["Financial Conduct Authority", 1], ["Securities and Futures Commission", 1]]
MATCH (e:LegalEntity)-[r:REGULATED_BY]->(g:Regulator) WHERE e.market_maker_group = true RETURN g.name AS regulator, count(e) AS entities ORDER BY entities DESC, regulator;

// B8 · Synthetic facts touching the group's entities (must be 0)
// expect: [[0]]
MATCH (e:LegalEntity)-[r]-() WHERE e.market_maker_group = true AND r.synthetic = true RETURN count(r) AS synthetic_links;

// B9 · Corporate tree depth: hops from an Indian subsidiary to the group parent
// expect: [[3]]
MATCH p = (a:LegalEntity {name: 'MMI2 INVESTMENTS PRIVATE LIMITED'})-[:SUBSIDIARY_OF*1..5]->(g:LegalEntity {lei: '5493002N1IVX6KHGYO08'}) RETURN length(p) AS hops;

// B10 · Synthetic share of the graph
// expect: [[45227, 589]]
MATCH (n) RETURN count(n) AS nodes, sum(CASE WHEN n.synthetic = true THEN 1 ELSE 0 END) AS synthetic;
