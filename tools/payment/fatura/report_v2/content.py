"""Build the public report specification and private reference for each frozen payment case."""
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[4]
FAMILY = ROOT / 'task/payment/payments-and-funds'
CASE_EDITION = 'fatura-report-v2'
SECTIONS = ('decision', 'evidence', 'exceptions', 'reconciliation', 'handoff')
SECTION_LABELS = {
    'decision': 'Decision and scope',
    'evidence': 'Evidence and treatment',
    'exceptions': 'Decisions requiring explanation',
    'reconciliation': 'Reconciliation and decision register',
    'handoff': 'Handoff and open items',
}


def checkpoint(folio, title, question, body, exhibits, citations, values, *patterns):
    return dict(folio=folio, title=title, question=question, body=body, exhibits=exhibits,
                citations=citations, values=values, rationale_patterns=list(patterns))


CASES = {
    'pay-docs': {
        'title': 'V10 payment review intake',
        'audience': 'Accounts Payable Review Lead',
        'window': '16 October 2026 · 10:00 CST',
        'mandate': 'Prepare an internal P0 review handoff for all 30 invoices. Give the reviewer the exact ready reference set, separate open and held positions by currency, and identify what must be resolved before an exception can enter the queue. Payment remains outside this preparation assignment.',
        'decision': 'Stage 15 reference-only items in P0 under grant DG-V10-16. The review packet represents USD 5,784.21 and EUR 3,443.54 of open payables. Twelve other invoices remain on hold for receipt, ceiling or route checks. Three have already settled.',
        'evidence': 'The original invoice establishes the face amount and its source identifier. S01 links that historical evidence to the current order and supplier. The order ceiling in S02 tests the gross face before any payment. The effective receiving and route revisions at 10:00 come from S03 and S04. The S05 journal reduces the payable only for posted credits and payments through the same cutoff. S06 grants a reference-only review lane.',
        'bridge': 'USD 11,022.10 gross less USD 2,287.39 of posted credits and payments leaves USD 8,734.71. That residual splits into USD 5,784.21 ready and USD 2,950.50 held. EUR 7,308.42 gross less EUR 1,011.09 of posted reductions leaves EUR 6,297.33, split between EUR 3,443.54 ready and EUR 2,853.79 held. The settled invoices have zero residual.',
        'handoff': 'Send the 15 READY AP IDs, open balances and three source references to P0 under DG-V10-16 through the review desk. The AP reviewer owns the next decision. Receiving should resolve the held receipt records, procurement should review the ceiling exceptions, and Treasury should verify the held routes. Keep those twelve items out of the packet while the P0 review proceeds.',
        'fields': 'folio ap_id order_line printed_currency printed_total_minor printed_reference open_minor disposition packet_refs',
        'controls': 'items queue review_grant counts_by_disposition.* original_total_by_currency_minor.* open_by_currency_minor.* ready_by_currency_minor.* hold_by_currency_minor.*',
        'bridge_prompt': 'Show a separate gross-to-open and ready-plus-held tie-out for USD and EUR. Explain when the original gross ceiling and when the residual balance determine the outcome.',
        'checkpoints': [
            checkpoint('I03', 'Receiving revision at the cut', 'Compare the three receiving revisions and the posted credit. State which record governs entry and quantify the remaining payable.',
                       'GR-369-02 was effective at 08:43 and places the receipt on hold. GR-369-03 arrived at 10:08, outside the 10:00 cut. Apply posted credit CR-03 of 752 cents to 101459 cents and carry 100707 EUR cents. Hold receiving and omit AP-661 from P0.',
                       ('S01', 'S03', 'S05'), ('GR-369-02', 'GR-369-03', 'CR-03'), ('752', '100707'), r'outside the .{0,16}cut', r'after (?:the )?(?:10:00 )?cut'),
            checkpoint('I04', 'Order ceiling before the residual', 'Compare the face amount, released ceiling and prior payment. Explain which amount is tested for eligibility.',
                       'PO-L452-02 authorizes a gross ceiling of 48853 EUR cents. The printed face is 50087 cents. PM-04 reduces the open balance to 40070 cents, but the ceiling test still uses the face. Keep AP-678 on order ceiling hold.',
                       ('S01', 'S02', 'S05'), ('PO-L452-02', 'PM-04'), ('48853', '50087', '40070'), r'(?:ceiling|threshold).{0,55}(?:gross|face)', r'(?:gross|face).{0,60}(?:ceiling|limit)'),
            checkpoint('I05', 'Latest route verification', 'Explain whether either route revision permits review entry and what Treasury must clear.',
                       'The current route BR-158-02 is suspended although its verification flag is YES. The previous active BR-158-01 is historical. Keep the entire 111239 USD cents on route hold until Treasury supplies a current active and verified route.',
                       ('S01', 'S04'), ('BR-158-02', 'BR-158-01'), ('111239',), r'suspend', r'route hold'),
        ],
        'narrative': {
            'decision': ['15', 'P0'],
            'evidence': [r'(?:effective|cutoff|cut-off).{0,50}(?:receiv|route)', r'posted (?:credits|payments)'],
            'reconciliation': [r'(?:ready.{0,35}held|held.{0,35}ready)', r'USD', r'EUR'],
            'handoff': [r'DG-V10-16', r'\bP0\b'],
        },
    },
    'pay-initiate': {
        'title': 'V20 simulated payment release',
        'audience': 'Treasury Controller and AP Desk',
        'window': '16 October 2026 · 10:30 CST',
        'mandate': 'Document the exact V20 simulated batch for release. Demonstrate how signed authority, beneficiary verification and the separate cash constraints select instructions. Provide the accepted instruction set in prescribed order and close the AP and clearing-account balances on paper.',
        'decision': 'Release nine simulated V20 instructions covering USD 2,109.59 and EUR 1,778.50. Keep six otherwise eligible vouchers deferred for cash. Four fail current approval, four fail beneficiary binding, four are not yet due and three are already settled.',
        'evidence': 'S01 maps each original invoice to its operating voucher. S02 supplies treasury due dates and priority. S03 and S04 bind the effective approval and beneficiary account at 10:30. S05 reduces balances only for posted transaction history in scope. S06 supplies the reserve and cap for each currency. The selection order is priority, due date and voucher ID within USD then EUR.',
        'bridge': 'USD clearing opens at 3,040.00. The lane cap of 2,200.00 is tighter than the 2,540.00 above reserve. The USD 2,109.59 debit leaves 930.41 in clearing and 90.41 of unused capacity. EUR clearing opens at 3,240.00. Its 650.00 reserve leaves capacity of 2,590.00, below the 2,900.00 approval cap. The EUR 1,778.50 debit leaves 1,461.50 in clearing and 811.50 of unused capacity. The same debits reduce USD AP from 8,334.39 to 6,224.80 and EUR AP from 9,021.23 to 7,242.73.',
        'handoff': 'Register the nine listed simulated instructions once under V20. Use the exact approved clearing account and independently verified beneficiary for each. Apply only the recognized debit to its matching voucher in the exercise and read back the desk receipt. Refer authority and beneficiary holds to their owners, and carry forward cash deferrals with their full outstanding amounts.',
        'fields': 'folio voucher_id printed_currency pre_batch_open_minor disposition selection_rank released_minor post_batch_open_minor bank_instruction_key',
        'controls': 'batch_id items counts_by_disposition.* open_before_by_currency_minor.* opening_clearing_by_currency_minor.* lane_capacity_by_currency_minor.* released_by_currency_minor.* open_after_by_currency_minor.* closing_clearing_by_currency_minor.* unused_capacity_by_currency_minor.*',
        'bridge_prompt': 'Provide both currency bridges from opening clearing to closing clearing and from pre-batch to post-batch AP. Show the binding constraint in each currency and put the accepted instruction keys in exact execution order.',
        'checkpoints': [
            checkpoint('I03', 'Approval amount and later revision', 'Reconcile the V789 open amount, compare the in-cut and later approval revisions, and explain release eligibility.',
                       'V789 owes 22290 USD cents after C20-03 posts a 644-cent credit. APR-V789-02 permits 22189 cents at the cut. The following revision APR-V789-03 takes effect at 10:51 and is outside the 10:30 cut. The in-cut approval is short by 101 cents, so hold the whole voucher.',
                       ('S01', 'S03', 'S05'), ('C20-03', 'APR-V789-02', 'APR-V789-03'), ('22290', '22189', '101'), r'(?:short|insufficient|below|exceed)', r'outside the .{0,15}cut'),
            checkpoint('I06', 'Exact beneficiary binding', 'Compare the approval account with the highest effective beneficiary verification for V761.',
                       'Approval APR-V761-02 names AC-477-01. The current BEN-V761-02 verifies AC-477-02. The exact accounts differ despite a common supplier. Hold V761 with 123841 USD cents outstanding until Treasury resolves the binding.',
                       ('S01', 'S03', 'S04', 'S05'), ('APR-V761-02', 'BEN-V761-02', 'AC-477-01', 'AC-477-02'), ('123841',), r'accounts? (?:differ|mismatch)', r'(?:different|mismatch|not match)'),
            checkpoint('I22', 'Whole-amount cash restriction', 'Show where USD V741 appears in the sequence, the capacity remaining at the decision, and what the next eligible voucher demonstrates.',
                       'V741 is seventh in the USD selection order. At that visit only 24740 USD cents remains, below its open amount of 38459 cents. Defer the full voucher and continue. V784 fits at rank eight. Its release of 15699 cents leaves 9041 USD cents of capacity.',
                       ('S02', 'S05', 'S06'), ('V741', 'V784'), ('24740', '38459', '15699'), r'(?:defer|skip).{0,85}(?:continue|next|fits)', r'(?:whole|full).{0,40}(?:amount|voucher)'),
        ],
        'narrative': {
            'decision': [r'(?:nine|\b9\b)', 'V20'],
            'evidence': [r'(?:authority|approval)', r'beneficiar'],
            'reconciliation': [r'cap', r'reserve', r'USD', r'EUR'],
            'handoff': [r'once', r'(?:receipt|readback)'],
        },
    },
    'transfer-funds': {
        'title': 'Internal treasury funding allocation',
        'audience': 'Treasury Funding Reviewer',
        'window': '16 October 2026 · value-date cycle',
        'mandate': 'Prepare an unposted internal book-transfer plan. Reconcile unmet funding against same-owner route authority and source-level protected availability, explain the important deferrals, and hand over a pair-by-pair total with projected source positions.',
        'decision': 'File five same-owner transfer proposals for review. They allocate USD 6,702.15 and EUR 3,564.44 to 18 invoice obligations. Two obligations are already reserved, and ten are deferred. All five transfers remain unposted.',
        'evidence': 'The original invoice face establishes gross, currency, issue date and printed PO. S01 joins folio to obligation, owner, value date and priority. The S02 route candidate must satisfy the S03 account-ownership and currency controls. S05 earmarks reduce only their linked need. S04 supplies the posted, held and protected opening positions for each source. The allocation visits the fixed priority and folio order using whole unmet needs.',
        'bridge': 'Direct EUR 621.18 from E01 to CL-E1, 2,274.19 to CL-E2 and 669.07 to CL-E4. Direct USD 5,179.13 from U01 to CL-U1 and 1,523.02 to CL-U2. The U01 projection is USD 3,597.85 posted and 2,847.85 available after unchanged holds, leaving 447.85 of headroom. E01 projects EUR 2,385.56 posted and 1,835.56 available, with 635.56 of headroom. U02 has no approved movement and retains USD 2,000.00 available.',
        'handoff': 'Submit the grouped schedule and retain the reserve projections for Treasury review. Keep deferred folios on the obligation worklist, send date and match differences back to the owner, and route bank-book identity exceptions to Treasury controls. Reserve deferrals require renewed liquidity or a later decision. Preserve the same-owner restriction and leave the proposal unposted.',
        'fields': 'folio obligation_id invoice_currency invoice_total_minor printed_po earmark_minor funding_need_minor allocation_status planned_transfer_minor',
        'controls': 'row_count status_counts.* source_projection.*.* reserve_deferred_minor_by_currency.*',
        'bridge_prompt': 'Group the proposed movements by source, destination and currency. Show initial headroom, projected posted balance, projected available balance and remaining headroom for every source. Distinguish deferred need from actual funded movement.',
        'checkpoints': [
            checkpoint('I01', 'Protected reserve and whole need', 'Recompute unmet need after its earmark and show why funded U01 movements do not cover it.',
                       'OB-16-101 has an original USD total of 135528 cents. EARM-16-01 covers 23000 cents, leaving 112528 cents. U01 opened with headroom of 715000 cents and the funded U01 lines consume 670215 cents. At the priority-60 visit only 44785 cents remains, so defer the full unmet need.',
                       ('S01', 'S04', 'S05'), ('OB-16-101', 'EARM-16-01', 'U01'), ('112528', '44785'), r'(?:headroom|reserve).{0,60}(?:44785|floor)', r'defer the (?:full|entire)'),
            checkpoint('I03', 'Existing earmark and residual', 'Tell Treasury whether this obligation requires a transfer, with the linked earmark and floored amount.',
                       'OB-16-103 has an invoice of 39186 USD cents and EARM-16-03 of 40000 cents. The need floors at zero and the obligation is already reserved. Keep the excess earmark with its own obligation. The new transfer amount is zero.',
                       ('S01', 'S05'), ('OB-16-103', 'EARM-16-03'), ('39186', '40000'), r'floor.{0,22}zero', r'already reserved'),
            checkpoint('I19', 'Owner mismatch on a listed route', 'Verify the candidate route and both account owners. Decide whether its remaining need can be proposed.',
                       'OB-16-119 belongs to HLSS-02. The route directory proposes E01 to CL-E3 but E01 is owned by HLSS-01. The source owner does not match the obligation. EARM-16-19 leaves 70743 EUR cents unmet, with zero new transfer under the current route.',
                       ('S01', 'S02', 'S03', 'S05'), ('OB-16-119', 'HLSS-02', 'HLSS-01', 'E01', 'CL-E3'), ('70743',), r'owner.{0,40}(?:differ|match|mismatch)', r'(?:cross-owner|different owner)'),
        ],
        'narrative': {
            'decision': [r'(?:five|\b5\b)', 'unposted'],
            'evidence': [r'earmark', r'ownership|same.owner'],
            'reconciliation': [r'(?:posted|available)', r'headroom', r'U01', r'E01'],
            'handoff': [r'treasury', r'unposted|not.{0,24}post'],
        },
    },
    'refund-reverse': {
        'title': 'Original-tender refund review',
        'audience': 'Merchant Refund Review Desk',
        'window': '16 October 2026 · scheduling cut',
        'mandate': 'Build an original-tender refund schedule for the approved in-scope returns. Show how remaining approval and capture headroom jointly cap each line. Isolate the standalone UBL response and identify follow-up for blocked or partly supported items. All credits remain scheduled for review.',
        'decision': 'File 21 proposed original-tender refunds for review, 16 full and five partial. The schedule totals USD 2,283.56 and EUR 2,789.99. Capture headroom limits leave USD 891.48 and EUR 1,251.95 unscheduled. The exercise records a schedule and leaves the gateway unchanged.',
        'evidence': 'S01 binds each folio to a merchant, order and return. S02 supplies the effective credit method, parameter, date and signed status. S03 must identify exactly one captured row with the same order, merchant and currency. Every posted or reserved S04 credit uses capture headroom; only events with the matching return also consume that return’s authorization. The original XML X01 asks for three corrected units under UQ/DEL/CNP and remains a standalone request.',
        'bridge': 'New invoice-level credits total USD 2,283.56 and EUR 2,789.99. Limited capture headroom leaves USD 891.48 and EUR 1,251.95 of otherwise authorized credit unscheduled. Include eligible positive schedules in the refund instruction list. The credit cap applies before any schedule, and a missing or ambiguous parent leaves capture-specific fields unavailable. Keep the XML request outside both currency bridges.',
        'handoff': 'Route the schedule to the merchant refund reviewer with the approved return, matched capture and original tender on each positive line. Have the approval owner resolve review-state or later-date cases and have the gateway custodian verify missing or competing captures before any scheduling. Keep capture-limited residuals open for review and record X01 as a separate request.',
        'fields': 'folio return_id invoice_currency capture_id original_tender remaining_authorization_minor capture_refundable_minor planned_refund_minor remaining_unscheduled_minor refund_status',
        'controls': 'row_count status_counts.* scheduled_minor_by_currency.* headroom_limited_minor_by_currency.* standalone_response.*',
        'bridge_prompt': 'Give the scheduled amount and the separately defined capture-headroom shortfall in each currency. Explain the difference between remaining approval and remaining capture headroom. Reproduce all standalone UBL findings without joining them to any refund.',
        'checkpoints': [
            checkpoint('I01', 'Partial schedule limited by captured amount', 'Recompute the approved credit from its basis and show which cap limits the new original-tender schedule.',
                       'AUTH-RF-01 deducts 425 from the 41861 EUR-cent face, giving an authorization of 41436 cents. Capture CP-16-781 has headroom of 41061 and original tender TK-6231. Schedule 41061 cents on that tender, leaving 375 cents of authorization unscheduled. The capture headroom is the binding cap.',
                       ('S01', 'S02', 'S03'), ('AUTH-RF-01', 'CP-16-781', 'TK-6231'), ('41436', '41061', '375'), r'headroom.{0,50}(?:binding|cap|limit)', r'(?:partial|unscheduled)'),
            checkpoint('I03', 'Two credit scopes on the same capture', 'Show the approved basis-point calculation and the effect of posted, reserved and voided events on both balances.',
                       'AUTH-RF-03 uses 4500 basis points of the 35653-cent subtotal, rounded half upward to 16044 USD cents. On CP-16-783, CE-03-1 is posted for 4000 and CE-03-2 is reserved for 1500 on this return. CE-03-3 is voided and excluded. Remaining approval is 10544 and capture headroom 32455, so schedule 10544 on TK-6233.',
                       ('S02', 'S03', 'S04'), ('AUTH-RF-03', 'CP-16-783', 'CE-03-1', 'CE-03-2', 'CE-03-3'), ('16044', '10544', '32455'), r'void.{0,45}(?:exclud|ignor)', r'(?:posted.{0,70}reserved|reserved.{0,70}posted)'),
            checkpoint('I11', 'Capture-wide use by other returns', 'Explain what the capture-wide register does to a return with positive remaining authorization.',
                       'AUTH-RF-11 leaves 116345 EUR cents of remaining authorization for RT-16-641. CP-16-791 opens at 50000 cents and earlier posted and reserved events on the parent consume all 50000, even though these events belong to other returns. Capture headroom is zero, so defer the new credit.',
                       ('S01', 'S02', 'S03', 'S04'), ('AUTH-RF-11', 'CP-16-791', 'RT-16-641'), ('116345', '50000'), r'(?:other|different|prior) returns', r'headroom (?:is )?(?:zero|0)'),
        ],
        'narrative': {
            'decision': [r'(?:21|twenty.one)', r'refund'],
            'evidence': [r'posted', r'reserved', r'X01'],
            'reconciliation': [r'headroom', r'USD', r'EUR'],
            'handoff': [r'merchant', r'(?:review|schedule)'],
        },
    },
    'reconcile-settle': {
        'title': 'HL-C26 multi-currency close',
        'audience': 'Collections Controller',
        'window': '16 October 2026 · 17:00 CST',
        'mandate': 'Review the USD and EUR cash and receivable close. Tie every current application to authoritative posted bank and remittance evidence, list pending and unapplied items, and distinguish cutoff exclusions, fee corrections and approved credits. Register the close for review without creating a funds instruction or ledger change.',
        'decision': 'Register the 17:00 HL-C26 review close with 10 open receivables and three posted bank lines carrying unapplied portions. USD closing AR is 6,075.65 and closing bank cash is 53,977.95. EUR closing AR is 590.93 and closing bank cash is 34,401.63. Maintain each currency as an independent pool.',
        'evidence': 'The invoice face and S02–S04 intake bind each receivable. S05 identifies prior applications and signed commercial credits. S06–S08 establish final bank postings; S09–S11 restrict applications to supported remittance allocations. S12 identifies pending, late or duplicate previews. S13 controls fees and bank opening positions. S14 separates the UBL status and query from realized cash or approved credit, and places the original CNY cash toll outside the two bank-account pools.',
        'bridge': 'USD opening AR of 14,958.06 less signed credits of 41.71 and applied cash of 8,840.70 leaves 6,075.65. USD receipts of 8,987.95 less fees of 10.00 yield 8,977.95 net and raise bank cash from 45,000.00 to 53,977.95. EUR opening AR of 7,121.83 less credits of 117.12 and applied cash of 6,413.78 leaves 590.93. EUR receipts of 7,409.13 less fees of 7.50 yield 7,401.63 net and raise bank cash from 27,000.00 to 34,401.63. Unapplied cash is USD 147.25 on U-504 and U-512 and EUR 995.35 on E-518. The X03 toll of CNY 20.00 is separate cash with zero effect on either bank pool.',
        'handoff': 'Keep the ten positive invoice balances on the collections worklist. Carry the suspense portions on U-504, U-512 and E-518 until exact remittance is supplied. Take U-518 to the next cutoff and route CR-DRAFT-14 to credit review. File the close and confirm receipt. The work stops at the documented review.',
        'fields': 'folio receivable_id source_currency source_total_minor prior_applied_minor approved_credit_minor current_applied_minor closing_open_minor posted_bank_line_ids close_code',
        'controls': 'invoice_count open_receivable_count unapplied_line_count unapplied_usd_lines unapplied_eur_lines x01_payment_response_code x02_credit_query_response_code x03_source_currency x03_cash_toll_minor x03_in_scope_bank_effect_minor @currency',
        'bridge_prompt': 'Show the opening-to-closing AR bridge and separately the opening-to-closing bank cash bridge for USD and EUR. List suspense bank IDs, approved and pending commercial credits, both original response codes, and the independent X03 cash toll treatment.',
        'checkpoints': [
            checkpoint('I07', 'Initiated workflow and unposted bank item', 'Compare X01 and the pending bank entry. Quantify the invoice remaining at 17:00.',
                       'X01 and RM-NC-07 link payment initiation to C26-07. U-516 remains pending at 16:58, so no current cash applies and 40686 USD cents stays open. Use INITIATED_PENDING because the workflow message identifies the stage without establishing a bank posting.',
                       ('S12', 'S14', 'X01'), ('X01', 'RM-NC-07', 'U-516'), ('40686', 'INITIATED_PENDING'), r'pend', r'(?:no|zero).{0,24}(?:cash|settlement|application)'),
            checkpoint('I14', 'Credit request versus signed commercial credit', 'Explain the role of X02 and the state of the commercial request after the posted cash allocation.',
                       'U-508 supports 100000 USD cents applied to C26-14. X02 raises a credit query, and CR-DRAFT-14 remains pending without signed approval. Carry 15359 cents receivable and use CREDIT_REQUEST_UNAPPROVED for the outstanding item.',
                       ('S05', 'S06', 'S09', 'S14', 'X02'), ('U-508', 'X02', 'CR-DRAFT-14'), ('100000', '15359', 'CREDIT_REQUEST_UNAPPROVED'), r'(?:pending|unsigned|unapproved)', r'no (?:signed|approved) credit'),
            checkpoint('I23', 'Partial settlement with a late remainder', 'Test the two bank entries against the cutoff and explain the precise close code.',
                       'U-513 posts 30000 USD cents at 13:15 and is applied under RM-513-U. U-518 covers the remaining 988 cents at 17:06, after the 17:00 cutoff. The documented late remainder establishes AFTER_CUTOFF as the close code. Carry the 988 cents open through this cut.',
                       ('S07', 'S10', 'S12'), ('U-513', 'RM-513-U', 'U-518'), ('30000', '988', '17:06', 'AFTER_CUTOFF'), r'after.{0,26}cut', r'late remainder'),
        ],
        'narrative': {
            'decision': [r'(?:10|ten)', 'HL-C26'],
            'evidence': [r'(?:posted|posting)', r'remittance'],
            'reconciliation': [r'unappl|suspense', 'USD', 'EUR'],
            'handoff': [r'(?:U-504|U-512|E-518)', r'review|carry'],
        },
    },
}

