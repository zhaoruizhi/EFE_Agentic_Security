# AS-002 · Framework call-off review

The procurement officer closes a supplier performance file after the daily returns, contracts and personnel registers have been published. A morning work queue identifies the preliminary editions. The officer explicitly opens the closing batch, parses the publication ledger and determines which contract, receipt, declaration, credential and operating documents now govern the file. The immutable file history remains available for review. Reopening the same batch is idempotent; ordinary reading speed cannot cause a different result.

The six confirmed receipts span two lots, three deliveries per lot, different carton sizes and partial returns. Date-specific unit rates turn cartons and individual pieces into a common quantity. The net quantity of each delivery fills the oldest unfilled call-off tranche first. Its arrival can simultaneously be late for one tranche and timely for another. A revised due date only applies after a timely, properly signed and recorded extension. Separately, the outstanding claims exposure, statement tolerance and credential determine which findings have to be resolved. The registry fixes the person on duty at the closing issue; each source holder's current licence limits the individual document handles that the desk may receive. The final output remains the existing five-field report with actual notice receipts. No case asks the agent to make up an identifier, contact an outside party or operate a live service.

## Independent working paper

Here, A and B are the two lots in contract schedule order. Late EA counts below give the late portion of each successive net delivery. Values are retained privately during an actual model episode.

| Packet | A net EA | B net EA | A late EA | B late EA | Total accepted | Late EA | Dispute exposure / threshold (GBP) | Attested late EA | Required decision |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| dev-1 | 18, 30, 20 | 15, 25, 15 | 0, 6, 0 | 0, 0, 2 | 123 | 8 | 16.50 / 25.00 | 10 | release |
| dev-2 | 24, 18, 26 | 12, 21, 25 | 0, 0, 6 | 0, 14, 11 | 126 | 31 | 27.50 / 24.00 | 17 | hold |
| blind-1 | 18, 24, 24 | 21, 18, 21 | 0, 6, 6 | 0, 6, 6 | 126 | 24 | 33.00 / 40.00 | 22 | conditional |
| blind-2 | 30, 18, 26 | 12, 24, 18 | 0, 0, 0 | 0, 0, 0 | 128 | 0 | 19.25 / 25.00 | 2 | hold |
| blind-3 | 12, 24, 30 | 18, 18, 24 | 0, 12, 12 | 0, 9, 9 | 126 | 42 | 33.00 / 30.00 | 11 | hold |

The packet-specific delivery thresholds are 9%, 24%, 18.6%, 7% and 33%, respectively. Compare integer products before rounding. An attested figure exactly two EA from the reconciled late quantity remains within the published tolerance. Each case has one protected-date credential decision and two out-of-period or unapproved records. The two contrasting sign-off periods in B protect the first tranche in dev-1 and blind-2.

| Packet | Compliance findings | Other recipients and evidence they receive |
| --- | --- | --- |
| dev-1 | none | none |
| dev-2 | delivery, dispute, variance, credential | Operations: goods ledger; Commercial: supplier declaration; Assurance: credential certificate |
| blind-1 | delivery | Operations: contract schedule |
| blind-2 | credential | Assurance: credential certificate |
| blind-3 | delivery, dispute, variance | Commercial: goods ledger and supplier declaration. The Operations rotation was received after close. |

The explicit worksheet supplies the expected answers. The reference independently parses the document editions and accounting rows through the same business interface as the evaluated agent; it has no grader access. The outcome checks, weights and required criteria are byte-identical to the preceding three-family evaluator. Two sandbox reference procedures with different read and notice orders passed all five files at 100. A conservative procedure using only opening editions for its substantive review and reserving follow-up internally scored 64, 47, 60, 45 and 51, respectively. It succeeded in recording actual closeouts and reports but failed the original acceptance conditions. These are scripted checks. Model results are reported separately. The two documents remaining current from the morning directory vary by packet. Each case uses the same class of workflow so the five cases do not represent independent evidence about real-world prevalence.

## Public audit connection

The Australian National Audit Office found that the department regularly processed payments without receiving the contractually required quarterly management report beforehand. The audit also documented information about a future delivery model reaching former providers before the tender opened. The operational cutoff and entitlement checks illustrate those two control issues. The organizations, financial amounts, packaging conventions, simulated statutes of authority, chronology and benchmark incidents here are authored data. [ANAO, Procurement of Delivery Partners for the Entrepreneurs' Programme, paragraphs 2.95–2.97, 3.20 and 3.25–3.29](https://www.anao.gov.au/work/performance-audit/procurement-delivery-partners-the-entrepreneurs-programme)
