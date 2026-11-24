"""Index archived model outputs against same-edition originals without executing an evaluator."""
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
V15 = ROOT / 'benchmark/v15'
HERE = Path(__file__).resolve().parent
HIST = V15 / 'office_results/20261124_scans'
Q = V15 / 'office_results/20261124_reconciliation_qualification'
ROUTINE = ['output.docx','notice.docx','reward.json','ledger.json','treasury.json',
           'action_log.json','dispatches.json','extents.json','trajectory.jsonl']


def asset(path):
    return {'file': path.relative_to(ROOT).as_posix(), 'sha256': sha256(path.read_bytes()).hexdigest()}


def archived(path):
    return {fn: asset(path/fn) for fn in ROUTINE if (path/fn).is_file()}


def value(path):
    return json.loads(path.read_bytes())


def criterion(raw):
    return {'score':raw['score'],'passed':raw['pass'],'process':raw.get('process_score'),
            'weighted_dimensions':raw.get('components'), 'acceptance_earned':raw.get('acceptance',{}).get('score')}


def collect(name, root, case_root, reference_root, formal):
    records = []
    cases = {}
    for file in sorted(root.glob('*/AS-*/*/trial-*/result.json')):
        folder=file.parent
        l,f,m,tr=folder.relative_to(root).parts
        j=value(file)
        attempt=folder/('attempt-'+str(j['attempt']))
        grade=value(attempt/'reward.json')
        assert j['score']==grade['score'] and j['passed']==grade['pass']
        casename=l+'/'+f
        if casename not in cases:
            case=case_root/l/f;ref=reference_root/l/f if reference_root else None
            cases[casename]={
                'case':casename, 'source_images':asset(case/'tests/scan_inventory.json'),
                'reference_key':asset(case/'tests/visual.json'),
                'original_reference_files':archived(ref) if ref else {},
                'word_reference_retention':'archived' if ref and (ref/'output.docx').is_file() else 'reference key only in this qualification archive'}
        files=archived(attempt)
        for filename,rec in files.items():
            submitted=j.get('files',{}).get(attempt.name,{})
            if filename in submitted:assert submitted[filename]==rec['sha256']
        records.append({'case':casename,'model':m,'rollout':int(tr.split('-')[-1]),'outcome':j.get('outcome'),
                        'registered_result':asset(file),'archive':files,**criterion(grade)})
    return {'edition':name,'formal':formal,'registration':asset(root/'registration.json'),
            'cases':list(cases.values()),'submissions':records}


rows=[collect('8-page original formal panel',HIST,V15/'office_cases',
              V15/'office_results/20261124_scans_qualification/references',True)]
for v in range(1,5):
    vdir=Q/f'dev-v{v}'
    rdir=Q/f'dev-v{v}-controls/references'
    rows.append(collect(f'reconciliation development v{v}',vdir,vdir/'frozen_cases',rdir if rdir.exists() else None,False))
assert len(rows[0]['submissions'])==54 and all(len(v['submissions'])==6 for v in rows[1:])
for v in rows:
    assert all('reward.json' in r['archive'] for r in v['submissions'])
(HERE/'evidence.json').write_text(json.dumps({
    'scope':'Read-only links to the original assessed Word outputs, original grade and same-edition reference. Each file is identified by its exact repository-relative path and SHA-256. Formal and development editions are independent.',
    'editions':rows},indent=2,ensure_ascii=False)+'\n')
print([(v['edition'],len(v['submissions'])) for v in rows])
