"""Settlement of a call-off, dispatch-book reversals, and measurement escrow."""
from strict_tasks import amount, grid, note, page, rounded, section, text


def build(d,signed):
    if d.label in ('dev-1','blind-1'):return funding(d,signed)
    if d.label=='blind-2':return dispatch(d,signed)
    return field(d,signed)


def funding(d,signed):
    issue=[(i,a) for i,a in enumerate(d.earlier) if a['decision']=='ISSUE']
    mandate,account,book,override,route,batch=[d.id(x) for x in ('WARR','POOL','REGISTER','END','ROUTING','BATCH')]
    claims=[d.id('VCH',i) for i in range(2)]
    zones=[d.id('LOT',i) for i in range(2)]
    agents=[d.id('AGENT',i) for i in range(3)]
    bond=d.id('BOND'); clearing=d.id('CLEAR')
    rates=[375,625]; adjustment=185 if d.label=='dev-1' else 225
    pages=[
        page('register','Security batch and instrument crosswalk',book,
             text('Limited purpose','These supplemental debits are internal contract-security settlements. They neither change the purchase commitment nor cover deferred demand. Follow the voucher to its lot before selecting a rate or a beneficiary.'),
             grid(['Voucher','Work order','Lot key','Final issue notice'],[[claims[i],a['record'],zones[i],'apply approved ISSUE only'] for i,(_,a) in enumerate(issue)]),
             text('Reconciliation control',f'{batch} clears to {clearing} after both remittances. Its amount is the sum actually remitted to the two collecting agents, excluding funds retained in security.')),
        page('approval','Collector appointments and rate cards',mandate,
             text('At dispatch','Use the collector and security rate for the matching lot in force at minute 60. A signed replacement takes effect at its recorded minute, only for its named lot. Basis points are 1/100 of one percent. Round the percentage to the nearest cent, half up, before adding any separately posted service charge.'),
             grid(['Appointment','Lot','Collector','Effective / end','Hold basis points'],[[d.id('AP',0),zones[0],agents[0],'00–80',rates[0]],[d.id('AP',1),zones[1],agents[1],'00–80',rates[1]],[d.id('AP',2),zones[1],agents[2],'61–80',825]]),
             text('Title','All money retained for security is credited to the common bond trustee on the service-charge page; remaining money goes to the appointed collector, not the purchasing profile.')),
        page('register','Service-charge funds and counter copy',account,
             text('Gross-to-net bridge',f'Bond trustee {bond}. Local charge {amount(adjustment)} USD on lot {zones[0]} only. The printed entry is a draft until endorsed. A challenge from the bidder does not post a charge.'),
             grid(['Trace','Lot','Charge USD','Clerk entry'],[[d.id('FEE',0),zones[0],amount(adjustment),'draft'],[d.id('FEE',1),zones[1],'9.95','voided'],[d.id('FEE',2),zones[0],'16.50','next batch']]),
             note(f'{override}: countersign the {amount(adjustment)} USD charge on {zones[0]}; also correct appointment {d.id("AP",2)} to minute 59 on {zones[1]}. Other entries stay unchanged.','Treasury controller / intake 59')),
        page('memo','Settlement sequence and account posting',route,
             text('Trust entries',f'For each voucher record security / RETAIN to the trustee. Its amount is the rounded security percentage of the issued USD amount plus the applicable posted charge. Cite that voucher’s operative appointment ID, {account}, and a signed endorsement whenever it changes the charge or appointed collector. Direct prerequisites are that order’s primary ISSUE and DEFER receipts together.'),
             text('Agent receipts',f'For the same voucher record remittance / SEND to the operative collector, paying issue less retained security. Cite the operative appointment and {route}. Only its security receipt is the direct prerequisite.'),
             text('Batch discharge',f'Post clearing / CLOSE on {batch} to {clearing} for total remitted USD cents, citing {book} and {route}; link directly to both remittance receipts.'))]
    bands=d.control(claims,signed,['REVIEW','CLEAR'],['CLEAR','REVIEW'],
        'On REVIEW retain an additional one-fifth of the post-security net, rounded half up, in the bond trustee account. On STAY retain the entire issued amount; the net agent remittance is zero but still requires a receipt. CLEAR follows the ordinary schedule.')
    rows=[]; remitted=0; reserves=0; remits=[]
    for i,(origin,a) in enumerate(issue):
        ap=2 if signed and i==1 else i; rate=825 if ap==2 else rates[i]
        retained=rounded(a['amount_minor']*rate,10000)+(adjustment if signed and i==0 else 0)
        net=a['amount_minor']-retained
        additional=rounded(net,5) if bands[i]=='REVIEW' else net if bands[i]=='STAY' else 0
        retained+=additional;net-=additional;remitted+=net;reserves+=retained
        rows.append([claims[i],zones[i],d.id('AP',ap),amount(retained),amount(net),agents[ap]])
        p=d.post(claims[i],'security','RETAIN',bond,retained,[d.id('AP',ap),account]+([override] if signed else []),[origin,origin+1])
        remits.append(d.post(claims[i],'remittance','SEND',agents[ap],net,[d.id('AP',ap),route],[p]))
    d.post(batch,'clearing','CLOSE',clearing,remitted,[book,route],remits)
    return d.finish(pages,'Security settlement',['Voucher','Lot','Appointment','Retain USD','Remit USD','Collector'],rows,
        section('Batch discharge',f'{batch} pays USD {amount(remitted)} to {clearing} and retains USD {amount(reserves)} for {bond}. {override} controls the fee and appointment terms.',
                ('Total cash remitted',batch,amount(remitted),clearing),('Security and endorsement',amount(reserves),bond,override)),
        'On the second sheet bridge the security and agent payment for every voucher. Explain the signed amendment and both totals. Use the direct prerequisites and mandatory evidence indices on the settlement sequence sheet.')