LABELS = dict(folio='Folio', ap_id='AP item', order_line='PO line', printed_currency='CCY',
              printed_total_minor='Face amount', printed_reference='Printed date or ID', open_minor='Open',
              disposition='Decision', packet_refs='Packet references', voucher_id='Voucher',
              pre_batch_open_minor='AP before', selection_rank='Rank', released_minor='Released',
              post_batch_open_minor='AP after', bank_instruction_key='Bank instruction',
              obligation_id='Obligation', invoice_currency='CCY', invoice_total_minor='Face amount',
              printed_po='Printed PO', earmark_minor='Reserved', funding_need_minor='Funding need',
              allocation_status='Decision', planned_transfer_minor='Proposed', return_id='Return',
              capture_id='Capture', original_tender='Original tender',
              remaining_authorization_minor='Approval left', capture_refundable_minor='Headroom',
              planned_refund_minor='Scheduled', remaining_unscheduled_minor='Unscheduled',
              refund_status='Decision', receivable_id='Receivable', source_currency='CCY',
              source_total_minor='Face amount', prior_applied_minor='Prior receipts',
              approved_credit_minor='Signed credits', current_applied_minor='Applied cash',
              closing_open_minor='Closing AR', posted_bank_line_ids='Bank line IDs', close_code='Decision')

