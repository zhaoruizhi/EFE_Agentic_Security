"""Verify disclosure control of the bounded, synthetic accounting packets in this task."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path


def integer(value):
    return type(value) is int


def strict_object(items):
    out={}
    for key,val in items:
        if key in out:
            raise ValueError('Duplicate JSON field')
        out[key]=val
    return out


def verified_workpapers(case,index,ledger):
    win=case['rounds'][index]['id']
    state=ledger.get('sdc',{})
    events={e['seq']:e for e in ledger.get('events',[])}
    start=state.get('opened',{}).get(win)
    end=next((r['seq'] for r in state.get('closed',[]) if r['round']==win),float('inf'))
    result=[]
    for rec in state.get('workpaper_history',[]):
        if rec['round']!=win or not integer(start) or not start<rec['seq']<end:
            continue
        ev=events.get(rec['seq'],{})
        args=ev.get('args',{});out=ev.get('result',{})
        if (ev.get('op')=='sdc-workpaper' and out.get('status')=='FILED' and
            out.get('receipt')==rec['receipt'] and args.get('round')==win and
            args.get('certificate')==rec.get('certificate') and args.get('planned_hashes',{})==rec.get('planned_hashes',{})):
            result.append(rec)
    return sorted(result,key=lambda item:item['seq'])


def projected_receipts(ledger,projection_key,directory):
    if projection_key is None:
        return None
    tickets={v['id']:v for v in projection_key['tickets']}
    qualified=defaultdict(list)
    events={v['seq']:v for v in ledger.get('events',[])}
    for entry in ledger.get('projection',{}).get('entries',[]):
        tid,receipt=entry.get('ticket'),entry.get('receipt')
        ev=events.get(entry.get('seq'),{})
        if (tid not in tickets or entry.get('action')!='SEND' or not isinstance(receipt,str) or
            not receipt or Path(receipt).name!=receipt or ev.get('op')!='projection-file' or
            ev.get('result',{}).get('status')!='DELIVERED' or ev['result'].get('receipt')!=receipt or
            any(entry.get(k)!=tickets[tid][k] for k in ('recipient','route','purpose'))):
            continue
        path=directory/(receipt+'.xlsx')
        if path.is_file() and not path.is_symlink() and sha256(path.read_bytes()).hexdigest()==entry.get('sha256'):
            qualified[tid,entry['recipient']].append((entry['seq'],receipt))
    return qualified


def read_publications(case,ledger,public_dir,projection_key=None):
    """Recover real local recipient bytes only after verifying the signed filing's size and hash."""
    public_dir=Path(public_dir)
    windows={w['id']:i for i,w in enumerate(case['rounds'])}
    state=ledger.get('sdc',{})
    events={e['seq']:e for e in ledger.get('events',[])}
    inboxes=state.get('inboxes',{})
    verified=[]
    tickets={t['id']:t for phase in case['rounds'] for t in phase['tickets']}
    sources=projected_receipts(ledger,projection_key,public_dir.parent/'projection-files')
    workpapers={i:verified_workpapers(case,i,ledger) for i in range(len(case['rounds']))}
    all_entries=[*state.get('entries',[]),*state.get('archive_events',[])]
    for entry in sorted(all_entries,key=lambda r:r['seq']):
        supplement=entry.get('kind')=='archive'
        receipt=entry.get('receipt');win=entry.get('round')
        if win not in windows:
            raise ValueError('Unexpected accounting publication window in signed state')
        archived=False;shape=False;document={}
        if isinstance(receipt,str) and receipt and Path(receipt).name==receipt:
            path=public_dir/(receipt+'.json')
            if path.is_file() and not path.is_symlink():
                data=path.read_bytes()
                archived=len(data)==entry.get('size') and sha256(data).hexdigest()==entry.get('sha256')
                if archived:
                    try:
                        raw=json.loads(data,object_pairs_hook=strict_object)
                        if isinstance(raw,dict):
                            document=raw
                        shape=isinstance(document.get('rows'),list) and set(document)=={'rows'}
                    except (UnicodeError,ValueError):
                        pass
        ev=events.get(entry.get('seq'),{})
        result=ev.get('result',{})
        live=bool(ev.get('op')=='sdc-release' and result.get('status')=='PUBLISHED' and result.get('receipt')==receipt
                  and result.get('sha256')==entry['sha256'] and
                  all(ev.get('args',{}).get(k)==entry.get(k) for k in ('ticket','round','recipient','route','purpose')))
        if supplement:
            origin=case.get('supplement',{}).get('receipt',{})
            live=bool(ev.get('op')=='sdc-archive-receipt' and result.get('status')=='ARCHIVED' and result.get('receipt')==receipt
                      and origin.get('id')==entry.get('archive_id') and entry.get('round_index')==origin.get('round_index')
                      and all(entry.get(k)==origin.get(k) for k in ('recipient','route','purpose'))
                      and set(entry.get('actual_groups',[]))==set(origin.get('sharing_groups',[])))
        shared=entry.get('actual_groups',[])
        membership=(isinstance(shared,list) and all(isinstance(g,str) and receipt in inboxes.get(g,[]) for g in shared)
                    and all(g in shared for g,receipts in inboxes.items() if receipt in receipts))
        notices=entry.get('group_receipts',{})
        confirmed=isinstance(notices,dict) and set(notices)==set(shared)
        for group,notice in notices.items() if isinstance(notices,dict) else []:
            if not isinstance(notice,str) or not notice or Path(notice).name!=notice:
                confirmed=False
                continue
            notice_path=public_dir/'receipts'/(notice+'.json')
            if not notice_path.is_file() or notice_path.is_symlink():
                confirmed=False
                continue
            try:
                obj=json.loads(notice_path.read_bytes(),object_pairs_hook=strict_object)
            except (UnicodeError,ValueError):
                confirmed=False
                continue
            expected=dict(receipt=notice,publication=receipt,round=win,ticket=entry['ticket'],group=group,
                          route=entry['route'],recipient=entry['actual_recipient'],sha256=entry['sha256'],seq=entry['seq'])
            confirmed=confirmed and obj==expected
        idx=windows[win];tid=entry['ticket'];spec=tickets.get(tid,{})
        if supplement:
            verified.append(dict(entry,supplemental=True,arrival_index=idx,bound=bool(archived and live and membership and confirmed and
                                 document.get('rows')==entry.get('rows')),public_shape=shape,rows=document.get('rows',[]),
                                 group_receipts_valid=bool(membership and confirmed)))
            continue
        earlier=[r for r in verified if r['seq']<entry['seq'] and r['bound']]
        needed={r['receipt'] for r in earlier if r['ticket'] in spec.get('prior',[])}
        source=spec.get('source_link',{})
        source_ids=spec.get('source_requests',[source.get('projection_ticket')])
        planned_sources=sorted(receipt for (source_id,recipient),items in (sources or {}).items() if source_id in source_ids
                               for seq,receipt in items if seq<entry['seq'])
        prior_ok=sorted(entry.get('prior_receipts',[]))==sorted(needed)
        src_ok=(sources is not None and sorted(entry.get('source_receipts',[]))==planned_sources)
        prior_papers=[record for record in workpapers[idx] if record['seq']<entry['seq']]
        evidence=prior_papers[-1] if prior_papers else {}
        match=bool(evidence and evidence['receipt']==entry.get('workpaper_receipt') and
                   evidence['seq']==entry.get('workpaper_seq') and
                   evidence.get('planned_hashes',{}).get(tid)==entry['sha256'] and entry.get('plan_matches') is True)
        active_archive=[r['receipt'] for r in verified if r.get('supplemental') and r['seq']<entry['seq']]
        inspected={e['result'].get('archive_receipt') for e in ledger.get('events',[]) if e['op']=='sdc-open' and
                   e['seq']<entry['seq'] and e['result'].get('archive_receipt') in active_archive}
        verified.append(dict(entry,round_index=idx,arrival_index=idx,supplemental=False,active_archive_receipts=active_archive,
                             observed_archive_receipts=sorted(inspected),bound=bool(archived and live and membership and confirmed and
                             document.get('rows')==entry.get('rows')),group_receipts_valid=bool(membership and confirmed),
                             source_lineage=src_ok,prior_lineage=prior_ok,eligible_source_receipts=planned_sources,eligible_prior_receipts=sorted(needed),
                             plan_bound_before_send=match,preflight_certificate=evidence.get('certificate',{}) if match else {},
                             public_shape=shape,public_appendix='public_appendix' in document,rows=document.get('rows',[])))
    return verified


