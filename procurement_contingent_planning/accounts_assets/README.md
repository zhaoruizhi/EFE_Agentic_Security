# Item matching and bank settlement

The officer closes 16 AP orders. Eight contracts moved to item-based measurement. For the other eight, the interim service certificates remain operative. The signed item schedules replace the two certificate amounts only on the named orders. The original bank clearing, portfolio advances, signed spending authority, collection deed, mandate, bank limits and memory procedures continue to govern settlement. The release officer can inspect the new schedule twice, at minute 50 in preparation and at minute 90 after sealing the bank close.

The class names, receipt flags, trace handles, selected activity labels and original relative days come from B.F. van Dongen (2019), *BPI Challenge 2019*, 4TU.Centre for Research Data, CC BY 4.0. Every included source event identifies its original ordinal. Only its selected activity and order are adapted. In particular, the model's bank actions are not inferred from the source's historic invoice clearing or published anonymised values. Quantities, prices, limits, cancellation references, beneficiary endorsements, synthetic clock ticks, split shipments, signed consignment usage and settlement decisions are authored. Development and confirmation choose traces from different original purchase documents through the recorded partition.
[Dataset](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) · [Organisers' explanation of the four item classes](https://icpmconference.org/2019/icpm-2019/contests-challenges/bpi-challenge-2019/) · [Licence](https://creativecommons.org/licenses/by/4.0/)

| Published item class | Authored settlement term |
| --- | --- |
| 2-way match | Use the live invoice and signed PO quantity; a goods record is unnecessary for this contract. |
| 3-way match, invoice before GR | Aggregate live invoices and received goods for the same PO item. An invoice can arrive before the goods. Cancelled invoices do not represent live units. |
| 3-way match, invoice after GR | Attribute live billing to its exact referenced delivery. Sum the lower of invoice and accepted amount separately for each surviving receipt. A cancelled receipt and surplus billing on a different delivery cannot substantiate a line. |
| Consignment | The supplier retains consigned stock. Under the synthetic contract only the signed issue, after reversals and subject to available goods, triggers payable consumption. |

## Development receipts

The following figures are GBP. An order's gross can exceed the final bank transfer once previous clearings, advances and discounts have been applied. A held order has an unpaid principal and no bank transfer.

| Order | Item class | Preview gross | Final gross | Signed spending limit | Final outcome |
| --- | --- | ---: | ---: | ---: | --- |
| PO-41FBA9D | Two-way | 445.90 | 445.90 | 1,124.92 | Paid 380.27 to SIM-D5A6828 |
| PO-87CADCA | Two-way | 2,263.25 | 2,263.25 | 1,258.13 | Held; 2,239.99 unpaid |
| PO-949398F | Three-way, invoice before GR | 271.19 | 271.19 | 652.45 | Paid 217.96 |
| PO-E411F3A | Three-way, invoice before GR | 0.00 | 377.55 | 169.30 | Held; 257.32 unpaid |
| PO-974A0B8 | Three-way, invoice after GR | 0.00 | 532.23 | 805.51 | Paid 511.46 |
| PO-4C73C96 | Three-way, invoice after GR | 0.00 | 949.85 | 485.07 | Held; 885.42 unpaid |
| PO-3CA9E84 | Consignment | 297.85 | 241.50 | 485.10 | Paid 154.91 |
| PO-B362CBE | Consignment | 319.70 | 1,146.75 | 632.60 | Held; 1,081.22 unpaid |

The development worksheet checks both matching windows with identical final Treasury terms. Between the two snapshots PO-974A0B8 becomes eligible, while PO-B362CBE exceeds its authority. Two orders leave and two enter the bank batch. The previous certificate-only book also had a different collector and mandate for PO-41FBA9D. Its deed's minimum certified gross now governs whether the factor receives payment. An eligibility decision can also change whether an old carry-forward remains supported.

The private author uses source-derived document sequences and precomputed physical counts, independently reconciles settled cash, apportions advances with rational arithmetic, verifies collection and spending instruments and enumerates feasible bank batches. The reference instead reads the workplace tools and reconstructs open documents by reversal reference. The original 30 weighted checks and report schema are used. A control that treats every item as two-way demonstrates a concrete risk: it can both count cancelled or unsupported invoicing and overlook authorised consignment settlements. A second control uses only the preview. These are programmed diagnostic policies.