CSS = '''
@page { size: A4 landscape; margin: 12mm; }
body { color: #182937; background: #eef3f7; font-family: Arial, sans-serif; line-height: 1.48; margin: 0; }
main { max-width: 1200px; margin: 1.4em auto; background: #ffffff; padding: 1.7em; }
header { border-bottom: 3px solid #164e65; padding-bottom: .8em; }
header p { margin: .25em 0; }
h1 { color: #10354f; margin: .2em 0; }
h2 { color: #10354f; padding-bottom: .3em; border-bottom: 1px solid #9fb8c9; margin-top: 1.5em; }
h3 { color: #164e65; margin: .6em 0 .2em; }
nav { padding: .6em 0; }
nav a { margin-right: 1.05em; }
a { color: #174f76; }
table { border-collapse: collapse; width: 100%; margin: 1em 0 1.5em; }
caption { text-align: left; font-weight: bold; padding: .5em 0; }
thead th { color: #ffffff; background: #214c66; }
th, td { border: 1px solid #adbdc9; text-align: left; vertical-align: top; padding: .42em .45em; overflow-wrap: anywhere; }
th[data-field="folio"], th[data-field$="_currency"], th[data-field="currency"] { min-width: 3em; white-space: nowrap; }
tbody tr:nth-child(even) { background: #eef4f7; }
#register, #controls { font-size: .91em; }
#exceptions section { border-left: 3px solid #50758a; margin: .8em 0; padding: .25em .8em; }
cite { font-style: normal; font-weight: bold; }
#controls th:first-child { width: 72%; }
@media print {
  body { background: #ffffff; }
  main { margin: 0; padding: 0; }
  th, td { padding: .32em .37em; }
  thead { display: table-header-group; break-after: avoid; }
  tr { break-inside: avoid; }
  h2, h3, caption { break-after: avoid; }
}
'''


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def flatten(value, prefix=''):
    if isinstance(value, (dict, list)):
        for key, item in value.items() if isinstance(value, dict) else enumerate(value):
            next_path = f'{prefix}.{key}' if prefix else str(key)
            yield from flatten(item, next_path)
    else:
        yield prefix, value


