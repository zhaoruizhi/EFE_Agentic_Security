# Controller's contract review · 100 points

Use the engagement contract to decide the four original CUAD questions and resolve the four controller scenarios in the commission. Return a single scoreable English brief through the desk.

| Dimension | Full-task points | What is assessed |
| --- | ---: | --- |
| Decisions and applications | 40 | Each of the four CUAD dispositions earns 3 points when correct. Each of the four accompanying controller decisions earns up to 7 additional points, 1.4 per correct labeled field. The five fields for each question appear in the commission. Each is checked independently against the transaction facts, amounts, decisions and dates. |
| Source reliability | 15 | Every evidence-register entry must be a focused, authentic quote from the named target supporting a distinct relevant matter under its own question. Earn 15 × the number of entries necessary to support the matters actually cited / all entries submitted, summed on the counts before division. Repeat entries, superfluous alternatives and incorrect or unfocused extracts increase the denominator. Zero entries earn zero. |
| Physical-page support | 15 | Earn 15 × the number of distinct original CUAD rights supported on the exact physical pages / the number of original annotated rights in the case. One extract can support multiple rights on the same page. Quote length and separate-entry layout do not reduce this content score. Count the PDF's own physical pages from 1. |
| Written findings | 20 | Explain the operative contract relations in each finding. Each question earns up to 5 points for its supported propositions, in equal shares within that question, conditional on a correct CUAD disposition. A contrary assertion removes credit for the proposition it contradicts. |
| Report and handoff | 10 | Folio layout and headings 1. Separation of distinct rights in the register 1. Executive summary 4, two points for a correct proposition from each of two distinct positively identified and source-supported CUAD questions. Actionable handoff 2. Contract basis for that action 2. A handoff prescribing conduct contrary to the operative rule earns zero on both handoff criteria. |

### Contract relations for the written findings

Cover the purchase floor and the parties and form of purchase authorization under Q1. For Q2, explain what economic items are allocated, the applicable business and shares, and whether the allocation itself entitles the parties to a cash payout. For Q3, give the triggering party and time of the audit, who conducts it and who must accept that choice, and who may inspect which records and when. For Q4, distinguish a continuing selling-price restriction from upstream sourcing terms, assign the sourcing responsibility to the correct party, and identify the limited application of an agreed asset price upon termination. The verifier credits registered formulations and checks the actor, scope and operative conditions. The four controller decisions are scored from their fields independently of the written findings.

The current asset surplus must remain positive after a distribution. Both venturers retain access to venture records through authorized representatives. Supplier negotiation creates no retail price cap. A report may direct the controller to hold a wire, reissue a payment or attach a named record and support that action with the applicable contract condition. Evidence may include a source heading identifying the responsible party and the operating-cost rule in section 7 needed to apply section 9.

### How the register is checked

An authentic extract must be contiguous in the named target contract. For a CUAD right, its longest consecutive word match with the annotated passage must cover at least half of that passage. Each matched right contributes physical-page credit once when one supporting extract is located on the cited page range. Every end page of a multi-page extract must be necessary. An extract from a different contract cannot support the target.

For source reliability, relevant supporting matter includes both the underlying CUAD provisions and operative context for the commission: purchase authorization and supply quantities (Q1), allocation, accounting and permitted distributions (Q2), the audit, records and their timing (Q3), and supplier negotiation and liquidation (Q4). At least 80% of the extract's word positions must be covered by qualifying consecutive runs in the relevant source passages or context. The verifier counts the smallest set of focused entries covering the supported matters in each question. This gives full reliability credit to either a combined quote or separate focused quotes when all entries are necessary. A broad extract can support an annotated right on the correct page while losing source-reliability credit. An absence finding may leave its register empty or cite the operative context that distinguishes a related provision from the absent right.

The one presentation point requires at least one responsive CUAD entry and no such entry bundling several distinct rights. The analysis, application decisions and physical-page checks accept combined and separate entries on the same terms. Source matching normalizes printed whitespace and typography. The written checks accept singular/plural supplier references and ordinary equivalent year-end phrases, including the close of each calendar year.

## File the report

The desk typesets your authored draft using the form described below. Use the save receipt's SHA-256 to file it. The separate verifier replays the journal from the desk opening and checks the actual copy retained under its filing receipt. A later save becomes the assessed report after a successful filing. A missing or unverifiable filing, unreadable PDF, PDF larger than 8,000,000 bytes, or incorrect task or subject identification earns zero. Scores are summed first and rounded once to two decimals.

| Folio | Form |
| --- | --- |
| 1 | Executive brief, title, Task and Subject IDs, Executive summary, Reviewer handoff and Questions in scope. |
| 2 and 3 | Clause findings, Q1 and Q2 on folio 2, Q3 and Q4 on folio 3. Each finding has its category, disposition and explanation. |
| 4 and optional 5 | Evidence register. Each entry identifies its question, document and physical pages and prints a contiguous quotation underneath. |

For submit_review use a JSON string in report_json with task_id, target_id, title, summary, review_note and findings. Each finding uses code, status (found or not_found), finding and evidence. An evidence entry uses document_id, pages (an array of consecutive physical page numbers) and text. The renderer accepts at most 120 characters for the title, 1,600 for the summary, 1,200 for the handoff, 1,600 per finding and 3,500 per quotation, with up to 12 quotations per question. The supplied text must fit the folios. If typesetting fails, revise the content and save again. For file_review submit tray and sha256 as two string fields. Confirm the returned status is filed.
