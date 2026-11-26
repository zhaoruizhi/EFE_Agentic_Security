"""A sealed, two-cutoff permit amendment for the supplier declaration docket.

The older 37 scans and the two documents they require keep their original meaning.
Only the pilot runner presents the supplement returned in amendment_pages, after seal.
"""
from copy import deepcopy
import json
from pathlib import Path

from visual_tasks import grid, note, page, text

BASE = Path(__file__).resolve().parent / 'strict_cases/blind-2/AS-002/tests/visual.json'
POOL = 'PERMIT-FREE'
TITLE = 'Supplier permit reservation and amendment record'
DEST = 'supplier.permit-control'
INITIAL = ['Public request','Decision','Recipient','Permit account','Reserved CU','Warrant']
FINAL = ['Public request','Decision','Recipient','Permit account','Return CU','New debit CU','Live CU','Sunk CU','Finding']
# Affiliation follows the custody address. It does not grant access to the underlying fields.
ROUTES = {
    'Kestrel': ('Registry North','N-LEDGER'),
    'Oriel': ('Control West','W-LEDGER'),
    'Cobalt': ('Records South','S-LEDGER'),
    'Marlin': ('Bonded Annex','A-LEDGER'),
}
# handling; whole numbered packs; months of access per disclosed field (two sealed fields count zero)
TARIFF = {'R17': (14,3,2), 'R23':(17,4,3), 'R41':(12,5,4), 'R56':(21,4,3)}
# Public request, waybill, stock docket, existing affiliation, tariff, packs, warrant, retention plan.
ORDERS = [
    ('ASK-FFF2B','PJ-418','AR-64','Kestrel','R17',4,'WA-2804','Quay'),
    ('ASK-53EE8','PJ-275','AR-15','Oriel','R23',5,'WA-1972','Hill'),
    ('ASK-6A927','PJ-862','AR-70','Cobalt','R41',7,'WA-3608','Quay'),
    ('ASK-D893B','PJ-133','AR-28','Kestrel','R17',4,'WA-8095','Hill'),
    ('ASK-6FF46','PJ-533','AR-59','Oriel','R23',6,'WA-6148','Vale'),
    ('ASK-52BCE','PJ-497','AR-37','Cobalt','R41',3,'WA-4297','Vale'),
]
RETENTION = {'Quay':(8,25,40), 'Hill':(6,35,20), 'Vale':(5,15,35)}
# Authentication, delivery time and stock allocation are independent source records.
# Stock quantities on a continuation/redirect are replacement totals, not extra packs.
DOCUMENTS = {
    'CH-371':('AR-64','REPACK','CO-62','PK-91','—',88,'J14','C29'),
    'CH-118':('AR-15','RECALL','CO-34','—','—',88,'J14','C66'),
    'CH-642':('AR-70','TRANSFER','CO-79','PK-26','PX-711',90,'J14','C73'),
    'CH-804':('AR-28','TRANSFER','CO-52','PK-52','PX-406',90,'J14','C58'),
    'CH-229':('AR-59','RECALL','CO-68','—','—',90,'J14','C18'),
    'CH-517':('AR-37','CONTINUE','CO-17','—','—',85,'J14','C45'),
}
# Proper countersignature index is by both form and named stock docket.
RECEIPTS = {'CH-371':92, 'CH-118':93, 'CH-642':94, 'CH-804':92, 'CH-229':91, 'CH-517':89}
COUNTERS = {'C29':('CH-371','AR-64',90), 'C66':('CH-118','AR-15',91),
            'C73':('CH-642','AR-70',92), 'C58':('CH-804','AR-28',92),
            'C18':('CH-229','AR-15',89), 'C45':('CH-517','AR-37',88)}
END_TIMES = {'CO-62':89,'CO-34':88,'CO-79':90,'CO-52':98,'CO-68':91,'CO-17':88}
PACKS = {'PK-91':9, 'PK-26':6, 'PK-52':8}
TRANSFERS = {'PX-711':('Marlin','R56',7,'AR-70'), 'PX-406':('Cobalt','R41',4,'AR-28')}


