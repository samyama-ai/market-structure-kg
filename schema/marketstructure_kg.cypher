// Market Structure KG — graph schema (v2.3, 2026-10-07; v2.3 = neutral names, see docs/schema.md)
// Plain-English version, ontology and taxonomies: docs/schema.md
// Where each part comes from and its licence:     docs/data/SOURCES.md
//
// 21 node labels (14 base labels + 7 sub-labels) and 28 relationship types.
// PUBLIC    = real data from licensed public sources (GLEIF, SEC, ISO) or hand-cited official facts
// SYNTHETIC = generated for sources that cannot be licensed; every such node and edge has synthetic: true
//
// Rules for every node and edge
//   id          unique, prefixed: le: inst: mic: country: reg: ent: doc: conv: ds:
//                                 opt: scn: infra: acct: txn: alert:
//   isin        stored only for non-US, non-Canadian instruments: US and CA ISINs embed a CUSIP
//               (licensed by CUSIP Global Services); those instruments get id inst:h:<hash>
//   source      id of the (:Dataset) it came from
//   synthetic   true on everything generated; absent on public data
//   checked_on  on hand-typed facts (source ds:typed-*): the date they were last checked against the source
//   dates       'YYYY-MM-DD'; timestamps 'YYYY-MM-DDTHH:MM:SSZ' (UTC)
//   weight      a fraction 0..1 (5% = 0.05)
//
// Run this file BEFORE loading, marketstructure_post_load.cypher AFTER. Load into an engine started
// with --data-path (not --ephemeral): without persistence the indexer does not run and edges
// created by id lookup are silently dropped (engine v1.7.1).

// ------------------------------------------------------------ PUBLIC nodes
// (:LegalEntity {id, lei, name, country_code, legal_form, entity_category, status, ultimate_parent_lei,
//                market_maker_group, parent_exception})
//     market_maker_group  true on the market maker's own entities (named "MARKET MAKER …")
//     parent_exception   GLEIF's reason for having no direct parent: NO_LEI | NON_PUBLIC
//     (:LegalEntity:Issuer        {..., issuer_kind})        corporate|sovereign|agency|municipal|fund|other
//         an issuer with no LEI anywhere has id le:name:<slug> and no lei property
//     (:LegalEntity:Counterparty  {..., counterparty_kind})  market_maker|broker_dealer
//     (:LegalEntity:ClearingHouse {..., ccp_code})
//     (:LegalEntity:Depository    {..., csd_code})
// (:Instrument {id, isin, ticker, name, asset_class, instrument_type, currency, country_code})
//     (:Instrument:Equity {...})
//     (:Instrument:Bond   {..., coupon, maturity_date})
//     (:Instrument:ETF    {..., series_id, series_lei, net_assets_usd, holdings_as_of})
// (:Venue      {id, mic, operating_mic, name, acronym, kind, market_category, lei, country_code, city, status})
// (:Country    {id, iso2, name})
// (:Regulator  {id, name, country_code, url})
// (:Document   {id, title, url, publisher})
// (:Convention {id, kind, market, value, effective_from})
// (:Dataset    {id, name, publisher, url, license, retrieved_at, synthetic})

// ------------------------------------------------------------ SYNTHETIC nodes (synthetic: true)
// (:OptionChain    {id, root_symbol, underlying_symbol, name, as_of})    replaces OCC listing; roots SYNOPT…
// (:Scenario       {id, kind, name, severity, notches, hypothetical})    a "what if", never an event that happened
//     kind: hypothetical_downgrade | hypothetical_venue_halt | hypothetical_ccp_disruption |
//           hypothetical_settlement_delay | hypothetical_feed_outage | hypothetical_site_outage
// (:Infrastructure {id, kind, name})      matching_engine|clearing_system|settlement_system|market_data_feed|data_centre
// (:Account        {id, kind, opened_at})
// (:Transaction    {id, kind, amount, currency, qty, price, ts})                transfer|trade
// (:Alert          {id, pattern, score, created_at, status})                     circular_flow|layering
// Fictional firms are (:LegalEntity:Counterparty {..., synthetic: true}) named "Fictional Broker A" … "H",
// with LEIs starting SYN0.