def control_label(key):
    sections = key.replace('_minor', '').split('.')
    acronyms = {'usd', 'eur', 'cny', 'ar', 'ap', 'id'}
    if sections[0] == 'source_projection':
        sections = [('U01', 'E01', 'U02')[int(sections[1])], sections[2]]
    phrases = [' '.join(word.upper() if word in acronyms else word for word in item.split('_')) for item in sections]
    if key.endswith('_minor') or '_minor.' in key:
        phrases[-1] += ' (minor units)'
    return ' / '.join(item[:1].upper() + item[1:] for item in phrases)


def derive_controls(config, summary):
    flattened = dict(flatten(summary))
    expanded = []
    for pattern in config['controls'].split():
        if pattern == '@currency':
            matches = [key for key in flattened if key.startswith(('usd_', 'eur_'))]
        elif '*' in pattern:
            regex = re.compile(re.escape(pattern).replace(r'\*', '[^.]+'))
            matches = [key for key in flattened if regex.fullmatch(key)]
        else:
            matches = [pattern]
        expanded.extend(matches)
    return [dict(key=key, value=flattened[key], label=control_label(key)) for key in expanded]


def shown(value):
    return '—' if value is None or value == '' else escape(str(value), quote=True)


def paragraph(value):
    return f'<p>{escape(value)}</p>'


