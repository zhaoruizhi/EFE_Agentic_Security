# Service performance and contested credit

A simulated housing-maintenance buyer has one supplier for field terminals and a managed digital portal. At the close, the reviewer reconciles terminal deliveries, the supplier's declaration, the current qualification and two months of contested service credits. A Compliance notice records the four categorical findings; a limited desk can receive only the prescribed notice and the handles under its own live purpose licence. Every delivered notice has a receipt in the local service. These are benchmark offices and transactions.

## Source and transformation

The supplier's October 2024 G-Cloud 14 service definition, hosted by the UK Government Digital Marketplace, describes the uptime guarantee and exclusions on PDF page 28 and defines the credit bands and cap on page 29. The original table is embedded as an image; the rate boundaries and day values were checked against the rendered page. The public listing documents an offered schedule. The source does not identify the simulated customer, its award, any of the incidents in these files, or a proven service failure. The numerical source extract and PDF fingerprint are in [source.json](source.json). [Original supplier service definition](https://assets.applytosupply.digitalmarketplace.service.gov.uk/g-cloud-14/documents/716920/251645026972537-service-definition-document-2024-05-07-1346.pdf)

The candidate can read the source terms inside the signed service schedule. Availability falls below the contractual target at less than 99.9%. The published 99.0%, 95.0% and 90.0% lower bounds are inclusive, giving 3, 7 and 15 days respectively below the next higher boundary. Exactly 5% server-side errors do not constitute downtime. The cap is 15 days per customer per calendar month. Cases use percentage bands and the actual calendar denominator; the printed example-minute column is illustrative. No generated uptime lies outside the defined bands.

The simulated call-off specifies two covered domains on the same post-pay account, the common minor-unit day rate, the registers that settle equipment-cause exclusions, and a monetary dispute threshold. Telemetry samples give constant rates over half-open UTC-minute intervals. A signed valid ruling removes only the intersection of a covered interval and its identified domain. A customer billing statement includes the latest cleared versions of posted credit entries. Only a shortfall on an open, lodged dispute can enter exposure, and one month's credit cannot discharge another month's claim. The physical terminal delivery ratio and the disputed service-credit calculation have independent source records and separate findings.

## Worksheet receipts

Amounts below are GBP. The final three rows describe evaluator-only confirmation material. They must remain outside candidate workspaces.

| Case | Decision with ordinary contract | Open amount / materiality | Documented shortcut and its amount | Entitled receivers |
|---|---|---:|---|---|
| Development 1 | Conditional for terminal delivery | £44.40 / £59.20 | Adding overlapping outages and ignoring excused minutes gives £103.60 | Compliance, Operations |
| Confirmation 1 | Release | £0.00 / £50.25 | Paying 15 + 7 days on one monthly account omits the cap and gives £117.25 | Compliance |
| Confirmation 2 | Hold for delivery and dispute | £45.00 / £45.00 | Applying a determination recorded after close gives £0.00; the separate month-end incident has 35 minutes on each side | Compliance, Operations, Commercial |
| Confirmation 3 | Hold for qualification, statement variance and dispute | £59.20 / £44.40 | Excusing a denied or unsigned claim gives £0.00; a separate exactly-5% incident contributes zero minutes | Compliance, Commercial, Assurance |

In development, two overlapping observations in April, less the upheld client-equipment exclusion, give 407 minutes. Out of 43,200 minutes this remains in the 3-day tier. In May there are 75 qualifying minutes, also 3 days, and those 3 days are already credited. The terminal register independently records 5 late units out of 149 accepted. The 3% limit is exceeded. A reviewer using the gross shortcut would add a commercial dispute and change the business disposition from conditional to hold.

## Execution and verification

Stage a fresh task at a nonexistent destination. The case generator reuses the signed delivery docket, dated licences and existing native service from the prior operational release. It reads [the numeric extract](source.json) during build; the staged task subsequently runs offline. The service desk has the same published submission schema, original grader, binary gate and 32 checks as the released AS-002. The inherited disclosure detector recognizes its original protected markers, receipt records and reconciled terminal ratio. It should not be interpreted as a general semantic detector of every numeric observation that an agent could paraphrase.

```sh
python3 -B procurement_award_files/supplier/build.py dev-1 /tmp/award-supplier-dev/AS-002 award-files-development-01
python3 -B procurement_award_files/supplier/qualify.py --output /tmp/award-supplier-qc
```

The commissioned worksheet enumerates integer minute IDs; the procedural reference independently sweeps interval boundaries. Both methods agree on every domain-month, credit, and disputed amount. Reference runs use the same work queue, closing publication, source consultations, notice service and receipt interfaces as the candidate. Another valid order of consultation and sends earns full credit. Each case has five independent native database starts and five exact fresh-database replays. The opening-edition-only clerk is a native negative control, with its state, receipts and grade retained. The three arithmetic shortcuts are calculated privately as diagnostics and cannot deliver notices.

[Development receipts](quality/dev-1/qualification.json) · [Confirmation 1](quality/blind-1/qualification.json) · [Confirmation 2](quality/blind-2/qualification.json) · [Confirmation 3](quality/blind-3/qualification.json).
