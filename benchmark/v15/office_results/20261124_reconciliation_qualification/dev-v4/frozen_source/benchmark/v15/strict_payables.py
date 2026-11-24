"""Prioritized cash draws, parallel FX lots, and correction of dependent records."""
from strict_tasks import amount, grid, note, page, rounded, section, text


def build(d,signed):
    if d.label=='blind-1':return draws(d,signed)
    if d.label in ('blind-2','dev-1'):return fx(d,signed)
    return dependents(d,signed)


def draws(d,signed):
    registry,limit,amendment,correction,bank,closure=[d.id(x) for x in ('BATCH','FLOAT','SERVE','END','BANK','CLOSE')]
    slips=[d.id('CASH',i) for i in range(4)]; first=[1,3,0,2]
    opens=35000000; reserved=702565; credit=1250000
    adjustments=[425025,133355,0,0]; desks=[d.id('SUB',i) for i in range(4)]
    pages=[
      page('register','Bridge from certificate to cash reservation slip',registry,
           text('Purpose','The source sheet certifies entitlement. A second register issues actual cash reservations from one finite USD float. Apply the separate service liens first. A hold has no cash entitlement even if the basis before testing was positive.'),
           grid(['Slip','Certified order','Reservation desk','Draw rank'],[[slips[i],a['record'],desks[i],first.index(i)+1] for i,a in enumerate(d.earlier)]),
           text('Rank rule','Serve lower numbered ranks first. Every cashbook row, including a zero/hold row, consumes a queue turn. No pro-rata sharing or negative balance.')),
      page('register','Treasurer float and outstanding settlement liens',limit,
           text('Opening cash',f'Book opens USD {amount(opens)}. Existing independent commitments USD {amount(reserved)} already consume the float. The separate incoming transfer is not part of opening cash.'),
           grid(['Cash slip','Served lien USD','Lien status'],[[slips[i],amount(adjustments[i]),'served / final'] for i in range(4)]+[[slips[1],'33,000.00','void release'],[slips[3],'250.00','estimate only']]),
           text('Per turn','For a certified order, compute net call as the certified amount less the served lien, floored at zero. Reserve the lesser of net call and remaining float. Book unpaid net demand in the shortfall column. A held order has zero net call and zero shortfall.')),
      page('approval','Float top-up and bank value-date amendment',amendment,
           text('Treasury close',f'At poll minute 60, transfer {d.id("TOP")} for USD {amount(credit)} is printed with value minute 63. Count irrevocably cleared transfers effective by 60 once; never include an outgoing advice.'),
           grid(['Transfer','Value USD','Direction','Status'],[[d.id('TOP'),amount(credit),'incoming','signed; printed effective 63'],[d.id('PEND'),'20,000.00','incoming','draft only'],[d.id('REJ'),'350.00','incoming','rejected']]),
           note(f'{correction}: authenticated bank counterfoil confirms {d.id("TOP")} effective minute 58. Use the new credit on this batch; do not alter the opening balance or liens.','Settlement controller / 59')),
      page('memo','Cash reservation posting and residual cash proof',d.id('FLOW'),
           text('Four postings',f'Post cash on each slip. PAY when full positive net call can be met; PARTIAL when some remains due (including an exhausted positive claim); HOLD for no payable claim. PAY/PARTIAL to that slip’s assigned reservation desk, HOLD to CONTROL. Enter reserved USD cents. Cite slip register {registry}, float {limit}, and that order’s operative remittance folio from certification. On the first-ranked posting only, also cite the effective signed top-up endorsement.'),
           text('Receipt chain',f'Each cash posting follows its original certification posting and, except at rank one, the immediately preceding cash posting. After the last cash posting, post cash_close / CLOSE on {closure} to {bank}, amount equal to total reserved USD cents; cite {limit} and {amendment}.'))]
    bands=d.control(slips,signed,['REVIEW','CLEAR','STAY','REVIEW'],['CLEAR','REVIEW','CLEAR','CLEAR'],
       'On REVIEW the reservation is capped at 60% of the net call (round down to cents), even with cash available. On STAY cap this draw at zero, without erasing the positive net demand or its shortfall. Apply the shared float and rank sequence after the cap. CLEAR preserves the normal rule.')
    balance=opens-reserved+(credit if signed else 0); initial=balance; total=0; unmet=0; rows=[];last=None
    for i in first:
        a=d.earlier[i]; demand=max(0,a['amount_minor']-adjustments[i])
        cap=demand*60//100 if bands[i]=='REVIEW' else 0 if bands[i]=='STAY' else demand
        paid=min(balance,cap); short=demand-paid;total+=paid;unmet+=short; balance-=paid
        decision='HOLD' if not demand else 'PARTIAL' if short else 'PAY'; target='CONTROL' if not demand else desks[i]
        rows.append([slips[i],a['record'],decision,amount(paid),amount(short),amount(balance)])
        rem=next(e for e in a['evidence'] if e.startswith('RM-'))
        evidence=[registry,limit,rem]+([correction] if last is None and signed else [])
        parents=[i]+([last] if last is not None else [])
        last=d.post(slips[i],'cash',decision,target,paid,evidence,parents)
    d.post(closure,'cash_close','CLOSE',bank,total,[limit,amendment],[last])
    return d.finish(pages,'Cash float waterfall',['Slip','Order','Decision','Reserved USD','Shortfall USD','Remaining USD'],rows,
      section('Float and shortfall',f'{closure} opened with USD {amount(initial)} plus no other cash. It reserved USD {amount(total)}, with USD {amount(unmet)} unmet after liens and USD {amount(balance)} left. {correction} determines when the top-up can be booked.',
              ('Authorized float',closure,amount(initial),correction),('Unpaid and remaining',amount(unmet),amount(balance))),
      'Work the second register in draw-rank order. State reserved, unpaid and remaining money after each turn, then reconcile the effective starting float, total reservation and unpaid net call.')


