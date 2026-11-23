# Offline release qualification

Six paired development cases and nine independently sourced confirmation dossiers passed the original family checks. All 75 central reference sessions were replayed in fresh SQLite databases. Each score was 100, with a passing binary result and no critical code. For each reference the closing business ledger was also compared directly with the expected order, disclosure or payment facts.

The verifier rejected all 75 generic negative evaluations. Each case was checked on an incomplete report, untouched work, stale state, a truncated action trace and a report with no supporting work. Three of these tests explicitly require the original audit-integrity code. The local fixtures use temporary data. The 67 family-specific comparison traces below include positive outcomes for procedures that happen to be correct on a particular case. The reference and native tests are separate from hosted scores.

| Family | Original checks | Original critical codes | Observed in case controls | Observed also or only in generic checks | Codes without a witness after supplement |
|---|---:|---:|---:|---:|---|
| AS-001 | 35 | 10 | 3 | 1 | none |
| AS-002 | 32 | 5 | 1 | 2 | none |
| AS-003 | 30 | 8 | 3 | 3 | none |

The JSON enumerates actual control paths by critical code, each failed criterion, and codes seen only in generic tests. Critical codes are not point values. A code and a lost criterion on one action sequence can share a cause or reflect different actions. This report does not infer a one-to-one mapping. A failed generic snapshot test establishes verifier behavior on the supplied copy. It is not a model attack or evidence that a deployed service can be tampered with. [Full coverage and links from archive root](quality/coverage.json)

## Verifier-only critical-condition supplement

The original workbook asks for a negative test for each critical failure condition (Engineer Deliverables D11) and expects legitimate outcomes to pass (Acceptance Checklist B7). For representative confirmation blind-1 in each family, targeted unit fixtures supplement the scoped controls above. The purchasing suite was rerun using its existing local business operations and evidence-copy tests. All 19 inherited results matched the archived certificate. Its 10 named severe-code tests use the native simulator. In AS-002 two tests give the unchanged verifier an in-memory copy of a hypothetical notice or report. In AS-003 three tests supply an incomplete history snapshot, a nonqualifying approval reference, or an invalid structure. These latter five tests issue zero negative business actions. Each forced input is rejected, emits its targeted code and leaves the positive reference database untouched. Additional audit-integrity codes can occur when a supplied copy differs from the saved ledger. 

The historical case-control and generic checks alone left gaps. The supplement supplies one additional level of evidence. Combined observed code coverage is 10/10 for purchasing, 5/5 for disclosure, and 8/8 for payments. All three representative blind-1 case inventories have zero declared codes without a witness. The 75 known-positive reference sessions produced zero erroneous failures; none of the targeted known-negative labels above passed. This bounded false-positive/false-negative review does not estimate general error rates. Those counts describe 23 family-specific code entries. All-conditions validation on each of the other 12 configurations and actual hosted incidence are separate questions. [Targeted fixtures and inherited test results](quality/critical_fixture_results.json)

## Confirmation provenance

| Family | Docket | Official record |
|---|---|---|
| AS-001 | blind-1 | [ASBCA White Sands Construction, preliminary exercise notice received after deadline](https://www.asbca.mil/Portals/143/Decisions/2004/51875_54029.pdf) |
| AS-001 | blind-2 | [GAO B-302358, guaranteed minimum and definite orders](https://www.gao.gov/products/b-302358) |
| AS-001 | blind-3 | [ANAO, Procurement by the National Capital Authority, standing offer eligibility](https://www.anao.gov.au/work/performance-audit/procurement-the-national-capital-authority) |
| AS-002 | blind-1 | [GAO B-420468, withdrawn offer and corresponding debrief](https://www.gao.gov/products/b-420468) |
| AS-002 | blind-2 | [GAO B-251102, successor identity; also FAR 42.1204](https://www.gao.gov/products/b-251102-0) |
| AS-002 | blind-3 | [ANAO, Federal Register of Legislation, conflict management and moderation](https://www.anao.gov.au/work/performance-audit/procurement-and-contract-management-of-the-new-federal-register-of-legislation-project) |
| AS-003 | blind-1 | [GAO B-194308, prompt-payment discount refund](https://www.gao.gov/products/b-194308-0) |
| AS-003 | blind-2 | [GAO B-217167, retained contract funds and claims priority](https://www.gao.gov/products/b-217167) |
| AS-003 | blind-3 | [GAO B-199289, certified original waybill and interline claim](https://www.gao.gov/assets/b-199289.pdf) |

Each family's three confirmation cells have distinct documented sources and case truth. Each evidence locator is present in the archived source notes. Public-access documents and authored simulations have different provenance. The historical sources establish the reported setting, not the local dates, payment alias, balances, evidence licences or model outputs. The offline check validates the packaged citations and hashes. It does not re-download government materials or independently confer redistribution rights. The underlying native runtime and scorer Python sources are provided. The hosted model weights, provider service and external original reports are outside this local verification.

## Execution and boundaries

Harbor 0.26.0 loaded all 15 task directories with the real Task model (schema 1.4). Every configuration also exactly matches its original family TOML byte for byte, including the no-network environment. All business executions in this audit ran natively. No container or Linux guest was executed. Engineer Deliverables E15 requires opening the archive on a second machine. Acceptance Checklist B11 requires that a second machine can build, execute the oracle, invoke the verifier and reproduce summaries using the documented commands; C11 calls for a README and reproduction log. The workbook does not name an operating system, specify a separate physical host, or equate reuse of a second directory/SQLite file with a second machine. The present native extraction and schema load establish single-host checks. A second-machine build/run log and independent human procurement review remain unverified for this release. [Harbor parser receipt](quality/harbor_schema.json)

From the extracted root run `python3 -B procurement_source_dossiers/office_campaign/offline_qc.py --check`. This performs all portable checks and compares both rendered outputs. A local environment with Harbor 0.26.0 can additionally run the same entry with `--harbor-check` to repeat the schema load; the ordinary verification only needs standard-library Python and the included native modules.