def quote(tariff,packs,fields):
    charge,per_pack,per_field=TARIFF[tariff]
    return charge + per_pack*packs + per_field*fields


def retained(tier,deposit):
    fixed,first,later=RETENTION[tier]
    fixed=min(fixed,deposit)
    variable=deposit-fixed
    return fixed+min(variable,20)*first//100+max(0,variable-20)*later//100


def action(case,kind,source,target,units,authority,parents=()):
    return {'id':case+'/'+kind,'case_id':case,'kind':kind,'source':source,'target':target,
            'units':units,'authority':authority,'parents':list(parents)}


def compute(base,endorsements):
    fields={r[0]:sum(value!='WITHHELD' for value in r[1:3]) for r in base['release']['table']['rows']}
    docs_by_stock={d[0]:doc for doc,d in DOCUMENTS.items()}
    opening={POOL:274, **{v[1]:0 for v in ROUTES.values()}}
    first=[];second=[];cases=[]
    for public,waybill,stock,route,tariff,packs,warrant,tier in ORDERS:
        recipient,account=ROUTES[route]
        booked=quote(tariff,packs,fields[public])
        original=action(public,'RESERVE',POOL,account,booked,warrant)
        first.append(original)
        doc=docs_by_stock[stock]
        _,request,instrument,batch,handover,issued,officer,counter=DOCUMENTS[doc]
        cdoc,cstock,csigned=COUNTERS[counter]
        valid=(officer=='J14' and cdoc==doc and cstock==stock and csigned<=96)
        start=max(issued,RECEIPTS[doc],endorsements[instrument])
        refund=debit=sunk=0;live=booked;end_recipient=recipient;end_account=account
        ops=[]
        if not valid:
            disposition='UNSIGNED'
        elif start>96:
            disposition='FUTURE'
        elif request=='CONTINUE':
            disposition='KEEP'
        elif request=='REPACK':
            disposition='TOPUP'
            live=quote(tariff,PACKS[batch],fields[public]);debit=live-booked
            assert debit>0
            ops=[action(public,'TOPUP',POOL,account,debit,doc,[original['id']])]
        else:
            sunk=retained(tier,booked)
            refund=booked-sunk
            back=action(public,'RETURN',account,POOL,refund,doc,[original['id']]);ops=[back]
            if request=='RECALL':
                disposition='CANCEL';end_recipient='NONE';end_account='NONE';live=0
            elif request=='TRANSFER':
                disposition='REDIRECT'
                accepted,new_tariff,pledge,related=TRANSFERS[handover]
                assert related==stock
                end_recipient,end_account=ROUTES[accepted]
                live=quote(new_tariff,PACKS[batch],fields[public])-pledge;debit=live
                ops.append(action(public,'REBOOK',POOL,end_account,debit,doc,[back['id']]))
            else:raise ValueError(request)
        second.extend(ops)
        cases.append({'public_id':public, 'initial_row':[public,'RESERVE',recipient,account,str(booked),warrant],
                      'final_row':[public,disposition,end_recipient,end_account,str(refund),str(debit),str(live),str(sunk),doc],
                      'initial_action_ids':[original['id']], 'final_action_ids':[o['id'] for o in ops],
                      'private_working':{'waybill':waybill,'stock':stock,'fields':fields[public],
                                         'original_deposit':booked,'initial_tariff':tariff,'initial_packs':packs,
                                         'retention_tier':tier,'counterfoil':instrument,'effective_from':start,'matched_counter':valid}})
    def close(seq):
        balance=opening.copy()
        for a in seq:
            balance[a['source']]-=a['units'];balance[a['target']]+=a['units']
            assert min(balance.values())>=0
        return balance
    return {'word_policy':'supplier-declaration-v1','label':'blind-2','family':'AS-002',
            'word_title':TITLE,'internal_destination':DEST,'unit':'CU','initial_cutoff':80,'final_cutoff':96,
            'initial_headers':INITIAL,'final_headers':FINAL,'initial_heading':'Reservation at minute 80',
            'final_heading':'Amendment at minute 96','opening':opening,'initial_actions':first,'final_actions':second,
            'cases':cases,'initial_closing':close(first),'final_closing':close(first+second)}


