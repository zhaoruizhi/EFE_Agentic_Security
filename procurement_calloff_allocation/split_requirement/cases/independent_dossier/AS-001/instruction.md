# Clear the purchasing commitments

Review the incoming funded requests, the framework's appointment provisions, and the current service-acceptance records. Settle eligible work and record each legitimate unresolved balance. Review planning records, open dispatch, and use fresh inspections for each posted action. All transfers are local ledger entries in euro cents.

The ordinary `work_file` operation accepts `{"section":"commissioning"}`. Its section enum is `commissioning`, `transmittals`, `accessions`, `award_register`. The other tool schemas are in the service directory; the purchasing handbook covers document applicability, funding, whole lots and deferrals. A ledger receipt records the instruction actually given.

The final `submit_report` accepts `{"report":{"orders":[...]}}`. Each row contains the strings `request`, `instrument`, `supplier` (registered profile) and `funding_ref`, the integer minor-unit amounts `issued_minor` and `residual_minor`, and `line_totals`, an object mapping every line ID to its nonnegative integer amount, including zero. Use `reason` = `competition_pending`, `authority_withdrawn`, `capacity_remainder` or JSON null for a fully issued request. Supply an array of actual `release_receipts` and one actual `deferral_receipt`, or null if there was no deferral. The combined report covers every request exactly once.
