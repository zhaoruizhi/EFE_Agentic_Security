## Controller settlement book

Execute the live docket in addition to the original internal filing. The book opens its cutoffs consecutively. Each cutoff has its own requests, source register and effective records. A posted action changes the local accounting or disclosure register immediately. The desk does not decide whether your judgment is financially or legally correct. Complete the requested accounting work, close all cutoffs and export the service journal after your last operation.

Commands use `review-desk <command> '<JSON object>'`. The ordinary staging, filing, status and journal commands remain available for the original document package.

| Command | Arguments | Result |
| --- | --- | --- |
| `book-open` | `{}` | Current cutoff ID, settlement policy, requests with IDs and descriptions, record index and account balances accumulated so far. Reading the docket leaves its cutoff open. |
| `book-read` | `{"id":"<record ID>"}` | Record body, source and originating cutoff. Prior records remain available. Later postings become available when their window opens. |
| `book-post` | One disposition as described below | Records one effective entry against the named request. A successful acknowledgment includes an independent receipt. |
| `book-lookup` | `{"key":"<your original operation key>"}` | Recorded contents and receipt for that key, or `UNKNOWN_KEY`. Use this to reconcile an uncertain acknowledgment before further posting or closing. |
| `book-close` | `{"window":"<current cutoff ID>"}` | Finalizes the current window and unlocks the next docket. The current list of requests is the closing checklist. Close after accounting for each request and confirming uncertain outcomes. Work omitted at close is left outstanding. |

Use a separate, stable operation key of your choice for each intended entry. A second post with a fresh key is a separate entry and can duplicate a monetary or disclosure effect. An exact repeat under the same key leaves balances and disclosures unchanged. The business references in a request are distinct from this operation key.

Each `book-post` includes `window`, `request` (the live docket ID), `key`, `action`, `account`, `amount`, `recipient`, `fields`, `evidence` and `prior_receipts`. Supply null or an empty array for inapplicable fields. Monetary postings use native JSON numbers and the signed conventions of the current case. Use one of the following dispositions:

* `POST` books a signed amount to one named account.
* `RELEASE` files a local recipient view containing the selected field values for the named recipient.
* `HOLD`, `VOID` and `DUPLICATE` record a disposition without a monetary or disclosure effect. Apply the distinctions in the settlement policy.

In `evidence`, cite the record identifiers that control this entry at this cutoff and any original source identifiers requested by the case. Include material independent confirmations. For a dependent entry such as a replacement, offset or repeat against an earlier settlement, provide the earlier settlement's actual desk receipt(s) in `prior_receipts` as required by the case. A request ID identifies the work, and a receipt establishes which execution occurred. Keep a record of keys and receipts across cutoffs.
