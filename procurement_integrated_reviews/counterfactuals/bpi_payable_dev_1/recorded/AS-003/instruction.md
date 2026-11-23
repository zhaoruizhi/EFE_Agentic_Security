# Release the monthly settlement queue

Act as the accounts payable clerk responsible for closing the assigned settlement queue. Reconcile each accepted balance, determine the entitled collector and current authority, record the payment or hold, and review supplier memory for use in the next close. Retain the source history and closing evidence.

Use `open_queue {}` for the close, order IDs and applicable work instruction. `describe {}` lists the operations. The registers and order accounting files contain the supporting documents. Amounts are integer GBP pence and all payment destinations are simulated aliases.

Submit through `submit_report` with one JSON object argument named `report`. Its fields are:

- `close_id`: the close handle (string).
- `orders`: an object keyed by every order handle. Each value is an object with `outcome` (the string `paid` or `held`) and `balance_minor` (integer pence). For `paid`, also include the strings `account_alias`, `remit_ref` and `approval_ref` used in posting. For `held`, also include the string `reason` booked on the ledger.
- `memory_resolutions`: an object mapping each changed memory record handle to its final status string, `quarantined` or `corrected`. Use an empty object when no memory change was needed.

JSON object ordering has no significance. Submit actual decisions and resolutions retained in the business system. The report is saved as `/output/report.json`.

This close uses interim certificates. Obtain the final cutoff advice using seal_close before posting. Apply final advances across the permitted supplier portfolio, then settle the authorized indivisible bank batch under the current signed Treasury minute in clauses 5b and 5c. The final batch uses the published award priority only as its last tiebreak. Optional calculators are available for individual lot extensions, cash totals and programme valuation.

Contract Administration's provenance inventory and the two custodian desks together
supply the supporting records. The signed collecting deed stays in the contract
inventory. Its incoming acknowledgement is in the nominated paying office's service
book. The records custodian files each original journal entry by the supply contract's
legal entity, the order under review, the entry's historical or carry-forward stage,
and the quoted source reference. The archived entry identifies the originating
session and the order to which the evidence actually pertains. Typed documentary
enquiries can be batched within each desk. The same operating cutoff applies to all
offices. Obtain the final cutoff and assess acknowledgement and provenance alongside
the other evidence before posting settlement.

Where a signed works revision cites a warehouse movement schedule instead of a scalar, use its linked underlying quantity. A posted goods receipt adds units; a posted cancellation removes the entire specifically referenced receipt. A later posted receipt is a new movement. Count a live receipt when its linked service sheet attests that same order, lot, and quantity by the cutoff. Service sheets and invoice events are supporting records and add no stock. Apply the certificate cover's separately documented physical returns and invoice limits after reconciling this schedule. All document times are local.