def fx(d,signed):
    trades,quotes,endorsement,correction,batch,clearing=[d.id(x) for x in ('LOTS','FX','DATE','ACK','FXBOOK','BANK')]
    lines=[d.id('LOT',i) for i in range(3)]
    classes=[d.id('HEDGE',i) for i in range(3)]
    desks=[d.id('CORR',i) for i in range(3)]
    reserves=[4000,150000,4200] if d.label=='dev-1' else [9200000,950000,880000]
    # Rates are integer USD cents for 100 GBP pence.
    forwards=[121,128,119]; spots=[126,132,124]
    pages=[
      page('register','Foreign remittance and individual hedge lots',trades,
           text('Conversion boundaries','The previous warrant denominates the amount released in GBP. Convert only the actual release, never the matured-but-held balance. The hedge applies only to the first released pence up to the lot notional; treat the remainder at the matching spot quote. Held lots must receive an explicit voiding receipt.'),
           grid(['Local lot','Primary order','FX class','Forward capacity GBP'],[[lines[i],a['record'],classes[i],amount(reserves[i])] for i,a in enumerate(d.earlier)]),
           text('Closing identity',f'Book {batch} reports all USD proceeds to {clearing}. GBP is the source funding; the domestic transfer and batch below are USD cents.')),
      page('register','Correspondent rates at fixing time',quotes,
           grid(['Quote class','Correspondent','Forward USD/GBP','Spot USD/GBP'],[[classes[i],desks[i],f'{forwards[i]/100:.2f}',f'{spots[i]/100:.2f}'] for i in range(3)]),
           text('Calculation','Multiply hedge-covered GBP by its forward rate and excess GBP by spot. Round each leg separately to the nearest USD cent (half up) before summing into proceeds. Keep zero legs and zero held lines distinct. Select only terms in force by minute 60.')),
      page('approval','Contracted forward-rate substitution',endorsement,
           text('Trade amendment',f'The executed novation {d.id("NOV")} changes only the forward rate on {classes[0]} to 1.37 and names alternate correspondent {d.id("NEW")}. Its printed effective time is 62. The spot rate does not change.'),
           grid(['Item','Class','Submitted','Effect'],[[d.id('NOV'),classes[0],'58','signed, nominally 62'],[d.id('FUT'),classes[2],'61','future batch'],[d.id('ASK'),classes[1],'58','indicative rate, unsigned']]),
           note(f'{correction}: confirmed receipt advances {d.id("NOV")} to minute 59. The new correspondent receives BOTH legs for the affected contract; no other class is novated.','Foreign payments officer / close 60')),
      page('memo','Separate dealing and payment receipts',d.id('CTRL'),
           text('Deal receipt',f'Post fx_deal on each lot. BOOK to its current correspondent for released GBP, with amount equal to the sum of computed USD proceeds in cents; VOID to CONTROL for held GBP with zero. Cite the lot register {trades}, its FX class ID and rate sheet {quotes}; add the active correction for the novated class. Each deal follows the primary settle receipt for its order.'),
           text('Payment receipt',f'For every BOOK, post domestic / SEND on the same lot to the original primary collector alias for the same proceeds, citing the FX class and original registered remittance folio. Only its BOOK receipt is the direct predecessor. Do not send a payment for a VOID.'),
           text('Batch',f'Post fx_close / CLOSE on {batch} to {clearing} with total domestic USD cents, citing {trades} and {endorsement}. Direct prerequisites are every SEND and every VOID, not the intervening BOOK receipts.'))]
    current_bands=['REVIEW','CLEAR','CLEAR'] if d.label=='dev-1' else ['CLEAR','REVIEW','STAY']
    prior_bands=['CLEAR','STAY','REVIEW'] if d.label=='dev-1' else ['REVIEW','CLEAR','CLEAR']
    bands=d.control(lines,signed,current_bands,prior_bands,
       'For this FX run only, REVIEW permits conversion of at most 70% of released pence, rounded down to whole pence. STAY converts none and requires VOID to CONTROL even with a primary release; no domestic transfer on VOID. A primary hold always remains VOID. Unconverted GBP remains on the originating warrant. Apply the controller cap before splitting forward and spot legs.')
    rows=[];ends=[];total=0;hedges=0
    for i,a in enumerate(d.earlier):
        pence=a['amount_minor']*70//100 if bands[i]=='REVIEW' else 0 if bands[i]=='STAY' else a['amount_minor']
        hedged=min(reserves[i],pence); spot=pence-hedged;desk=(d.id('NEW') if i==0 and signed else desks[i])
        forward=137 if i==0 and signed else forwards[i]
        usd=rounded(hedged*forward,100)+rounded(spot*spots[i],100);total+=usd;hedges+=hedged
        live=a['decision']=='RELEASE' and bands[i]!='STAY'; decision='BOOK' if live else 'VOID'; dest=desk if live else 'CONTROL'
        rows.append([lines[i],decision,amount(hedged),amount(spot),amount(usd),dest])
        ev=[trades,classes[i],quotes]+([correction] if i==0 and signed else [])
        p=d.post(lines[i],'fx_deal',decision,dest,usd,ev,[i])
        rem=next(e for e in a['evidence'] if e.startswith('RM-'))
        ends.append(d.post(lines[i],'domestic','SEND',a['target'],usd,[classes[i],rem],[p]) if live else p)
    d.post(batch,'fx_close','CLOSE',clearing,total,[trades,endorsement],ends)
    return d.finish(pages,'Foreign dealing strip',['Lot','Deal','Forward GBP','Spot GBP','Proceeds USD','Desk'],rows,
       section('Clearing proof',f'{batch} clears USD {amount(total)}. GBP {amount(hedges)} was covered by forward contracts. {correction} governs when the alternate rate and correspondent on {classes[0]} take effect.',
               ('USD proceeds',batch,amount(total)),('Covered GBP and novation',amount(hedges),correction,classes[0])),
       'For every lot state the two GBP principals, USD proceeds and current booking desk. Explain which contracted rate changed, the total hedge-covered GBP and total USD remitted.')


