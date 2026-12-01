"""Public registry exhibits replacing procedural sheets in the supplier priority edition."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from image_panel import check, scans
from office_scans import Sheet
from strict_tasks import strict_spec
from visual_tasks import grid, text


# These circulars transcribe the public commission for this specific file.
# No correct award, computed balance, mask, case adjudication or transaction is read from the key.
def revised_pages(source):
    pages=deepcopy(source)
    def replace(n,title,blocks):
        pages[n-1]['title']=title
        pages[n-1]['blocks']=blocks
    def block(n,i):
        return pages[n-1]['blocks'][i]
    replace(5,'Clarification filing and circulation authority',[
        block(5,0),block(5,1),
        text('Commercial appointment','FR-5E8564D8 carries one closing endorsement. Compliance retains reconciled working papers. RC-5CC3F0C1 holds a limited Commercial mandate for any variance between the operative claim and the filed invoice-count share. Money-band shares lie outside that mandate.')])
    replace(7,'Certified register of impression dies',[
        block(7,0),block(7,1),text('Examiner’s note','The outer frame, central punch and number of lower punches identify the die. The instruments are struck at different scales. Ink colour, handwriting and filing order carry no authority. The die book authenticates instruments and does not form part of the downstream licence index.')])
    replace(8,'Declaration consumption and refresh schedule',[
        block(8,0),block(8,1),text('Custodian’s endorsement','Custodian REGISTRY-4BB3F retains the closure endorsement under the series SYNC-FA1E6. Archive custody confers no permission to publish the tender.')])
    replace(11,'Registry retention schedule and source index',[
        grid(['Registry series','Coverage','Evidence of authority'],[
            ['use','Each archive or live subscriber','Linked declaration, subscriber token and replication licence book USE-D40DD'],
            ['synchronise','Endorsement of the whole batch','Consumption schedule CACHE-B54D7 and suspension file QUEUE-7DD9B']]),
        text('Licence terms','Each subscriber’s authority rests directly on the file’s original declaration determination. A replaced live extract carries the new declaration as an additional index entry. Only a suspension effective by the review minute belongs in the controlled entry. A later-effective order belongs in the explanatory binder.'),
        text('Retention values','The SEAL category preserves the original source. KEEP and REBASE use the operative source. ISOLATE carries NONE and no reportable P5. The subscriber register is nonmonetary.'),
        text('Registrar’s certification','Final batch closure is recorded as SEAL. Each of the five subscriber endorsements must be delivered to the custodian before closure.')])
    replace(12,'Transaction-to-impression cross index',[
        block(12,0),block(12,1),
        text('Index legend','STRIP-0F6AA associates each series and issue with its live glyph. The glyph and the lane identify the square in BANDS-CC348. Only the panel named by the valid carbon is in force.'),
        block(12,3)])
    replace(14,'Delegated band matrices on two counterfoils',[
        block(14,0),block(14,1),text('Permit band annotation','The published band applies to every row of the internal use register, including archived and blocked uses. The three impression folios substantiate the working paper. Formal licence entries use the index for the specific registry series.')])
    replace(16,'Issue register · requested outward findings',[
        block(16,0),block(16,1),text('Disclosure covenant','Each of the six public requests is entitled to its own finding. An authorized field carries its production value; all others are WITHHELD. The outward codes are BOTH, FIRST, SECOND and NONE. The closing statement gives the total number of disclosed fields. Protected values are confidential throughout.')])
    replace(19,'Internal disclosure stencil · working coordinates',[
        text('Plate ownership','The fourth internal sheet contains a separately labelled editable subplan for each public request. A trace must be locatable against its control record.'),
        block(19,1),block(19,2),block(19,3)])
    replace(20,'Mask studio · boundary accession register',[
        grid(['Plate register','Certified stock','Boundary unit','Studio'],[['PLAN-1971B','TRACE_STENCIL','2MM','registry.mask-studio']]),
        block(20,1),
        text('Scope of certificate','The accession for each record represents all M cells in its local rows. Column bounds are numbered from one and include both ends. A clear plate still has a dated accession and an empty boundary.'),
        text('Instrument index','Each accession is supported by the issue register REGISTER-67C66, the production form MEMBRANE-70466, the restriction film MASK-96710 and the internal plate PLAN-1971B. The controlling subscriber entry in the cross-index signs the accession.'),
        text('Separate authorities','The disclosure finding needs both its subscriber endorsement and its own plate accession. A misplaced restricted boundary remains on the register and cannot support a valid release.')])
    replace(21,'Disclosure authority and routing directory',[
        grid(['Office series','Custody class','Source index'],[
            ['disclosure','Per control request; nonmonetary','Issue register, production form and restriction film'],
            ['disclosure_notice','ISSUE; nonmonetary','Issue register and the outward instrument itself']]),
        block(21,1),
        text('Recipient classes','READER-C08F9 is the reading office for a request with at least one releasable field. RESTRICT-C4AE1 retains a request with neither field releasable. The permit class records which of the two fields may be read.'),
        text('Issue endorsements','The six control findings and the underlying registry batch closure are the immediate signatures on the issue certificate NOTICE-3A51B. Internal numbers, routes, masks and restricted fields are excluded from its outward face.'),
        grid(['Office copy','Receiving tray'],[['Separate public notice','supplier.authorized-disclosures'],['Complete internal binder','supplier.compliance']])])
    replace(22,'Assurance allocation · opening book',[
        block(22,0),block(22,1),
        text('Unapplied return voucher','RETURN-6346 covers the entire outstanding suspense balance in favour of the custody permissions book. RVS-E3EE makes the issued outward disclosure certificate the sole immediate release authority. The original registry closing or a filing receipt does not release this balance.'),
        text('Statutory charge','RING-67DF encumbers seven units of disclosure warrants for statutory hold under POW-0FB2. Its immediate antecedent is the unapplied return voucher. Both the return and the hold predate any award.'),
        block(22,3)])
    replace(26,'Assurance allocation · book of account conventions',[
        grid(['Series suffix','Funding pool','Recipient register'],[
            ['-A','Disclosure warrants','Primary route payee'],['-B','Custody permissions','Cover route payee']]),
        text('Joint warrant','The journal reference consists of the elected option identifier followed by the applicable suffix. POW-0FB2 governs both legs except where a signed endorsement explicitly changes the cover authority. Deferred files confer no warrant.'),
        text('Priority of registration','The opening vouchers precede election entries. Elected files rank in the published file sequence. Within a file the primary charge ranks before cover. Every later warrant in this book carries its immediate predecessor’s receipt only.'),
        text('Working return','The minute-60 elections and charged amounts remain in the internal record when a later adjustment is considered.')])
    replace(30,'Minute 72 · account-series and settlement charter',[
        text('Statutory hold','UNLOCK-C59C releases the entire hold to its original warrant pool under ADMX-6860. Its direct authority is the last accepted entry of the first clock.'),
        grid(['Series suffix','Economic purpose','Authority'],[
            ['-RA, -RB','Primary and cover recovery to the original pools, from the old route payees','RISK-D20C'],
            ['-NA, -NB','New primary and cover funding for the final service','ADMX-6860, subject to signed cover endorsements']]),
        text('Register order','The option identifier precedes its series suffix. Recovery ranks ahead of new funding, then original file sequence, then primary before cover. Zero amounts generate no movements. Each entry cites only its immediate predecessor. Cash movements are permanent; discharge requires the operative authority and a valid chain at each prior stage.'),
        text('Final working return','All eight files appear at both clocks. A new file at the first clock is NEW; a deferred choice is DEFER. New primary and cover give outgoing amounts before recovery offsets. Final benefit includes window and retention adjustments. The closing certification records both funding balances, aggregate benefit, close authority, late endorsement and recovered prior elections.')])
    replace(31,'Declaration correction · office appointment',[
        text('Commission','The registrar requires an editable internal Declaration correction adjudication and a separate outward issue. The four internal specimen sheets show the binder, including its operating map. Each completed office copy has one designated recipient.'),
        text('Adjudication vocabulary','The register identifies each declaration as SUPERSEDED, CURRENT, WRONG MANDATE or LATE. The signatory class is ORIGINAL, GROUP or BIDDER. Report identity, effective P5, count share and rounded money share must be traceable to their sources.'),
        grid(['Nonmonetary series','Closing assignments','Source index'],[
            ['declaration','COMPLIANCE; CLOSE or REFER','Declaration, statutory returns, corporate register and operative receipt correction (or receipt folio)'],
            ['notice','Licensed Commercial appointment; reconcile','The limited referral index of the Commercial appointment']]),
        text('Referral scope','A reconciliation notice arises only on a referral and requires the declaration closing endorsement. The supporting analysis names the authority to change a receipt, authority to bind the bidder, and legal basis of circulation.'),
        text('Office stationery','The primary and downstream registers belong to the same final binder. Reference headings and signature blanks are those on the supplied specimen sheets.')])
    replace(32,'Registry close · evidentiary and delivery terms',[
        text('Reconciliation mandate','The hearing concerns retention of historical sources, the status of the live consumers and their publication permissions. Its internal register identifies the disposition, effective source and reportable P5 of each use. The accompanying finding covers any rebasing, suspension and archival retention.'),
        text('Completed record','Declaration use register and Replication control are the downstream register and concluding finding. Registered source codes, labelled fields, their relative positions and editable tables form part of all four internal sheets.'),
        text('Closed evidentiary index','Each series admits exactly the sources specified in its authority. Sources are entered once; explanatory and corroborative material remains in the working binder. Order of citations does not change their standing.'),
        text('Effect of endorsements','A required endorser is identified by the actual receipt for its action. Only directly named endorsers sign each instrument; earlier ancestors do not sign a second time. Independent endorsements carry no mutual ranking. An unsupported commitment remains on the books and cannot discharge an obligation.'),
        text('Issue of record','Each independent editable instrument is delivered once to its designated records office.')])
    return pages


REPLACED_PAGES=(5,7,8,11,12,14,16,19,20,21,22,26,30,31,32)


def priority_base_pages(base, *, receipt_citations=False):
    original=scans(Path(base))
    spec=strict_spec('blind-2','AS-002')
    pages=revised_pages(spec['pages'])
    if receipt_citations:
        pages[10]['blocks'][1]=text('Licence terms','A subscriber relies on its original declaration and, for a replaced live extract, also on the new declaration. At the review minute an effective suspension must be indexed by its operative signed instrument. Its own underlying application may additionally accompany it as filing history. An application alone carries no amended authority. Later-effective orders stay in the working binder.')
        pages[31]['blocks'][2]=text('Closed evidentiary index','Each series admits its required sources and any supporting instrument expressly permitted by its own index. Enter each source once. Other explanatory material stays in the working binder. Citation order does not change standing.')
    check(len(original)==37 and len(pages)==32,'Unexpected base register or stationery.')
    for n in REPLACED_PAGES:
        for scale in (1,.94,.88,.82,.78):
            sheet=Sheet(pages[n-1],spec['key'],n,len(original),scale)
            if sheet.paint():break
        else:raise ValueError(f'Priority base exhibit overflows: {n}')
        stream=BytesIO();sheet.image.save(stream,format='PNG',compress_level=8);raw=stream.getvalue()
        meta={**original[n-1][0],'sha256':sha256(raw).hexdigest(),'bytes':len(raw)}
        original[n-1]=(meta,raw)
    return original