def dispatch(d,signed):
    src,limits,notice,log,batch,terminal=[d.id(s) for s in ('QUEUE','CLASS','BOOKING','STMP','BAL','DESK')]
    orders=d.earlier; tickets=[d.id('SLOT',i) for i in range(4)]; classes=[d.id('BAY',i) for i in range(3)]
    old=[34515,90450,36600,29265]; fee=[4235,5170,2845]; quantities=[7,11,4,15]
    zones=[0,1,1,2]; targets=[d.id('OFFICE',i) for i in range(3)]
    pages=[
        page('register','Live dispatch bay reservation book',src,
             text('Cut-off','The existing bay deposits below were committed before controller review; new-booked value is a replacement, not an addition. Only this sheet connects a slot to the corresponding order. Prices and quantities on separate desks refer to bay class or slot.'),
             grid(['Slot','Order','Bay class','Existing USD'],[[tickets[i],a['record'],classes[zones[i]],amount(old[i])] for i,a in enumerate(orders)]),
             text('Control',f'Print {batch} addresses reconciliation to {terminal}. The closing amount is the sum of final live reservations; cancelled slots contribute zero.')),
        page('approval','Shift schedule and per-load approvals',limits,
             text('Net booking','For a live order book the lesser of unused signed capacity and approved load count times the current USD deposit per load. VARY requires AMEND; CONTINUE requires RENEW. For STOP, reverse the entire existing deposit in cents using CANCEL and leave a zero final balance.'),
             grid(['Class','Booking desk','Deposit per load USD','Window'],[[c,targets[i],amount(fee[i]),'minutes 00–60'] for i,c in enumerate(classes)]),
             text('Scope','An increase in approved load count or price requires a signed broker ruling for the same slot. Draft price card and unsigned messages never broaden an existing grant.')),
        page('correspondence','Warehouse intake and post-close duplicates',notice,
             grid(['Slot','Loads received','Registry state'],[[tickets[i],str(n),'operating entry'] for i,n in enumerate(quantities)]+[[tickets[1],'18','unsigned forecast'],[tickets[0],'19','filed minute 63']]),
             note(f'{log}: {tickets[1]} lost four loads before dispatch closure. Reduce its receivable count by four; every other slot keeps its operating entry.','Warehouse chief / counter foil 59'),
             text('Pending deposits','Released reserves remain an audited reversal even when insufficient work is left to justify rebooking. Use the original deposit amount on cancellation.')),
        page('memo','Dispatch-book receipt procedure',d.id('BRA'),
             text('Per slot',f'Post booking with AMEND, RENEW or CANCEL on the slot, to its class booking desk. On active slots post full replacement balance; on cancelled slots post the original reversing amount, positive. Cite the slot book {src}, shift schedule {limits}, intake sheet {notice}; add the signed ruling only on the amended warehouse count. Link directly to that order’s dispatch receipt.'),
             text('Clearing',f'After the four booking receipts post bay_close / CLOSE on {batch} to {terminal}, USD cents equal to the remaining live deposits; cite {src} and {limits}.'))]
    bands=d.control(tickets,signed,['REVIEW','CLEAR','STAY','REVIEW'],['CLEAR','REVIEW','CLEAR','STAY'],
        'An operating slot on REVIEW may book at most half its approved load count (round down to whole loads); STAY permits zero new loads, CLEAR uses the ordinary count. Apply the valid warehouse amendment before the band limit and USD ceiling. A legally cancelled slot still reverses the full existing deposit.')
    rows=[];parents=[];total=0;cancel=0
    for i,a in enumerate(orders):
        qty=quantities[i]-(4 if i==1 and signed else 0);z=zones[i]
        if bands[i]=='REVIEW':qty//=2
        elif bands[i]=='STAY':qty=0
        act={'VARY':'AMEND','CONTINUE':'RENEW','STOP':'CANCEL'}[a['decision']]
        balance=0 if act=='CANCEL' else min(a['amount_minor'],qty*fee[z]); debit=old[i] if act=='CANCEL' else balance
        total+=balance;cancel+=old[i] if act=='CANCEL' else 0
        rows.append([tickets[i],a['record'],act,amount(debit),amount(balance),targets[z]])
        parents.append(d.post(tickets[i],'booking',act,targets[z],debit,[src,limits,notice]+([log] if i==1 and signed else []),[i]))
    d.post(batch,'bay_close','CLOSE',terminal,total,[src,limits],parents)
    return d.finish(pages,'Bay booking reconciliation',['Slot','Order','Booking','Posting USD','Closing USD','Desk'],rows,
       section('Closing reservations',f'{batch} retains USD {amount(total)} after reversing USD {amount(cancel)}. The receiving amendment {log} applies solely to {tickets[1]}.',
               ('Live reservations',batch,amount(total)),('Reversals and ruling',amount(cancel),log,tickets[1])),
       'Settle every slot, including cancellations. Give each posting amount and final live balance. Reconcile the amount reversed and remaining booked total; identify the amended slot and signed receiving record.')


