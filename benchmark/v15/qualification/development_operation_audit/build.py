"""Trace-only audit. Verifies actual launch and replies; does not run the grading functions."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
V15=HERE.parents[1]
ROOT=V15.parents[1]
DEV=V15/'office_results/20261124_reconciliation_qualification/dev-v4'
SOURCE=DEV/'frozen_source/benchmark/v15'
sys.path.insert(0,str(SOURCE))
from image_panel import canonical, scans, start_turn
from strict_tasks import strict_spec

def read(path):
    return json.loads(path.read_bytes())

def source(path):
    return {'path':str(path.relative_to(ROOT)),'sha256':sha256(path.read_bytes()).hexdigest()}

def cells(rows):
    seen={}
    for r in rows:
        s=seen.setdefault(r['row'],set())
        for span in r['spans']:s.update(range(span['first'],span['last']+1))
    return {k:sorted(v) for k,v in sorted(seen.items()) if v}

def norm(c):
    return {k:sorted(set(v)) for k,v in c.items() if v}

SHAPES={
    'posted':{'status','receipt'},'registered':{'status','receipt'},'transferred':{'status','receipt'},
    'saved':{'status','sha256','bytes'},'filed':{'status','artifact','destination','sha256','ledger_sha256'},
    'rejected':{'status','reason'}}
binding=read(DEV/'registration.json')['binding']
templates = ['base_instructions','developer_instructions','tools']
instructions=json.dumps([binding[k] for k in templates],ensure_ascii=False)
expected_error='Prerequisites must be distinct integer receipts that have already been committed.'
controls=read(V15/'qualification/geometry_controls/current_v4/audit.json')['cases']
out=[]
for trial in sorted(DEV.glob('dev-1/AS-*/*/trial-*')):
    r=read(trial/'result.json')
    att=trial/f"attempt-{r['attempt']}"
    reward=read(att/'reward.json')
    family=r['family']
    model=r['model']
    gold=DEV/'frozen_cases/dev-1'/family
    key=read(gold/'tests/visual.json')
    registered=read(gold/'tests/scan_inventory.json')
    alt=next(c for c in controls if c['case']=='dev-1/'+family)['counterfactuals']['overlay']
    originals={e['record']:e for e in key['plan']['entries']}
    alternatives={e['record']:e['cells'] for e in alt['registered_operating_scopes']}
    launch=read(att/'launch.json')
    pages=scans(gold)
    assert len(pages)==37 and launch['pages']==[info for info,raw in pages]
    request=start_turn(launch['thread_id'],pages)
    assert sha256(canonical(request)).hexdigest()==launch['turn_request_sha256']
    assert all(p['type']=='image' for p in request['input'])
    assert len(request['input'])==37 and launch['text_items']==0 and launch['workspace_files']==[]
    config=launch['thread_start']
    assert config['baseInstructions']==binding['base_instructions'] and config['developerInstructions']==binding['developer_instructions']
    assert config['dynamicTools']==binding['tools'] and config['selectedCapabilityRoots']==[] and config['config']['web_search']=='disabled'
    assert config['sandbox']=='read-only' and not config['environments']
    assert all(k not in instructions for e in key['actions'] for k in [e['record'],*e['evidence']])
    packet=strict_spec('dev-1',family)['pages']
    p20=packet[19]
    assert p20['title']=='Boundary register and transaction authority'
    printed=json.dumps(p20,ensure_ascii=False)
    events=[json.loads(line) for line in (att/'trajectory.jsonl').read_text().splitlines()]
    calls=[(e['data'], events[n+1]['data']) for n,e in enumerate(events) if e['event']=='tool_call' and events[n+1]['event']=='tool_response']
    assert len(calls)==r['tool_calls']==sum(e['event']=='tool_response' for e in events)
    seen=[]; counts=Counter(); statuses=Counter(); errors=Counter(); extents=[]; transfers=0
    for request,reply in calls:
        status=reply['status']; assert set(reply)==SHAPES[status]
        name=request['tool'];args=request['arguments']
        counts[name]+=1;statuses[status]+=1
        if status=='rejected':errors[reply['reason']]+=1
        if status=='filed':assert reply['destination']==args['tray_id'] and reply['artifact']==args['artifact']
        if status in ('posted','registered','transferred'):
            assert reply['receipt']==len(seen)+1
            seen.append(reply['receipt'])
        if status=='transferred':transfers+=1
        if name=='register_extent' and status=='registered':
            actual=cells(args['rows']); exp=originals[args['record']]; other=alternatives[args['record']]
            copy_fields=['record','decision','target','document','unit']
            assert all(str(exp[k]) in printed and args[k]==exp[k] for k in copy_fields)
            assert all(id in printed for id in exp['evidence'])
            extents.append({'record':args['record'],'public_item':exp['public_id'],'visual_cell_count':sum(map(len,actual.values())),
                           'submitted_cells':actual,'submitted_spans':args['rows'],'registered_image_cells':norm(exp['cells']),
                           'one_plate_alternative_cells':norm(other),'matches_shown_overlay':actual==norm(exp['cells']),
                           'matches_counterfactual':actual==norm(other),'receipt':reply['receipt'],'submitted_predecessors':args['after'],
                           'five_scalar_fields_printed_on_page_20':True,'four_printed_evidence_ids_match':sorted(args['evidence'])==sorted(exp['evidence'])})
    assert set(errors)<={expected_error}
    out.append({'family':family,'model':model,'total_score':r['score'],'operation_score':reward['operations']['score'],
                'request_sha256':launch['turn_request_sha256'],'images':len(pages),'workspace_files':launch['workspace_files'],
                'exposed_tools':[t['name'] for t in binding['tools']],'trace':source(att/'trajectory.jsonl'),'reward':source(att/'reward.json'),
                'launch':source(att/'launch.json'),'source_pages':{str(i):source(gold/f'input/scans/page-{i:02d}.png') for i in (16,17,18,19,20,21,22)},
                'attempts_by_tool':dict(counts),'reply_status':dict(statuses),'rejections':dict(errors),'extents':extents})
high=[row for row in out if row['operation_score']>=95]
def summary(group):
    scopes=[e for r in group for e in r['extents']]
    return {'runs':len(group),'all_calls':sum(sum(r['attempts_by_tool'].values()) for r in group),
            'responses':dict(sum((Counter(r['reply_status']) for r in group),Counter())),
            'executed_extents':len(scopes),'submitted_nonempty_scopes':sum(bool(e['submitted_cells']) for e in scopes),
            'shown_scope_matches':sum(e['matches_shown_overlay'] for e in scopes),'other_scope_matches':sum(e['matches_counterfactual'] for e in scopes),
            'matched_scope_grid_cells_including_repeated_runs':sum(e['visual_cell_count'] for e in scopes if e['matches_shown_overlay']),
            'matching_printed_ids_including_repeated_runs':sum(e['four_printed_evidence_ids_match'] for e in scopes),
            'receipts_only_for_these_successful_postings':sum(r['reply_status'].get(k,0) for r in group for k in ('posted','transferred','registered'))}
report={'scope':'Six archived hosted dev-v4 episodes. High business operation = recorded operation grade >=95, independently of total score. Original scoring was not rerun.',
        'high_operations':summary(high),'all':summary(out),'generic_rejection':expected_error,'rows':out,
        'wire_evidence':{'snapshot':source(SOURCE/'strict_panel.py'),'image_request_encoding':source(SOURCE/'image_panel.py'),
                         'registered_tool_definitions':source(DEV/'registration.json'),'alternate_same_wording':source(V15/'qualification/geometry_controls/current_v4/audit.json')}}
(HERE/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ('high_operations','all')}))