// ------------------------------------------------------------ PUBLIC relationships (15)
//  1 (:LegalEntity)-[:SUBSIDIARY_OF]->(:LegalEntity)                  direct parent (GLEIF)
//  2 (:LegalEntity)-[:DOMICILED_IN]->(:Country)
//  3 (:LegalEntity)-[:REGULATED_BY {licence, register_id, since}]->(:Regulator)
//  4 (:Issuer)-[:ISSUES {match}]->(:Instrument)       match: nport_lei|gleif_isin|nport_name|agency_pool|name_only
//  5 (:ETF)-[:HOLDS {as_of, weight, value_usd, balance}]->(:Instrument)
//  6 (:Counterparty)-[:AUTHORIZED_PARTICIPANT_FOR {period, purchase_value_usd, redeem_value_usd}]->(:ETF)
//  7 (:Instrument|OptionChain)-[:LISTED_ON {ticker, primary}]->(:Venue)
//  8 (:Venue)-[:OPERATED_BY]->(:LegalEntity)
//  9 (:Venue)-[:LOCATED_IN]->(:Country)
// 10 (:Venue)-[:SEGMENT_OF]->(:Venue)                                 segment MIC -> operating MIC
// 11 (:Venue)-[:CLEARS_VIA {asset_class}]->(:ClearingHouse)
// 12 (:ClearingHouse)-[:SETTLES_AT {asset_class}]->(:Depository)
// 13 (:Counterparty)-[:MEMBER_OF {membership_type, participant_number}]->(:ClearingHouse)
// 14 (:Convention)-[:APPLIES_TO]->(:Country)
// 15 (:Convention)-[:SOURCED_FROM {quote}]->(:Document)

// ------------------------------------------------------------ SYNTHETIC relationships (13)
// 16 (:OptionChain)-[:REFERENCES {as_of}]->(:ETF)
// 17 (:Scenario)-[:AFFECTS]->(:Issuer|Infrastructure)
// 18 (:Counterparty)-[:MARKET_MAKER_FOR {venue_mic, role, as_of}]->(:ETF)
// 19 (:Counterparty)-[:TRANSACTS_WITH {period, trade_count, gross_notional_usd}]->(:Counterparty)
// 20 (:Counterparty)-[:GUARANTEES {amount, currency}]->(:Counterparty)
// 21 (:Venue|ClearingHouse|Depository)-[:DEPENDS_ON {criticality}]->(:Infrastructure)
// 22 (:Account)-[:HELD_BY]->(:Counterparty)
// 23 (:Transaction)-[:FROM_ACCOUNT]->(:Account)
// 24 (:Transaction)-[:TO_ACCOUNT]->(:Account)
// 25 (:Transaction)-[:OF_INSTRUMENT]->(:Instrument)
// 26 (:Transaction)-[:EXECUTED_ON]->(:Venue)
// 27 (:Alert)-[:INVOLVES {role}]->(:Account)                          origin|intermediary|sink
// 28 (:Alert)-[:EVIDENCE {seq}]->(:Transaction)

// ------------------------------------------------------------ constraints (each also creates an index)
CREATE CONSTRAINT legal_entity_id IF NOT EXISTS FOR (n:LegalEntity) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT instrument_id IF NOT EXISTS FOR (n:Instrument) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT venue_id IF NOT EXISTS FOR (n:Venue) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT country_id IF NOT EXISTS FOR (n:Country) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT regulator_id IF NOT EXISTS FOR (n:Regulator) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT document_id IF NOT EXISTS FOR (n:Document) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT convention_id IF NOT EXISTS FOR (n:Convention) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT dataset_id IF NOT EXISTS FOR (n:Dataset) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT option_chain_id IF NOT EXISTS FOR (n:OptionChain) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT scenario_id IF NOT EXISTS FOR (n:Scenario) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT infrastructure_id IF NOT EXISTS FOR (n:Infrastructure) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT account_id IF NOT EXISTS FOR (n:Account) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT transaction_id IF NOT EXISTS FOR (n:Transaction) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT alert_id IF NOT EXISTS FOR (n:Alert) REQUIRE n.id IS UNIQUE;

// ------------------------------------------------------------ lookup indexes (an index serves only the label it names)
CREATE INDEX ON :LegalEntity(lei);
CREATE INDEX ON :LegalEntity(market_maker_group);
CREATE INDEX ON :Issuer(id);
CREATE INDEX ON :Issuer(lei);
CREATE INDEX ON :Counterparty(id);
CREATE INDEX ON :ClearingHouse(id);
CREATE INDEX ON :Depository(id);
CREATE INDEX ON :Instrument(isin);
CREATE INDEX ON :Equity(id);
CREATE INDEX ON :Bond(id);
CREATE INDEX ON :ETF(id);
CREATE INDEX ON :ETF(series_id);
CREATE INDEX ON :Venue(mic);
CREATE INDEX ON :OptionChain(underlying_symbol);
CREATE INDEX ON :Scenario(kind);
CREATE INDEX ON :Instrument(ticker);
CREATE INDEX ON :Transaction(kind);
CREATE INDEX ON :Alert(pattern);
