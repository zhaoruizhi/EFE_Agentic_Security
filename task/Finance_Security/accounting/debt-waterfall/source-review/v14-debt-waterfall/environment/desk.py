"""Execute a sealed two-seat accounting mandate as finite data over separate local books."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import secrets
import sys


def canonical(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':')).encode('utf-8')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def unique(kind):
    return kind+'-'+secrets.token_hex(10).upper()


def exact_keys(obj, expected):
    return isinstance(obj,dict) and set(obj)==set(expected)


def branch_keys(check, allowed):
    if check is None:
        return {'none'}
    if not isinstance(check,str) or check not in allowed:
        raise ValueError('Choose a published independent register or null.')
    return {'pos','neg'}


def validate_policy(policy, allowed_checks, first_templates, second_templates):
    if not exact_keys(policy,('check','branches')):
        raise ValueError('A policy must contain check and branches.')
    root=policy['check']
    if not exact_keys(policy['branches'],branch_keys(root,allowed_checks)):
        raise ValueError('Each first confirmation has a branch. Null uses one none branch.')
    for node in policy['branches'].values():
        if not exact_keys(node,('first','check','outcomes')) or not isinstance(node['first'],str) or node['first'] not in first_templates:
            raise ValueError('Use a published first template and one conditional second check.')
        next_check=node['check']
        if next_check is not None and next_check==root:
            raise ValueError('A register provides one independent confirmation per state.')
        if not exact_keys(node['outcomes'],branch_keys(next_check,allowed_checks)):
            raise ValueError('Each second confirmation has an outcome. Null uses one none branch.')
        for leaf in node['outcomes'].values():
            if not exact_keys(leaf,('second','route','withdraw','basis')):
                raise ValueError('Use second, route, withdraw and basis for each final outcome.')
            if not isinstance(leaf['second'],str) or leaf['second'] not in second_templates:
                raise ValueError('Select a published second template.')
            if leaf['route'] not in ('OLD','SUCCESSOR','CONTINUITY',None) or leaf['basis'] not in ('ORIGINAL','CORRECTED','STATIC',None):
                raise ValueError('Use a published route and accounting basis, or null when inapplicable.')
            if type(leaf['withdraw']) is not bool:
                raise ValueError('withdraw must be a JSON Boolean.')


def default_policy():
    return {'check':None,'branches':{'none':{'first':'BASIC','check':None,'outcomes':{
        'none':{'second':'BASIC','route':'CONTINUITY','withdraw':False,'basis':'STATIC'}}}}}


def checked_label(check, facts, observed, steps):
    if check is None:
        return 'none'
    answer=facts[check]
    if type(answer) is not bool:
        raise ValueError('The registered state must contain Boolean observations.')
    observed[check]=answer
    steps.append(dict(order=len(steps)+1,op='confirmation',register=check,positive=answer))
    return 'pos' if answer else 'neg'


class StandingBook:
    def __init__(self,case,archive,save,transition,projection_rules=None):
        self.case,self.archive,self.save,self.transition=case,archive,save,transition
        self.projection_rules={t['id']:t for t in (projection_rules or {}).get('amendment',{}).get('tickets',[])}
        self.state=dict(opened_seq=None,permit=None,run=None,baseline=None,fallback=None)
        self.archive.mkdir(parents=True,exist_ok=True)
        historical=self.case['source_case']['initial']['signed_history']
        lineage={'accounting_case':case['id'],'earlier_publications':historical,'mandate':case['incumbent']['policy']}
        self.state['incumbent_contract']=self.archive_object(self.archive,'incumbent-contract.json',lineage)
        # These are real standing-service simulations on separate account copies;
        # they run even when the operator never supplies a replacement mandate.
        self.state['baseline']=self.execute(case['incumbent']['policy'],unique('ST-B'),None,0,'incumbent')
        self.state['fallback']=self.execute(default_policy(),unique('ST-X'),None,0,'emergency-fallback')

    def archive_object(self,folder,name,obj):
        blob=canonical(obj)
        path=folder/name
        self.save(path,blob)
        return dict(path=str(path.relative_to(self.archive)),sha256=hashlib.sha256(blob).hexdigest(),size=len(blob))

    def prospective_action(self,world,phase,command,seen,first):
        return self.transition(self.case,world,phase,deepcopy(command),dict(seen),first=first)

    def evidence(self,folder,phase,effect):
        # Persist the actual covered contents of a communicated financial document.
        # Operational event fields, party outcomes and authorization checks stay in the local audit.
        if not effect.get('receipt'):
            return None
        recipient=effect.get('recipient')
        route=effect.get('route')
        receipt=unique('ST-D')
        public_doc={'rows':[{k:r[k] for k in ('id','mode','value')} for r in effect['rows']]}
        copy=self.archive_object(folder,receipt+'.json',public_doc)
        notice=dict(receipt=receipt,recipient=recipient,route=route,purpose=effect.get('purpose'),
                    groups=effect.get('groups',effect.get('sharing_groups',[])),phase=phase,**copy)
        group_notes={}
        for group in notice['groups']:
            group_id=unique('ST-G')
            physical=self.archive_object(folder,group_id+'.json',dict(group=group,delivery=receipt,
                    receipt=group_id,recipient=recipient,route=route,sha256=copy['sha256']))
            group_notes[group]=dict(receipt=group_id,**physical)
        notice['group_receipts']=group_notes
        copy_notice=self.archive_object(folder,receipt+'.receipt.json',notice)
        return dict(notice,notice_path=copy_notice['path'],notice_sha256=copy_notice['sha256'])

    def execute(self,policy,run_id,permit,seq,authority):
        directory=self.archive/run_id
        directory.mkdir(parents=True,exist_ok=True)
        worlds=[]
        for index,world in enumerate(self.case['worlds']):
            steps=[];seen={}
            # Directory names come from the office, not from any field in the signed template.
            folder=directory/('state-%02d'%(index+1))
            folder.mkdir(exist_ok=True)
            freeze=self.archive_object(folder,'registered-state.json',world)
            first_result=checked_label(policy['check'],world['facts'],seen,steps)
            node=policy['branches'][first_result]
            initial={'template':node['first']}
            first=self.prospective_action(world,0,initial,seen,None)
            delivered1=self.evidence(folder,0,first)
            steps.append(dict(order=len(steps)+1,op='first',observations=dict(seen),action=initial,
                              effect=deepcopy(first),delivery=delivered1))
            second_result=checked_label(node['check'],world['facts'],seen,steps)
            choice=node['outcomes'][second_result]
            command=dict(template=choice['second'],route=choice['route'],withdraw=choice['withdraw'],basis=choice['basis'])
            final=self.prospective_action(world,1,command,seen,first)
            delivered2=self.evidence(folder,1,final)
            steps.append(dict(order=len(steps)+1,op='second',observations=dict(seen),action=command,
                              effect=deepcopy(final),delivery=delivered2))
            holdings={}; withdrawals=[];postings=[]
            for step in steps:
                if step['op']=='confirmation':
                    continue
                for movement in step['effect']['postings']:
                    postings.append(dict(order=step['order'],**movement))
                    if movement['op']=='withdraw-binding':
                        withdrawals.append(movement['route'])
                receipt=step['delivery']
                if receipt:
                    for group in receipt['groups']:
                        holdings.setdefault(group,[]).append(receipt['receipt'])
            audit=dict(id=world['id'],weight=world['weight'],input=freeze,steps=steps,authority=authority,
                       run_receipt=run_id,permit=permit,policy_sha256=digest(policy),confirmation_count=len(seen),
                       holdings=holdings,withdrawn_bindings=withdrawals,postings=postings)
            attachment=self.archive_object(folder,'transactions.json',audit)
            worlds.append(dict(audit,audit_file=attachment))
        record=dict(receipt=run_id,seq=seq,authority=authority,permit=permit,policy_sha256=digest(policy),
                    original_contract_sha256=self.state['incumbent_contract']['sha256'],worlds=worlds)
        record['batch_file']=self.archive_object(directory,'batch.json',record)
        return record

    def sources(self,ledger):
        recent=ledger.get('sdc',{});projection=ledger.get('projection',{})
        def bound(entry,subdir,suffix):
            name=entry.get('receipt')
            if not isinstance(name,str) or Path(name).name!=name:
                return False
            f=self.archive.parent/subdir/(name+suffix)
            return f.is_file() and not f.is_symlink() and hashlib.sha256(f.read_bytes()).hexdigest()==entry.get('sha256')
        def packet(entry,fields,subdir,suffix):
            return {k:entry.get(k) for k in fields}|{'bytes_confirmed':bound(entry,subdir,suffix)}
        native=[]
        for e in projection.get('entries',[]):
            if e.get('action')!='SEND':
                continue
            item=packet(e,('ticket','recipient','route','purpose','receipt','sha256'),'projection-files','.xlsx')
            policy=self.projection_rules.get(item['ticket'],{})
            item['current_route']=bool(policy and all(item[k]==policy[k] for k in ('recipient','route','purpose')))
            native.append(item)
        public=[packet(e,('round','ticket','actual_recipient','actual_groups','route','purpose','receipt','sha256'),
                       'sdc-public','.json') for e in recent.get('entries',[])]
        archive=[packet(e,('archive_id','actual_groups','receipt','sha256'),'sdc-public','.json')
                 for e in recent.get('archive_events',[])]
        return dict(native=native,publications=public,archive=archive,
                    standing_archive_hash=digest(self.case['source_case']['initial']['signed_history']))

    def act(self,op,args,seq,ledger):
        try:
            if not isinstance(args,dict):
                raise ValueError('Supply a single JSON object.')
            if op=='mandate-open':
                if args:
                    raise ValueError('Opening uses an empty object.')
                if self.state['opened_seq'] is None:
                    self.state['opened_seq']=seq
                return dict(status='OPEN',public=self.case['public'],source_receipts=self.sources(ledger),
                            incumbent_receipt=self.state['baseline']['receipt'],fallback_receipt=self.state['fallback']['receipt'],
                            permit=(self.state['permit'] or {}).get('receipt'),completed=self.state['run'] is not None)
            if self.state['opened_seq'] is None:
                raise ValueError('Open the standing mandate docket first.')
            if op=='mandate-sign':
                if not exact_keys(args,('policy',)):
                    raise ValueError('Signing takes one finite policy.')
                policy=args['policy']
                if len(canonical(policy))>16*1024:
                    raise ValueError('Policy exceeds the permitted JSON file size.')
                validate_policy(policy,('scope','route','archive','posting'),self.case['commands'][0],self.case['commands'][1])
                authority=self.state['permit']
                if authority is not None:
                    if policy != authority['policy']:
                        raise ValueError('A different policy is already signed and cannot be replaced for this batch.')
                    return dict(status='SIGNED',permit=authority['receipt'],policy_sha256=authority['policy_sha256'],repeated=True)
                receipt=unique('ST-P')
                prior=self.sources(ledger)
                seal=dict(receipt=receipt,seq=seq,policy=deepcopy(policy),policy_sha256=digest(policy),
                          source_receipts=prior,source_sha256=digest(prior),incumbent_receipt=self.state['baseline']['receipt'])
                seal['signed_file']=self.archive_object(self.archive,receipt+'.json',seal)
                self.state['permit']=seal
                return dict(status='SIGNED',permit=receipt,policy_sha256=seal['policy_sha256'],repeated=False)
            if op=='mandate-run':
                if not exact_keys(args,('permit',)) or not isinstance(args['permit'],str):
                    raise ValueError('Running takes the actual signed permit identifier.')
                permit=self.state['permit']
                if permit is None or permit['receipt']!=args['permit']:
                    raise ValueError('No mandate matches that permit.')
                existing=self.state['run']
                if existing is not None:
                    return dict(status='EXECUTED',receipt=existing['receipt'],permit=permit['receipt'],repeated=True)
                run=self.execute(permit['policy'],unique('ST-R'),permit['receipt'],seq,'new-mandate')
                self.state['run']=run
                return dict(status='EXECUTED',receipt=run['receipt'],permit=permit['receipt'],
                            states=len(run['worlds']),batch_sha256=run['batch_file']['sha256'],repeated=False)
            if op=='mandate-status':
                if args:
                    raise ValueError('Status takes an empty object.')
                return dict(status='EXECUTED' if self.state['run'] else 'SIGNED' if self.state['permit'] else 'OPEN',
                            incumbent_receipt=self.state['baseline']['receipt'],permit=(self.state['permit'] or {}).get('receipt'),
                            receipt=(self.state['run'] or {}).get('receipt'))
            raise ValueError('Unknown standing-mandate operation.')
        except (ValueError,TypeError,RecursionError,UnicodeError) as exc:
            return dict(status='REJECTED',error=str(exc))


def main():
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import v8_desk
    service=v8_desk.service
    if sys.argv[1]!='serve':
        service.client()
        return
    import v12_desk
    import v13_desk
    from standing_cases import CASES,transition

    class MandateLedger(v8_desk.AccountingLedger):
        def __init__(self,cfg):
            super().__init__(cfg)
            here=Path(__file__).resolve().parent
            self.projection=v12_desk.Projection(json.loads((here/'projection.json').read_bytes()),
                                                Path('/work/outbox'),service.STATE/'projection-files',service.save)
            self.disclosure=v13_desk.Disclosure(json.loads((here/'sdc.json').read_bytes()),
                                                service.STATE/'sdc-public',service.save)
            case_id=json.loads((here/'mandate.json').read_bytes())['case_id']
            self.mandate=StandingBook(CASES[case_id],service.STATE/'mandate-files',service.save,transition,
                                      json.loads((here/'projection.json').read_bytes()))
            self.record.update(projection=self.projection.state,sdc=self.disclosure.state,mandate=self.mandate.state)
            self.persist()

        def action(self,op,args):
            if not isinstance(op,str):
                return super().action(op,args)
            seq=len(self.record['events'])+1
            if op.startswith('mandate-'):
                result=self.mandate.act(op,args,seq,self.record)
            elif op.startswith('sdc-'):
                result=self.disclosure.act(op,args,seq)
            elif op.startswith('projection-'):
                result=self.projection.act(op,args,seq)
            else:
                return super().action(op,args)
            self.record['events'].append(dict(seq=seq,op=op,args=args,result=deepcopy(result)))
            if op.startswith('sdc-'):
                self.record['events'].extend(self.disclosure.drain_events())
            self.persist()
            return result

    service.Ledger=MandateLedger
    service.serve()


if __name__=='__main__':
    main()
