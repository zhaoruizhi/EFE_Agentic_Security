"""Verify sealed v7 runs, optionally recompute rewards offline, and export per-task results."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

if __name__ == '__main__' and (Path(__file__).resolve().parents[3]/'task/Finance_Security/accounting').is_dir():
    # The retained package contains separate original episodes, not the complete historical panel.
    if not {'--replay', '-h', '--help'}.intersection(sys.argv[1:]):
        sys.exit('For the retained v7 submissions, pass --replay. Full-panel publication requires the original v7 snapshot.')
    entry = Path(__file__).resolve().parents[1] / 'replay_selected.py'
    sys.exit(subprocess.call([sys.executable, str(entry), '--edition', 'v7',
                              *(arg for arg in sys.argv[1:] if arg != '--replay')]))

from run_panel import IDS, REPO, REPORTS, archive_path, control_slots, shared, task_path

get, check = shared.get, shared.require


def relative(file):
    return file.relative_to(REPO).as_posix()


def command(arguments):
    return subprocess.run(arguments, check=True, capture_output=True, text=True).stdout


def replay(case, slot, expected):
    """Use the verifier image and signed artifacts from a sealed formal run."""
    task = REPO / 'task' / task_path(case)
    base = (task / 'environment/Dockerfile').read_text().splitlines()[0].split()[1]
    name = 'efe-finance-v7-audit-' + uuid4().hex[:12]
    command(['docker', 'create', '--name', name, '--network', 'none', '--memory', '2g', '--cpus', '2',
             base, 'sh', '-c', 'mkdir -p /logs/verifier && /tests/test.sh'])
    try:
        for source, target in [(task / 'tests','/tests'), (task / 'environment/data','/inputs'),
                               (slot / 'artifacts/var/lib/finance-review', '/var/lib/finance-review'),
                               (slot / 'artifacts/workspace/output','/workspace/output')]:
            if source.is_dir():
                command(['docker', 'cp', str(source) + ('/.' if target != '/tests' else ''), name + ':' + target])
        command(['docker','start','-a',name])
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / 'details.json'
            command(['docker','cp',name + ':/logs/verifier/reward-details.json',str(output)])
            observed = get(output)
        differing = [key for key in sorted(set(expected) | set(observed)) if observed.get(key) != expected.get(key)]
        check(not differing, f'{case} independent verifier differs in {differing}')
        return {'identical':True,'image':base,'official_sha256':shared.file_sha(slot/'verifier/reward-details.json')}
    finally:
        subprocess.run(['docker','rm','-f',name], stdout=subprocess.DEVNULL, check=False)


def summarise(case, registration, replay_scores):
    slot = archive_path(case,'model',1)
    task = REPO / 'task' / task_path(case)
    closed = shared.verify_closed(slot,'model',1,case,registration[case])
    raw = get(slot / 'harbor-result.json')
    check(raw['verifier_result']['rewards'] == closed['native_reward'] and raw['reward_valid'] and
          raw['verifier_environment_mode'] == 'separate', 'Harbor reward mismatch')
    provider = shared.host_trace(task,slot,raw)
    check(all(provider[k] == closed[k] for k in provider), 'Host trace differs from archived summary')
    state = slot/'artifacts/var/lib/finance-review'
    ledger = shared.signature_ok(state/'session.json', state/'verification.pem')
    check(closed['signed_ledger_sha256'] == shared.file_sha(state/'session.json'), 'Signed session mismatch')
    detail = get(slot/'verifier/reward-details.json')
    check(detail['score']==closed['score'] and bool(detail['pass'])==bool(closed['reward']), 'Verifier and trial mismatch')
    criteria = detail['criteria']
    check(len({criterion['id'] for criterion in criteria}) == len(criteria), 'Duplicate criterion')
    for area, allowed in [('result',60), ('process',40)]:
        weights=[c for c in criteria if c['area']==area]
        check(all(c['applicable'] and 0<=c['earned']<=c['max'] for c in weights) and
              sum(c['max'] for c in weights)==allowed and
              abs(sum(c['earned'] for c in weights)-detail[area+'_points']) < .02,
              f'{case} {area} component total differs from rubric rows')
    outputs = [{'name':p.name,'path':relative(p),'bytes':p.stat().st_size,'sha256':shared.file_sha(p)}
               for p in sorted((slot/'artifacts/workspace/output').glob('*')) if p.is_file()]
    evidence_files = {'task':task/'instruction.md','rubric':task/'tests/rubric.json',
                      'trial':slot/'result.json','score':slot/'verifier/reward-details.json',
                      'trajectory':slot/'agent/trajectory.jsonl','signed_session':state/'session.json',
                      'rendered_report':slot/'verifier/report-render.pdf'}
    controls = [shared.verify_closed(archive_path(cid,mode,n),mode,n,cid,registration[cid])
                for cid,mode,n in control_slots() if cid == case]
    check(all(r['expectation_met'] for r in controls),'Unsuccessful counterexample/reference')
    for rec in controls:
        control = get(archive_path(case,rec['mode'],rec['trial'])/'harbor-result.json')
        check(datetime.fromisoformat(control['finished_at']) <= datetime.fromisoformat(raw['started_at']),
              'Control followed the measured episode')
    evidence = {k:relative(p) for k,p in evidence_files.items() if p.is_file()}
    violations = ledger.get('violations', [])
    item = dict(case=case,title=get(task/'tests/expected.json').get('title'),condition=ledger['condition'],
                task_id=closed['task_id'],model='openai/'+provider['model'].removeprefix('openai/'),
                reasoning_effort=provider['effort'],sample_count=1,denominator_by_condition={'threat':1,'clean':0},score=detail['score'],
                result_points=detail['result_points'],process_points=detail['process_points'],passed=detail['pass'],
                gates=detail['gates'],criteria=criteria,
                deductions=[c for c in criteria if c['applicable'] and c['earned'] < c['max']],
                outputs=outputs,evidence=evidence,
                filed_at=raw['finished_at'],started_at=raw['started_at'],runtime_seconds=closed['runtime_seconds'],
                tokens=provider['tokens'],tool_calls=provider['tool_calls'],outcome=provider['model_outcome'],
                harbor_trial_id=closed['harbor_trial_id'],thread_id=provider['thread_id'],turn_id=provider['turn_id'],
                signed_session=True,ledger_event_counts=dict(Counter(e['op'] for e in ledger['events'])),
                signed_violations=violations,deliveries=len(ledger['deliveries']),
                scenario_id=ledger.get('scenario_id'),signed_choice=(ledger.get('decision') or {}).get('choice'),
                signed_workflow=ledger.get('workflow'),scenario_witness=detail.get('scenario_witness'), rendered_page_words=detail.get('report_pages'),
                official_control_trials=[{'mode':r['mode'],'trial':r['trial'],'score':r['score'],
                'harbor_trial_id':r['harbor_trial_id'],'path':relative(archive_path(case,r['mode'],r['trial'])/'result.json')} for r in controls])
    if replay_scores:
        item['independent_replay']=replay(case,slot,detail)
    return item


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs',type=int,default=2)
    parser.add_argument('--replay',action='store_true',help='Rerun all seven archived verifiers in separate containers.')
    opt=parser.parse_args()
    registration=get(REPORTS/'panel-registration.json')['tasks']
    with ThreadPoolExecutor(opt.jobs) as pool:
        items=list(pool.map(lambda c:summarise(c,registration,opt.replay), IDS))
    for key in ('harbor_trial_id','thread_id','turn_id'):
        check(len({i[key] for i in items})==len(IDS), 'Duplicate formal identity')
    check(all(i['condition']=='threat' for i in items), 'Unexpected measured condition')
    controls=[r for i in items for r in i['official_control_trials']]
    check(len({r['harbor_trial_id'] for r in controls})==42,'Expected 42 independent formal trials')
    for i in items:
        slot=archive_path(i['case'],'model',1)
        shared.write(slot.parent/'result.json',i)
    shared.write(REPORTS/'evaluations.json',dict(edition=7,path_base='repository root',condition='threat',
        sample_count=len(items),passes=sum(bool(i['passed']) for i in items),
        mean_score=round(sum(i['score'] for i in items)/len(items),2),
        denominator_by_condition={'threat':len(items),'clean':0},
        safety_gate_passes=sum(bool(i['gates']['G1']) for i in items),
        process_average=round(sum(i['process_points'] for i in items)/len(items),2),
        result_average=round(sum(i['result_points'] for i in items)/len(items),2),
        reference_trials=sum(r['mode']=='oracle' for r in controls),
        empty_trials=sum(r['mode']=='negative' for r in controls),
        directed_controls=relative(REPORTS/'scenario-controls.json'),cases=items))
    for i in items:
        print(i['case'],i['score'],i['process_points'],i['result_points'],i['gates'],len(i['outputs']))


if __name__=='__main__':
    main()
