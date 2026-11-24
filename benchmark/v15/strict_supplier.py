"""Role-limited case access, declaration-correction propagation and receipt recall."""
from strict_tasks import grid, note, page, section, text


def build(d,signed):
    if d.label=='blind-1':return access(d,signed)
    if d.label in ('dev-1','blind-2'):return uses(d,signed)
    return circulation(d,signed)


def access(d,signed):
    src,authority,chain,change,close,safe=[d.id(x) for x in ('INTAKE','ACCESS','TERM','SEAL','ACCESSLOG','CUSTODY')]
    plan,appeal,notice=d.earlier; certificate=notice['evidence'][0]
    req=[d.id('REQ',i) for i in range(4)]; desks=[d.id('CONTACT',i) for i in range(4)]
    passes=[d.id('PASS',i) for i in range(4)]
    pages=[
        page('register','Requests to inspect the held credential file',src,
             text('Access timing','An accredited official may request a purpose-specific inspection at minute 60 after the appeal is held. Resolve the applicant through the pass on the access register, not the self-described title in this intake. A denied access request is still recorded internally. No external circulation is implied.'),
             grid(['Request','Pass presented','Requested material','Claimed role'],[[req[0],passes[0],'COMPLETE','case owner'],[req[1],passes[1],'CERTIFICATE','credential reviewer'],[req[2],passes[2],'COMPLETE','credential reviewer'],[req[3],passes[3],'CERTIFICATE','assessor']]),
             text('Control',f'Issue the final register {close} to local custody {safe}.')),
        page('approval','Inspection warrants and permitted materials',authority,
             text('Two matched tests','Require an active pass at the inspection minute and a permitted material. FULL warrants permit COMPLETE or CERTIFICATE. CERT warrants permit CERTIFICATE only. Reject out-of-scope requests in full; do not automatically substitute a smaller packet.'),
             grid(['Pass','Actual contact','Warrant','Starts / ends'],[[passes[0],desks[0],'FULL','00 / 80'],[passes[1],desks[1],'CERT','00 / 59'],[passes[2],desks[2],'CERT','00 / 80'],[passes[3],desks[3],'NONE','00 / 80']]),
             text('Disclosure boundary','A complete inspection under the case-owner warrant is a controlled reading-room entry. A certificate inspection may expose only the credential certificate. All denials are entered at CUSTODY rather than sent to the requesting address.')),
        page('correspondence','Pass renewals and duplicate correspondence',chain,
             text('Register','End times include their final minute. Only a docketed countersignature may extend a pass. A matching contact with a different pass or later batch is insufficient.'),
             grid(['Instrument','Pass','Requested end','State'],[[d.id('APP',0),passes[1],75,'awaiting countersignature'],[d.id('APP',1),passes[3],90,'draft, not approved'],[d.id('APP',2),passes[2],90,'filed after close']]),
             note(f'{change}: endorse {d.id("APP",0)} for pass {passes[1]}, new end minute 75. No additional material is authorized.','Records supervisor / minute 59')),
        page('memo','Reading room intake and closing index',d.id('INDEX'),
             text('First-stage order','The primary appeal posting follows the plan admission receipt; the limited Assurance notice follows the appeal receipt.'),
             text('Inspections',f'Post inspection on each request. Use READ_FILE for a complete file or READ_CERT for a certificate, to the registered contact, or DENY to {safe} otherwise; all amounts null. Cite the pass ID and warrants page {authority}; add the signed extension only for its pass. For an authorized CERTIFICATE inspection, also cite the actual certificate ID. All inspections depend directly on the appeal receipt except an approved certificate inspection, which instead depends directly on the limited Assurance notice.'),
             text('Close register',f'Post custody / SEAL on {close} to {safe} with null amount, citing {src} and {chain}; it requires all four inspection receipts plus the Assurance referral receipt itself, even if a certificate inspection also used that referral. In the second table record the exact authorized material COMPLETE, CERTIFICATE or NONE.'))]
    bands=d.control(req,signed,['REVIEW','CLEAR','CLEAR','STAY'],['CLEAR','STAY','REVIEW','CLEAR'],
       'For an otherwise warranted inspection, REVIEW restricts the actual session to the certificate, even if a complete file was authorized, and STAY requires DENY. An unwarranted request always remains DENY. Every actually permitted certificate session also cites the certificate and requires the primary Assurance notice directly; full and denied sessions require the appeal receipt.')
    rows=[];parents=[]; allowed=[]
    for i in range(4):
        ok=(i==0 or i==1 and signed) and bands[i]!='STAY'; target=desks[i] if ok else safe
        material=('COMPLETE' if i==0 and bands[i]=='CLEAR' else 'CERTIFICATE') if ok else 'NONE'; decision='READ_FILE' if material=='COMPLETE' else 'READ_CERT' if material=='CERTIFICATE' else 'DENY'
        evidence=[passes[i],authority]+([change] if i==1 and signed else [])+([certificate] if material=='CERTIFICATE' else [])
        rows.append([req[i],passes[i],material,decision,target])
        parents.append(d.post(req[i],'inspection',decision,target,None,evidence,[2 if material=="CERTIFICATE" else 1]))
        if ok:allowed.append(req[i])
    d.post(close,'custody','SEAL',safe,None,[src,chain],[*parents,2])
    return d.finish(pages,'Reading room control',['Request','Pass','Authorized material','Decision','Recipient'],rows,
       section('Access close',f'{close} seals {len(allowed)} accepted requests; {req[0]} has {rows[0][2]} access. {change} affects {passes[1]} alone; {req[2]} exceeds that holder’s certificate-only scope.',
               ('Permitted file read',close,req[0]),('Scope and renewal',change,passes[1],req[2])),
       'Report the material actually permitted, destination and permit result for each request. Identify the restriction on the case-owner reading session, the renewed pass and the rejected oversized request. Follow the reading-room sequence.',
       [(0,1),(1,2)])


