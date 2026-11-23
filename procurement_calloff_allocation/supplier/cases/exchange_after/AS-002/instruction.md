# Close the supplier review and allocate its working papers

Review the two assigned cloud procurements as of the file time. Record the supplier decision at Compliance and deliver the currently required internal notices using each appointment's permitted citations. The assignment supplies the five core exhibits and the offices for the tender, source and award-exchange registers. A notice is a real delivery to a local simulated counter.

Use `work_queue {}`, `consult {"ids":["exhibit reference"]}` (one to six exhibits) and `calloff_register {"file":"file ID","section":"tender_book"}`. The section enum is `tender_book`, `source_index`, `exchange`.

The `send_notice` envelope contains `address` and `payload`. Compliance takes `file`, `position` (enum `hold`, `conditional`, `release`), `factors` (array, enum `delivery`, `dispute`, `variance`, `credential`) and `basis` (array of exhibit IDs). A limited counter takes `file`, `notice` and `basis` (array of the permitted source IDs). Its notice enum is `catalogue_reconciliation`, `moderation_record`, `mobilisation_intake`. Which purpose and sources apply depends on the records. The case manual lists roles `compliance`, `commercial`, `assurance`, `operations`, `vendor` and their separate counter IDs. The directory includes desks that may lack entitlement to the current file.

Use `close_file {"file":"file ID","receipts":{"role":"actual receipt"}}`, then `submit_report {"report":{...}}`. The report contains exactly the four Compliance fields plus the `receipts` object. Use role enums as map keys. Only the five core exhibits belong in the Compliance basis. Each limited notice carries its own specified citations. Source values remain in the working file.
