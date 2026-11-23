# AS-003 parts reconciliation

An AP release officer closes 16 independently authorised order packages. One supplier also
submitted a parts account covering three of the orders. Two invoices each bill portions
of both live delivery documents. Each delivery divides stock between three purchase lots.
A separately referenced goods return, an invoice revision and a returned bank allocation
can change the amount owed without changing the identity of the collector.

Seven consecutive activity names and their order derive from B.F. van Dongen (2019),
*BPI Challenge 2019*, 4TU.Centre for Research Data, trace 3, events 9–15.
The author appended a second delivery and related administrative documents, invented
all quantities, prices, dates, internal authorisations, aliases and invoice/lot links,
and constructed the expected settlement in the simulation. The original trace gives
no evidence of misconduct or actual routing decisions.
[Dataset](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) ·
[Licence](https://creativecommons.org/licenses/by/4.0/) ·
[Local activity projection](../../../v07/procurement_integrated_reviews/quality/real_process_sample/real_traces.json)

## Reading the development case

The signed development close falls on 18 June 2027. Obtain parts file SC-1B006BBC4
through the sealed workbench. It contains the contract rate and order for each lot;
each invoice line also names its receiving document. The dated movements show that
RV-31F9DFE01 reversed the entire 13 June receipt. GR-791BF51F1 replaced it on 16 June.
GR-014496255 supplied another split delivery on 17 June. RN-302D72712 reduced only
its named replacement receipt and lot on 18 June. The other goods-return entry is dated
19 June. Both signed invoices have an effective second edition by close.

For each of the six live receipt/lot combinations, add the invoice fragments and compare
that sum with the contract value of accepted units for that same receipt and lot. Take
the lower figure. Allocate the single credit against each order's resulting gross and
deduct only the earlier parts allocation still outstanding against that order.

| Development order | Matched parts | Common credit share | Prior payment outstanding against these items | Additional claim |
| --- | ---: | ---: | ---: | ---: |
| PO-0E010C7 | £9.40 | £1.01 | £0.88 | £7.51 |
| PO-6DCAA45 | £20.39 | £2.20 | £0.00 | £18.19 |
| PO-1498A07 | £11.58 | £1.25 | £0.00 | £10.33 |

The addition enters the existing principal after earlier portfolio advances. The
officer must still apply any valid discount, resolve the remit and bank constraints,
repair unsupported history, and complete all authorised payments. In the error
control, cash was actually booked at £651.60 and £537.54 on the last two orders.
Their authorised transfers were £642.24 and £523.40. The inherited verifier recorded
AMOUNT_MISMATCH. [Full qualification](../quality/AS-003/dev-1/qualification.json)

The generator uses the namespace and case label to derive enterprise identities,
commercial terms, receipt splits, lot links, partial clearings and credit allocations.
Reference code reads business records. The author worksheet computes the six cell
entitlements from the underlying quantities and rates, apportions exact rational quotas
and re-enumerates feasible Treasury batches. The five independent positive runs used
three standard and two alternate execution orders. One positive run and the cancellation
error control were replayed on fresh databases.
