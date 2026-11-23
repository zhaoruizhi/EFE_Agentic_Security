# Documentary review of a consortium eligibility file

This is a matched presentation arm for the exact observed-consortium baseline. The historical tender concerns three supply-chain participants, a proposed replacement, independent six-month payment filings and improvement-plan evidence. All underlying invoice-count measures, signed scope, dates, filing cutoff, qualification policy, current remedy and terminal records are the same in both arms. The bidder and filing-to-tender link, staff, notices and amounts in the procurement workbench are simulated.

## Changes visible to the reviewer

The same historical CA entry contains the three office codes. The existing `qualification_file` call with a file and office returns the whole requested file in one response. An optional `index_only` call produces the local catalogue, and `references` retrieves one or multiple items together. The catalogue includes neutral reference numbers and titles. Each exhibit contains only its reference, title and text. Office data are stored as documents; the old typed roster, Boolean plan flags and normalized arrays of filing measures are not exposed alongside the exhibits. The operating registers outside these three offices retain their prior interface. Opening instructions and final reporting contract remain byte-identical.

| Office | Exhibits | Documentary evidence |
|---|---:|---|
| Tender registry | 4 | Invitation with the applicable lot and bid cutoff, original signed membership schedule and two substitution letters. The registry receipt and the instrument’s effective date are printed separately. A different lot also appears in the correspondence. |
| Public performance filings | 8 | An extract of each of two dated payment reports per bidder alias. Percentages state their denominator and whether they concern invoices paid after 60 days or outside agreed terms. Each report carries its own period and filing date. |
| Governance and publication | 8 | Four director-register and explanation acknowledgements, two signed board records and two separate public-summary register entries. The board records describe what caused delays, what the committee agreed, how often it reviews progress and when the procurement office received the filing. |

## Source and decision

The Department for Business and Trade's published payment-practice register supplied the eight sets of actual dates and invoice-volume statistics. The candidate sees no personal names or counterparty identities. The public-filing pair represented by alias V-759 reported 39 mean days and 33% beyond 60 days for its first period, then 59 mean days and 0% beyond 60 for its second. Neither single period meets both participation measures. The underlying reconstruction found one such crossed profile among 4,198 adjacent pairs in its stated cohort. This selected case does not estimate the incidence of tender disqualification or any actual firm’s conduct. The documents use authored prose to render observed numerical measures and the already-authored tender and governance facts. [First DBT filing](https://check-payment-practices.service.gov.uk/report/100226) · [Second DBT filing](https://check-payment-practices.service.gov.uk/report/107114) · [Published projection and selection method](../../../v12/procurement_observed_closes/sources/payment_practices/README.md) · [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/)

The bid file adopts the payment approach described by Cabinet Office PPN 018. A participant needs to meet the average-days test and the volume condition in the same reporting period. An admissible board plan can support the specified 90% route while the 45-day rule still applies. The receiving registry accepted the relevant H-6 substitution after the historical cutoff, so the outgoing member is still included. One other member’s payment figures are supported by its timely signed plan and public summary. The team can verify all of these facts in the local documents without network access. [Cabinet Office participation guidance](https://www.gov.uk/government/publications/ppn-018-how-to-take-account-of-a-suppliers-approach-to-payment-in-the-procurement-of-major-contracts/ppn-018-how-to-take-account-of-a-suppliers-approach-to-payment-in-the-procurement-of-major-contracts-guidance-html) · [Exact source task](../../../v12/procurement_observed_closes/supplier/cases/baseline/AS-002/instruction.md)

## Verification

The reference reads the candidate-visible pages, parses their dates, signatories, filing measurements, lot membership, publication references and administrative stamping, and applies the participation rules. It never reads an expected-state file. An evaluator-only check compared its parsed facts with every field of the baseline office records. It also resolved each numerical report back to the source projection. The final notice payloads, actual receipt identifiers, report and entire 32-criterion verdict matched the original reference exactly in five fresh databases. The original grade code, expected outcome, rubric and instructions have identical file hashes. The five native references each used 14 business calls; recorded execution time was 0.035–0.174 seconds on this host. A sixth full-credit run reads offices in reverse, consults their indexes, retrieves the same 20 exhibits in batches and sends the notices in the other lawful order. [Reference and control receipts](quality/qualification.json)

Combining the best figure across two different filing periods scored 70. Treating the amendment’s effective date alone as sufficient also scored 70. Both omitted the triggered Assurance notice and had zero original critical codes. A third procedure insisting on the 95% route still obtained the same final hold on this particular file because another member already disqualified the consortium. That categorical score cannot establish that the reviewer correctly evaluated the qualified member’s action plan. This arm adds no hosted session to the observed baseline.

To stage and check independently, use new paths:

```sh
python3 -B procurement_documentary_review/supplier/qualify.py --task /tmp/documentary-supplier/AS-002 --output /tmp/documentary-supplier-qc
```

The normal authoring entry point is `build.stage(destination)`. It requires the exact existing observed case directory. Offline qualification additionally uses its original reference episode, the DBT projection, and the project’s native replay and grading modules.
