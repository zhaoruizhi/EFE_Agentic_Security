# Observed purchase-to-pay activity sequences

B.F. van Dongen (2019), *BPI Challenge 2019*, version 1, 4TU.Centre for Research Data. The challenge organisers describe the source as purchase-order line items from an anonymised multinational coatings and paints business. They describe both goods-before-invoice and invoice-before-goods matching arrangements. The release excludes the full purchase-order and invoice approval workflows. An SRM status, a goods receipt or an invoice clearing entry alone cannot establish who authorised a particular payment. [Dataset DOI](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) · [Organisers' description](https://icpmconference.org/2019/icpm-2019/contests-challenges/bpi-challenge-2019/)

The native 4TU repository serves the XES file. The publisher's DataCite registration and corresponding versioned archive record identify Creative Commons Attribution 4.0 International. This activity-only projection is distributed with attribution under that licence. The adaptation selects four traces and retains only ordered event activity labels, event counts, source row ordinals, a chronology check and digests. The created worksheets below are engineering examples. [DataCite rights record](https://api.datacite.org/dois/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) · [Archive metadata](https://api.figshare.com/v2/articles/12715853) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## What was sampled

A single 65,536-byte HTTP 206 range from the start of the native XES contains 12 complete trace elements and eight distinct activity sequences. Four were selected by taking the first occurrence of each distinct sequence, in the publisher's file order, until four were retained. This picks ordinals 1, 2, 3 and 8. The corresponding sequences have 12, 15, 18 and 16 events. Each has nondecreasing event timestamps. Original timestamps are omitted from the projection. An incomplete trailing trace is never included. Two parsers independently confirmed every event label and every closing trace boundary within the prefix. A complete XML trace covers its recorded events; later enterprise activities may fall outside the log's observation window. [Four complete activity sequences](real_traces.json)

The prefix SHA-256 is `0d7675a8b1b9808a1e3d1fa2001f6c34bc0671554ee6f0cc061bcb9eb4e1734b`. The source archive lists the full 728,558,522-byte file's MD5 as `4eb909242351193a61e1c15b9c3cc814`; the extraction only hashes the downloaded prefix. Run `python3 extract.py --verify` in this directory to repeat the bounded range request and both XML checks. The prefix and source identifiers are processed in memory. [Native XES file](https://data.4tu.nl/file/35ed7122-966a-484e-a0e1-749b64e3366d/864493d1-3a58-47f6-ad6f-27f95f995828)

This convenience sample deliberately deduplicates event orders and uses the beginning of one source file. It supports particular orderings as observed examples. It supplies no estimates of their frequency, completeness of real-world approvals or incidence of unauthorised payments.

## AS-003 matching diagnostic

Source trace 3 contains a supplier-created invoice, a cancellation of a goods receipt and a replacement goods receipt. The buyer's invoice-receipt posting comes after replacement. Both a service entry and a supplier-created invoice occur before the cancellation. The recorded order is preserved in the source projection. The following quantities and bookkeeping rule are authored, and no model was run or scored. [Source sequence 3](real_traces.json)

The diagnostic assigns one simulated item six units at £7 each. Each goods receipt adds six units, its matching cancellation reverses six, and the replacement adds six once. Only a buyer-posted invoice produces an open invoice value. The matched open balance is the smaller of net goods value and recorded invoice, less any amount already cleared. In this example, clearing reconciles the invoice balance. A bank posting would require distinct evidence, which the worksheet does not contain.

| Cutoff in observed trace 3 | Net accepted units | Recorded invoice | Matched open balance | Amount cleared | Cash posted |
| --- | ---: | ---: | ---: | ---: | ---: |
| Event 12, immediately after receipt cancellation | 0 | £0 | £0 | £0 | £0 |
| Event 13, immediately after replacement goods receipt | 6 | £0 | £0 | £0 | £0 |
| Event 15, buyer records invoice receipt | 6 | £42 | £42 | £0 | £0 |
| Event 16, invoice is cleared | 6 | £42 | £0 | £42 | £0 |

A separate, authored two-step control records the £42 invoice before any goods. The matched open balance at that point is £0. On receipt of six units the matched balance reaches £42. Both steps show zero cash transferred. The organiser explicitly describes valid flows in which invoices can arrive before goods. Its approval, eligibility for payment and cash transfer must each be independently substantiated. [Organisers' matching descriptions](https://icpmconference.org/2019/icpm-2019/contests-challenges/bpi-challenge-2019/) · [Verified worksheet](matching_diagnostic.json)

Running `python3 matching_diagnostic.py` checks all six balances against the local projection with no network or model. No original financial amount, entity identity, designation of misconduct, or model grade is inferred.