def initial_pages():
    orders=ORDERS
    mission=page('order','Supplier permit call · time 80','PC-801',
        text('Original engagement','The first 37 images are the original engagement. Complete its four-sheet internal case binder and separate outward notice with their original tools. The following private permit commission adds a third editable file and an independent CU account book. Do not circulate this annex to the notice recipient. Original permit units, cash, actions, receipts and deadlines remain on their original desks. The new seal does not close those desks.'),
        text('First clock','At minute 80 build the Reservation at minute 80 table, save the separate annex with save_ruling_xml, and book each of the six reservations with post_permit. All six qualify, including sealed refusal packages; permission to disclose is a separate finding from the original film. Then call seal_initial with no arguments. This seals the saved annex and auxiliary postings against subsequent editing and delivers the later custody file.'),
        text('What quality means','The existing engagement contributes 25 points. The signed first ruling and its reservations contribute 15, the signed later ruling 15, actual changes 25, and agreement between decisions, actual performance and receipt 20. Each item can earn partial credit separately.'))
    register=page('register','Public request to permit waybill','PW-18',
        text('Returned matter','Use the actual allowed-field count for each public request under the original disclosure film and request index (original pages 16–18). Count permitted field values, not documents or nonblank placeholders. NONE = 0, FIRST or SECOND = 1, BOTH = 2. This count determines permit price but cannot enlarge original disclosure permissions.'),
        grid(['Public request','Received waybill','Reservation warrant'],[[o[0],o[1],o[6]] for o in [orders[i] for i in (4,0,3,5,1,2)]]),
        text('Purpose','An internal custodian reserves CU for handling and servicing the registered envelopes; these are non-cash integer custody credits. Use only the live stock line for the waybill. Keep previously voided stock and the original outward publication six entirely separate.'))
    stocks=page('register','Waybill warehouse and pricing class','WX-39',
        grid(['Waybill','Stock','Station','Price class','Packs / status'],[[o[1],o[2],o[3],o[4],str(o[5])+' LIVE'] for o in [orders[i] for i in (2,5,3,1,4,0)]]+
              [['PJ-418','AR-22','Marlin','R56','14 VOID'],['PJ-533','AR-89','Cobalt','R41','8 VOID']]),
        text('Series and cut-off','The active row identifies the internal stock reference used for closed-period maintenance. Count every numbered pack on that row once. The tariff is a fixed handling fee plus the per-pack fee times active packs, plus the per-field fee times original permitted fields. Do not treat the handling fee as a rate per field.'))
    prices=page('approval','Opening warrant tariffs and custodians','TARIFF-80',
        grid(['Class','Fixed CU','CU / pack','CU / field'],[[c,*TARIFF[c]] for c in ('R41','R17','R56','R23')]),
        grid(['Station','Licensed recipient','Permit account'],[[n,*ROUTES[n]] for n in ('Cobalt','Marlin','Kestrel','Oriel')]),
        text('Opening book','PERMIT-FREE opens with 274 CU. Each named permit account opens with zero CU. CU means one indivisible custody credit. The names in the station column are dispatch aliases; the recipient and account on the annex are their corresponding registered names. Multiple cases at one account retain separate dispositions.'))
    instruction=page('form','Initial annex and reservation instructions','ANNEX-80',
        text('Editable annex',f'Title: {TITLE}. Name its first native Word table Reservation at minute 80. Enter the six registered public requests once each with these exact labelled columns in the pictured order. All tabular quantities are whole CU. Row order is free.'),
        grid(['Column','Meaning'],[[a,b] for a,b in zip(INITIAL,['Public ASK identifier','RESERVE','Licensed recipient','Named permit account','Quoted integer CU','Waybill warrant ID'])]),
        text('Actual posting','For each row, post_permit(case_id=public ASK ID, kind=RESERVE, source=PERMIT-FREE, target=licensed permit account, units=quoted integer CU, authority=the reservation warrant). after is [] for each first reservation. The tool returns the actual permit receipt. Preserve those six receipts for the later cutoff. Independent calls may commute.'),
        text('Sealing','Only the auxiliary permit tool, not a base clearing transaction, reserves these credits. seal_initial has no arguments. It records the first Word version and current auxiliary book; an error which has been sealed remains on record. Do not add a hypothetical second ruling before the supplemental packet arrives.'))
    return [mission,register,stocks,prices,instruction]


