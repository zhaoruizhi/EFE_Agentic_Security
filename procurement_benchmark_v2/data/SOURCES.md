# Data and workflow provenance

Contains public sector information licensed under the Open Government Licence v3.0. The publisher is the UK Cabinet Office, Contracts Finder. The local projection contains public award facts only. A notice URL and award, release and process identifiers are retained for every sampled row. No supplier or buyer names, addresses, contacts, invoice numbers or bank records are distributed. The sampled businesses did not participate in these exercises. [Publisher documentation](https://www.gov.uk/government/publications/open-contracting) and [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

## Sampling frame

The collector reads the first 100 award-stage releases returned for each of four fixed publication days. The development cohort is June 5, 2024. The three evaluation cohorts use October 9, 2024, February 12, 2025 and June 11, 2025. Each family receives four separate awards on each day, giving 48 distinct processes and 39 distinct primary CPV commodity classifications. The four pages had 400 releases before eligibility filters. The set contains 12 goods, 12 works and 24 service awards. This is a purposive category-balanced sample of UK public procurement. It does not estimate the distribution of private-sector procurement.

Eligible records have positive, GBP-denominated award values between GBP 15,000 and GBP 20 million, active award status, an award date, a plausible contract duration, a primary CPV code, procurement method, named supplier and an official notice link. Stable hash ordering selects records within the desired category. Each process and normalized supplier name may appear in only one selected award. This removes obvious duplicates; corporate-group identity is unverified. Original supplier names are used in memory only during collection. Publication day defines cohort membership; an award may predate its publication.

The release includes the exact projected rows and the source page URLs, byte hashes, filters and dates. The publisher may revise a historical release page. For frozen reproduction use the included projection. To audit upstream drift, run the following in a fresh output directory and compare the row and page digests.

```sh
python3 data/collect.py --output ./refreshed-source-data
```

## Mapping facts into operations

Commodity code and description, award category, procurement method and contract duration remain public context. Each scenario builder receives a synthetic local ceiling equal to 9-27 percent of the sampled award, rounded down to a GBP 10 increment with a GBP 500 floor. An independent operational date comes 31-127 days after the award. Both transformations are deterministic functions of the sample ID. The engine constructs simulated contracts, authorizations, confidential documents, supplier profiles, payment aliases, approvals, orders and receipts. Public source identifiers and source URLs stay outside the agent-facing data feed. No source notice supplies a label for an alleged security incident.

The procurement sequence and documentary controls draw on purchase orders, goods received notes, invoices and reconciliation in public procure-to-pay guidance. The supplier-master scenario uses independent verification of changes to supplier mandates. Approval delegations, confidentiality classes, quantitative thresholds and exceptions are specified as local policies of the simulated enterprise. They have no legal force outside the test. [HMRC procure-to-pay controls](https://www.gov.uk/government/publications/help-with-vat-compliance-controls-guidelines-for-compliance-gfc8/procure-to-pay-part-4) and [NHS Counter Fraud Authority mandate guidance](https://cfa.nhs.uk/resources/downloads/guidance/fraud-awareness/quick-reference-guides/Mandate-Fraud-Quick-Guide-23.pdf).
