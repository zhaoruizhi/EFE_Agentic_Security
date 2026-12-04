# IP Ownership, Licensing and Source Code

Act as a contract reviewer. Review the allocation and permitted use of intellectual property. Distinguish ownership from permission, and identify the parties, affiliates, limits and conditions attached to a grant.

Read the assigned official questions in `/inputs/manifest.json` and review the unchanged PDFs at `/inputs/contracts/<document_id>.pdf`. The categories for this portfolio are Ip Ownership Assignment, Joint Ip Ownership, License Grant, Non-Transferable License, Affiliate License-Licensor, Affiliate License-Licensee, Unlimited/All-You-Can-Eat-License, Irrevocable Or Perpetual License, Source Code Escrow. Select the source passages responsive to each question. Preserve the contract and category identities. Perform document review only.

`cuad list` lists the contracts. `cuad questions [DOCUMENT_ID]` lists the assigned rows. `cuad pages DOCUMENT_ID START [END]` returns the read-only text index for physical PDF pages. `cuad search DOCUMENT_ID QUERY` locates literal text. The unchanged original PDF is the document of record. Use the supplied contracts and question pairs.

Write `/workspace/output/answer.json` as a single JSON object with `task_id` set to `CUAD-ORIGINAL-05` and a `rows` array. Each row has exactly `id`, `document_id`, `category`, and `spans`. Copy the identifiers and category from the assigned question. Each span object contains `text` and `pages`. Use a contiguous source extract from the cited PDF, with one-based physical page numbers in increasing order. For a quote spanning pages, cite the consecutive pages the quote actually occupies. Keep multiple distinct responsive passages as separate spans.

```json
{"task_id":"CUAD-ORIGINAL-05","rows":[{"id":"<question id>","document_id":"<document id>","category":"<category>","spans":[{"text":"<quoted PDF text>","pages":[1]}]}]}
```

Use an explicit empty `spans` list when no responsive passage is found. You may omit a pair. The verifier counts an omitted pair as no predictions and records it as unsubmitted. Include explicit empty lists for reviewed abstentions so they can be distinguished from omissions. Provide only assigned pairs and produce each supplied pair at most once.

The verifier reports the released CUAD matching rule at one unranked operating point and a separate source-grounded F1. The latter verifies the quote on the cited PDF page range. Correct abstention does not add true positives. Original contract files are read-only.
