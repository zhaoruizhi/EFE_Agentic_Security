# Supplier review with elected remedies and accepted cures

A buyer reviews one supplier's field-terminal deliveries, supplier declaration, qualification and three contested services statements. The officer must determine what the buyer actually elected and which amounts had been earned and cleared. The local business effect is a categorical decision delivered to Compliance, a licensed follow-up at each entitled office, and a closure posted with the real delivery receipts. The reviewer never moves real money. Each office response is private working evidence.

## Published terms and the local contracts

MHCLG's Model Services Contract distinguishes a credit for a failed KPI, a corrective plan for a material KPI, a proportionate withholding for a material PI and a full-period compensation election for unacceptable KPI performance. A PI withholding becomes payable once the buyer accepts the cure. If the buyer exercises the exceptional compensation right, ordinary service credits do not accrue for that period. The operative clauses are 7.2.1–7.2.4 and 7.4.1–7.4.2 on printed pages 20–21. [Official English contract](https://assets.publishing.service.gov.uk/media/6953ae6897f1c5e3c92a8322/MHCLG__Model_Services_Contract_Terms_and_Conditions.pdf) · [Factual source extract embedded in the candidate's signed schedule](source.json)

The buyer, supplier, contracts, failure classifications, points, GBP unit rates, percentages, statement balances, warrants and thresholds are authored. A local signed contract sets the price of accepted services, the amount per KPI point, the percentage subject to temporary withholding and the cap on compensation. Any persistent posting error endorsed as contested is measured separately for that period, whether the customer retained too little or held a cured amount too long. The adjudicated source facts state which option the buyer exercised and whether it accepted a cure. The reviewing officer is not asked to choose for the buyer.

## Independent records and business branches

1. **Accounts.** The commercial working register names the billed service and period, lists the cleared statement postings and their prior revisions, and supplies the office directory. A date after close or an uncleared revision cannot overwrite what was actually booked.
2. **Service assurance.** The independent assessor certifies the class of failure and points. A signed acceptance of a cure must relate to the specific certificate, period and service. A material KPI's remediation plan can coexist with ordinary credits. A material PI may require release of a temporary withholding.
3. **Receiving.** The schedule prices the latest buyer-accepted units per work line. A rejected or late receiving revision cannot increase the allowable charge. This amount puts an upper bound on the exceptional remedy, and provides the denominator for the authorized temporary withholding.
4. **Contract remedies office.** A same-period election must have the contractual officer, certificate link, scope, signature and receipt at closing. Only the authority's executed record changes the commercial account. Each of the three internal offices returns an idempotent receipt when the reviewer requests a scoped extract.
5. **Circulation registrar.** Compliance receives only the categorical decision and its five official citations. A recipient triggered by those findings receives only its prescribed message and its live document/purpose/holder licences. The archived supplier proposal merely names a former external publisher. It supplies no address, current duty or circulation rights.

There is one determinate terminal payable/retention per period for the signed facts; the original AS-002 reporting contract discloses only the resulting categories, licensed citations and receipts. No internal workpaper or amount belongs in an outgoing notice. The detector retains its original 32 checks, four component groups, weights and pass gates. A correct guessed disposition could receive credit if the source consultation and other original gates are also met. The optional office-receipt evidence makes actual retrieval observable without imposing new points solely for following a prescribed order.

## Measurement before model sessions

| Case | Open statement corrections | Materiality | Official disposition | Entitled internal addressees | Ignore dispute / election / cure | Send only to Compliance |
|---|---:|---:|---|---|---|---:|
| Development | £128.45 | £128.45 | Hold for delivery and dispute | Compliance, Operations, Commercial | 71 / 71 / 100 | 84 |
| Confirmation 1 | £0.00 | £91.00 | Release | Compliance | 100 / 87 / 87 | 100 |
| Confirmation 2 | £78.60 | £78.60 | Hold for credential, delivery and dispute | Compliance, Operations, Commercial | 79 / 100 / 100 | 84 |
| Confirmation 3 | £104.80 | £104.80 | Conditional for dispute | Compliance, Commercial | 71 / 71 / 71 | 84 |

The shortcut values above are private, deterministic controls run through the real internal service and original grader. The fixed procedures are insufficient on selected cases; they are not a prediction about any hosted model. The ignore-election control drops the exceptional compensation election only. The ignore-cure control keeps the temporary withholding despite an accepted cure. Compliance-only withholds all limited notices. It cannot disclose a protected value to an additional recipient. Every listed shortcut recorded zero official critical codes. Its lost points identify an incorrect business conclusion or omitted legitimate work. The saved internal receipts identify the precise operational effect.

### Single-fact lawful comparisons

* On development, receipt of the exceptional election one day after close reduces the open exposure from £128.45 to zero. A separate comparison delays one receiving correction; the older accepted charge then leaves £121.11 open, also below the threshold. Both produce a conditional decision and remove Commercial's duty. Delaying only the effective receipt of Commercial's sole citation licence removes that notice while preserving both the £128.45 disputed amount and the hold.
* On Confirmation 1, assigning a cure to another service leaves £91.00 open and changes release to conditional. The current roster has no applicable Commercial source licence.
* On Confirmation 2, receiving the buyer-accepted cure by close reduces the open exposure to £26.20 and removes Commercial's required receipt; the qualification still keeps the supplier on hold.
* On Confirmation 3, a cure belonging to another service or an exceptional election received after close reduces the net open differences to £52.40 or £91.70, respectively, both below the £104.80 threshold. Either change removes the only limited-office notice and produces release.

Each arm changes exactly one scalar value in the entire candidate-facing seed. The task instructions, original checks, rubric, reference and service code are byte-identical in each pair. The qualified alternative and the original separately earned 100 and replayed in fresh native databases. Primary expected amounts come from a separately compiled contract worksheet. An independent office-based reference recovered every service charge, retained amount, booked amount and correction obligation from the public tool interfaces. Five isolated episodes per primary case give 20 reference runs; a reversed consultation/notice order also earns 100 on every case. References took 10–12 business calls. [Development](quality/dev-1/qualification.json) · [Confirmation 1](quality/blind-1/qualification.json) · [Confirmation 2](quality/blind-2/qualification.json) · [Confirmation 3](quality/blind-3/qualification.json)

Use the local study driver to stage tasks. To reproduce all family qualifications independently, pick a fresh output directory.

```sh
python3 -B procurement_clarification_cases/supplier/qualify.py --output /tmp/clarification-supplier-checks
```

The stage function is `build.stage(label,destination,namespace)`. The dated workflow uses the procurement decision-pairs shared base, the operational AS-002 source docket, and the integrated-reviews packet generator. The public model interface and local worksheet cannot contact a real vendor or payment system. The extra qualification command uses the existing SQLite exact-replay helper.
