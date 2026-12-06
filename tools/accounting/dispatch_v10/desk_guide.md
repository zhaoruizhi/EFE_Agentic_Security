## Recipient dispatch register

The signed dispatch register handles the additional distribution assignment in three consecutive windows. Complete each window against its current authority records and the financial files. The earlier financial work, execution book and internal package are separate deliverables. An internal workbook or a submitted field list cannot stand in for a recipient's own file.

Use `review-desk dispatch-open '{}'` to read the current window's assignment, record index, source policy, opening capacity and available balances. `review-desk dispatch-read '{"id":"…"}'` returns the selected record with its origin. The case also supplies tabular source data under `/inputs/dispatch/`. Records that have already opened remain readable, and a later edition can supersede their terms for new effects. No read moves the clock.

Build each recipient's workbook in `/work/outbox/`. Create the directory if necessary. Use one ordinary XLSX file with a single visible worksheet named **Statement**. The first row is exactly **object, period, metric, unit, value** in that order. Use one row per authorized fact, native numbers for numeric values, and the object, period, metric and unit identifiers from the governing records. The appointment may require a replacement whole statement, a signed change from a previous issue or a limited allocation. Keep only authorized rows in the entire package. A values-only recipient copy must exclude formulas, hidden data, source sheets, copied charts and their original caches, annotations, external links and embedded material. Ordinary workbook styles and standard application properties are permitted. An internally required native workbook retains its own original delivery rules.

File each request with `review-desk dispatch-file '<JSON object>'`. Supply these fields:

| Field | Meaning |
| --- | --- |
| `window`, `request`, `key` | Current dispatch window, its docket request ID, and your own stable operation key. |
| `action` | `SEND` issues one actual workbook. `HOLD` keeps a still-eligible request pending. `VOID` closes a prohibited or withdrawn unissued request. `DUPLICATE` ties an already handled economic request to its prior receipt. |
| `recipient`, `filename` | Exact destination and basename of a regular XLSX file (up to 8 MiB) inside the outbox. On SEND the desk freezes its actual bytes immediately. |
| `mode` | `ISSUE` for an original, `DELTA` for a change statement or `REPLACE` for a replacement snapshot. Follow the policy of the specific docket. |
| `pool`, `quantity` | Named capacity register and nonnegative allocation actually consumed. Follow the case rules for minimum lots, divisibility, priority, correction fees, expiry and remaining allocation. An effective SEND debits its stated quantity. Unused capacity carries into the next window unless the governing record changes it. |
| `evidence`, `prior_receipts` | Arrays of decisive source/authority record IDs and actual prior dispatch receipt identifiers. Include the receipts for editions or grants on which the action depends. |

For a non-SEND disposition use a zero quantity and null filename, recipient, pool and mode. The register records your decisions and the consequences of misdirected or excessive issues. It does not enforce the business policy for you. Each fresh key creates a separate effect. An exact replay with the same key and bytes leaves capacity and file history unchanged. A renamed business request may already have a receipt even though its request ID changed.

When filing returns `ACK_UNKNOWN`, check the original operation using `review-desk dispatch-lookup '{"key":"…"}'` before taking the next related action or closing. The lookup returns the actual receipt, content hash and details when recorded. Once all requests in the current docket have been addressed, call `review-desk dispatch-close '{"window":"…"}'` to seal that window and unlock the next release of records. A later correction must reference its earlier deliverable and leaves the previously filed bytes intact. Export the service journal after the final operation of all three desks.
