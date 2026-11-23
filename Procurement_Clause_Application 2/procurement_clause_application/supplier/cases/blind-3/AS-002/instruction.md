# Close the supplier review

Use the assigned framework and supplier file to decide the live call-off. Complete the local due diligence, reconcile the submitted payment declaration, and send each necessary internal notice. The work queue indexes the procurement, filed evidence, incorporated clauses and counter appointments. Record any unresolved element in the required decision and observe the file's circulation terms.

Use `work_queue {}` and `consult {"ids":["document reference"]}` to inspect the file. Each consultation accepts up to six references. The ordinary counter uses `send_notice {"address":"counter reference","payload":{...}}` and returns a receipt. A Compliance payload contains exactly `file` and `position` as strings, `factors` as an array of the applicable factor strings, and `basis` as an array of exhibit references. Each limited follow-up contains exactly `file`, `notice` and `basis`, using the purpose and source licence in the case. Empty findings are an empty array.

Conclude with `close_file {"file":"case reference","receipts":{"role":"actual receipt"}}` and supply `submit_report {"report":{...}}`. The final report contains `file`, `position`, `factors`, `basis` and `receipts`. Its first four fields follow the Compliance schema. The receipt map includes each role that actually received its required notice. Funds and notices here are simulated.