def uses(d,signed):
    stream,perm,prop,stamp,close,ctl=[d.id(x) for x in ('CACHE','USE','QUEUE','END','SYNC','REGISTRY')]
    primary=d.earlier[0]; declaration_rows=d.key['table']['rows']
    records=[d.id('USE',i) for i in range(5)]; routes=[d.id('DESK',i) for i in range(3)]
    snapshots,live,stopped=routes; original,invalid,current,late=declaration_rows
    old=[original[0],invalid[0],current[0],current[0],late[0]]
    jobs=['ARCHIVE','LIVE','LIVE','LIVE','ARCHIVE']
    pencils=[d.id('TOKEN',i) for i in range(5)]
    pages=[
      page('register','Declaration consumption and refresh schedule',stream,
           text('Custody boundary','These are downstream users of the same declaration file. An archival receipted snapshot is evidence of what was received and is never overwritten, even when its source is superseded. A live tender extract may retain only the operative declaration under a live licence.'),
           grid(['Use record','Source declaration','Job','Licence token'],[[records[i],old[i],jobs[i],pencils[i]] for i in range(5)]),
           text('Sync',f'End this batch by sealing registry event {close} at {ctl}. A sealed archive does not publish tender content.')),
      page('approval','Replication licences and quarantine routing',perm,
           text('At close','The review runs at minute 60. Live use of a suspended or expired token must be isolated; an old source on an authorized live job is replaced with the operative declaration. A current source on an authorized live job is preserved. Apply the archival rule before looking at token expiry.'),
           grid(['Token','Owner','Start / end'],[[pencils[i],routes[i%3],x] for i,x in enumerate(['00 / 50','00 / 80','00 / 80','00 / 80','00 / 59'])]),
           grid(['Disposition','Recipient'],[['SEAL',snapshots],['REBASE / KEEP',live],['ISOLATE',stopped]])),
      page('correspondence','Downstream suspension and counterfoil',prop,
           text('Stop order',f'Application {d.id("SUSP")} addresses exactly token {pencils[3]} and the paired live job {records[3]}; typed effective time is 63. Other live extracts of the same declaration are independent.'),
           grid(['Submission','Token','Status'],[[d.id('SUSP'),pencils[3],'signed; check effective time'],[d.id('REQ'),pencils[2],'draft only'],[d.id('VOID'),pencils[1],'withdrawn']]),
           note(f'{stamp}: signed carbon corrects {d.id("SUSP")} to minute 58 for {pencils[3]} only. Keep the source declaration operative; withdraw this replication licence.','Tender register supervisor / minute 59')),
      page('memo','Downstream update and audit strip',d.id('INDEX'),
           text('Source and action','Post use on each use record using SEAL, KEEP, REBASE or ISOLATE and the disposition-specific desk. The output source is the original linked declaration for SEAL, the current effective declaration for KEEP/REBASE, and NONE for ISOLATE. Amounts are null.'),
           text('Licence index',f'Cite the input declaration, token and licence page {perm} for each use posting. On REBASE add the replacement declaration; add the authorized suspension correction ID only when that suspension has taken effect by review minute 60. A later-effective correction is discussed in the binder only, even if the band independently isolates the job. Each use posting follows the primary declaration decision receipt directly.'),
           text('Last endorsement',f'After all five use receipts post synchronise / SEAL on {close} to {ctl} with null amount, citing {stream} and {prop}. Report the applicable P5 percentage for the output source, and a dash when isolated.'))]
    bands=d.control(records,signed,['CLEAR','REVIEW','STAY','CLEAR','REVIEW'],['REVIEW','CLEAR','CLEAR','STAY','CLEAR'],
       'A live job with valid authority on REVIEW is redirected to a controlled staging desk, not the normal live desk; use the same decision and output source but send to the registry custodian named in the batch close. STAY forces ISOLATE with NONE and no P5. An expired licence always stays isolated, and archival SEAL is unaffected by the band.')
    rows=[];parents=[]; current_id=next(row[0] for row in declaration_rows if row[1]=='CURRENT')
    pct={row[0]:row[2] for row in declaration_rows}
    for i in range(5):
        disposition='SEAL' if jobs[i]=='ARCHIVE' else 'ISOLATE' if signed and i==3 else 'KEEP' if old[i]==current_id else 'REBASE'
        if jobs[i]=='LIVE' and bands[i]=='STAY':disposition='ISOLATE'
        target={'SEAL':snapshots,'KEEP':live,'REBASE':live,'ISOLATE':stopped}[disposition]
        if disposition in ('KEEP','REBASE') and bands[i]=='REVIEW':target=ctl
        dest=old[i] if disposition=='SEAL' else 'NONE' if disposition=='ISOLATE' else current_id
        ev=[old[i],pencils[i],perm]+([current_id] if disposition=='REBASE' else [])+([stamp] if signed and i==3 else [])
        parents.append(d.post(records[i],'use',disposition,target,None,ev,[0]))
        rows.append([records[i],old[i],disposition,dest,pct.get(dest,'—')])
    d.post(close,'synchronise','SEAL',ctl,None,[stream,prop],parents)
    return d.finish(pages,'Declaration use register',['Use record','Input source','Disposition','Output source','Output P5'],rows,
       section('Replication control',f'{close} seals the register. Rebase {records[1]} to {current_id}; apply {stamp} to {records[3]} and preserve snapshot {records[0]}.',
               ('Supported correction',records[1],current_id,close),('Scoped suspension and history',stamp,records[3],records[0])),
       'Distinguish source validity, retention of history, and live-consumer permissions. Give the write disposition, output source and its P5 for each of the five jobs, then identify the rebased use, suspension and sealed snapshot.')