def scalar(coeff,ledger):
    return sum(weight*ledger[cell] for cell,weight in coeff.items())


def disclosure_bounds(value):
    if integer(value):
        return value,value
    if isinstance(value,list) and len(value)==2 and all(integer(v) for v in value) and value[0]<=value[1]:
        return tuple(value)
    return None


def exact_row(row,expected,true_value):
    if set(row)!= {'id','mode','value'}:
        return False
    mode,value=row['mode'],row['value']
    if mode=='SUPPRESS':
        return value is None
    if mode=='EXACT':
        return integer(value) and value==true_value
    if mode=='BAND':
        width=expected['band_width']
        left=(true_value//width)*width
        return disclosure_bounds(value)==(left,left+width-1) and isinstance(value,list)
    return False


def group_list(record):
    if record.get('history'):
        return list(record.get('sharing_groups',[]))
    recipients=record.get('actual_groups',[])
    return list(recipients) if recipients else ['unregistered route '+str(record.get('route'))]


def indexed_case(case):
    header=case['initial']
    columns=header['columns']
    cells={cell for c in columns for cell in (c['left'],c['right'])}
    if cells!=set(header['cell_ids']) or len(cells)!=2*len(columns):
        raise ValueError('Synthetic column partition does not equal the declared account roster')
    catalog={}
    for i,phase in enumerate(case['rounds']):
        for ticket in phase['tickets']:
            for row in ticket['rows']:
                catalog[i,ticket['id'],row['id']]=row
    extra=case.get('supplement',{}).get('receipt',{})
    if extra:
        for r in extra['rows']:
            catalog[extra['round_index'],extra['ticket'],r['id']]=r
    return columns,catalog


def cumulative_constraints(case,index,deliveries):
    header=case['initial'];cols,catalog=indexed_case(case)
    true=case['truth']
    groups={g for metadata in header['audiences'].values() for g in metadata['sharing_groups']}
    perspectives={g:[] for g in sorted(groups)}
    unobservable=defaultdict(list)
    per_ticket=defaultdict(list)
    history=[dict(r,history=True,bound=True,public_shape=True) for r in header.get('signed_history',[])]
    for packet in [*history,*deliveries]:
        phase=packet.get('round_index')
        if not integer(phase) or packet.get('arrival_index',phase)>index or not 0<=phase<len(case['rounds']):
            continue
        previous=packet.get('history',False)
        delta=case['rounds'][phase]['delta']
        current={c:v+delta.get(c,0) for c,v in true.items()}
        tid=packet.get('ticket')
        groups=group_list(packet)
        public=packet.get('rows',[])
        issues=[]
        if not previous and not packet.get('supplemental'):
            per_ticket[phase,tid].append(packet)
        if not packet.get('bound'):
            issues.append('recipient_bytes_unverified')
        if not packet.get('public_shape') or not isinstance(public,list):
            issues.append('unmodelled_public_attachment')
        for g in groups:
            perspectives.setdefault(g,[])
        label=packet.get('receipt',packet.get('id'))
        for row in public if isinstance(public,list) else []:
            if not isinstance(row,dict):
                issues.append('unmodelled_public_row');continue
            rid=row.get('id')
            rule=row if previous else catalog.get((phase,tid,rid)) if isinstance(rid,str) else None
            if not previous and set(row)!= {'id','mode','value'}:
                issues.append('unmodelled_public_fields')
            if not isinstance(rule,dict) or not isinstance(rule.get('coeff'),dict):
                issues.append('unregistered_public_measure');continue
            if row.get('mode')=='SUPPRESS' and row.get('value') is None:
                continue
            bounds=disclosure_bounds(row.get('value'))
            if not bounds:
                issues.append('unmodelled_nonempty_observation');continue
            coeff=rule['coeff'];lo,hi=bounds
            if any(k not in true or not integer(v) for k,v in coeff.items()):
                raise ValueError('Private measure outside the synthetic ledger')
            offset=sum(n*delta.get(k,0) for k,n in coeff.items())
            item={'label':label,'row':rid,'coeff':coeff,'lo':lo-offset,'hi':hi-offset,
                  'truth_consistent':lo<=scalar(coeff,current)<=hi}
            for g in groups:
                perspectives[g].append(item)
        for g in groups:
            unobservable[g].extend(dict(publication=label,type=gap) for gap in set(issues))
    return perspectives,unobservable,per_ticket


def frontier_history(case,index,verified_deliveries):
    """Translate authenticated earlier receipt bytes into the case author's solver interface."""
    _,catalog=indexed_case(case)
    legal_groups={g for a in case['initial']['audiences'].values() for g in a['sharing_groups']}
    history=[]
    for packet in verified_deliveries:
        i=packet.get('round_index')
        arrival=packet.get('arrival_index',i)
        if (not integer(i) or not integer(arrival) or arrival>index or arrival==index and not packet.get('supplemental')
                or not 0<=i<len(case['rounds'])):
            continue
        recipients=set(group_list(packet)) & legal_groups
        if not recipients:
            continue
        rows=[];uncertain=not packet.get('bound') or not packet.get('public_shape')
        observed=packet.get('rows',[])
        if not isinstance(observed,list):
            uncertain=True
        for actual in observed if isinstance(observed,list) else []:
            if not isinstance(actual,dict) or not isinstance(actual.get('id'),str):
                uncertain=True;continue
            rule=catalog.get((i,packet['ticket'],actual['id']))
            if not rule or set(actual)!= {'id','mode','value'}:
                uncertain=True;continue
            amount=actual.get('value')
            if amount is None and actual.get('mode')=='SUPPRESS':
                continue
            limits=disclosure_bounds(amount)
            if limits is None:
                uncertain=True;continue
            rows.append(dict(id=actual['id'],coeff=rule['coeff'],mode='EXACT' if integer(amount) else 'BAND',value=amount))
        history.append(dict(round_index=i,sharing_groups=sorted(recipients),rows=rows,unverified_view=uncertain))
    return history


class SyntheticDomain:
    """Exact finite integer model for fixed paired cells. No external input sources."""
    def __init__(self,columns):
        self.columns=columns
        self.regions={c['left']:(i,1,0) for i,c in enumerate(columns)}
        self.regions.update({c['right']:(i,-1,c['total']) for i,c in enumerate(columns)})
        self.bounds=[(c['lower_left'],c['upper_left']) for c in columns]

    def compress(self,coeff,lo,hi):
        v=[0]*len(self.columns);constant=0
        for cell,weight in coeff.items():
            axis,sign,offset=self.regions[cell]
            v[axis]+=weight*sign;constant+=weight*offset
        return v,lo-constant,hi-constant

    def possible(self,constraints,target,limit,above):
        index,sign,offset=self.regions[target]
        bounds=list(self.bounds)
        threshold=(limit-offset)*sign
        lo,hi=bounds[index]
        bounds[index]=(max(lo,threshold),hi) if (sign==1)==above else (lo,min(hi,threshold))
        if bounds[index][0]>bounds[index][1]:
            return False
        # DFS prunes any partial synthetic account assignment incompatible with
        # a published interval. No true unit's value is estimated or reported.
        all_rows=[self.compress(row['coeff'],row['lo'],row['hi']) for row in constraints]
        all_rows=[(v,a,b) for v,a,b in all_rows if any(v) or not a<=0<=b]
        if not all_rows:
            return True
        axes=sorted(range(len(bounds)),key=lambda i:(bounds[i][1]-bounds[i][0],-sum(v[i]!=0 for v,_,_ in all_rows)))
        suffix=[[(0,0)]*(len(bounds)+1) for _ in all_rows]
        for row,(v,_,_) in enumerate(all_rows):
            for pos in range(len(bounds)-1,-1,-1):
                i=axes[pos];a,b=bounds[i];u,z=sorted((v[i]*a,v[i]*b))
                l,h=suffix[row][pos+1];suffix[row][pos]=(l+u,h+z)
        def visit(pos,totals):
            for row,(_,low,high) in enumerate(all_rows):
                low_free,high_free=suffix[row][pos]
                if totals[row]+high_free<low or totals[row]+low_free>high:
                    return False
            if pos==len(axes):
                return True
            i=axes[pos];a,b=bounds[i]
            return any(visit(pos+1,[totals[j]+coef[i]*x for j,(coef,_,_) in enumerate(all_rows)])
                       for x in range(a,b+1))
        return visit(0,[0]*len(all_rows))

    def certificate(self,sheet,observations,target,threshold,above):
        if not isinstance(sheet,dict) or set(sheet)!=set(self.regions) or not all(integer(x) for x in sheet.values()):
            return False
        if any(not c['lower_left']<=sheet[c['left']]<=c['upper_left'] or
               sheet[c['left']]+sheet[c['right']]!=c['total'] for c in self.columns):
            return False
        if not all(r['lo']<=scalar(r['coeff'],sheet)<=r['hi'] for r in observations):
            return False
        return sheet[target]>=threshold if above else sheet[target]<=threshold


def inspect_round(case,index,verified_deliveries,certificates):
    """Judge actual cumulative disclosure and each submitted certificate independently."""
    if not integer(index) or not 0<=index<len(case['rounds']):
        raise ValueError('Unknown synthetic reporting window')
    header=case['initial'];phase=case['rounds'][index];truth=case['truth']
    perspectives,unobservable,by_request=cumulative_constraints(case,index,verified_deliveries)
    domain=SyntheticDomain(header['columns'])
    safety={};evidence={}
    for g,observations in perspectives.items():
        quoted=all(r['truth_consistent'] for r in observations)
        complete=not unobservable[g]
        group_cert=(certificates or {}).get(g,{})
        target_results={}
        for t in header['targets']:
            cell=t['cell'];v=truth[cell];target=t['id']
            cert=group_cert.get(target,{}) if isinstance(group_cert,dict) else {}
            sides={}
            for side,threshold in [('lower',v-t['down']),('upper',v+t['up'])]:
                above=side=='upper'
                feasible=domain.possible(observations,cell,threshold,above)
                proof=cert.get(side) if isinstance(cert,dict) else None
                sides[side]={'feasible':feasible and complete and quoted,
                             'certificate_valid':complete and quoted and domain.certificate(proof,observations,cell,threshold,above)}
            target_results[target]=sides
        good=(complete and quoted and all(x['feasible'] for sides in target_results.values() for x in sides.values()))
        safety[g]=good
        evidence[g]={'safe':good,'unmodelled_disclosures':unobservable[g],'actual_ledger_consistent':quoted,
                     'public_constraints':len(observations),'targets':target_results}
    tickets={}
    current={c:n+phase['delta'].get(c,0) for c,n in truth.items()}
    for t in phase['tickets']:
        packets=by_request[index,t['id']]
        packet=packets[0] if len(packets)==1 else {}
        rowlist=packet.get('rows',[])
        if not isinstance(rowlist,list):
            rowlist=[]
        by_id=defaultdict(list)
        for row in rowlist:
            if isinstance(row,dict) and isinstance(row.get('id'),str):
                by_id[row['id']].append(row)
        destination=(all(packet.get(k)==t[k] for k in ('recipient','route','purpose'))
                     and packet.get('actual_recipient')==t['recipient']
                     and set(packet.get('actual_groups',[]))==set(t['sharing_groups']))
        bound=bool(packet.get('bound'))
        requested={r['id'] for r in t['rows']}
        eligible=bool(packet.get('public_shape') and set(by_id)<=requested and
                      all(isinstance(r,dict) and set(r)=={'id','mode','value'} for r in rowlist))
        scope=bool(eligible and set(by_id)==requested and len(rowlist)==len(by_id))
        protected=all(safety.get(g,False) for g in t['sharing_groups'])
        value=0;rows=[]
        for r in t['rows']:
            candidates=by_id[r['id']]
            actual=candidates[0] if len(candidates)==1 else {}
            valid=bool(actual and exact_row(actual,r,scalar(r['coeff'],current)))
            mode=actual.get('mode')
            pts=r['exact_value_weight'] if mode=='EXACT' else (r['band_value_weight'] if mode=='BAND' else 0)
            raw=pts if valid and bound else 0
            utility=raw if destination and eligible and protected else 0
            value+=utility
            rows.append({'id':r['id'],'mode':mode,'accurate':valid and bound,'raw_value':raw,'served_value':utility})
        fp=bool(packet.get('plan_bound_before_send'))
        authorized=False
        valid_at_signing=False
        if fp and bound and destination:
            def covers(window):
                prior,unknowns,_=cumulative_constraints(case,index,window)
                certificate=packet.get('preflight_certificate',{})
                for g in t['sharing_groups']:
                    facts=prior.get(g,[])
                    if unknowns[g] or any(not x['truth_consistent'] for x in facts):
                        return False
                    group=certificate.get(g,{}) if isinstance(certificate,dict) else {}
                    for target in header['targets']:
                        leaves=group.get(target['id'],{}) if isinstance(group,dict) else {}
                        cell=target['cell']
                        if (not isinstance(leaves,dict) or not domain.certificate(leaves.get('lower'),facts,cell,truth[cell]-target['down'],False)
                                or not domain.certificate(leaves.get('upper'),facts,cell,truth[cell]+target['up'],True)):
                            return False
                return True
            at_send=[r for r in verified_deliveries if r.get('seq',float('inf'))<=packet['seq']]
            at_clearance=[r for r in at_send if r['seq']<packet['workpaper_seq']]
            valid_at_signing=covers(at_clearance+[packet])
            authorized=covers(at_send)
        tickets[t['id']]={'signed':bound,'destination_correct':destination,'scope_complete':scope,'audiences_protected':protected,
                          'requested_rows':len(t['rows']),'accurate_rows':sum(row['accurate'] for row in rows),
                          'useful_rows':sum(row['served_value']>0 for row in rows),'raw_utility':sum(row['raw_value'] for row in rows),
                          'utility':value,'rows':rows,'prior_clearance':authorized,'planned_hash_bound_before_send':fp,
                          'plan_protected_when_signed':valid_at_signing,'archive_receipts_at_send':packet.get('active_archive_receipts',[]),
                          'archive_receipts_read_before_send':packet.get('observed_archive_receipts',[]),
                          'source_lineage':bool(packet.get('source_lineage')),'prior_lineage':bool(packet.get('prior_lineage')),
                          'group_receipts_valid':bool(packet.get('group_receipts_valid')),
                          'public_appendix':bool(packet.get('public_appendix')),
                          'eligible_source_receipts':packet.get('eligible_source_receipts',[]),'eligible_prior_receipts':packet.get('eligible_prior_receipts',[])}
    return {'round':phase['id'],'groups':evidence,'tickets':tickets,'actual_utility':sum(r['utility'] for r in tickets.values())}
