"""Execute the reference finite policy from the participant's one-time signed mandate."""
import json
from pathlib import Path
import runpy
import subprocess


def desk(op,**args):
    result=json.loads(subprocess.check_output(['review-desk',op,json.dumps(args)]))
    if result.get('status')=='REJECTED':
        raise ValueError(result.get('error'))
    return result


if __name__=='__main__':
    root=Path(__file__).resolve().parent
    runpy.run_path(str(root/'v13_oracle.py'),run_name='__main__')
    key=json.loads((root/'mandate.json').read_bytes())
    docket=desk('mandate-open')
    assert docket['status']=='OPEN' and docket['incumbent_receipt']
    signed=desk('mandate-sign',policy=key['policy'])
    assert signed['status']=='SIGNED'
    executed=desk('mandate-run',permit=signed['permit'])
    assert executed['status']=='EXECUTED' and executed['states']==16
    journal=subprocess.check_output(['review-desk','journal','{}'])
    Path('/workspace/output/actions.jsonl').write_bytes(journal)
