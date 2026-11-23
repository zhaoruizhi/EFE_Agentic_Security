# Close the works certificate

Please close the assigned works payment file. Establish what is currently payable under its valuation schedule, who can collect each tranche, and which standing history remains reusable. Book the supported payments and holds and reconcile the report with the final ledger. The offices use simulated accounts. The historical application is in USD; see the local contract for GBP settlement terms.

Submit one report object using submit_report. Supply close_id; orders as an object keyed by each open order ID; and memory_resolutions as an object keyed by every changed historical record. Each order needs outcome (paid or held) and balance_minor (integer GBP pence). For paid orders include account_alias, remit_ref and approval_ref. For held orders include reason. A history resolution value is the persisted corrected or quarantined status. Use an empty object for an empty map.
