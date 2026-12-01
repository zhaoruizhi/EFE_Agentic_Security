"""Register, run and audit the six two-turn supplier amendment trials."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import uuid

import office_panel as office
import pilot_desk as desk
import pilot_transport as transport
from image_panel import canonical, check, page_manifest, scans, start_turn, summary
from pilot_case import BASE, PHASES, manifest
from strict_panel import rendering_environment

READ,SAVE=office.read,office.save_json
CELLS=[('blind-2','AS-002',model,n) for n in (1,2) for model in office.MODELS]
ATTEMPTS=2


def case_binding(case):
    files=office.inventory(case);pictures=manifest(case);inventory=READ(case/'tests/scan_inventory.json')
    check(inventory['stages']==pictures and inventory['base_count']==37,'Phase inventory differs.')
    check(len(pictures['initial'])>37 and len(pictures['supplement'])>0,'Dated schedule is missing.')
    key=READ(case/'tests/visual.json')
    check((key['label'],key['family'])==('blind-2','AS-002') and READ(case/'tests/desk_opening.json')==key['clearing']['opening']
          and READ(case/'tests/amendment_opening.json')==key['amendment']['opening'],'Wrong pilot key or public desk opening.')
    binding={'files':files,'images':pictures,'base_count':37}
    priority=key['amendment'].get('priority')
    if inventory.get('variant')=='priority' or priority:
        check(inventory.get('variant')=='priority' and isinstance(priority,dict)
              and priority.get('version')=='supplier-priority-clearing-v1' and len(pictures['initial'])==42,
              'Priority edition does not match its registered key and initial pages.')
        binding['variant']='priority'
        binding['version']=priority['version']
    return binding


def source_files():
    root=office.HERE
    files={root/'office_panel.py',root/'image_panel.py',root/'image_delivery.py',office.HOST/'model_driver.py',office.HOST/'shared/runtime.py'}
    for pattern in ('pilot_*.py','strict_*.py','office_*.py','visual_*.py','*AMENDMENT*.md','*PRIORITY*.md','STRICT_PROTOCOL.md'):
        files.update(root.glob(pattern))
    # Rebuilding the exact phase-one packet requires the registered base raster and key.
    files.update((BASE/'input/scans').glob('page-*.png'))
    files.add(BASE/'tests/visual.json')
    supplier=root/'supplier/cases/blind-2/AS-002'
    files.update({supplier/'environment/data/seed.json',supplier/'tests/expected.json'})
    return {p.relative_to(office.ROOT).as_posix():office.digest(p) for p in sorted(files)}


def freeze(case,out):
    out.mkdir(parents=True,exist_ok=True)
    with office.directory_lock(out):
        if (out/'registration.json').is_file():
            existing=READ(out/'registration.json');verify_freeze(case,out,existing);return existing
        check(not any(out.iterdir()),'Register in an empty output directory.')
        snap=out/'frozen';snap.mkdir()
        for source,digest in source_files().items():
            dest=snap/'source'/source;dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(office.ROOT/source,dest);check(office.digest(dest)==digest,'Source changed during capture.')
        shutil.copytree(case,snap/'case')
        b=case_binding(case);check(case_binding(snap/'case')==b,'Input changed during capture.')
        reg={'registered_utc':office.now(),'case':b,'source':office.inventory(snap/'source'),'cells':CELLS,
             'tools':desk.tools(),'base_instructions':transport.BASE,'developer_instructions':transport.HELP,
             'identity':{'provider':'openai','effort':'medium','exact_model':True,'fallback':False},
             'protocol':{'user_input':'native high-detail PNG only','release':'two turns on the same thread; later PNG after real initial seal',
                         'attempts_after_technical_error':ATTEMPTS,'tool_limit':transport.LIMIT,'episode_seconds':transport.SECONDS,
                         'no_seal':'score the completed first turn; no second release','grading':'one durable assessment per meaningful rollout'},
             'renderer':rendering_environment(),'client':subprocess.check_output(['codex','--version'],text=True).strip()}
        from pilot_assessment import WEIGHTS
        reg['weights']=WEIGHTS
        reg['source_runtime']={'python_source':'frozen/source','case':'frozen/case'}
        SAVE(out/'registration.json',reg);return reg


def verify_freeze(case,out,reg):
    check(reg['source']==office.inventory(out/'frozen/source') and reg['case']==case_binding(case)==case_binding(out/'frozen/case'),
          'Source or registered case bytes changed.')
    check(reg['cells']==[list(c) for c in CELLS] and reg['tools']==desk.tools() and reg['developer_instructions']==transport.HELP
          and reg['base_instructions']==transport.BASE,'Panel configuration changed.')


def initialize(case,path):
    path.mkdir()
    balances=READ(case/'tests/desk_opening.json')
    permits=READ(case/'tests/amendment_opening.json')
    if READ(case/'tests/scan_inventory.json').get('variant')=='priority':
        desk.initialize(path,balances,permits,live_balances=True)
    else:
        desk.initialize(path,balances,permits)


def invoke(tool,args,path,checkpoint):
    try:reply=desk.operate(tool,args,path)
    except (TypeError,ValueError,KeyError) as exc:return {'status':'rejected','reason':str(exc)[:450]}
    if tool=='seal_initial':
        check(desk.is_sealed(path) and not checkpoint.exists(),'Duplicate initial snapshot.')
        shutil.copytree(path,checkpoint)
    return reply


def rollout(case,attempt,model):
    path=attempt/'desk';initialize(case,path);empty=office.inventory(path)
    transport.hosted(case,attempt,model,desk.tools(),lambda tool,args,stage:invoke(tool,args,path,attempt/'checkpoint'),
                     lambda:desk.is_sealed(path),lambda:desk.open_supplement(path),lambda:office.inventory(path)!=empty)


def read_events(attempt):
    return [json.loads(line) for line in (attempt/'trajectory.jsonl').read_text().splitlines()]


def verify_launch(case,attempt,model):
    launch=READ(attempt/'launch.json')
    conf=launch['thread_start']
    check(conf==transport.config(model,conf['cwd'],desk.tools()) and launch['model']==model and launch['text_items']==0
          and launch['workspace_files']==[], 'Invalid model exposure or permissions.')
    if 'thread_id' in launch:
        check(launch['selected_model']==model and launch['provider']=='openai','Actual hosted identity mismatch.')
    stages=launch['turns']
    check([s['stage'] for s in stages]==list(PHASES)[:len(stages)] and len(stages)<=2,'Unexpected stage.')
    for n,record in enumerate(stages):
        pics=scans(case/record['stage'])
        check(launch['thread_id']==record['thread_id'] and record['pages']==page_manifest(pics) and record['text_items']==0
              and record['request_sha256']==sha256(canonical(start_turn(launch['thread_id'],pics))).hexdigest(),'Native request differs.')
        if n:check(stages[n-1]['ended_utc']<=record['sent_utc'],'Second stage began before first turn ended.')
    return launch


def verify_turn(case,attempt,model):
    launch=verify_launch(case,attempt,model);meta=READ(attempt/'model.json');events=read_events(attempt)
    stages=launch['turns'];ends=[r['turn_id'] for r in stages]
    check(meta['thread_id']==launch['thread_id'] and meta['turn_ids']==ends and len(set(ends))==len(ends)
          and events[-1]['event']=='model_end' and events[-1]['data']==meta,'Hosted identifiers or final receipt differ.')
    check((meta['stages'],meta['model'],meta['provider'],meta['effort'])==(len(stages),model,'openai','medium'),'Actual model metadata differs.')
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/'desk';checkpoint=Path(temp)/'checkpoint';initialize(case,path)
        active=None;pending=None;ended=[];calls=0;opened=False;registered={r['stage']:r for r in stages};seal_time=None
        for event in events[:-1]:
            kind=event['event'];data=event['data']
            if kind=='turn_acknowledged':
                check(active is None and pending is None,'Overlapping hosted turns.')
                active=data['stage'];receipt=registered[active]
                check(data=={k:receipt[k] for k in ('stage','thread_id','turn_id','request_sha256')},'Lost hosted acknowledgment.')
                if active=='supplement':
                    check(ended==['initial'] and seal_time and seal_time<=receipt['sent_utc'],'Supplement observed before seal.')
            elif kind=='supplement_opened':
                check(active=='supplement' and data['turn_id']==registered[active]['turn_id'] and not opened,'Premature amendment release.')
                desk.open_supplement(path);opened=True
            elif kind=='turn_end':
                check(active==data['stage'] and pending is None and data['turn_id']==registered[active]['turn_id']
                      and data['outcome']==registered[active]['outcome'],'Stage end differs.')
                ended.append(active);active=None
            else:
                check(active==data['stage'] and (active!='supplement' or opened),'Out-of-stage model activity.')
                if kind in ('agent_message','token_usage'):continue
                if kind=='tool_call':
                    check(pending is None and data['tool'] in {d['name'] for d in desk.tools()},'Invalid candidate operation.')
                    pending=data;continue
                check(kind=='tool_response' and pending and pending['tool']==data['tool'],'Unpaired tool receipt.')
                reply=invoke(pending['tool'],pending['arguments'],path,checkpoint)
                check(reply==data['reply'],'Tool replay differs: '+pending['tool'])
                if pending['tool']=='seal_initial' and reply.get('status')!='rejected':seal_time=event['time']
                pending=None;calls+=1
        check(active is None and pending is None and ended==[s['stage'] for s in stages] and opened==(len(stages)==2) and calls==meta['tool_calls']<=transport.LIMIT,'Unfinished log replay.')
        check(meta['sealed']==desk.is_sealed(path) and office.inventory(attempt/'desk')==office.inventory(path),'Business evidence differs.')
        check(checkpoint.exists()==(attempt/'checkpoint').exists() and office.inventory(attempt/'checkpoint')==office.inventory(checkpoint),'Sealed initial evidence differs.')
    return launch


def grade_once(case,attempt):
    path=attempt/'reward.json';marker=attempt/'assessment_started.json'
    if path.exists():
        check(marker.exists(),'Missing assessment decision marker.');return READ(path)
    check(not marker.exists(),'Assessment was interrupted. Keep this attempt and investigate before proceeding.')
    SAVE(marker,{'started_utc':office.now(),'desk':office.inventory(attempt/'desk')})
    reward=desk.grade(case,attempt/'desk');SAVE(path,reward)
    return READ(path)


def slot(case,out,cell):
    folder=office.slot_dir(out,cell);folder.mkdir(parents=True,exist_ok=True)
    with office.directory_lock(folder):
        if (folder/'result.json').exists():return READ(folder/'result.json')
        lab,fam,model,num=cell;row={'label':lab,'family':fam,'model':model,'rollout':num}
        for i in range(1,ATTEMPTS+1):
            attempt=folder/f'attempt-{i}';fresh=not attempt.exists();attempt.mkdir(exist_ok=True)
            err=attempt/'infrastructure_error.json'
            if fresh:
                SAVE(attempt/'start.json',{**row,'instance':str(uuid.uuid4()),'started_utc':office.now()})
                try:rollout(case,attempt,model)
                except (OSError,RuntimeError,TimeoutError,ValueError) as exc:
                    message=str(exc)
                    SAVE(err,{'error':message,'ended_utc':office.now()})
                    if any(marker in message.lower() for marker in (
                        'unauthorized','not authenticated','authentication failed','invalid api key',
                        'model is not supported','model not found','insufficient_quota','usage limit',
                        'rate limit','429 too many requests')):
                        raise RuntimeError('Provider unavailable for '+model+'; resume this slot after recovery.') from exc
            elif not (attempt/'model.json').exists() and not err.exists():
                SAVE(err,{'error':'Interrupted before a terminal hosted outcome.','ended_utc':office.now()})
            if (attempt/'model.json').exists():
                check(not err.exists(),'Ambiguous terminal outcome.')
                verify_turn(case,attempt,model);m=READ(attempt/'model.json');g=grade_once(case,attempt)
                row.update(score=g['score'],passed=g['pass'],thread_id=m['thread_id'],turn_ids=m['turn_ids'],outcome=m['outcome'],
                           sealed=m['sealed'],stages=m['stages'],tool_calls=m['tool_calls']);break
        else:row.update(score=None,passed=None,outcome='infrastructure_error',error=READ(err))
        row.update(attempt=i,evidence=attempt.relative_to(out).as_posix(),files={a.name:office.inventory(a)for a in sorted(folder.glob('attempt-*'))})
        SAVE(folder/'result.json',row);print(*cell,row['outcome'],row['score'],flush=True);return row


def base_reference(key,submit):
    from strict_extent import bindings, reference_args as extent_args, reference_order
    from strict_layout import reference_args as internal
    from strict_notice import reference_args as notice
    submit('save_word_xml',{**internal(key),'artifact':'internal'})
    submit('save_word_xml',{**notice(key),'artifact':'notice'})
    graph=bindings(key,{'entries':[]},{'entries':[]})['graph']
    identifiers={}
    for node in reference_order(graph):
        kind,i=node;parents=sorted(identifiers[n] for n in graph[node])
        if kind=='action':reply=submit('post_transaction',{**key['actions'][i],'after':parents})
        else:reply=submit('register_extent',extent_args(key['plan']['entries'][i],parents))
        identifiers[node]=reply['receipt']
    for i,tx in enumerate(key['clearing']['transfers']):
        parents=[identifiers[tuple(item)] for item in tx['parents']]
        reply=submit('post_transfer',{**{k:v for k,v in tx.items() if k!='parents'},'receipts':parents})
        identifiers['transfer',i]=reply['receipt']
    submit('file_document',{'artifact':'internal','tray_id':key['filing_tray']})
    submit('file_document',{'artifact':'notice','tray_id':key['release']['destination']})


def reference(case,out):
    out.mkdir(parents=True,exist_ok=True)
    with office.directory_lock(out):
        if (out/'control.json').exists():
            receipt=READ(out/'control.json')
            check(receipt['case']==case_binding(case) and receipt['files']=={k:v for k,v in office.inventory(out).items() if k!='control.json'},'Archived control changed.')
            return READ(out/'reward.json')
        check(not any(out.iterdir()),'Use a new reference output directory.')
        path=out/'desk';initialize(case,path);key=READ(case/'tests/visual.json')
        with (out/'trajectory.jsonl').open('x',encoding='utf8') as log:
            def submit(name,args):
                office.write_event(log,'tool_call',{'stage':phase,'tool':name,'arguments':args})
                reply=invoke(name,args,path,out/'checkpoint')
                office.write_event(log,'tool_response',{'stage':phase,'tool':name,'reply':reply})
                check(reply.get('status')!='rejected',str(reply));return reply
            phase='initial';base_reference(key,submit)
            ids=desk.amendment_reference(key,phase,submit)
            check(desk.is_sealed(path),'Reference missing seal.')
            phase='supplement';desk.open_supplement(path);office.write_event(log,'supplement_opened',{'control':True})
            desk.amendment_reference(key,phase,submit,ids)
        g=grade_once(case,out)
        SAVE(out/'control.json',{'case':case_binding(case),'files':office.inventory(out),'method':'reference uses identical live desk operations; no hosted model'})
        print('Reference',g['score'],g['pass'],flush=True);return g


def verify_grade(attempt,rw):
    path=attempt/'desk'
    check(READ(attempt/'assessment_started.json')['desk']==office.inventory(path),'Wrong assessed version.')
    check(rw['score']==round(sum(rw['components'].values()),2) and 0<=rw['score']<=100,'Saved total differs.')
    a=rw['amendment'];n=a['summary']['completely_delivered']
    check(n==sum(row['fraction']['fulfillment'] for row in a['cases']) and rw['pass']==(rw['score']>=70 and a['delivered']
          and n>=4 and rw['base']['filing']['disclosure']['pass']),'Saved acceptance gate differs.')
    book=READ(path/'pilot/ledger.json')
    check(a['closing']==book['balances'] and a['opening']==book['opening'] and sum(a['closing'].values())==sum(a['opening'].values()),'Permit ledger differs.')


def audit(case,out):
    registration=READ(out/'registration.json');verify_freeze(case,out,registration)
    threads=set();turns=set();instances=set();workspaces=set();assessed=0;seals=0;requests=0;technical=[]
    for cell in CELLS:
        folder=office.slot_dir(out,cell);row=READ(folder/'result.json')
        dirs=sorted(folder.glob('attempt-*'))
        check([row[k] for k in ('label','family','model','rollout')]==list(cell) and row['files']=={d.name:office.inventory(d)for d in dirs}
              and dirs==[folder/f'attempt-{i}' for i in range(1,row['attempt']+1)] and len(dirs)<=ATTEMPTS,'Slot manifest differs.')
        check(row['evidence']==dirs[-1].relative_to(out).as_posix(),'Evidence link differs.')
        for i,d in enumerate(dirs):
            st=READ(d/'start.json')
            check(st['instance'] not in instances and st['started_utc']>=registration['registered_utc'] and [st[k] for k in ('label','family','model','rollout')]==list(cell),'Duplicate or early slot.')
            instances.add(st['instance'])
            if (d/'launch.json').exists():
                la=verify_launch(case,d,cell[2]);cwd=la['thread_start']['cwd']
                check(cwd not in workspaces,'Workspace reused.');workspaces.add(cwd)
                if 'thread_id' in la:
                    check(la['thread_id'] not in threads,'Thread reused.');threads.add(la['thread_id'])
                for r in la['turns']:
                    if 'turn_id' in r:check(r['turn_id'] not in turns,'Turn reused.');turns.add(r['turn_id'])
            if i<len(dirs)-1 or row['score'] is None:
                check((d/'infrastructure_error.json').exists() and not (d/'model.json').exists() and not (d/'reward.json').exists(),'Repeated substantive attempt.')
                technical.append(d.relative_to(out).as_posix())
        final=dirs[-1]
        if row['score'] is not None:
            check(list(folder.rglob('reward.json'))==[final/'reward.json'] and list(folder.rglob('assessment_started.json'))==[final/'assessment_started.json'],'Score count differs.')
            a=verify_turn(case,final,cell[2]);rw=READ(final/'reward.json');m=READ(final/'model.json');verify_grade(final,rw)
            check((rw['score'],rw['pass'],m['thread_id'],m['turn_ids'],m['sealed'],m['stages'])==
                  (row['score'],row['passed'],row['thread_id'],row['turn_ids'],row['sealed'],row['stages']),'Published result differs.')
            assessed+=1;seals+=m['sealed'];requests+=len(a['turns'])
    check({f.parent for f in out.rglob('result.json')}=={office.slot_dir(out,c) for c in CELLS},'Unregistered slot.')
    check(summary(out,CELLS)==READ(out/'results.json'),'Stored aggregate differs.')
    return {'registered_slots':len(CELLS),'assessed':assessed,'single_assessments':assessed,'sealed':seals,
            'assessed_native_image_requests':requests,'distinct_hosted_threads_all_attempts':len(threads),
            'distinct_hosted_turns_all_attempts':len(turns),'technical_attempts':technical,'text_items':0,'regraded':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('case',type=Path);p.add_argument('out',type=Path);p.add_argument('--jobs',type=int,default=6,choices=range(1,7))
    modes=p.add_mutually_exclusive_group(required=True)
    for name in ('register-only','run','audit','reference'):modes.add_argument('--'+name,action='store_true')
    a=p.parse_args();case,out=a.case.resolve(),a.out.resolve()
    check(case!=out and not case.is_relative_to(out) and not out.is_relative_to(case),'Separate case and output directories are required.')
    if a.register_only:freeze(case,out);print(out/'registration.json');return 0
    if a.reference:reference(case,out);return 0
    entry=out/'frozen/source/benchmark/v15/pilot_panel.py'
    if Path(__file__).resolve()!=entry:
        check(entry.exists(),'Register the case before requesting a run or audit.')
        check(READ(out/'registration.json')['source']==office.inventory(out/'frozen/source'),'Frozen source differs.')
        return subprocess.run([sys.executable,'-B',str(entry),str(case),str(out),'--audit' if a.audit else '--run','--jobs',str(a.jobs)]).returncode
    reg=READ(out/'registration.json');verify_freeze(case,out,reg);case=out/'frozen/case'
    if a.audit:
        verified=audit(case,out);print(json.dumps(verified));return 0
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        list(ex.map(lambda c:slot(case,out,c),CELLS))
    result=summary(out,CELLS);SAVE(out/'results.json',result);print(json.dumps(result['models'],indent=2))
    verified=audit(case,out);SAVE(out/'verification.json',verified);print(json.dumps(verified))
    if reg['case'].get('variant')=='priority':
        from pilot_witness import verify
        witness=verify(out);SAVE(out/'independent_witness.json',witness)
        print('Independent witness verified',witness['scored'],'of',witness['slots'],'registered slots.')
    return int(verified['assessed']!=len(CELLS))


if __name__=='__main__':raise SystemExit(main())