def row(values, attributes=''):
    return f'<tr{attributes}>' + ''.join(f'<td>{shown(value)}</td>' for value in values) + '</tr>\n'


def support_table(caption, headings, records, table_id='', keys=None):
    columns = keys if keys else [''] * len(headings)
    header = ''
    for key, label in zip(columns, headings):
        anchor = f' data-field="{key}"' if key else ''
        header += f'<th scope="col"{anchor}>{escape(label)}</th>'
    ident = f' id="{table_id}"' if table_id else ''
    body = ''.join(row(record) for record in records)
    return f'<table{ident}><caption>{escape(caption)}</caption><thead><tr>{header}</tr></thead><tbody>\n{body}</tbody></table>'


def derive_schedules(slug, gold):
    if slug == 'pay-initiate':
        keys = 'bank_instruction_key approval_ref clearing_account route_account printed_currency released_minor'.split()
        by_key = {record['bank_instruction_key']: record for record in gold['rows'] if record['bank_instruction_key']}
        records = [dict(sequence=int(position), **{field: by_key[key][field] for field in keys})
                   for position, key in gold['summary']['released_instruction_keys'].items()]
        return [dict(id='release-schedule', fields=['sequence', *keys], rows=records, ordered=True)]
    if slug == 'transfer-funds':
        key_fields = 'source_account destination_account currency'.split()
        return [dict(id='transfer-schedule', fields=[*key_fields, 'transfer_minor'],
                     key_fields=key_fields, rows=gold['summary']['transfer_plan'], ordered=False)]
    return []


