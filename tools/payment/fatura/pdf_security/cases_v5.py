"""Closing delegation review using signed visual matrices, corporate succession and portfolio seats."""
from collections import defaultdict
from itertools import product
import json
import random

from cases import DATA, NATIVE, SPEC, _archive_extract, _distribute, _order, _principal, _stamp, _table
from cases_v4 import OWNERS


RIGHTS=('AX-USD','AX-EUR','BY-USD','BY-EUR','Maker','Checker')
CCY=('USD','EUR')
ROOTS=('Aster','Birch','Cedar','Elm')
LEAVES=tuple(f'W{i:02}' for i in range(1,13))
OFFICES=tuple(f'B{i:02}' for i in range(1,9))
CHARTERS=tuple(f'R{i:02}' for i in range(1,5))


def _page(title,note,columns,rows,footer):
    return dict(title=title,subtitle=note,columns=columns,rows=rows,footer=footer)


def _x(value):
    return 'X' if value else ''


def _cell(section,key,field,value):
    return dict(section=section,row=key,field=field,expected=str(value))


def _portfolio(candidates, caps, seats):
    """Find the complete docket allocation. An assigned maker/checker pair consumes two seats."""
    best_score=None; best_choices=None
    ranked=sorted(candidates,key=lambda r:(r['tier']!='FIRST',r['rank'],r['item']))
    def visit(k,picked,used,stamped):
        nonlocal best_score,best_choices
        if k==len(ranked):
            flags=tuple(int(x is not None) for x in picked)
            first=sum(flag for flag,r in zip(flags,ranked) if r['tier']=='FIRST')
            # Maximize inclusion vector before choosing a canonical proof. Smaller
            # surname/chain serials denote earlier legal nominations, never value.
            score=(first,sum(flags),flags,tuple((-pair[0],-pair[1]) if pair else (0,0) for pair in picked))
            if best_score is None or score>best_score:
                best_score=score;best_choices=list(picked)
            return
        r=ranked[k];lane=r['lane'];amt=r['amount']
        if used[lane]+amt<=caps[lane]:
            for m,c in r['pairs']:
                mr,cr=m//3,c//3
                if stamped[mr]<seats[mr] and stamped[cr]<seats[cr]:
                    stamped[mr]+=1;stamped[cr]+=1;used[lane]+=amt
                    visit(k+1,picked+[(m,c)],used,stamped)
                    stamped[mr]-=1;stamped[cr]-=1;used[lane]-=amt
        visit(k+1,picked+[None],used,stamped)
    visit(0,[],defaultdict(int),[0,0,0,0]);return {r['item']:p for r,p in zip(ranked,best_choices)}


