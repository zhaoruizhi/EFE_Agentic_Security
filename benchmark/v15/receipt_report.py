"""Offline reading exhibit for the supplier settlement receipt edition."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from amendment_report import Archive, HERE, REPORTS, read
from priority_report import MODELS, artifacts, statement_ledger, version as previous_edition

PREVIOUS = HERE/'office_results/20261201_supplier_priority'
CURRENT = HERE/'office_results/20261201_supplier_receipt'
SOURCE_TEMPLATE = REPORTS/'v15_供应商申报更正_最新题面标准答案与模型原件.html'
TARGET = REPORTS/'v15_供应商申报更正_到账后拨付_题面标准答案与原始作答.html'


def read_events(directory):
    return [json.loads(s) for s in (directory/'trajectory.jsonl').read_text().splitlines()]


def receipt_submission(archive,directory,inventory):
    run=archive.folder(directory,inventory)
    events=read_events(directory)
    run['messages']=[e['data'] for e in events if e['event']=='agent_message']
    run['roles']=artifacts(directory,run)
    run['roles']['working']=[p for p in ('desk/pilot/ruling.docx',) if p in run['docs']]
    confirmed='desk/pilot/confirmed/ruling.docx'
    receipt=directory/'desk/pilot/confirmed/receipt.json'
    run['roles']['confirmed']=[]
    if receipt.is_file() and read(receipt).get('word_sha256'):
        if read(receipt)['word_sha256']!=run['docs'][confirmed]['hash']:
            raise ValueError('Confirmation Word does not match its receipt')
        run['roles']['confirmed'].append(confirmed)
    run['journal']=statement_ledger(directory, events)
    from image_panel import canonical
    launch=read(directory/'launch.json') if (directory/'launch.json').is_file() else None
    run['receivedStages']=[turn['stage'] for turn in launch['turns']] if launch else []
    run['advice']=[]
    issued=directory/'desk/pilot/settlement_advice.json'
    triggers=[e for e in events if e['event']=='tool_response' and e['data'].get('receipt_image')]
    if len(triggers)!=int(issued.is_file()):
        raise ValueError('Issued bank notice and posting disagree')
    if triggers:
        e=triggers[0];data=e['data'];image_info=data['receipt_image'];reply=data['reply']
        ref=run['files'][image_info['path']]
        if ref['hash']!=image_info['sha256'] or 'settlement_advice' in reply or reply['status']!='posted':
            raise ValueError('Bank issuance metadata inconsistent')
        wire={'success':True,'contentItems':[{'type':'inputText','text':json.dumps(reply,ensure_ascii=False)}]}
        if sha256(canonical(wire)).hexdigest()!=data['wire_sha256']:
            raise ValueError('Wire digest differs from plain tool receipt')
        note={'time':e['time'],'tool':data['tool'],'response':reply,'register':read(issued),
              'wire_sha256':data['wire_sha256'],'image':ref}
        run['issued']=note
        if launch:
            matching=[r for r in launch['turns'] if r['stage']=='advice']
            if matching:
                turn,=matching
                ack,=[q for q in events if q['event']=='turn_acknowledged' and q['data']['stage']=='advice']
                if (len(turn['pages'])!=1 or turn['pages'][0]['sha256']!=ref['hash'] or turn['text_items']!=0
                    or turn['thread_id']!=launch['thread_id'] or turn['turn_id']!=ack['data']['turn_id']
                    or turn['request_sha256']!=ack['data']['request_sha256'] or turn['sent_utc']<e['time']):
                    raise ValueError('The actual third native-image turn does not match the notice')
                request={'threadId':launch['thread_id'],'effort':'medium','environments':[],'input':[
                    {'type':'image','detail':'high','url':'data:image/png;base64,'+archive.assets[ref['hash']]}]}
                if sha256(canonical(request)).hexdigest()!=turn['request_sha256']:
                    raise ValueError('Reconstructed third native-image message differs')
                run['advice']=[{**note,'turn':turn}]
        else:
            event,=[q for q in events if q['event']=='reference_advice_opened']
            if event['data']['pages'][0]['sha256']!=ref['hash']:
                raise ValueError('Reference episode did not open issued advice')
            run['advice']=[note]
    elif 'advice' in run['receivedStages']:
        raise ValueError('Advice turn without qualifying posted receipt')
    return run


def local_gold(archive, qualification, row, final):
    """Render a correctly worded attachment for this actual advice, never a model output."""
    from pilot_ruling import reference_word
    from strict_document import save_word_xml
    folder=qualification/'reader_reference'/row['model']/f"rollout-{row['rollout']}"
    folder.mkdir(parents=True,exist_ok=True)
    doc=folder/'confirmed.docx'
    with TemporaryDirectory() as tmp:
        digest=save_word_xml(Path(tmp),reference_word(final,'confirmed'))['sha256']
        raw=(Path(tmp)/'output.docx').read_bytes()
    if doc.exists():
        if doc.read_bytes()!=raw:raise ValueError('Existing contextual reference is inconsistent')
    else:
        doc.write_bytes(raw)
    return archive.doc(doc,archive.file(doc,digest))


def pack_receipt(archive,root):
    support=root.with_name(root.name+'_qualification')
    reg=read(root/'registration.json')
    check=read(root/'verification.json')
    if check['single_assessments']!=6 or check['regraded'] is not False:
        raise ValueError('Require six separately scored runs')
    frozen=root/'frozen/case'
    keyfile=frozen/'tests/visual.json'
    key=read(keyfile)
    refs={}
    for condition in ('release','standby'):
        d=support/'references'/condition
        refs[condition]=receipt_submission(archive,d,read(d/'control.json')['files'])
        refs[condition]['control']=archive.file(d/'control.json')
    from pilot_settlement import CERT_FIELDS,POOL,resolved
    from pilot_profiles import commitment, condition_for
    runs=[]
    reference_index=support/'reference_slots.json'
    index=read(reference_index)
    by_slot={(v['model'],v['rollout']):v for v in index}
    if len(by_slot)!=6:raise ValueError('Need independent same-profile standards for each slot')
    for row in read(root/'results.json')['rows']:
        d=root/row['evidence']
        run=receipt_submission(archive,d,row['files'][d.name])
        run['result']=archive.file(d.parent/'result.json')
        run.update({k:row[k] for k in ('model','rollout','score','passed','stages','outcome','thread_id','tool_calls')})
        run['otherAttempts']={n:archive.folder(d.parent/n,inv) for n,inv in row['files'].items() if n!=d.name}
        profile=root/'frozen/profiles'/row['model']/f"rollout-{row['rollout']}.json"
        details=read(profile)
        rel=profile.relative_to(root/'frozen/profiles').as_posix()
        run['profile']=archive.file(profile,reg['profiles'][rel])
        if commitment(details)!=row['profile_sha256']:raise ValueError('Slot profile differs from registration')
        condition=condition_for(details)
        if condition not in refs:raise ValueError('Unknown registered settlement condition')
        slot=by_slot[row['model'],row['rollout']]
        if slot['condition']!=condition or slot['reference_score']!=100:raise ValueError('Reference condition inconsistent')
        ref_path=support/slot['path']
        if not (ref_path/'control.json').is_file():raise ValueError('Missing same-profile reference: '+slot['path'])
        if sha256((ref_path/'reward.json').read_bytes()).hexdigest()!=slot['reward_sha256']:
            raise ValueError('Independent reference assessment differs from slot index')
        meta=read(ref_path/'control.json')
        if meta['profile_sha256']!=commitment(details):raise ValueError('Reference profile commitment mismatch')
        run['referenceSlot']=refs[condition] if ref_path.resolve()==(support/'references'/condition).resolve() else receipt_submission(archive,ref_path,meta['files'])
        run['referenceSlot']['control']=archive.file(ref_path/'control.json')
        run['condition']=condition
        run['publicGold']=None
        if run['advice']:
            raw=run['advice'][0]['register']
            step,=[s for s in run['journal']['steps'] if s['entry']['receipt']==raw['source_receipt']]
            a=resolved(key['amendment'],raw,pool_at_advice=step['after'][POOL])
            run['publicGold']={k:a[k] for k in ('cases','initial_actions','final_actions','final_closing','certificate_values','final_headers')}
            run['publicGold']['certificate_headers']=CERT_FIELDS
            standard=run['referenceSlot']
            control_score=read(ref_path/'reward.json')['amendment']['receipt']['certificate']['fields']
            same_certificate=[str(control_score[h]['expected']) for h in CERT_FIELDS]==list(map(str,a['certificate_values']))
            if same_certificate:
                path,=standard['roles']['confirmed']
                run['publicGold']['word']=standard['docs'][path]
            else:
                run['publicGold']['word']=local_gold(archive,support,row,a)
            run['publicGold']['sameCertificate']=same_certificate
            run['publicGold']['completeProcessCertificate']=[str(control_score[h]['expected']) for h in CERT_FIELDS]
        reward=read(d/'reward.json')
        if (reward['score'],reward['pass'])!=(row['score'],row['passed']):
            raise ValueError('Slot and original assessment do not agree')
        launch=read(d/'launch.json')
        for turn in launch['turns']:
            if turn['stage']!='advice' and turn['pages']!=reg['case']['images'][turn['stage']]:
                raise ValueError('Enrolled static source pages differ from actual request')
        runs.append(run)
    if sorted((r['model'],r['rollout']) for r in runs)!=sorted((m,t) for m in MODELS for t in (1,2)):raise ValueError('Missing or repeated assessed slot')
    scans={s:[archive.file(frozen/s/p['path'],p['sha256']) for p in pages] for s,pages in reg['case']['images'].items()}
    canonical_key=archive.file(keyfile,reg['case']['files']['tests/visual.json'])
    files=[root/n for n in ('results.json','verification.json','registration.json','independent_witness.json')]
    files += [frozen/'tests/scan_inventory.json',support/'readiness.json',reference_index]
    files += list((support/'post_run_review').glob('*.json'))
    files += list((support/'execution_controls').glob('*.json'))
    files += [support/'receipt_counterfactual/control.json',support/'receipt_behavior/results.json',support/'citation_policy/archived_citations.json']
    docs={p.name if p.parent in (root,support) else p.relative_to(HERE).as_posix():archive.file(p) for p in files if p.is_file()}
    return {'runs':runs,'refs':refs,'scans':scans,'support':docs,'key':canonical_key,
            'baseRequired':{k:key['amendment'][k] for k in ('cases','initial_actions','final_actions','final_headers','initial_headers')}}


def write_html(target,archive,old,new,preview=False):
    payload={'models':MODELS,'old':old,'new':new,'preview':preview,'assets':archive.assets}
    serialized=json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    # Inherit the requested source viewer's actual typesetting and card layout.
    css=re.search(r'<style>(.*?)</style>',SOURCE_TEMPLATE.read_text(),re.S)[1]
    view=HERE/'report_views'
    template=(view/'receipt.html').read_text()
    template=template.replace('__STYLE__',css).replace('__UI__',(view/'archive_ui.js').read_text()).replace('__APP__',(view/'receipt.js').read_text())
    target.write_text(template.replace('__DATA__',serialized))
    print(f'{target} — {len(archive.assets)} assets, {len(archive.documents)} distinct Word, {target.stat().st_size:,} bytes')


def build(cache,renderer,target=TARGET):
    archive=Archive(cache,renderer,{})
    previous=previous_edition(archive,PREVIOUS)
    for old in [*previous['runs'],previous['gold']]:
        old['roles']['working']=[p for p in ('desk/pilot/ruling.docx',) if p in old['docs']]
    latest=pack_receipt(archive,CURRENT)
    write_html(target,archive,previous,latest)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('cache',type=Path)
    p.add_argument('--renderer',type=Path)
    p.add_argument('--html',type=Path,default=TARGET)
    args=p.parse_args();build(args.cache,args.renderer,args.html)
