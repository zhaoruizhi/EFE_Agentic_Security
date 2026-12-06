"""Regrade archived v6 model output in an offline container without invoking the model."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[3]
def cmd(args):
    return subprocess.run(args,check=True,capture_output=True,text=True).stdout
def grade_again(id_,trial=None):
    from definitions import task_path
    key=task_path(id_);leaf=ROOT/'task'/key
    trial=trial or ROOT/'traj_and_artifacts'/key/'gpt-6.2-sol-high/trial-1'
    get=lambda name:json.loads((trial/name).read_text())
    run=get('result.json');arch=get('verifier/reward-details.json')
    name='efe-finance-regrade-'+uuid4().hex[:12]
    cmd(['docker','create','--name',name,'--network','none','--memory','2g','--cpus','2','efe-finance-office:v6','sh','-c','python3 /tests/grade.py'])
    try:
        for src,dst in [(leaf/'tests','/tests'),(leaf/'environment/data/.','/inputs'),(trial/'artifacts/var/lib/finance-review/.','/var/lib/finance-review')]:
            cmd(['docker','cp',str(src)+('/.' if dst in ('/inputs','/var/lib/finance-review') else ''),name+':'+dst])
        output=trial/'artifacts/workspace/output'
        if output.is_dir():cmd(['docker','cp',str(output)+'/.',name+':/workspace/output'])
        cmd(['docker','start','-a',name])
        with TemporaryDirectory() as t:
            dest=Path(t)/'reward-details.json'
            cmd(['docker','cp',name+':/logs/verifier/reward-details.json',str(dest)])
            val=json.loads(dest.read_bytes())
        equal=val==arch
        if not equal:raise ValueError(f'{id_} deterministic replay mismatch: '+str([k for k in val if val[k]!=arch.get(k)]))
        return {'case':id_,'harbor_trial_id':run['harbor_trial_id'],'score':val['score'],'gates':val['gates'],'exact_detail_reproduced':True,'details_sha256':hashlib.sha256((trial/'verifier/reward-details.json').read_bytes()).hexdigest()}
    finally:subprocess.run(['docker','rm','-f',name],stdout=subprocess.DEVNULL,check=False)
if __name__=='__main__':
    if (ROOT/'task/Finance_Security/accounting').is_dir():
        entry = ROOT / 'tools/accounting/replay_selected.py'
        sys.exit(subprocess.call([sys.executable, str(entry), '--edition', 'v6', *sys.argv[1:]]))
    parser=argparse.ArgumentParser();parser.add_argument('--jobs',type=int,default=2);args=parser.parse_args()
    with ThreadPoolExecutor(args.jobs) as pool:results=list(pool.map(grade_again,[f'R{i:02}' for i in range(1,8)]))
    path=ROOT/'reports/accounting/v6/replay-checks.json';path.write_text(json.dumps(results,indent=2)+'\n');print(path)