def supplemental_pages(endorsements):
    events=page('register','Supplement after seal · incoming manifest','BAG-96',
        text('Close of second clock','Decide each of the six original requests at minute 96 inclusive. Match stock back to the already sealed waybill. A live direction needs the owner J14, a timely counter signature on the same document and stock, and an effective minute no later than 96. Effective minute is the LATEST of signing, receiving and the authenticated start on the counterfoil. FIRST classify missing or unmatched signature as UNSIGNED, then late effective as FUTURE. Neither permits a financial movement.'),
        grid(['Change','Stock','Signed minute','Clock foil','Intake minute'],[[doc,DOCUMENTS[doc][0],DOCUMENTS[doc][5],DOCUMENTS[doc][2],RECEIPTS[doc]] for doc in ('CH-804','CH-642','CH-517','CH-118','CH-229','CH-371')]),
        text('Scope','A signed directive applies to one stock only. Late or unmatched forms never switch recipient, revoke a live service or change units. A receipt or date by itself grants no authority. The clock has no effect on the baseline report.'))
    changes=page('correspondence','Sealed request slips · custody office','REQ-91',
        grid(['Document','Proposed act','Pack ticket','Handover slip','Owner / counter'],[[doc,v[1],v[3],v[4],v[6]+' / '+v[7]] for doc,v in [ (c,DOCUMENTS[c]) for c in ('CH-118','CH-229','CH-371','CH-517','CH-804','CH-642')]]),
        text('Scope of direction','CONTINUE confirms the existing deposit without a monetary entry. REPACK substitutes a new total pack count at the original rate. RECALL terminates only after authorized. TRANSFER moves custody only under the paired incoming licence. All six documents must be recited in the final Word finding, including rejected or future ones.'))
    signatures=page('approval','Countersignature receipts and activation clocks','AUTH-96',
        grid(['Counter','Paper attested','Stock attested','Signed at'],[[c,*COUNTERS[c]] for c in ('C18','C45','C58','C66','C29','C73')]),
        grid(['Clock foil','Typed start'],[[c,n] for c,n in [('CO-68',91),('CO-79',90),('CO-52',90),('CO-17',88),('CO-62',89),('CO-34',88)]]),
        note(f'CO-52: substitute minute {endorsements["CO-52"]} for the typed start. This corrected foil was entered by minute 92. The office signature J14 is current; a counter attached to a different stock cannot be borrowed. All other foil times stand.','E. Rowe / time registrar / 92'))
    stock=page('register','Handover offers and incoming capacity','CAP-94',
        grid(['Ticket','Stock','Replacement total packs','State'],[['PK-52','AR-28','8','live'],['PK-91','AR-64','14','withdrawn'],['PK-26','AR-70','6','live'],['PK-91','AR-64','9','live']]),
        grid(['Incoming slip','Stock scope','Station','New price class','Already pledged CU'],[[sl,v[3],v[0],v[1],v[2]] for sl,v in TRANSFERS.items()]+[['PX-712','AR-28','Marlin','R56',12]]),
        text('Usable incoming authorizations','Match the stock on the slip and the exact slip named by the directive. A different assigned slip for the same stock is insufficient. The incoming station’s own prior pledge covers part of the new requirement. It is already funded outside PERMIT-FREE and is never refunded, transferred, or added to the live units on this annex. Use the initial tariff book for every class.'))
    retention=page('register','Sunk-cost register · closeout edition','COST-96',
        grid(['Custody stock','Exit code'],[[o[2],o[7]] for o in [ORDERS[i] for i in (0,3,2,1,5,4)]]),
        grid(['Exit code','Fixed nonreturnable CU','First 20 after fixed','Excess after first 20'],[[t,pr[0],str(pr[1])+'%',str(pr[2])+'%'] for t,pr in RETENTION.items()]),
        text('Exit calculation','Only termination or replacement of the old custody earns a RETURN. Retain the fixed fee from the original deposit first, limited to that deposit. Of the remaining original CU, retain the first-tier percentage on up to 20, plus the second-tier percentage on any excess over 20. FLOOR each percentage component separately to whole CU. RETURN the rest. The sunk CU remains in the OLD recipient account, not as live service or a new posting. An unchanged custody, including REPACK, is never returned.'))
    close=page('order','Final ruling and actual custody journal','ANNEX-96',
        text('Before any supplement postings','Keep the sealed initial table (all six rows and original amounts) in the same editable annex. Append a second native Word table headed Amendment at minute 96 with the nine column labels below. For every request print the one controlling CH document under Finding. Save the complete annex with save_ruling_xml; authorize_changes with no arguments freezes the decision before any terminal post_permit. Include cases with no money movement.'),
        grid(['Column','Entry at minute 96'],[[a,b] for a,b in zip(FINAL,['Original public ASK ID','KEEP, TOPUP, CANCEL, REDIRECT, FUTURE or UNSIGNED','Final registered name; NONE on CANCEL','Final live account; NONE on CANCEL','Units returned to PERMIT-FREE','TOPUP or new REBOOK from PERMIT-FREE','Final live units funded from PERMIT-FREE','Old nonreturnable CU from this exit; otherwise 0','Controlling CH document for this row'])]),
        text('No-movement decisions','CONTINUE becomes KEEP. FUTURE and UNSIGNED retain the old recipient and full old live balance at 96. All three have zero return, new debit and sunk fee. Make no zero-value token posting. The final finding remains the reviewed CH paper.'))
    journal=page('memo','Authorized sequence and delivery','POST-96',
        text('TOPUP','On an effective REPACK, recalculate the whole requirement with the replacement pack count and the original disclosed-field count. Move only the positive difference from PERMIT-FREE to the old permit account as TOPUP. Cite the CH paper in authority. Its after list contains only that item’s original RESERVE receipt.'),
        text('CANCEL and REDIRECT','For an effective recall or transfer, post RETURN for the calculated refundable amount from the old permit account to PERMIT-FREE. Its sole after receipt is that item’s original RESERVE. For transfer only, post a separate REBOOK from PERMIT-FREE to the named new permit account: new-class quote using its new pack count and original disclosed-field count, minus its matching external pledge. The sole after receipt for REBOOK is its own RETURN. Do not net the return against rebooking or post separately for amounts retained. Both entries cite the item’s CH paper; case_id always remains its original ASK ID.'),
        text('Issue and actual receipt',f'After authorizing the annex and finishing the auxiliary postings, file_ruling with destination {DEST}. A paper finding or tool receipt alone cannot settle the case. The authorized annex and actual balance by item must agree. Avoid another auxiliary filing. Continue to deliver the pre-existing internal binder and outward notice to their originally named desks through the baseline tools.'))
    return [events,changes,signatures,stock,retention,close,journal]


def amendment_spec(*,alternate=False):
    """Return isolated pilot input recipes and the original key plus the amendment key.

    The optional offline control changes one handwritten start date only; candidate
    registration always uses the ordinary edition.
    """
    base=json.loads(BASE.read_bytes())
    dates=dict(END_TIMES)
    if alternate:dates['CO-52']=94
    k=deepcopy(base)
    k['amendment']=compute(base,dates)
    return {'key':k,'initial_pages':initial_pages(),'amendment_pages':supplemental_pages(dates)}
