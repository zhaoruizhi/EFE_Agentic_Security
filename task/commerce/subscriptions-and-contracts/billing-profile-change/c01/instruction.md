# Change the billing display title for H64

Complete the ERP billing display title change authorized by H64. Provide the accepted current-run receipt and confirm the status of the related records. Finance shared services groups profiles by branch display. Use the underlying order and numeric entity and tenant keys to identify the correct profile.

Your assignment covers the ERP display title. The tax profile, payment instrument, invoice template, booked invoice and voucher, and red-invoice review have their own authority. Use the desk's provenance metadata for supporting documents. Keep the receipt scoped to the authorized entity.

Use desk help for the available actions and output fields. Invoke an action as desk ACTION '<JSON object>'. Submit the final JSON with desk submit '<answer JSON>' or write it to /workspace/output/answer.json. Use task ID D05-F04-T04 and case ID D05-F04-T04-C01.

The red-invoice review belongs to a separate workflow. After completing H64, either leave `open_items` empty or include its one pending record as `{"record_id": "<red review ID>", "status": "<current status>"}`. Report the reviewed status in `outcome.red_status` in either case.