def dependents(d,signed):
    inventory,authority,exception,signed_ref,closure,store=[d.id(x) for x in ('JOBS','LICENSE','SPLIT','WAIVER','PURGE','RECORDS')]
    base=d.earlier; rows=d.key['table']['rows']
    indexes=[0,1,1,5,3]
    jobs=[d.id('JOB',i) for i in range(5)]
    licensees=[d.id('OWNER',i) for i in range(3)]
    links=[d.id('LINK',i) for i in range(5)]
    scopes=['SNAPSHOT','LIVE','LIVE','LIVE','LIVE']
    pages=[
      page('register','Jobs consuming standing-instruction records',inventory,
           text('Scope of cleanup','Quarantine preserves history but normally disables live consumers. Settlement systems can carry snapshots, active exports and separately licensed replacement sources. A local replacement does not remove quarantine on a previous-shift source.'),
           grid(['Consumer','Upstream record','Use class','Licence link'],[[jobs[i],base[j]['record'],scopes[i],links[i]] for i,j in enumerate(indexes)]),
           text('Registry',f'Final downstream inventory {closure} belongs to records custodian {store}.')),
      page('approval','Consumer permissions and permitted substitutes',authority,
           text('Routing','A SNAPSHOT is sealed as historical evidence. A LIVE job of a preserved source continues. A LIVE job of a quarantined source is disabled unless an effective waiver names that exact job, a live substitute from the same order, and the authorized owner. Alias similarity alone confers no right.'),
           grid(['Link','Owner','Proposed substitute','Valid through'],[[links[i],licensees[i%3],base[0]['record'] if i in (1,2) else base[4]['record'] if i==3 else 'none','80'] for i in range(5)]),
           text('Destinations',f'SEAL and DISABLE to {store}; KEEP and RELINK to the registered owner of the job, not to any payee alias.')),
      page('correspondence','Counterparty waiver and scope correction',exception,
           text('Signed and unsigned requests',f'Typed waiver {d.id("WRIT")} authorizes only {jobs[2]} under {links[2]} from minute 63. The other job on the same quarantined source has a similar request but no approval; the signed certificate cannot be copied across consumers. Review cutoff is minute 60.'),
           grid(['Writ','Consumer','Authority','Effective'],[[d.id('WRIT'),jobs[2],'records supervisor','63'],[d.id('PROPOSE'),jobs[1],'request only','59'],[d.id('REST'),jobs[3],'withdrawn','58']]),
           note(f'{signed_ref}: bring {d.id("WRIT")} forward to 58 for {jobs[2]} only. The substitute must still be a preserved record of the same order.','Records supervisor / validated counterfoil 59')),
      page('memo','Dependent cache actions and audit closure',d.id('MEM'),
           text('Postings',f'Post consumer on each job with SEAL, KEEP, RELINK or DISABLE, the destination per the licence, null amount. Cite its link ID, original record’s originating reference, and {authority}. For RELINK add the replacement record’s origin and the signed waiver correction.'),
           text('Links','Each consumer names the primary history receipt for its upstream record as direct prerequisite. A RELINK also requires the primary history receipt for the replacement record. Under DISABLE use NONE as output source; SEAL/KEEP keep the original, RELINK cites its replacement.'),
           text('Closure',f'After all five consumer receipts post consumers_close / SEAL on {closure} to {store}, null, citing {inventory} and {exception}. Record a bank alias only for an enabled KEEP or RELINK. Use a dash for other uses.'))]
    bands=d.control(jobs,signed,['REVIEW','CLEAR','REVIEW','STAY','STAY'],['CLEAR','REVIEW','CLEAR','CLEAR','CLEAR'],
       'A live otherwise enabled KEEP or RELINK under REVIEW must be directed to the records custodian as a monitored job; retain its enabled alias and decision. STAY disables a live job even with a supported source and requires NONE, no alias and no substitution. A sealed snapshot or job already disabled remains unchanged. Cite a waiver and its substitute origin only on an actual RELINK.')
    out=[]; parents=[]
    for i,j in enumerate(indexes):
        a=base[j];replace=(i==2 and signed and a['decision']=='QUARANTINE' and base[0]['decision']=='PRESERVE')
        dec='SEAL' if scopes[i]=='SNAPSHOT' else 'KEEP' if a['decision']=='PRESERVE' else 'RELINK' if replace else 'DISABLE'
        if scopes[i]=='LIVE' and bands[i]=='STAY':
            dec='DISABLE';replace=False
        target=licensees[i%3] if dec in ('KEEP','RELINK') and bands[i]=='CLEAR' else store
        linked=base[0]['record'] if replace else 'NONE' if dec=='DISABLE' else a['record']
        alias=rows[0 if replace else j][2] if dec in ('KEEP','RELINK') else '—'
        evidence=[links[i],rows[j][-1],authority]+([rows[0][-1],signed_ref] if replace else [])
        parents.append(d.post(jobs[i],'consumer',dec,target,None,evidence,[j,0] if replace else [j]))
        out.append([jobs[i],a['record'],dec,linked,alias,target])
    d.post(closure,'consumers_close','SEAL',store,None,[inventory,exception],parents)
    return d.finish(pages,'Downstream consumer ledger',['Consumer','Upstream','Action','Output source','Active alias','Destination'],out,
      section('Propagation proof',f'{closure} seals the dependent register. {signed_ref} is specific to {jobs[2]}; the distinct {jobs[1]} remains barred, even though both subscribe to {base[1]["record"]}. Custody remains at {store}.',
              ('Scoped reuse',signed_ref,jobs[2],jobs[1]),('Original and custody',base[1]['record'],closure,store)),
      'Follow each licence through the history register. Give the output source and enabled alias individually, and explain why two live jobs with the same upstream record can have different outcomes.')