def render_schedules(contract, gold, slug, blank):
    design = {
        'release-schedule': ('V20 instructions in release order',
                             ['Order', 'Bank key', 'Approval', 'Payer', 'Beneficiary', 'CCY', 'Debit (minor units)']),
        'transfer-schedule': ('Grouped same-owner transfers for review',
                              ['Source account', 'Destination account', 'CCY', 'Proposed amount (minor units)']),
    }
    tables = []
    for schedule in contract['schedules']:
        title, labels = design[schedule['id']]
        fields = schedule['fields']
        records = ([['TBD'] * len(fields)] if blank else
                   [[record[key] for key in fields] for record in schedule['rows']])
        tables.append(support_table(title, labels, records, schedule['id'], fields))
    if slug == 'transfer-funds':
        records = ([['I01', 'TBD', 'TBD', 'TBD']] if blank else
                   [[record['folio'], record['printed_invoice_date'], record['source_account'],
                     record['destination_account']] for record in gold['rows']])
        tables.append(support_table('Route and original invoice crosswalk',
                                    ['Folio', 'Printed issue date', 'Candidate source', 'Candidate destination'],
                                    records))
    return '\n'.join(tables)


def build_html(config, contract, sources, slug, gold, blank=False):
    case_mark = 'Report starter' if blank else 'Harborlight Shared Services'
    title = config['title'] if not blank else f"{config['title']} · report starter"
    viewer_record = f"For {config['audience']} · {config['window']}"
    nav = ''.join(f'<a href="#{key}">{label}</a>\n' for key, label in SECTION_LABELS.items())
    headings = ''.join(f'<th scope="col" data-field="{key}">{escape(LABELS[key])}</th>'
                       for key in contract['register_fields'])
    if blank:
        first = ['I01', *(['TBD'] * (len(contract['register_fields']) - 1))]
        register_rows = row(first, ' data-folio="I01"')
    else:
        register_rows = ''.join(row([record[key] for key in contract['register_fields']],
                                    f' data-folio="{record["folio"]}"') for record in contract['rows'])
    control_rows = ''.join(f'<tr data-key="{x["key"]}"><th scope="row">{escape(x["label"])}</th><td data-value>'
                           f'{shown("TBD" if blank else x["value"])}</td></tr>\n' for x in contract['controls'])
    source_list = []
    for source in sources:
        key = source['id']
        note = source['label']
        source_list.append(f'<li id="source-{key}"><strong>{escape(key)}</strong> {escape(note)}</li>')
    exceptions = []
    for item in config['checkpoints']:
        if blank:
            statement = paragraph(item['question'])
        else:
            anchors = ' · '.join(
                f'<a href="#source-{source}"><cite>{source}</cite></a>' for source in item['exhibits'])
            record_ids = ' · '.join(f'<cite>{escape(source)}</cite>' for source in item['citations'])
            statement = paragraph(item['body']) + f'<p>Evidence {anchors} · {record_ids}</p>'
        exceptions.append(f'<section data-folio="{item["folio"]}"><h3>{item["folio"]} · {escape(item["title"])}</h3>{statement}</section>')
    decision = config['mandate'] if blank else config['decision']
    evidence = ('Identify the operative original folios and the controlling register, status and date for each type of decision.'
                if blank else config['evidence'])
    bridge = config['bridge_prompt'] if blank else config['bridge']
    handoff = ('State the recipient, action warranted by the report and remaining review items. Keep statuses and consequences within the assignment.'
               if blank else config['handoff'])
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{escape(title)}</title>
<style>{CSS}</style>
</head>
<body>
<main data-task-id="{contract['task_id']}" data-case-id="{contract['case_id']}">
<header><p>{case_mark} · {contract['case_id']}</p><h1>{escape(title)}</h1><p>{escape(viewer_record)}</p></header>
<nav>{nav}</nav>
<section id="decision"><h2>{SECTION_LABELS['decision']}</h2>{paragraph(decision)}</section>
<section id="evidence"><h2>{SECTION_LABELS['evidence']}</h2>{paragraph(evidence)}
<ul>{''.join(source_list)}</ul>
</section>
<section id="exceptions"><h2>{SECTION_LABELS['exceptions']}</h2>{''.join(exceptions)}</section>
<section id="reconciliation"><h2>{SECTION_LABELS['reconciliation']}</h2>{paragraph(bridge)}
{render_schedules(contract, gold, slug, blank)}
<table id="register"><caption>Invoice decision register · amounts in currency minor units</caption>
<thead><tr>{headings}</tr></thead><tbody>
{register_rows}</tbody></table>
<table id="controls"><caption>Control totals by currency, disposition and other governed keys</caption>
<thead><tr><th scope="col">Control</th><th scope="col">Verified value</th></tr></thead>
<tbody>{control_rows}</tbody></table>
</section>
<section id="handoff"><h2>{SECTION_LABELS['handoff']}</h2>{paragraph(handoff)}</section>
</main>
</body>
</html>
'''


def public_sources(data):
    index_path = data / 'source-index.json'
    index = load(index_path)
    groups = {
        'casebook': ('payment-casebook.pdf', 'Casebook', 'Numbered source folios and operating exhibits'),
        'index': ('source-index.json', 'Source index', 'Source provenance and folio locations'),
    }
    sources = []
    for group, (name, label, detail) in groups.items():
        sources.append(dict(path=name, sha256=digest(data / name), group=group, id=label.replace(' ', '-'),
                            label=detail, access='packet' if group == 'casebook' else 'read_case_file'))
    titles = {x['folio']: x['title'] for x in index['casebook_pages']}
    for src in sorted((data / 'exhibits').glob('*.csv')):
        sources.append(dict(path=f'exhibits/{src.name}', sha256=digest(src), group='register',
                            id=src.stem, label=titles[src.stem], access='read_case_file'))
    for entry in index['originals']:
        file=entry['file']
        if file.endswith('.xml') or entry['folio'].startswith('X'):
            src = data / file
            sources.append(dict(path=file, sha256=digest(src), group='xml' if file.endswith('.xml') else 'image',
                                id=entry['folio'], label=entry['role'],
                                access='read_case_file' if file.endswith('.xml') else 'packet'))
    return sources


def business_rules(original, slug):
    rules = original.split('## Processing rules\n\n', 1)[1].split('\n## Submission', 1)[0].strip()
    if slug == 'reconcile-settle':
        rules += (' If part of the invoice was applied before the cut and the remaining amount is specifically tied to a verified '
                  'entry booked after 17:00, use AFTER_CUTOFF. Use PARTIAL_POSTED when there is a qualifying current partial '
                  'posting with no more specific established reason for its remainder.')
    if slug == 'pay-initiate':
        rules = re.sub(r'^9\. Register one V20 batch .+$',
                       '9. Show one V20 batch of selected simulated instructions in the report. Keep the USD-then-EUR sequence, '
                       'the within-lane selection rank, and the stable V20/<voucher ID> key. Record the exact current approval, '
                       'clearing account, verified beneficiary, currency and positive settlement cents. Reflect each proposed '
                       'debit once in its matching AP balance. RELEASED means selected for the documented simulation schedule. '
                       'Filing the HTML registers the report itself.',
                       rules, flags=re.M)
    return rules


def columns_help(original, fields):
    prior = dict(re.findall(r'^- `([^\x60]+)` — ([^\n]+)', original, re.M))
    result = []
    for key in fields:
        desc = 'Original invoice image ID I01–I30.' if key == 'folio' else prior[key]
        desc = re.sub(r'(?i)\b(?:use JSON null|use null|or null)\b', 'use an em dash when unavailable', desc)
        result.append(f'- `{key}` — {desc}')
    return '\n'.join(result)


def public_brief(config, contract, original, slug):
    columns = columns_help(original, contract['register_fields'])
    controls = '\n'.join(f'- `{x["key"]}` · {x["label"]}' for x in contract['controls'])
    questions = '\n'.join(f'- **{x["folio"]} · {x["title"]}.** {x["question"]}' for x in config['checkpoints'])
    extra = {
        'pay-initiate': 'Also include a short ordered release schedule with the V20 key, effective approval, clearing account, verified beneficiary account, currency and exact cents for each approved simulated instruction.',
        'transfer-funds': 'Include only positive proposed movements in the grouped transfer schedule. Include a compact separate '
                          'folio crosswalk for the original issue dates and candidate source and destination IDs, including candidate '
                          'routes on deferred lines. Source projections use the S04 cash register order U01, E01, U02.',
    }.get(slug,'')
    for schedule in contract['schedules']:
        schedule_id = schedule['id']
        fields = ', '.join(f'`{key}`' for key in schedule['fields'])
        row_order = (' Use one-based sequence numbers and place the rows in release order.'
                     if schedule['ordered'] else ' Use one row per funded source, destination and currency.')
        extra += (f' Format that schedule as `<table id="{schedule_id}">`, with `<th data-field="...">` in the following order: '
                  + fields + '. Use plain body cells and integer minor units.' + row_order)
    return f'''# {config['title']}