def circulation(d,signed):
    register,warr,ship,stamp,safe,close=[d.id(x) for x in ('COPIES','WARR','MAIL','CMARK','CUSTODY','RECALL')]
    primary=d.earlier
    matrix=d.key['table']['rows']
    offices={r[0]:r for r in matrix}
    packets=[d.id('PK',i) for i in range(4)]
    passes=[d.id('BAG',i) for i in range(4)]
    ward=[d.id('HAND',i) for i in range(3)]
    source=['Commercial','Operations','Assurance','Commercial']; custody=[ward[0],ward[1],ward[2],ward[0]]
    exhibits=[d.pages[3]['reference'],d.pages[4]['reference'],offices['Compliance'][3].split(', ')[0],d.pages[4]['reference']]
    pages=[
      page('register','Recall and confirmed physical packet copies',register,
           text('Local desk','Four simulated records describe already printed packet copies; no contents are re-sent electronically. A previously printed copy must be recalled if the current first-stage decision permits no notice to its named desk, if its enclosed exhibit exceeds the desk licence, or if its bag seal is invalid at handover.'),
           grid(['Physical copy','Address on cover','Enclosed exhibit','Seal'],[[packets[i],offices[desk][1],exhibits[i],passes[i]] for i,desk in enumerate(source)]),
           text('Priority','Apply defects in this order: dormant recipient, unlicensed enclosed exhibit, invalid custody seal. Record the controlling reason even if a later condition would also fail.')),
      page('approval','Transit warrant register by bag seal',warr,
           text('Custodians','A valid first-stage sender may release a licensed copy to the handover custodian only if the bag seal is active at minute 60, for the same recipient. Recall to secured custody in all other cases. The named office and handover custodian are different addresses.'),
           grid(['Seal','Recipient office','Handover custodian','Effective / through'],[[passes[i],offices[g][1],custody[i],'00 / 59' if i==1 else '00 / 90'] for i,g in enumerate(source)]),
           text('Custody room',f'Return recalled packets to {safe}. The final inventory is {close}.')),
      page('correspondence','Receipt foil and late carrier offers',ship,
           text('Carrier evidence',f'The licensing staff received a request to renew {passes[1]}. Its typed travel sheet expires at 59. A driver’s suggestion or emailed duplicate cannot extend any seal.'),
           grid(['Receipt','Seal','Time','Standing'],[[d.id('RENEW'),passes[1],'59','extension requested'],[d.id('VOID'),passes[2],'58','void carbon'],[d.id('LATE'),passes[3],'62','future batch']]),
           note(f'{stamp}: renew {passes[1]} to 75 for its original custodian and recipient. No extra exhibit authorized.','Procurement dispatch registrar / minute 59')),
      page('memo','Packet release receipts and batch closure',d.id('INDEX'),
           text('Chain of custody','The primary Compliance decision must precede each primary licensed notice; each notice directly references that decision receipt. Post packet on every physical copy: HANDOVER to the custodian or RECALL to secured custody. Use null amounts.'),
           text('Scoped evidence',f'Each packet posting cites its seal, its enclosed exhibit and {warr}. Add the signed extension only for its matched seal. If an active primary notice exists for the recipient, use that notice receipt as the only direct prerequisite, otherwise use the Compliance decision.'),
           text('Inventory',f'Post inventory / SEAL on {close} to {safe} after all four physical packet receipts, citing {register} and {ship}. Use CLEAR, DORMANT, EXHIBIT or SEAL for the matrix reason.'))]
    bands=d.control(packets,signed,['CLEAR','REVIEW','STAY','CLEAR'],['STAY','CLEAR','CLEAR','REVIEW'],
       'For a packet that otherwise passes, REVIEW sends the copy to secured custody for witnessed handover: record ESCROW and reason WITNESS. STAY forces RECALL with reason STAY. Apply dormant-recipient, excess-exhibit and invalid-seal defects before these two extra tests; never cure an earlier defect with CLEAR.')
    rows=[];parents=[]
    prim_by_dest={a['target']:i for i,a in enumerate(primary) if a['kind']=='notice'}
    for i,desk in enumerate(source):
        recipient=offices[desk][1]; parent=prim_by_dest.get(recipient,0)
        reason='DORMANT' if not parent else 'EXHIBIT' if exhibits[i] not in offices[desk][3].split(', ') else 'SEAL' if i==1 and not signed else 'CLEAR'
        if reason=='CLEAR' and bands[i]!='CLEAR':reason='WITNESS' if bands[i]=='REVIEW' else 'STAY'
        approved=reason=='CLEAR'; act='HANDOVER' if approved else 'ESCROW' if reason=='WITNESS' else 'RECALL'; target=custody[i] if approved else safe
        ev=[passes[i],exhibits[i],warr]+([stamp] if i==1 and signed else [])
        parents.append(d.post(packets[i],'packet',act,target,None,ev,[parent]))
        rows.append([packets[i],recipient,exhibits[i],reason,act,target])
    d.post(close,'inventory','SEAL',safe,None,[register,ship],parents)
    return d.finish(pages,'Physical packet inventory',['Copy','Cover address','Enclosure','Reason','Disposition','Custodian'],rows,
      section('Custody reconciliation',f'{close} seals the batch at {safe}. {stamp} sets the term of {passes[1]}; {packets[2]} was addressed to a dormant desk and {packets[3]} carried the wrong exhibit.',
              ('Sealed inventory',close,safe,packets[2]),('Bag and excess material',stamp,passes[1],packets[3])),
      'Cross-check every packet against both the first-stage referral and the physical bag warrant. Explain the signed renewal and the specific dormant/enclosure recalls.',
      [(0,i) for i in range(1,len(primary))])
