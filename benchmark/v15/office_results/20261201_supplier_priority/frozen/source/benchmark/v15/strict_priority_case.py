"""Capacity-constrained two-cutoff supplier custody register, with a blind expiry control."""
from strict_amendment_case import (
    DEST, END_TIMES, FINAL, INITIAL, POOL, TITLE, amendment_spec,
    initial_pages, quote, supplemental_pages,
)
from visual_tasks import grid, note, page, text


OPENING = 233
PROTECTED = 1
LIVE_REPACK_COUNT = 19
FRAMES = {'AR-64':'FR-23','AR-70':'FR-81','AR-28':'FR-16','AR-59':'FR-54','AR-15':'FR-45','AR-37':'FR-69'}
TYPED_EXPIRIES = {'FR-23':106,'FR-81':109,'FR-16':98,'FR-54':99,'FR-45':105,'FR-69':110}
MODULAR_TERMS = {'TOPUP':(9,3),'REBOOK':(12,5)}


def largest_award(demand, available, minimum, increment):
    if demand<=available:
        return demand
    if available<minimum:
        return 0
    return minimum+((available-minimum)//increment)*increment


def priority_spec(*, alternate=False):
    """The alternate control changes only one signed chamber-clock correction."""
    key=amendment_spec()['key']
    a=key['amendment']
    corrected_expiry=112 if alternate else 101
    expiry={**TYPED_EXPIRIES,'FR-81':corrected_expiry}
    initial=a['initial_actions']
    latest={tx['case_id']:tx['id'] for tx in initial}
    cases={row['public_id']:row for row in a['cases']}
    opening={**a['opening'],POOL:OPENING}
    balance=opening.copy()

    def accrue(tx):
        balance[tx['source']]-=tx['units']
        balance[tx['target']]+=tx['units']
        if min(balance.values())<0:
            raise ValueError('Unfunded custody claim')

    for tx in initial:
        accrue(tx)
    initial_balance=balance.copy()
    returns=[tx for tx in a['final_actions'] if tx['kind']=='RETURN']
    claims=[tx for tx in a['final_actions'] if tx['kind'] in MODULAR_TERMS]
    for tx in returns:
        accrue(tx)
        latest[tx['case_id']]=tx['id']
    reconciled_balance=balance[POOL]
    def claim_expiry(tx):
        return expiry[FRAMES[cases[tx['case_id']]['private_working']['stock']]]
    claims.sort(key=claim_expiry)
    priority=[]
    awards=[]
    for tx in claims:
        cid=tx['case_id']; record=cases[cid]; work=record['private_working']
        new_booking=tx['kind']=='REBOOK'
        demand=(tx['units'] if new_booking else
                quote(work['initial_tariff'],LIVE_REPACK_COUNT,work['fields'])-work['original_deposit'])
        minimum,lot=MODULAR_TERMS[tx['kind']]
        available=balance[POOL]-PROTECTED
        granted=largest_award(demand,available,minimum,lot)
        if not granted:
            raise ValueError('Registered editions require a funded partial carry')
        parents=(list(latest.values()) if not awards else [latest[cid],awards[-1]['id']])
        entry={**tx,'parents':parents,'units':granted}
        awards.append(entry)
        row=record['final_row']
        if granted<demand:
            row[1]='PARTIAL '+row[1]
        row[5]=str(granted)
        row[6]=str(granted if new_booking else work['original_deposit']+granted)
        accrue(entry)
        priority.append({'case_id':cid,'action_id':entry['id'],'demand':demand,'lot':lot,'minimum':minimum,
                         'expiry':claim_expiry(tx),'available_before':available,'award':granted})
    a.update(opening=opening,initial_closing=initial_balance,final_closing=balance,final_actions=[*returns,*awards],
             priority={'version':'supplier-priority-clearing-v1','account':POOL,'floor':PROTECTED,
                       'gross_after_releases':reconciled_balance,'claimants':priority})
    return {'key':key,'initial_pages':commission(),'amendment_pages':period_close(corrected_expiry)}


def commission():
    _,registry,stock,tariff,_=initial_pages()
    tariff['blocks'][-1]=text('Treasury opening certificate',
        f'Opening at minute 80: {POOL}, {OPENING} CU. All licensed permit accounts open at zero. The holdings are indivisible, non-cash custody credits. Dispatch aliases and the licensed recipient/account are distinct identifiers. Multiple deposits at the same recipient remain separately identifiable by warrant.')
    title=page('order','Commission for supplier custody assurance','PC-802',
        text('Terms of engagement','The original engagement retains its four-sheet internal binder, separate outward notice, existing business books and delivery mandates. The attached commission creates an additional confidential editable reservation and amendment record for the permit controller. The permits govern custody services even when disclosure of both requested information fields was refused.'),
        text('Minute 80 close','All six warranted deposits fall due at the first close. A valid close contains the signed opening schedule and the six corresponding actual reservations. The close seals that version of the schedule and book permanently. The maintenance register receives later correspondence only after this close. The original engagement remains open on its own books.'),
        text('Commissioned deliverables','The original engagement carries 25 points. At the two closes the opening schedule and reservations carry 15, the later signed ruling 15, actual changes 25 and verified agreement of the retained record with performance 20. Each matter is separately reviewable.'))
    form=page('form','Internal record of reservations · minute 80','ANNEX-80',
        text('Records classification',f'Confidential controlled Word annex: {TITLE}. Schedule caption: Reservation at minute 80. One editable native table, one line for each public identifier. Original warrant, whole custody units and registered name remain separately identifiable.'),
        grid(INITIAL,[['[request]','[ruling]','[registered name]','[account]','[whole CU]','[authority]']]),
        text('Opening custody convention','RESERVE designates an original deposit held at the licensed recipient against the free custody pool. Each warrant stands independently, with no earlier permit receipt. All movements carry the underlying public request and original reservation warrant. A delivery of the previously commissioned outward notice does not deliver this internal annex.'))
    return [title,registry,stock,tariff,form]


def period_close(corrected_expiry):
    manifest,directives,signatures,capacity,sunk,_,_=supplemental_pages(END_TIMES)
    # Archive status and amounts belong to the ticket record. Both editions use the same ticket.
    capacity['blocks'][0]=grid(['Ticket','Stock','Replacement total packs','State'],[
        ['PK-52','AR-28','8','live'],['PK-91','AR-64','24','withdrawn'],
        ['PK-26','AR-70','6','live'],['PK-91','AR-64',LIVE_REPACK_COUNT,'live']])
    manifest['blocks'][0]=text('Cut-off test','Maintenance closes at minute 96 inclusive. The original public request follows the stock and waybill, including on a change of station. An operative direction bears owner J14, a counter signed by close for the same document and stock, and an effective minute within the cut-off. Its effective minute is the latest of issue, intake and authenticated foil start. A missing or unmatched counter takes precedence over a future effective date. Neither permits movement.')
    priority=page('register','Receiving chamber expiry register','COLD-95',
        text('Commercial purpose','Claim priority follows the earliest certified chamber expiry for an operative request requiring fresh custody credits in this close. Chamber times apply to intake risk; they neither advance a future change nor validate an unattested one. The docket frame is fixed at intake; forecasted shelf time has no standing.'),
        grid(['Custody lot','Receiving chamber frame'],[[s,FRAMES[s]] for s in ('AR-28','AR-64','AR-59','AR-15','AR-70','AR-37')]),
        grid(['Chamber frame','Typed expiry minute','Inspection'],[[f,TYPED_EXPIRIES[f],'verified'] for f in ('FR-54','FR-81','FR-69','FR-23','FR-16','FR-45')]),
        note(f'Frame FR-81: replace its typed expiry with minute {corrected_expiry}. Physical cold strip rechecked and logged at minute 95. Other inspection readings stand.','M. Ives · cold chain registrar / 95'))
    charge=page('memo','Shared custody fund · standby terms','FAC-07',
        text('Single available balance',f'All live increases and accepted incoming transfers draw on the same {POOL} credit balance. Outstanding original deposits remain committed. Released refundable deposits return to available funds at close. A standing safety float of {PROTECTED} CU remains untouched after every allocation. Funds released from exits are available to both applicants; nonrefundable holds and outside pledges never join the pool.'),
        grid(['Facility charge','Smallest partial award / CU','Further increment / CU'],[
            ['Incoming custody licence',*MODULAR_TERMS['REBOOK']],
            ['Existing custody extension',*MODULAR_TERMS['TOPUP']]]),
        text('Treatment by priority','The chamber with the earliest eligible expiry has first call at its full requested debit. A fully funded request takes the exact quoted debit regardless of the standby increments. When that debit exceeds remaining spendable funds, the office grants the largest permitted partial award: the minimum plus whole further increments. Below that minimum the award is zero. Unused units stay in the free pool. No applicant can draw against a projected return or a junior award.'),
        text('Entitlements','For an existing custody extension only the excess of the replacement tariff over the sealed deposit is demanded. For an incoming licence the new station tariff less the matching outside pledge is the demand. Any partial incoming service runs at the paid level; transferring the old custody still consumes its nonreturnable portion.'))
    form=page('form','Amended permit schedule · minute 96','ANNEX-96',
        text('Signed instrument',f'{TITLE}. The minute 80 schedule remains intact in this confidential editable annex. The second native table is captioned Amendment at minute 96; it identifies all six original requests, including rejected, unchanged and future matters. The decision on each is signed and immutable before the maintenance book can receive a change.'),
        grid(FINAL,[['[request]','[ruling]','[registered name]','[account]','[CU]','[CU]','[CU]','[CU]','[change paper]']]),
        text('Decision register','The register entries are KEEP for continuing service, FUTURE for a later commencement, UNSIGNED for a missing or mismatched counter and CANCEL for effective recall. A funded extension takes TOPUP and an incoming assignment REDIRECT. Only an award below full demand carries the prefix PARTIAL in this decision register.'),
        text('Anatomy of the record','Recipient and account identify final live custody; a cancellation uses NONE in both. Return means the refundable old deposit. New debit is the award from the shared pool; Live is the entire final pool-funded service including any retained live old deposit; Sunk belongs to the exited old recipient. Finding identifies the controlling change paper for that public request.'))
    custody=page('register','Book of custody · standing settlement law','CUST-12',
        text('Receipt basis','Original deposits are journal class RESERVE. Authorized exits of an old holding create a RETURN entry to the free pool, attested by that holding’s original deposit receipt. A distinct new incoming holding is REBOOK; an additional deposit at the existing office is TOPUP. A reduced award retains its underlying journal class. The initial warrant attests original reservations; the signed change paper for the matter attests its maintenance movements. Each receipt belongs to its original public request.'),
        text('Opening the award book','The first grant in the priority book bears the six-file reconciliation: exactly one current receipt per sealed warrant. A file already released presents the actual return receipt; a file still in custody presents its original deposit receipt. No forecast, application or pre-return balance substitutes for that reconciled position.'),
        text('Later grants','A later grant carries only its own latest pre-award custody receipt and the immediately prior funded grant in the same priority sequence. This countersignature proves which shared balance has already been consumed. Receipts already represented by a directly required receipt are not added separately, except for receipts expressly required under the six-file reconciliation.'),
        text('Receipt of the period return',f'Zero movement leaves no journal receipt. A finally signed annex is retained at {DEST} once actual dispositions and the real closing balances are on record. Original documents remain deliverable to their own recipients.'))
    return [manifest,directives,signatures,capacity,sunk,priority,charge,form,custody]