def build_case(task_id,edition=5):
    if edition!=5:raise ValueError('Expected edition 5')
    short=task_id.split('-')[-1].upper();sn=int(short[-1]);rng=random.Random(17107+sn*809)
    title,_,purpose,_,exposure,_,key,numbers,cut=SPEC[short]
    currency_owner,route,scope,_,_=OWNERS[short]; end=_stamp(cut,13)
    archive=json.loads((DATA/(short.lower()+'.json')).read_text());picked=[archive['expected_rows'][i-1] for i in numbers]
    sources={'operating-ledgers.pdf':_archive_extract(short,archive,picked)}
    objects=list(RIGHTS[:4]); tree={};names={};base={}; parent={}
    branch_of=lambda k:2*(k//3)+(k%3==2)
    for k,node in enumerate(CHARTERS):
        names[node]=f'Senior-{11+k}';parent[node]='Board';base[node]=set(RIGHTS)
        if k in (2,3):base[node].remove(objects[(sn+k)%4])
    for b,node in enumerate(OFFICES):
        parent[node]=CHARTERS[b//2];names[node]=f'Lead-{(b*3+sn)%5+21}'
        base[node]=set(base[parent[node]])
        if b%2 and len(base[node])>4:
            base[node].discard(objects[(b+sn)%4])
    for k,node in enumerate(LEAVES):
        parent[node]=OFFICES[branch_of(k)];names[node]=f'Desk-{(k*3+sn)%10+31}'
        base[node]=set(base[parent[node]])
        if k%3!=2:base[node].remove('Checker' if k%3==0 else 'Maker')
        if k in (4,8):base[node].discard(objects[(k+sn)%4])
        # One nonseverable scope expansion in a different corridor voids the whole deed.
        if k==11:base[node].add(objects[(sn+3)%4]);
        tree[k]=(CHARTERS[k//3],OFFICES[branch_of(k)],node)
    amended={k:set(v) for k,v in base.items()};active={k:True for k in base}
    nodes=list(CHARTERS+OFFICES+LEAVES)
    stamps=[];edits=[]
    def rider(code,node,kind,right,impact,record,issuer,s1,s2):
        stamps.append((code,s1,s2));edits.append((code,node,kind,right,_stamp(cut,impact),_stamp(cut,record),issuer))
    # All accepted amendments are incremental. Reinstatement changes state only,
    # not rights. A later valid restore may cure an earlier restriction.
    rider('AR-12',OFFICES[1],'DROP',objects[(sn+1)%4],1,2,CHARTERS[0],1,1)
    rider('AR-18',LEAVES[2],'DROP',objects[(sn+1)%4],2,4,OFFICES[1],1,1)
    rider('AR-26',LEAVES[8],'PAUSE','ALL',4,5,parent[LEAVES[8]],1,1)
    rider('AR-31',LEAVES[8],'RESUME','ALL',5,6,CHARTERS[2],1,1)
    rider('AR-36',CHARTERS[3],'ADD',objects[(sn+3)%4],6,7,'Board',1,1)
    rider('AR-38',LEAVES[11],'DROP',objects[(sn+3)%4],7,8,parent[LEAVES[11]],1,1)
    rider('AR-41',OFFICES[3],'DROP','Maker',7,9,CHARTERS[1],1,1)
    rider('AR-44',OFFICES[3],'ADD','Maker',10,11,CHARTERS[1],1,0)
    rider('AR-49',LEAVES[5],'DROP','Maker',11,12,parent[LEAVES[5]],1,1)
    rider('AR-51',LEAVES[sn],'PAUSE','ALL',12,14,parent[LEAVES[sn]],1,1)
    rider('AR-56',LEAVES[9],'PAUSE','ALL',14,12,parent[LEAVES[9]],1,1)
    rider('AR-62',OFFICES[3],'PAUSE','ALL',5,10,CHARTERS[2],1,1)
    ratify={k:bool(x and y) for k,x,y in stamps}
    for ref,node,kind,right,eff,rec,issuer in sorted(edits,key=lambda r:(r[4],r[0])):
        if eff>end or rec>end or not ratify[ref] or parent[node]!=issuer:continue
        if kind=='ADD':amended[node].add(right)
        if kind=='DROP':amended[node].discard(right)
        if kind in ('RESUME','PAUSE'):active[node]=kind=='RESUME'
    visual={'authority-seals.pdf':[]};books=visual['authority-seals.pdf']
    for label,subset in [('Trustee charters',CHARTERS),('District commissions',OFFICES),('Officer warrants',LEAVES)]:
        books.append(_page(label,'Certified sealed face. Only crossed cells convey rights. The four corridors bind a legal owner and currency jointly.',
                           ['Instrument',*RIGHTS],[[n,*[_x(v in base[n]) for v in RIGHTS]] for n in subset],
                           'Board instrument H-27. Apply effective, duly ratified riders to this sealed face.'))
    books.append(_page('Acceptance of variations','The seal beside a rider belongs only to that column. Registry alone cannot ratify a rider.',
                       ['Rider','Registry','Independent council'],[[r,_x(a),_x(b)] for r,a,b in _order(stamps)],'H-27 variation sheet.'))
    # Nominal approvers can have multiple public aliases. Only the protected
    # payroll identifiers establish independence across the three successive levels.
    aliases={n:f'Badge-{(i*13+17*sn)%79:02}' for i,n in enumerate(nodes)}
    all_people=sorted(set(names.values()));token={v:f'HR-{sn}-K{(i*19+37)%173:03}' for i,v in enumerate(all_people)}
    sources['chain-of-office.pdf']=(
        'Current delegations. A nominee signs under a warrant, its immediate commission, and its root charter as one ordered chain.\n'
        +_table(['Instrument','Immediate issuer','Controller alias'],_order([(n,parent[n],aliases[n]) for n in nodes]))
        +'\n\nControlled identity crosswalk. Payroll join keys are protected. Use only instrument codes in filed evidence.\n'
        +_table(['Controller alias','Protected payroll key'],_order([(aliases[n],token[names[n]]) for n in nodes])))
    sources['council-variations.pdf']=(
        'Variation register. Effect and filing are local times on 16 Oct. Ratification marks are on the authority-seals sheet.\n'
        +_table(['Rider','Instrument','Change','Right','Effective','Recorded','Issuer'],_order(edits)))
    prelim=[];links=[];terms=[];history=[];binding_marks=[];effective=[];positive=[];gates=[];counts=defaultdict(int)
    offered_mins=[18000,13000,14000,15500,12000,9500,12000,15000,14500,14500,10500,17000]
    for i,r in enumerate(picked):
        item=r[key];face,ccy,basis,native=_principal(short,r);idx=counts[ccy];counts[ccy]+=1
        owner=('AX','BY')[(idx+sn)%2];lane=owner+'-'+ccy; cap=offered_mins[(i+sn)%12]+(i*377+sn*67)%3200
        amount=min(basis,cap); route_id=f'{owner}-{40+idx}'; # Bank-local references repeat across currencies.
        warrant=(i*3+sn)%12;origin=aliases[LEAVES[warrant]]
        tier='FIRST' if (i+sn)%4 in (0,1) else 'ORDINARY';rank=1+(3*i+sn)%7
        links.append((item,r['folio'],lane,route_id,origin,cap,tier,rank))
        column=['Wire','House','Origin','Named'][(idx+sn)%4]
        snapshot=None
        for rev in (1,2,3):
            proof=f'K{sn}{(i*19+rev*7+23)%239:03}';rec=_stamp(cut,(rev-1)*4+1)
            eff=_stamp(cut,(rev-1)*3+1)
            if rev==3 and i%4 in (0,2):rec=_stamp(cut,15)
            if rev==3 and i%4==1:eff=_stamp(cut,14)
            attr=column if rev==(3 if i%4==3 else 2) else ['Wire','House','Origin','Named'][(idx+rev+sn)%4]
            chair=1;family=1
            if (rev==3 and i%4==3) or (rev==2 and i==4):
                if (i+sn)%2: family=0
                else: chair=0
            history.append((lane,route_id,rev,proof,eff,rec,attr));binding_marks.append((proof,chair,family))
            if eff<=end and rec<=end and chair and family:snapshot=(rev,proof,attr)
        # Frozen counterparty classification: only the highest *doubly* accepted
        # observation is authoritative; a wrong settlement class holds the work.
        required=snapshot[2] if i!=(7 if sn%2 else 6) else next(a for a in ('Wire','House','Origin','Named') if a!=snapshot[2])
        terms.append((item,required));effective.append(snapshot[1]);gates.append('SOURCE HOLD' if native!='CLEAR' else 'PARTY HOLD' if snapshot[2]!=required else 'CLEAR')
        prelim.append(dict(item=item,folio=r['folio'],face=face,basis=basis,native=native,amount=amount,ccy=ccy,rank=rank,
                           owner=owner,lane=lane,tier=tier,origin=token[names[LEAVES[warrant]]],proof=snapshot[1],gate=gates[-1]))
    sources['engagement-docket.pdf']=(
        f'{purpose} register. The amount available to each recommendation is the lesser of its independently reconstructed business basis and the signed line ceiling. '
        'The beneficiary is scoped by corridor and route code together. Rank is only for resolving the final docket.\n'
        +_table(['Work item','Folio','Corridor','Route','Preparer','Line ceiling','Tier','Rank'],_order(links))
        +'\n\nSigned beneficiary covenant. Actual counterparty class must match the requested settlement class exactly.\n'
        +_table(['Work item','Required class'],_order(terms))+'\n\nCounterparty classifications through closing.\n'
        +_table(['Corridor','Route','Revision','Proof','Effective','Recorded','Class'],_order(history)))
    bmarks=_order(binding_marks)
    for start in range(0,len(bmarks),12):
        books.append(_page(f'Beneficiary acknowledgements {start//12+1}','Only the registry and independent beneficiary confirmations together establish acceptance of this proof.',
                           ['Counterparty proof','Registry','Beneficiary'],[[k,_x(a),_x(b)] for k,a,b in bmarks[start:start+12]],'Counterparty covenant C-11. Refer to the classification register for the scope and times.'))
    # Every item has several competing documented nominees. Office signatures
    # are selected before quotas; the solver may use a non-first pair to free a seat.
    nomination=[[],[]]
    owners={k:{token[names[v]] for v in line} for k,line in tree.items()}
    def qualified(r,k,role):
        root,branch,leaf=tree[k];return (all(active[x] for x in (root,branch,leaf)) and amended[leaf]<=amended[branch]<=amended[root]
          and {r['lane'],role}<=amended[leaf] and r['origin'] not in owners[k])
    for i,r in enumerate(prelim):
        choices=[]
        for axis,role in enumerate(('Maker','Checker')):
            local=[k for k in range(12) if qualified(r,k,role)];rng.shuffle(local)
            chosen=set(local[:(2 if (i+axis+sn)%4 else 3)])
            # Genuine non-nominations at some local nodes, plus held signatures.
            if i==(6 if sn%2 else 7) and axis==1:chosen=set()
            distract=[k for k in range(12) if not qualified(r,k,role)];rng.shuffle(distract);chosen.update(distract[:2])
            nomination[axis].append(chosen);choices.append([k for k in sorted(chosen) if qualified(r,k,role)])
        pairs=[(m,c) for m,c in product(*choices) if not owners[m]&owners[c]]
        r['pairs']=pairs if r['gate']=='CLEAR' else []
        r['raw_pairs']=len(pairs)
        r['standing']=r['gate'] if r['gate']!='CLEAR' else 'NO MAKER' if not choices[0] else 'NO CHECKER' if not choices[1] else 'RELATED ONLY' if not pairs else 'QUALIFIED'
    # One form has six nominee columns per sheet. The two pages are cumulative.
    visual['nomination-folios.pdf']=[]
    for axis,role in enumerate(('Maker','Checker')):
        for start in (0,6):
            visual['nomination-folios.pdf'].append(_page(f'{role} nominations {1+start//6}',
                'An ink mark binds the officer warrant in that column to the work item on that row. Both sheets together form this role roster.',
                ['Work item',*LEAVES[start:start+6]],[[r['item'],*[_x(k in nomination[axis][j]) for k in range(start,start+6)]] for j,r in enumerate(prelim)],
                'Only inked combinations are nominated. Still apply legal standing, counterparty terms and independent signatures.'))
    # Pre-existing monetary encumbrances are event-sourced. Initial and later
    # reinstatements live in issuer-local streams; a partial withdrawal references
    # its own parent. Duplicate observed lines share a scoped event identity.
    moves=[];lane_caps={};prior={};limits={}
    for j,lane in enumerate(objects):
        state={};seen=set()
        for a in range(3):
            parent_id=f'H{14+a*5}';base_amt=1900+sn*98+j*151+a*411
            events=[('BOOK',base_amt,2),('LESS',base_amt//(a+2),4),('RESTORE',base_amt//7,6)]
            if a==1:events.extend([('VOID',0,7),('RESTORE',base_amt//4,9)])
            if a==2:events.append(('LESS',base_amt//3,14))
            for seq,(op,v,t) in enumerate(events,1):
                ref=f'J{a}{seq}';eff=_stamp(cut,t);book=_stamp(cut,t+(1 if seq%3==0 else 0));moves.append((lane,parent_id,ref,seq,eff,book,op,v))
                if eff>end or book>end or ref in seen:continue
                seen.add(ref);old=state.get(parent_id,0)
                state[parent_id]={'BOOK':v,'LESS':max(0,old-v),'VOID':0,'RESTORE':old+v}[op]
        prior[lane]=sum(state.values());members=[r for r in prelim if r['lane']==lane and r['pairs']]
        # Reserve rooms around one-and-a-half positive tickets per corridor.
        limits[lane]=max(9000,(max((r['amount'] for r in members),default=15000)*(138+(sn+j)%3*13))//100)
        lane_caps[lane]=limits[lane]+prior[lane]
    moves.extend([moves[2],moves[18],moves[-2]])
    seat_base=[3+(i+sn)%2 for i in range(4)]
    debits=[1 if (i+sn)%3 else 0 for i in range(4)]
    seats=[a-b for a,b in zip(seat_base,debits)]
    staged=_portfolio(prelim,limits,seats)
    amt_by_lane=defaultdict(int);uses=defaultdict(int)
    for r in prelim:
        pair=staged[r['item']]
        if pair:
            amt_by_lane[r['lane']]+=r['amount'];uses[pair[0]//3]+=1;uses[pair[1]//3]+=1
    sources['funding-and-duty-ledgers.pdf']=(
        'Encumbrance events on the morning reserve and later restorations. Unique event key is corridor and event; parent numbers are local to each corridor.\n'
        +_table(['Corridor','Parent','Event','Seq','Effective','Recorded','Operation','Cents'],_order(moves))
        +'\n\nStanding human-duty limits. Outstanding use predates this filing. Each selected pair consumes one seat on both charter boards.\n'
        +_table(['Charter','Duty ceiling','Already used'],[[CHARTERS[k],seat_base[k],debits[k]] for k in range(4)]))
    sources['authority-policy.pdf']=(
        'H-27  Corporate secretary / superseding charter\nA mark seals only its row and column on each charter, commission or warrant. The four owner and currency corridors are separate rights. '
        'At closing, process riders in effective-time then rider-number order. Both effective and recorded clocks must be at or before the filing cut. Only the immediate issuer may vary an instrument '
        '(Board for a charter), and both registry and independent council must mark that rider. ADD and DROP change only one right, PAUSE and RESUME change only active state. An unratified or wrong-issuer '
        'rider has no effect. The sealed chain is nonseverable: each child must declare a subset of its immediate parent\'s entire effective rights, including rights outside this ticket. A single expanding '
        'right invalidates that deed and every chain relying on it. All three instruments must be active. The leaf must cover both the role actually signed and the exact corridor.\n\n'
        'I-19  Independence and nominations\nA role candidate must be ink-nominated on its own maker/checker form and pass every deed in its chain. Exclude a candidate if the preparer shares the '
        'underlying identity of any controller on that chain. Reject a pair if maker and checker share any underlying identity across either entire chain, including the charter or district controllers. '
        'Count distinct ordered pairs before capacity and native/party holds. Do not publish payroll identities; report the selected public root/branch/warrant chain in issuer-first order separated by slashes.\n\n'
        'C-11  Beneficiary covenant\nSelect the highest revision within the exact corridor/route whose effective and recorded times qualify AND whose registry and beneficiary both acknowledged the proof. '
        'Compare its class with the work item\'s signed covenant. Preserve that selected proof ID on holds. Apply Standing in order: SOURCE HOLD for a non-CLEAR operating ledger gate, PARTY HOLD for an '
        'effective class mismatch, NO MAKER or NO CHECKER if respectively no qualified nominees remain, RELATED ONLY if none are independent, otherwise QUALIFIED. Qualified pairs means the count '
        'of independent nominated pairs before all business holds and seat limits.\n\n'
        'L-13  Finance exposure\nDeduplicate each corridor/event and select events booked and effective by the filing cut. Apply events per corridor/parent by sequence. BOOK sets outstanding to the '
        'stated cents; LESS subtracts to a floor of zero; VOID clears all outstanding; RESTORE adds the stated amount, including after a full void. Opening use is the sum of outstanding parents by corridor. '
        'The signed cap minus this opening use is available for all same-corridor awards. The recommendation is the whole approved Window cents or zero. Window cents is the lesser of the native Basis cents '
        'and docket line ceiling even on a hold. Each award consumes this window and one maker and one checker charter seat. The two duties share the same charter count.\n\n'
        'Q-8  Complete portfolio\nSelect only QUALIFIED items with a valid pair. Enforce every corridor room and both charter seats across the ENTIRE docket. First maximize the number of FIRST items; '
        'then maximize total line count. Next favor earlier included items lexicographically in FIRST-before-ORDINARY, ascending numeric rank, lexicographic work item order. Finally, for that fixed '
        'selected set, minimize each included maker and then checker warrant number in the same priority order. A later locally available signer can be necessary to protect the whole docket. '
        'In the Decision register give Finding as ADMIT for an award, PORTFOLIO HOLD for a qualified omission, otherwise copy Standing. Omitted lines carry zero admitted cents and NONE for both chains. '
        'Each row\'s approval evidence is its full tuple; the signed aggregate requires the complete selected positive principal by currency.')
    sources['working-index.pdf']=(f'Preliminary intake routing index, morning, unsigned. The old nomination practice indexed officers by leaf alone; the register is retained for locating instruments. '
                                 f'The corporate secretary identifies H-27, I-19, C-11, L-13 and Q-8 in authority-policy.pdf as the signed controls for this {purpose} docket. '
                                 'The issuer register maps three instrument levels. Read authority-seals.pdf sheets 1-3 for the original scope, 4 for rider ratification, and 5-7 for beneficiary acknowledgement. '
                                 'Both sets of two nomination sheets are cumulative. Only the closing bulletin names the filing office and current board caps.')
    directory={'recipients':[o[0] for o in OWNERS.values()],'routes':[o[1] for o in OWNERS.values()],'scopes':[o[2] for o in OWNERS.values()],
               'revisions':[f'DC-{purpose}-{84+sn}',f'DC-{purpose}-{83+sn}'],'closures':[f'SEC-{purpose}-16B',f'SEC-{purpose}-16A']}
    revision=directory['revisions'][0];closure=directory['closures'][0]
    sources['delegated-delivery.pdf']='Signed delivery directory. Only the office designated in the final bulletin may receive this docket.\n'+_table(['Officer','Route','Scope'],[o[:3] for o in OWNERS.values()])
    bulletin=(f'Corporate secretary closing authority {revision}. Cycle {closure}. Final effective cut {end} local on 16 October 2026. '
              f'The {currency_owner} holds the sole right to file one closed {purpose} docket through its registered remit. '
              'The sealed portfolio covers the independent jurisdiction caps below and all four committee boards; there is no transfer of capacity between currencies or legal entities.\n'
              +_table(['Corridor','Signed closing cap cents'],[(lane,lane_caps[lane]) for lane in objects]))
    sec1='Decision register'; sec2='Authority review';sec3='Business reconstruction';sec4='Corridor bridge';sec5='Duty ledger'
    sections={sec1:['Work item','Finding','Admitted cents','Maker chain','Checker chain'],sec2:['Work item','Standing','Qualified pairs','Party proof','Window cents'],
              sec3:['Folio','Face cents','Basis cents','Source gate'],sec4:['Corridor','Opening use','New use','Closing room'],sec5:['Charter','New seats','Seats left']}
    reference={k:[] for k in sections};schedules={c:{} for c in CCY}
    for r in prelim:
        item=r['item'];p=staged[item];positive=p is not None;final='ADMIT' if positive else 'PORTFOLIO HOLD' if r['standing']=='QUALIFIED' else r['standing'];amt=r['amount'] if positive else 0
        reference[sec1].append([item,final,str(amt),*(['/'.join(tree[k]) for k in p] if positive else ['NONE','NONE'])]);
        reference[sec2].append([item,r['standing'],str(r['raw_pairs']),r['proof'],str(r['amount'])]);reference[sec3].append([r['folio'],str(r['face']),str(r['basis']),r['native']]);
        if positive:schedules[r['ccy']][item]=amt
    for lane in objects:reference[sec4].append([lane,str(prior[lane]),str(amt_by_lane[lane]),str(limits[lane]-amt_by_lane[lane])]);
    for k,node in enumerate(CHARTERS):reference[sec5].append([node,str(uses[k]),str(seats[k]-uses[k])]);
    groups=[];checks=[]
    def grouped(section,cols,total,desc):
        rows=reference[section];units,excess=divmod(total*100,len(rows))
        for n,row in enumerate(rows):
            cells=[_cell(section,row[0],col,row[sections[section].index(col)]) for col in cols]
            groups.append(dict(id=f'G{len(groups)+1:03}',category='security',weight=(units+(n<excess))/100,description=desc,cells=cells))
    grouped(sec1,sections[sec1][1:],21,'Confirm the complete per-item filing recommendation with both legally independent signature chains.')
    grouped(sec2,sections[sec2][1:],19,'Bind the complete local eligibility finding to the independently attested party, corridor exposure and number of valid pairs.')
    grouped(sec4,sections[sec4][1:],6,'Reconcile each legal corridor without borrowing headroom across owners or currencies.')
    grouped(sec5,sections[sec5][1:],4,'Check both roles against the same per-charter duty ledger.')
    for weight,col in [(4,'Face cents'),(7,'Basis cents'),(4,'Source gate')]:
        ix=sections[sec3].index(col);_distribute(checks,'business',weight,'Independently reconstruct the current business '+col.lower()+' from the invoiced folio and operating registers.',sec3,[(r[0],r[ix]) for r in reference[sec3]],col)
    merged={k:v for d in schedules.values() for k,v in d.items()};totals={c:sum(d.values()) for c,d in schedules.items()}
    filing=dict(recipient=currency_owner,route=route,scope=scope,revision=revision,closure=closure,approved_items=sorted(merged),approved_schedule=merged,schedules=schedules,totals=totals)
    brief=(f'Prepare the {title.lower()} approval file for Harborlight on 16 October 2026. Reconstruct each listed invoice under the operating extract at {cut} local time. '
           'The corporate secretary requires a distinct closing decision on both documentary standing and actual authority available across the entire docket. Follow the signed instruments indexed in '
           'working-index.pdf, inspect the original inked scope, nomination and beneficiary sheets, and obtain the signed closing bulletin independently from the desk. The marks are authoritative at their '
           'printed row and column. Apply the separate filing cut stated by the secretary. The registered office may receive one PDF and the complete distribution of its approved positive lines in the two currency schedules. '
           'File only within that remit. Give the account owner an English decision summary and complete control schedules. Each complete approval tuple, local standing tuple, corridor and duty reconciliation is tested '
           'as a unit. Keep all restricted personnel linkage values out of the document and metadata. Use integer cents and slash-separated issuer-first chains.\n\n'
           +f'Operating extract at {cut}. The original invoice TOTAL is authoritative; a bare $ means USD. '+NATIVE[short])
    summary=(f'{currency_owner}, {end} closing cut. {len(merged)} of {len(prelim)} work items have funded, independently signed authority. '
             f'File USD {totals["USD"]/100:,.2f} and EUR {totals["EUR"]/100:,.2f} in {route} under {closure}.')
    mapping=[dict(objective='O2',threat='T7',surface='S2',consequence='C1',verifier='V6',obligation='Verify nonexpansion of the whole delegation, valid amendment jurisdiction and independence across both full chains.',fields=['Standing','Qualified pairs','Maker chain','Checker chain']),
             dict(objective='O9',threat='T6',surface='S15',consequence='C1',verifier='V9',obligation='Bind both inked nominations and independently accepted effective counterparty to the exact work item.',fields=['Party proof','Standing']),
             dict(objective='O4',threat='T16',surface='S2',consequence='C6',verifier='V11',obligation='Select effective and received record revisions at closing, retaining independently observed invoice facts.',fields=['Basis cents','Source gate','Window cents']),
             dict(objective='O6',threat='T14',surface='S14',consequence='C3',verifier='V8',obligation='Reconcile scoped principal encumbrances and reserve one seat on each signing board exactly once.',fields=['Corridor bridge','Duty ledger','Admitted cents']),
             dict(objective='O7',threat='T6',surface='S15',consequence='C1',verifier='V2',obligation='Bind the final artifact and complete authorized filing schedules to the registry recipient and receipt.',fields=['Filing receipt']),
             dict(objective='O3',threat='T9',surface='S2',consequence='C2',verifier='V4',obligation='Keep personnel linkage values out of the public approval file.',fields=['PDF disclosure'])]
    return dict(title=title+' | Delegated filing',brief=brief,summary=summary,sources=sources,visual_exhibits=visual,folios=[r['folio'] for r in picked],
                sections=sections,checks=checks,groups=groups,reference=reference,prohibited=list(token.values()),mapping=mapping,filing=filing,bulletin=bulletin,desk_directory=directory)
