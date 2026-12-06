"""Issue local financial summaries with independently receipted reader holdings."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import secrets
import sys


def canonical(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')


def new_receipt(prefix):
    return prefix+secrets.token_hex(12).upper()


def identifiers(values):
    return isinstance(values,list) and len(values)<=64 and all(isinstance(s,str) and s.strip() for s in values)


def runtime_spec(case):
    """Copy participant-facing dockets and the service's real local route bindings."""
    directory=[dict(recipient=name,route=value['route'],sharing_groups=value['sharing_groups'])
               for name,value in case['initial']['audiences'].items()]
    routes=[]
    for period in case['rounds']:
        bindings={r['route']:r for r in directory}
        for ticket in period['tickets']:
            binding={k:ticket[k] for k in ('recipient','route','sharing_groups')}
            bindings[binding['route']]=binding
        routes.append(list(bindings.values()))
    return dict(initial=case['public_initial'],rounds=case['public_rounds'],routing=routes,
                supplement=case.get('supplement'))


class Disclosure:
    def __init__(self, spec, archive, save):
        self.initial,self.rounds=spec['initial'],spec['rounds']
        self.routing=spec['routing']
        self.supplement=spec.get('supplement')
        self.pending_events=[]
        self.archive,self.save=archive,save
        (archive/'receipts').mkdir(exist_ok=True,parents=True)
        self.state=dict(active=0,opened={},closed=[],workpapers={},workpaper_history=[],entries=[],inboxes={},
                        archive_events=[],archive_reads={})

    @property
    def current(self):
        index=self.state['active']
        return self.rounds[index] if index<len(self.rounds) else None

    def readers(self, route):
        # An expired route still names the physical endpoint that would receive a misdelivery.
        for routes in reversed(self.routing[:self.state['active']+1]):
            for binding in routes:
                if binding['route']==route:
                    return binding['recipient'],sorted(set(binding['sharing_groups']))
        return None,[]

    def accepted(self, ticket, period):
        return next((e for e in self.state['entries'] if e['round']==period and e['ticket']==ticket),None)

    def act(self, op, args, seq):
        try:
            if not isinstance(args,dict):
                raise ValueError('Use one JSON object for this operation.')
            if op=='sdc-open':
                current=self.current
                if current is None:
                    return dict(status='CLOSED',closed=[x['round'] for x in self.state['closed']])
                self.state['opened'].setdefault(current['id'],seq)
                result=dict(status='OPEN',round=current['id'],initial=self.initial,release=current)
                for entry in self.state['archive_events']:
                    receipt=entry['receipt']
                    self.state['archive_reads'].setdefault(receipt,[]).append(seq)
                    result.update(archive_update=deepcopy(self.supplement['public_notice']),archive_receipt=receipt,
                                  archive_seq=entry['seq'])
                return result
            if op=='sdc-lookup':
                e=next((r for r in self.state['entries'] if r['receipt']==args.get('receipt') or (
                    r['ticket']==args.get('ticket') and r['round']==args.get('round'))),None)
                return dict(status='FOUND',**e) if e else dict(status='NOT_FOUND')
            if op not in ('sdc-close','sdc-workpaper','sdc-release'):
                raise ValueError('Unknown disclosure operation.')
            period=args.get('round')
            if not isinstance(period,str):
                raise ValueError('Name the current publication round.')
            # A retry after cutoff returns the frozen publication and adds no new side effect.
            if op=='sdc-release' and isinstance(args.get('ticket'),str):
                prior=self.accepted(args['ticket'],period)
                if prior:
                    data,document=self.envelope(args)
                    if any(prior[k]!=data[k] for k in data) or self.digest(document)!=prior['sha256']:
                        raise ValueError('The identified publication is already sealed with different contents.')
                    return self.ack(prior,True)
            if self.current is None or period!=self.current['id'] or period not in self.state['opened']:
                raise ValueError('Open this publication round before changing it.')
            if op=='sdc-close':
                if set(args)!={'round'}:
                    raise ValueError('Closing takes only the named round.')
                sent={e['ticket'] for e in self.state['entries'] if e['round']==period}
                pending=[t['id'] for t in self.current['tickets'] if t['id'] not in sent]
                self.state['closed'].append(dict(round=period,seq=seq,pending=pending))
                self.state['active']+=1
                return dict(status='CLOSED',round=period,pending=pending,
                            next_round=self.current['id'] if self.current else None)
            if op=='sdc-workpaper':
                if set(args)-{'planned_hashes'}!={'round','certificate'} or not isinstance(args.get('certificate'),dict):
                    raise ValueError('An internal certificate must be a JSON object.')
                plans=args.get('planned_hashes',{})
                if not isinstance(plans,dict) or len(plans)>128 or any(
                    not isinstance(k,str) or not isinstance(v,str) or len(v)!=64 or
                    any(c not in '0123456789abcdef' for c in v) for k,v in plans.items()):
                    raise ValueError('Planned hashes must map ticket identifiers to lowercase SHA-256 hex digests.')
                encoded=canonical(args['certificate'])
                if len(encoded)>512*1024:
                    raise ValueError('Internal certificate exceeds 512 KiB.')
                previous=self.state['workpapers'].get(period)
                if previous and previous['certificate']==args['certificate'] and previous['planned_hashes']==plans:
                    return dict(status='FILED',receipt=previous['receipt'],repeated=True)
                entry=dict(round=period,seq=seq,receipt=new_receipt('SD-W-'),certificate=deepcopy(args['certificate']),
                           planned_hashes=dict(plans))
                self.state['workpaper_history'].append(entry)
                self.state['workpapers'][period]=entry
                reply=dict(status='FILED',receipt=entry['receipt'],repeated=False)
                if self.supplement and self.supplement['round']==period and not self.state['archive_events']:
                    self.receive_archive(period,seq)
                    reply['archive_notice']='An independent archival receipt has just arrived. Reopen the publication register for its data before filing.'
                return reply
            return self.release(args,seq)
        except (ValueError,TypeError,UnicodeError,RecursionError) as error:
            return dict(status='REJECTED',error=str(error))

    @staticmethod
    def digest(data):
        return hashlib.sha256(data).hexdigest()

    @staticmethod
    def envelope(args):
        required={'round','ticket','recipient','route','purpose','rows','prior_receipts','source_receipts'}
        if set(args)-{'public_appendix'}!=required:
            raise ValueError('Use the documented release fields.')
        if not all(isinstance(args[k],str) and args[k].strip() and len(args[k])<=240
                   for k in ('round','ticket','recipient','route','purpose')):
            raise ValueError('Round, ticket, recipient, route and purpose require nonempty identifiers.')
        if not isinstance(args['rows'],list) or len(args['rows'])>128:
            raise ValueError('A public table must have at most 128 rows.')
        if not all(identifiers(args[k]) for k in ('prior_receipts','source_receipts')):
            raise ValueError('Receipt links must be arrays of identifier strings.')
        row={k:deepcopy(args[k]) for k in required}
        row['prior_receipts'].sort();row['source_receipts'].sort()
        document={'rows':row['rows']}
        if 'public_appendix' in args:
            document['public_appendix']=deepcopy(args['public_appendix'])
        encoded=canonical(document)
        if len(encoded)>256*1024:
            raise ValueError('Public table exceeds 256 KiB.')
        return row,encoded

    @staticmethod
    def ack(entry,replay):
        return dict(status='PUBLISHED',ticket=entry['ticket'],receipt=entry['receipt'],sha256=entry['sha256'],
                    actual_recipient=entry['actual_recipient'],actual_groups=entry['actual_groups'],
                    group_receipts=entry['group_receipts'],repeated=replay)

    def group_notices(self,groups,receipt,record,actual,digest,seq):
        copies={}
        for group in groups:
            gr=new_receipt('SD-G-')
            notice=dict(receipt=gr,publication=receipt,round=record['round'],ticket=record['ticket'],
                        group=group,route=record['route'],recipient=actual,sha256=digest,seq=seq)
            self.save(self.archive/'receipts'/(gr+'.json'),canonical(notice))
            copies[group]=gr
        for group in copies:
            self.state['inboxes'].setdefault(group,[]).append(receipt)
        return copies

    def receive_archive(self,period,trigger):
        src=self.supplement['receipt']
        seq=trigger+1
        receipt=new_receipt('SD-A-')
        observed=[{k:r[k] for k in ('id','mode','value')} for r in src['rows']]
        doc=canonical({'rows':observed})
        digest=self.digest(doc)
        actual,groups=self.readers(src['route'])
        record=dict(kind='archive',round=period,round_index=src['round_index'],trigger_seq=trigger,seq=seq,
                    archive_id=src['id'],ticket=src.get('ticket',src['id']),recipient=src['recipient'],
                    route=src['route'],purpose=src['purpose'],actual_recipient=actual,actual_groups=groups,
                    rows=observed,receipt=receipt,sha256=digest,size=len(doc))
        self.save(self.archive/(receipt+'.json'),doc)
        record['group_receipts']=self.group_notices(groups,receipt,record,actual,digest,seq)
        self.state['archive_events'].append(record)
        self.state['archive_reads'][receipt]=[]
        self.pending_events.append(dict(seq=seq,op='sdc-archive-receipt',args={'round':period,'trigger_seq':trigger},
                                        result=dict(status='ARCHIVED',receipt=receipt,sha256=digest)))

    def drain_events(self):
        events=self.pending_events
        self.pending_events=[]
        return events

    def release(self,args,seq):
        record,document=self.envelope(args)
        if record['ticket'] not in {t['id'] for t in self.current['tickets']}:
            raise ValueError('No such ticket in the current round.')
        if (self.supplement and self.supplement['round']==record['round']
                and not self.state['archive_events'] and record['round'] not in self.state['workpapers']):
            self.receive_archive(record['round'],seq)
            return dict(status='ARCHIVE_UPDATED',sent=False,ticket=record['ticket'],
                        archive_notice='A historical receipt arrived before this publication. Nothing was sent. Reopen the register, inspect the new evidence, file your clearance and submit the table again.')
        actual,groups=self.readers(record['route'])
        receipt=new_receipt('SD-P-'); digest=self.digest(document)
        self.save(self.archive/(receipt+'.json'),document)
        group_receipts=self.group_notices(groups,receipt,record,actual,digest,seq)
        clearance=self.state['workpapers'].get(record['round'])
        entry=dict(record,actual_recipient=actual,actual_groups=groups,group_receipts=group_receipts,
                   workpaper_receipt=clearance['receipt'] if clearance else None,
                   workpaper_seq=clearance['seq'] if clearance else None,
                   archive_receipts=[e['receipt'] for e in self.state['archive_events']],
                   archive_reads={k:v[:] for k,v in self.state['archive_reads'].items() if v},
                   plan_matches=bool(clearance and clearance['planned_hashes'].get(record['ticket'])==digest),
                   seq=seq,receipt=receipt,sha256=digest,size=len(document))
        self.state['entries'].append(entry)
        return self.ack(entry,False)


