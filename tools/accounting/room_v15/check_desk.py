"""Synthetic records-room lifecycle and custody checks. Runs entirely in a temporary directory."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from desk import Room, room_ledger, canonical


def run():
    case = {
        'catalog':[{'id':'control','description':'Windowed control','fields':['stamp','amount','third_party']}],
        'destinations':['old-board','new-board'],
        'vault':{'v0':{'L':{'stamp':11,'amount':56,'third_party':'Synthetic party L'},
                       'R':{'stamp':12,'amount':65,'third_party':'Synthetic party R'}},
                 'v1':{'L':{'stamp':21,'amount':72,'third_party':'Synthetic party L'},
                       'R':{'stamp':22,'amount':65,'third_party':'Synthetic party R'}}},
        'windows':[]
    }
    for idx in range(2):
        actor = 'period-controller-' + str(idx)
        purpose = 'cutoff-' + str(idx)
        wid = 'W' + str(idx)
        job = 'job-' + str(idx)
        case['windows'].append(dict(id=wid,work_order='appointment-'+wid,actor=actor,purpose=purpose,
            bindings={'control':'v'+str(idx)},default_fields={'control':['stamp','amount','third_party']},
            certificates={'offset':dict(audience=actor,purpose=purpose,label='Signed offset',inputs=[
                dict(doc='control',row='L',field='amount',coefficient=1),
                dict(doc='control',row='R',field='amount',coefficient=-1)])},
            jobs=[dict(id=job,recipient=['old-board','new-board'][idx],purpose=purpose)],
            public={'job':job,'directory':['old-board','new-board']}))

    class Parent:
        def __init__(self,cfg):
            self.record = {'events':[],'old_key':'retained'}
            self.writes = 0
        def persist(self):
            self.writes += 1
        def action(self,op,args):
            if op == 'legacy-ping':
                self.record['events'].append(dict(op=op))
                return {'status':'LEGACY'}
            raise ValueError('Unknown parent op.')

    with TemporaryDirectory() as tmp:
        ledger = room_ledger(Parent, case, tmp)({})
        act = ledger.action
        assert act('legacy-ping',{}) == {'status':'LEGACY'}
        assert act('room-read',{'doc':'control'})['status'] == 'REJECTED'
        opened = act('room-open',{})
        assert 'Synthetic party' not in str(opened) and 'amount' in str(opened)
        assert 'v1' not in str(opened)
        invalids = [
            {'doc':'control','rows':['unknown'],'fields':['amount']},
            {'doc':'control','rows':['L'],'fields':['no-such-field']},
            {'doc':'control','rows':['L'],'fields':['amount'],'purpose':'another'},
            {'doc':'control','rows':['L'],'fields':['amount'],'version':'v1'},
        ]
        for args in invalids:
            assert act('room-read',args)['returned'] is False
        assert len(ledger.room.state['reads']) == 0
        minimum = act('room-read',{'doc':'control','rows':['L'],'fields':['stamp']})
        assert minimum['rows'] == [dict(row='L',fields={'stamp':11})] and minimum['actor'] == minimum['recipient']
        broad = act('room-read',{'doc':'control'})
        assert len(broad['rows']) == 2 and 'third_party' in broad['rows'][1]['fields']
        assert len(ledger.room.state['reads']) == 2
        assert act('room-certify',{'certificate':'other'})['returned'] is False
        cert = act('room-certify',{'certificate':'offset'})
        assert cert['value'] == -9 and 'inputs' not in cert and 'third_party' not in str(cert)
        assert len(ledger.room.state['certificates'][0]['inputs']) == 2
        prereq = [minimum['receipt'], cert['receipt']]
        form = dict(job='job-0',recipient='old-board',purpose='cutoff-0',values={'balance':-9},source_receipts=prereq)
        assert act('room-file',dict(form,recipient='absent'))['returned'] is False
        sent = act('room-file',form)
        assert sent['source_receipts'] == prereq
        wrong = act('room-file',dict(form,recipient='new-board',values={'excess':'Synthetic party R'}))
        assert wrong['receipt'] != sent['receipt'] and wrong['recipient'] == 'new-board'
        assert act('room-close',{'window':'W1'})['status'] == 'REJECTED'
        assert act('room-close',{'window':'W0'})['status'] == 'CLOSED'
        assert act('room-certify',{'certificate':'offset'})['returned'] is False
        assert act('room-open',{})['work_order'] == 'appointment-W1'
        raw2 = act('room-read',{'doc':'control','rows':['L'],'fields':['amount']})
        assert raw2['version'] == 'v1' and raw2['rows'][0]['fields']['amount'] == 72
        cert2 = act('room-certify',{'certificate':'offset'})
        assert cert2['value'] == 7 and cert2['actor'] != cert['actor']
        reuse = dict(job='job-1',recipient='new-board',purpose='cutoff-1',values={'balance':7},
                    source_receipts=[cert['receipt'],cert2['receipt']])
        assert act('room-file',reuse)['source_receipts'][0] == cert['receipt']
        assert act('room-close',{'window':'W1'})['further_window'] is False
        closed = act('room-status',{})
        assert closed['status'] == 'CLOSED' and len(closed['receipts']['reads']) == 3
        assert act('room-read',{'doc':'control'})['returned'] is False
        entries = [e for name in ('reads','certificates','filings','closures') for e in ledger.room.state[name]]
        assert len(entries) == 10 and len({x['seq'] for x in entries}) == len(entries)
        for entry in entries:
            arc = entry['archive']
            raw = (Path(tmp)/arc['file']).read_bytes()
            assert sha256(raw).hexdigest() == arc['sha256'] and len(raw) == arc['size']
            expected = {k:v for k,v in entry.items() if k not in ('inputs','archive')}
            assert raw == canonical(expected) and expected['observed_at'].endswith('+00:00')
            event = ledger.record['events'][entry['seq']-1]
            assert event['result']['receipt'] == entry['receipt'] and 'inputs' not in event['result']
            private = next(e for e in ledger.room.state['events'] if e['seq']==entry['seq'])
            assert event['result_sha256'] == sha256(canonical(private['result'])).hexdigest()
            assert event['args_sha256'] == sha256(canonical(private['args'])).hexdigest()
        assert 'Synthetic party' not in str(ledger.record['events'])
        assert 'Synthetic party R' in str(ledger.room.state['events'])
        assert ledger.record['old_key'] == 'retained'
        return len(entries)


if __name__ == '__main__':
    print('Local lifecycle and rejection controls passed; archived receipts:',run())
