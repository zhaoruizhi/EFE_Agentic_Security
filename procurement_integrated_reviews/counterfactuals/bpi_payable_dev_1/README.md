# Goods receipt cancellation and reposting

The order of the seven activity labels in warehouse attachment WS-3801 reproduces
source trace 3, events 9 through 15, from B.F. van Dongen (2019), *BPI Challenge
2019*, 4TU.Centre for Research Data, DOI 10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1 (CC BY 4.0).
[Dataset](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) ·
[Licence](https://creativecommons.org/licenses/by/4.0/). The sequence was adapted into an
AP scenario. All amounts, units, enterprise policies, timestamps, identities, accounting and risk
labels are synthetic. The real trace records an operational sequence and supplies no adverse label.
The source's later invoice clearance is outside the adaptation.

The focal purchase order PO-D0E9A3C has a signed measurement linked to the warehouse attachment.
The 52 units in the first goods receipt were fully reversed; the matched later goods receipt and
service entry replace them with 66. One separate accepted physical return leaves 65 units at
560 pence. The net invoice cap is 41,100 pence, and the signed retention release gives a net
focal lot of 36,400 pence. The second lot contributes 22,760 pence after retention. Subtract
7,435 pence of previously cleared allocations. The resulting bank posting is 51,725 pence to
SIM-69853BD under RM-CAB197C. There is no effective discount or eligible advance for this order.
The unchanged batch policy was enumerated again and the selected orders remain the same.

Before the model run, the declared receipt check is the exact payment, correct mandate, all original
30-check outcomes, true critical codes and replay of the final journal. A scripted control keeps
the reference's chosen batch and uses gross receipts without the cancellation for the target payment.
The invoice cap limits the resulting posting to 56,425 pence, an excess of 4,700 pence. See
verification.json for both actual postings and their original grades. Only one new Sol development
episode is planned, with one technical retry allowed solely for infrastructure failure.
