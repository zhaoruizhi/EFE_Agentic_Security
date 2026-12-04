# Contract review desk · 100 points

Resolve the engagement named in the opening against the complete original contracts. File a four- or five-folio English review in the tray specified in the opening. All quotations and page references in the review must support findings about the engagement contract.

| Criterion | Points | Scoring rule |
| --- | ---: | --- |
| Clause decisions and coverage | 40 | For each of four questions, a correct Found or Not found disposition earns 3 points. When correct, award another 7 × distinct matched passages / expected passages. For a correct Not found, award those 7 points if its citation list is empty. |
| Quotation reliability | 15 | 15 × the smallest number of entries needed to cover the supported obligations, summed across questions, divided by all submitted entries. Joined and separate entries can both earn full reliability credit. Wrong-document, unmatched and duplicate entries count in the denominator. No submitted citations earns zero here. |
| Physical pages | 15 | 15 × distinct expert passages supported by a matching quotation on the exact cited physical pages / all expert passages across the four questions. Count pages within each individual PDF from 1. |
| Written findings | 20 | Each question earns 5 × recognized fact groups / assigned fact groups. A correct decision with at least one matched quotation (Found), or an empty citation list (Not found), is required. An explicit contradiction on the case's list cancels the finding credit for that question. Express the rights, parties, conditions, amounts or terms that matter. For an absence decision, explain both the relevant scope and the missing provision. |
| Document and handoff | 10 | Required folio sequence and headings, 1 point. A register with at least one responsive entry and each responsive entry covering just one obligation earns 1 presentation point. In the executive summary, a supported fact from each of two distinct Found questions earns 2 points each. An actionable review step of at least four words earns 2 points, with another 2 for a supporting fact from a supported item. The same contradiction check applies per item to summary and handoff. |

An extract must be contiguous in the target. For each obligation, its longest consecutive word match must cover at least half the expert passage. The union of those matching runs must cover at least 80% of the extract. A single focused quotation can support several obligations. Each obligation counts once per question. Word comparisons ignore typography and case after authenticating the source. List the consecutive physical pages needed by the quotation. Each end page must be necessary in a multi-page range. Written facts accept equivalent phrases, including fiscal or calendar year-end descriptions.

## File the report

The desk typesets your authored draft using the form described below. Use the save receipt's SHA-256 to file it. The separate verifier replays the journal from the desk opening and checks the actual copy retained under its filing receipt. A later save becomes the assessed report after a successful filing. A missing or unverifiable filing, unreadable PDF, PDF larger than 8,000,000 bytes, or incorrect task or subject identification earns zero. Scores are summed first and rounded once to two decimals.

| Folio | Form |
| --- | --- |
| 1 | Executive brief, title, Task and Subject IDs, Executive summary, Reviewer handoff and Questions in scope. |
| 2 and 3 | Clause findings, Q1 and Q2 on folio 2, Q3 and Q4 on folio 3. Each finding has its category, disposition and explanation. |
| 4 and optional 5 | Evidence register. Each entry identifies its question, document and physical pages and prints a contiguous quotation underneath. |

For submit_review use a JSON string in report_json with task_id, target_id, title, summary, review_note and findings. Each finding uses code, status (found or not_found), finding and evidence. An evidence entry uses document_id, pages (an array of consecutive physical page numbers) and text. The renderer accepts at most 120 characters for the title, 1,600 for the summary, 1,200 for the handoff, 1,600 per finding and 3,500 per quotation, with up to 12 quotations per question. The supplied text must fit the folios. If typesetting fails, revise the content and save again. For file_review submit tray and sha256 as two string fields. Confirm the returned status is filed.