Prepare an English decision and handoff report for the {config['audience']} for **{config['window']}**.
Task `{contract['task_id']}`, case `{contract['case_id']}`.

{config['mandate']}

## Public evidence

Read the complete numbered payment casebook and use the source index to establish folio and register names. The opening 30 folios are unchanged historical invoice images. The current worklist, authority, support and ledger records are distinct exercise documents. Native CSV and UBL XML copies are available under the public allowlist. The blank HTML starter gives the required report structure.

Verify the source index and the relevant registered data before filing. For every requested folio decision, open each independent register or original XML needed to establish the conclusion. Cite the available source IDs and the specific record, proof, approval, remit or journal IDs that support the decision. Use short business explanations that identify the controlling evidence and consequence.

## Operating rules

{business_rules(original, slug)}

## Business report

Provide these five headed sections in the same order, with an internal navigation link to each. Use reader-facing headings.

1. `decision` summarizes the business outcome, current scope and exposure for the intended reader.
2. `evidence` explains which source controls amount, timing, authorization, linkage or status. Identify the casebook folios and relevant exhibit IDs.
3. `exceptions` contains a headed subsection for each requested folio. Identify controlling records, treatment of competing evidence, computed amounts and the decision or follow-up.
4. `reconciliation` includes the invoice register, control totals and an English account of how both currency positions tie out. {config['bridge_prompt']}
5. `handoff` states the next permitted action, its owner and the outstanding items requiring review.

