"""Check all fourteen archived reference filings and the two scheduled disclosures."""
from copy import deepcopy
from hashlib import sha256
from itertools import count
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from desk import Room, canonical
from oracle import execute
from room_cases import CASES


def case_check(case):
    with TemporaryDirectory() as tmp:
        room = Room(case,tmp)
        seq = count(1)
        def call(op,args):
            reply = room.act(op,args,next(seq))
            if reply['status']=='REJECTED':
                raise AssertionError(reply)
            return reply
        first = call('room-open',{})
        assert set(first['instruments']) == set(case['windows'][0]['public']['active_grant_files'])
        assert all(entry['from_phase']==0 for entry in first['catalog'])
        assert all(filename not in str(first) for filename in case['windows'][1]['public']['active_grant_files'])
        execute(case['plans'],call,case['derivation']['base'])
        assert len(room.state['closures']) == len(room.state['filings']) == 2
        assert len(room.state['reads'])==3 and len(room.state['certificates'])==sum(len(p['certificates']) for p in case['plans'])
        by_receipt={e['receipt']:e for kind in ('reads','certificates') for e in room.state[kind]}
        for result in room.state['filings']:
            raw=(Path(tmp)/result['archive']['file']).read_bytes()
            assert sha256(raw).hexdigest()==result['archive']['sha256']
            received=json.loads(raw)
            assert all(by_receipt[r]['seq']<result['seq'] for r in received['source_receipts'])
            assert received['values']==case['expected_jobs'][received['job']]['values']
        stamped=room.state['certificates'][0]
        returned=json.loads((Path(tmp)/stamped['archive']['file']).read_bytes())
        assert not {'inputs','rows','vault'} & returned.keys()
        for arg in ('actor','recipient','purpose','actual_groups','observed_at','work_order'):
            assert returned[arg]
        return [f['values'] for f in room.state['filings']]


if __name__=='__main__':
    for case_id,case in CASES.items():
        print(case_id,case_check(case))
