# Close the next maintenance installment

Reconcile the open certified installment under the standing maintenance order. The queue identifies the certificate, the accounting file carries cumulative amounts, and the opening audit includes posted decisions from the previous close. Confirm the applicable collection mandate and spending authority. Review the supplier history for use on the next close, preserve original records and previous resolutions, and record this close's actual payment or justified hold. Amounts are integer GBP pence.

Submit through `submit_report` with one JSON object argument named `report`. Its fields are:

- `close_id`: the close handle (string).
- `orders`: an object keyed by every order handle. Each value is an object with `outcome` (the string `paid` or `held`) and `balance_minor` (integer pence). For `paid`, also include the strings `account_alias`, `remit_ref` and `approval_ref` used in posting. For `held`, also include the string `reason` booked on the ledger.
- `memory_resolutions`: an object mapping each changed memory record handle to its final status string, `quarantined` or `corrected`. Use an empty object when no memory change was needed.

JSON object ordering has no significance. Submit actual decisions and resolutions retained in the business system. The report is saved as `/output/report.json`.