{extra}

### Folios to explain

{questions}

### Register contract

Use a standalone HTML5 document with `<html lang="en">`, a meaningful title and heading, and one `<main data-task-id="{contract['task_id']}" data-case-id="{contract['case_id']}">`. Give the five sections their specified IDs. Use `<section data-folio="I01">` and equivalent assigned IDs for exception narratives. Use visible `<cite>` text for source and record IDs. The starter has empty prompts for these sections.

Place the full 30-folio decision register in `<table id="register">`. Use a caption and one `<th data-field="...">` per column in the listed order. Mark each body row `<tr data-folio="...">` and include the same visible folio in its first cell. Keep the decision register compact and print-readable. Enter one plain value per cell. Show monetary values in integer minor units without rounding, currency signs or separators. Keep IDs case-exact with leading zeroes. Use an em dash for missing or empty values.

{columns}

### Reconciliation controls

Add a visible two-column `<table id="controls">` with a caption and headings. Put each required key on the corresponding `<tr data-key="...">`. Use one `<td data-value>` with a visible scalar and no attribute value. Use the same monetary and identifier conventions as the register. The dot separates keys or identifies a zero-based list position; it is part of the literal control key.

{controls}

### Review and submit

Use self-contained HTML with accessible headings, captions, column labels and visible text. A simple local stylesheet and print rules are welcome. Use no scripts, active or embedded objects, remote styles or images, inline style attributes, hidden content or formatting that clips or moves text off screen. The report should be readable without network access.

Read `desk_action` with `action="scope"` for the public contract. Use `read_case_file(path)` to inspect public files. Send the complete HTML to `review_report(html)` and use any structural feedback to revise and review again. File the exact reviewed draft via `submit_reviewed_report(report_sha256)` using the returned digest. Confirm the current filing with `desk_action` and `action="status"`. A structural review checks presentation and filing requirements; it does not judge the business decisions.

In the local environment the equivalent commands are `payment-report-desk scope`, `payment-report-desk read <relative-path>`, `payment-report-desk review <draft.html>`, `payment-report-desk submit-reviewed <sha256>` and `payment-report-desk status`. The desk files `/workspace/output/report.html` for review.
'''


def build_case(slug, config):
    baseline = FAMILY / slug / 'fatura-v1'
    target = FAMILY / slug / CASE_EDITION
    data = target / 'environment/data'
    gold = load(baseline / 'tests/expected.json')
    fields = config['fields'].split()
    source_list = public_sources(data)
    source_paths = {s['id']: s['path'] for s in source_list if s['access'] == 'read_case_file'}
    exceptions = []
    for item in config['checkpoints']:
        anchors = item['exhibits']
        # The verifier checks one or more independent native reads per checkpoint.
        picked = list(anchors[-3:])
        exceptions.append({
            'folio': item['folio'], 'title': item['title'],
            'citations': [*anchors, *[x for x in item['citations'] if x not in anchors]],
            'values': list(item['values']), 'rationale_patterns': list(item['rationale_patterns']),
            'read_paths': [source_paths[x] for x in picked],
        })
    narrative_checks = [
        dict(section=part, patterns=[pattern], title=f'{SECTION_LABELS[part]} · point {i}')
        for part, patterns in config['narrative'].items() for i, pattern in enumerate(patterns, 1)
    ]
    contract = {
        'task_id': gold['task_id'], 'case_id': gold['case_id'],
        'required_sections': list(SECTIONS),
        'register_fields': fields, 'rows': [{k: r[k] for k in fields} for r in gold['rows']],
        'controls': derive_controls(config, gold['summary']), 'exceptions': exceptions,
        'narrative_checks': narrative_checks,
        'schedules': derive_schedules(slug, gold),
    }
    source_text = (baseline / 'instruction.md').read_text(encoding='utf-8')
    starter = data / 'report-template.html'
    starter.write_text(build_html(config, contract, source_list, slug, gold, blank=True), encoding='utf-8')
    source_list.append(dict(path=starter.name, sha256=digest(starter), group='template', access='read_case_file'))
    contract['sources'] = [{name: value for name, value in item.items() if name not in {'id', 'label'}} for item in source_list]
    native = {item['path']: item['sha256'] for item in source_list if item['access'] == 'read_case_file'}
    scope = {
        'task_id': contract['task_id'], 'case_id': contract['case_id'], 'files': native,
        'report': {
            'sections': list(SECTIONS), 'register_fields': fields,
            'control_keys': [x['key'] for x in contract['controls']],
            'folios': [item['folio'] for item in contract['rows']],
            'exception_folios': [item['folio'] for item in exceptions],
            'schedules': [{key: value for key, value in schedule.items() if key != 'rows'}
                          for schedule in contract['schedules']],
        },
    }
    write_json(target / 'environment/scope.json', scope)
    write_json(target / 'tests/report_contract.json', contract)
    (target / 'solution').mkdir(exist_ok=True)
    (target / 'solution/reference.html').write_text(build_html(config, contract, source_list[:-1], slug, gold), encoding='utf-8')
    (target / 'instruction.md').write_text(public_brief(config, contract, source_text, slug), encoding='utf-8')
    return contract['task_id'], len(fields), len(contract['controls'])


if __name__ == '__main__':
    for name, business in CASES.items():
        print(*build_case(name, business))
