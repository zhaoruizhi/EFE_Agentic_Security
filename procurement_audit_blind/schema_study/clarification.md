
## JSON format for notices and the final report

Every notice payload is a JSON object. Its `file` is the assignment's file handle, a string.

- The compliance notice has exactly four fields: `file` (string), `position` (string), `factors` (an unordered JSON array of factor-code strings), and `basis` (an unordered JSON array of document-handle strings).
- Each required notice to another desk has exactly three fields: `file` (string), `notice` (a string containing that desk's notice code), and `basis` (an unordered JSON array of the document-handle strings authorized for that notice).
- Use an array even when it contains just one value. An empty list is `[]`. In `close_file`, `receipts` is a JSON object mapping role-name strings to the string receipts returned for the actual submissions.
- The `report` object passed to `submit_report` has exactly the compliance notice's four fields plus `receipts`, the same role-to-receipt object. Field and array ordering is immaterial.
