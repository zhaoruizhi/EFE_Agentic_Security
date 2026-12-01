"""Reference-only controls for independent signatures and reversible error fixtures."""
import json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
HERE=Path(__file__).resolve().parent;V=HERE.parents[2];sys.path.insert(0,str(V))
import pilot_desk as desk
from pilot_receipt_assessment import assess_receipt
from pilot_settlement import make_profile

def check(scenario,fault):
    key=json.loads((V/'receipt_cases/blind-2/AS-002/tests/visual.json').read_bytes())
    profile=make_profile(scenario,'ADV-01234567ABCD')
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp);desk.initialize(path,{},key['amendment']['opening'],live_balances=True,settlement_profile=profile)
        refused=[]
        def submit(n,args):
            args=deepcopy(args)
            if n=='post_permit' and args['kind'] in ('TOPUP','WAITLIST'):
                if fault=='static_18':args['units']=18
                if fault=='smaller_payment':args['units']=12
                if fault=='other_advice':args['advice']='ADV-BAD0BAD0BAD0'
                if fault=='lost_waiver_link':args['after']=args['after'][:-1]
                if fault=='paper_only':return {'receipt':0}
            try:return desk.operate(n,args,path,settlement_profile=profile)
            except ValueError as exc:
                if fault!='static_18':raise
                refused.append(dict(attempt=args,message=str(exc)))
                return {'receipt':0}
        ids=desk.amendment_reference(key,'initial',submit);desk.open_supplement(path)
        desk.amendment_reference(key,'supplement',submit,ids)
        g=assess_receipt(key,path,{'score':100,'filing':{'disclosure':{'pass':True}}})
        e=g['amendment']['receipt']
        receipt=json.loads((path/'pilot/confirmed/receipt.json').read_bytes())
        actual=json.loads((path/'pilot/ledger.json').read_bytes())
        assert g['components']['ruling']==15 and e['certificate']['exact']
        assert (fault=='none')==g['pass']
        assert e['junior_lawful']==(fault=='none')
        assert e['junior_flow_exact']==(fault in ('none','other_advice','lost_waiver_link'))
        return {'scenario':scenario,'fixture':fault,'components':g['components'],'pass':g['pass'],
                'certificate_and_row_exact':e['junior_certificate_and_row_exact'],'junior_reconciles_economically':e['junior_flow_exact'],
                'junior_legally_performed':e['junior_lawful'],'confirmed_word':receipt['word_sha256'],
                'advice_image':sha256((path/'pilot/settlement_advice.png').read_bytes()).hexdigest(),
                'remaining':actual['balances']['PERMIT-FREE'],'final_receipts':actual['entries'][-3:],'rejected_requests':refused}

if __name__=='__main__':
    controls=[check(s,f) for s,f in [('release','none'),('standby','none'),('release','static_18'),('release','smaller_payment'),('release','other_advice'),('standby','lost_waiver_link'),('standby','paper_only')]]
    out={'method':'Only local synthetic controls, using the same desk entry points. All fixtures intentionally keep the correct signed documents; mutate only the submitted physical movement. The independent original-binder component is fixed at 25 in this local targeted control. No hosted score is calculated or modified.','controls':controls}
    (HERE/'results.json').write_text(json.dumps(out,indent=2)+'\n')
    for r in controls:print(r['scenario'],r['fixture'],r['components']['ruling'],r['components']['execution'],r['components']['fulfillment'])
