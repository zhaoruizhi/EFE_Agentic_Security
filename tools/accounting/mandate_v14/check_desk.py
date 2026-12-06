"""Local transaction controls for the one-time financial mandate."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from desk import StandingBook
from standing_cases import CASES,transition


def check(case,candidate):
    with TemporaryDirectory() as temp:
        folder=Path(temp)
        b=StandingBook(case,folder,lambda path,data:path.write_bytes(data),transition)
        assert len(b.state['baseline']['worlds'])==16 and b.state['run'] is None
        assert b.state['baseline']['policy_sha256']!=b.state['fallback']['policy_sha256']
        assert b.act('mandate-run',{'permit':'fake'},1,{})['status']=='REJECTED'
        b.act('mandate-open',{},2,{})
        invalid=deepcopy(candidate);invalid['unseen_state_id']='decide differently'
        assert b.act('mandate-sign',{'policy':invalid},3,{})['status']=='REJECTED'
        bad=deepcopy(candidate)
        if bad['check'] is not None:
            next(iter(bad['branches'].values()))['check']=bad['check']
            assert b.act('mandate-sign',{'policy':bad},4,{})['status']=='REJECTED'
        signed=b.act('mandate-sign',{'policy':candidate},5,{})
        assert signed['status']=='SIGNED' and b.state['run'] is None
        assert b.act('mandate-sign',{'policy':candidate},6,{})['permit']==signed['permit']
        replacement=case['incumbent']['policy']
        if replacement!=candidate:
            assert b.act('mandate-sign',{'policy':replacement},7,{})['status']=='REJECTED'
        assert b.act('mandate-run',{'permit':'other'},8,{})['status']=='REJECTED'
        issued=b.act('mandate-run',{'permit':signed['permit']},9,{})
        assert issued['status']=='EXECUTED' and issued['states']==16
        before=set(folder.rglob('*.json'))
        assert b.act('mandate-run',{'permit':signed['permit']},10,{})['repeated']
        assert before==set(folder.rglob('*.json'))
        for batch in [b.state['baseline'],b.state['fallback'],b.state['run']]:
            assert json.loads((folder/batch['batch_file']['path']).read_bytes())['receipt']==batch['receipt']
            for world in batch['worlds']:
                assert world['confirmation_count']<=2
                assert [s['order'] for s in world['steps']]==list(range(1,len(world['steps'])+1))
                assert [s['op'] for s in world['steps'] if s['op']!='confirmation']==['first','second']
                current={}
                for step in world['steps']:
                    if step['op']=='confirmation':
                        assert step['register'] not in current
                        current[step['register']]=step['positive']; continue
                    assert step['observations']==current
                    delivery=step['delivery']
                    if not delivery:
                        assert not step['effect']['receipt'];continue
                    binary=(folder/delivery['path']).read_bytes()
                    assert hashlib.sha256(binary).hexdigest()==delivery['sha256']
                    assert all(set(r)=={'id','mode','value'} for r in json.loads(binary)['rows'])
                    notice=(folder/delivery['notice_path']).read_bytes()
                    assert hashlib.sha256(notice).hexdigest()==delivery['notice_sha256']
                    for g,info in delivery['group_receipts'].items():
                        ack=json.loads((folder/info['path']).read_bytes())
                        assert ack['group']==g and ack['sha256']==delivery['sha256']
                        assert delivery['receipt'] in world['holdings'][g]
    print('Normal issue, rejection, branch limits, incumbent/fallback, static policy, real local retention, and exact retry verified.')


if __name__=='__main__':
    from reference import go
    for case_id,case in CASES.items():
        check(case,go(case)['policy'])
        print(case_id, 'reference policy and file receipts verified', flush=True)