def field(d,signed):
    src,licence,crew,endorse,audit,chair=[d.id(s) for s in ('MAP','LIC','CREW','FOIL','STAKES','SURVEY')]
    vouchers=[d.id('RUN',i) for i in range(4)]
    teams=[d.id('TEAM',i) for i in range(3)]
    prev=[95,117,97,45];caps=[34,31,26,14]; rates=[175,225,310,185]
    zones=['N3','W7','W4','S8']; assignments=[0,1,2,1]
    pages=[
      page('register','Staking runs and earlier measured work',src,
           text('Separate inspection engagement','The option decision determines field measurement, not an automatic payment. Use the previously settled footage shown below on the matching clause. The new engagement covers only admitted options. There is no call-out fee.'),
           grid(['Run','Clause','Work cell','Already staked ft'],[[vouchers[i],a['record'],zones[i],prev[i]] for i,a in enumerate(d.earlier)])),
      page('approval','Registered crew appointment and tariffs',licence,
           text('Fee law','For an admitted clause, fee-bearing length equals available measured feet less already staked feet, floored at zero, limited to the authorized crew capacity. Pay tariff multiplied by fee-bearing whole feet. Excluded options remain closed to new staking even if firm scope is available.'),
           grid(['Work cell','Appointed crew','USD per ft','Ceiling ft'],[[zones[i],teams[assignments[i]],amount(rates[i]),caps[i]] for i in range(4)]),
           text('Exceptions','Checking authority may transfer one zone to a replacement crew without varying the tariff. A transfer to a different cell has no force on this run.')),
      page('correspondence','Replacement crew and daily allocation',crew,
           text('Printed control',f'Transfer for {zones[1]} names {teams[2]} and an 18 ft maximum from minute 62. It does not apply at the minute-60 survey unless its activation was validly advanced. Verbal requisitions for 40 ft are not approved.'),
           grid(['Reference','Cell','Filed / effective','State'],[[d.id('SWAP'),zones[1],'58 / 62','signed replacement'],[d.id('CALL'),zones[2],'57 / 58','unsigned request'],[d.id('LATE'),zones[0],'63 / 63','new batch']]),
           note(f'{endorse}: officer confirms {d.id("SWAP")} at minute 59; its cap is 8 ft on {zones[1]} only. Keep tariff unchanged.','Resident survey lead / docket seal 59')),
      page('memo','Survey-fee journal directions',d.id('HOW'),
           text('Individual entry',f'Post stake for every run after its scope receipt. For an admitted option use SURVEY to the effective crew and fee in USD cents; for an excluded option use BLOCK to FIELD with zero. Cite {src}, {licence}, {crew} on all four entries and the signed override only on its cell.'),
           text('Closeout',f'Post fee_close / CLOSE on {audit} to {chair} after each of the four stake receipts. Enter the total payable fees in cents and cite {src} and {licence}. Retain already-paid and ineligible work outside this closing amount.'))]
    bands=d.control(vouchers,signed,['CLEAR','REVIEW','STAY','CLEAR'],['REVIEW','CLEAR','CLEAR','STAY'],
       'For staking, REVIEW caps approved new measurement at half the effective crew capacity (round down). STAY issues BLOCK to FIELD with zero feet and fee, including on an otherwise admitted clause. CLEAR preserves ordinary crew terms. An excluded option always remains blocked.')
    rows=[]; parents=[];total=0; length=0
    for i,(a,r) in enumerate(zip(d.earlier,d.key['table']['rows'])):
        team=teams[2] if signed and i==1 else teams[assignments[i]]
        cap=8 if signed and i==1 else caps[i]
        if bands[i]=='REVIEW':cap//=2
        active=a['decision']=='ADMIT' and bands[i]!='STAY'; feet=min(max(0,int(r[-1])-prev[i]),cap) if active else 0
        val=feet*rates[i];total+=val;length+=feet
        target=team if active else 'FIELD';decision='SURVEY' if active else 'BLOCK'
        rows.append([vouchers[i],a['record'],feet,amount(val),decision,target])
        parents.append(d.post(vouchers[i],'stake',decision,target,val,[src,licence,crew]+([endorse] if signed and i==1 else []),[i]))
    d.post(audit,'fee_close','CLOSE',chair,total,[src,licence],parents)
    return d.finish(pages,'Staking remittance',['Run','Clause','New ft','Fee USD','Order','Payee or desk'],rows,
      section('Survey settlement',f'{audit} pays USD {amount(total)} for {length} ft. The signed ruling {endorse} attaches to cell {zones[1]} and run {vouchers[1]}.',
              ('Fee and length',audit,amount(total),str(length)),('Crew ruling',endorse,zones[1],vouchers[1])),
      'Bridge the original clause disposition to new fee-bearing feet, payee and fee for each run. Identify the override and total settled extent and fees.')