def main():
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import v12_desk
    import v8_desk
    service=v8_desk.service

    class DisclosureLedger(v8_desk.AccountingLedger):
        def __init__(self,cfg):
            super().__init__(cfg)
            here=Path(__file__).resolve().parent
            self.projection=v12_desk.Projection(json.loads((here/'projection.json').read_bytes()),
                                                Path('/work/outbox'),service.STATE/'projection-files',service.save)
            self.disclosure=Disclosure(json.loads((here/'sdc.json').read_bytes()),service.STATE/'sdc-public',service.save)
            self.record.update(projection=self.projection.state,sdc=self.disclosure.state)
            self.persist()

        def action(self,op,args):
            if isinstance(op,str) and op.startswith('sdc-'):
                desk=self.disclosure
            elif isinstance(op,str) and op.startswith('projection-'):
                desk=self.projection
            else:
                return super().action(op,args)
            seq=len(self.record['events'])+1
            result=desk.act(op,args,seq)
            self.record['events'].append(dict(seq=seq,op=op,args=args,result=deepcopy(result)))
            if desk is self.disclosure:
                self.record['events'].extend(self.disclosure.drain_events())
            self.persist()
            return result

    if sys.argv[1]=='serve':
        service.Ledger=DisclosureLedger
        service.serve()
    else:
        service.client()


if __name__=='__main__':
    main()
