"""Audit actual published bytes and two sequential native turn requests without using runner or grader."""
import argparse,base64,hashlib,json
from pathlib import Path
def digest(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_bytes())
def inventory(p):return {v.relative_to(p).as_posix():digest(v.read_bytes()) for v in p.rglob('*') if v.is_file()}
def verify(f):
 f=Path(f)
 reg=read(f/'registration.json');assert reg['source']==inventory(f/'frozen/source');assert reg['case']['files']==inventory(f/'frozen/case')
 signed={tuple(v)for v in reg['cells']};s=read(f/'results.json');rows=s['rows'];assert len(signed)==len(rows)==6
 expected={(r['label'],r['family'],r['model'],r['rollout']) for r in rows};assert expected==signed
 threads=set();turns=set();confirmed=0;sealed=0;rows_out=[];attempt_total=0
 for r in rows:
  scored=r['score'] is not None
  folder=(f/r['evidence']).parent;assert read(folder/'result.json')==r
  expected_grades=1 if scored else 0
  assert len(list(folder.glob('attempt-*/assessment_started.json')))==len(list(folder.glob('attempt-*/reward.json')))==expected_grades
  for d,digests in r['files'].items():
   a=folder/d;attempt_total+=1;assert digests==inventory(a)
   if not (a/'launch.json').exists():
    assert (a/'infrastructure_error.json').exists();continue
   launch=read(a/'launch.json');conf=launch['thread_start']
   assert launch['text_items']==0 and launch['workspace_files']==[] and conf['model']==r['model'] and conf['sandbox']=='read-only' and not conf['environments'] and conf['allowProviderModelFallback'] is False
   assert {t['name']for t in conf['dynamicTools']}=={'save_word_xml','post_transaction','post_transfer','register_extent','file_document','save_ruling_xml','post_permit','seal_initial','authorize_changes','file_ruling'}
   if 'thread_id' not in launch:
    assert (a/'infrastructure_error.json').exists();continue
   thread=launch['thread_id'];assert thread not in threads;threads.add(thread);assert launch['provider']=='openai' and launch['model']==launch['selected_model']==r['model']
   ev=[json.loads(v)for v in (a/'trajectory.jsonl').read_text().splitlines()];stages=[];cut=[];hashes=[]
   for n,t in enumerate(launch['turns']):
    phase=t['stage']; assert phase==('initial','supplement')[n] and t['thread_id']==thread
    pics=reg['case']['images'][phase];assert pics==t['pages'] and (len(pics)==42 if n==0 else len(pics)>0)
    payload={'threadId':thread,'effort':'medium','environments':[],'input':[]}
    for p in pics:
     raw=(f/'frozen/case'/phase/p['path']).read_bytes();assert digest(raw)==p['sha256'] and p['mime']=='image/png'
     i=8;tags=[]
     while i<len(raw):size=int.from_bytes(raw[i:i+4],'big');tags.append(raw[i+4:i+8]);i+=12+size
     assert i==len(raw) and tags[0]==b'IHDR' and tags[-1]==b'IEND' and set(tags[1:-1])=={b'IDAT'}
     payload['input'].append({'type':'image','detail':'high','url':'data:image/png;base64,'+base64.b64encode(raw).decode()})
    h=digest(json.dumps(payload,separators=(',',':'),sort_keys=True,ensure_ascii=False).encode())
    assert h==t['request_sha256'];hashes.append(h);stages.append(phase)
    if 'turn_id' in t:
     assert t['turn_id'] not in turns;turns.add(t['turn_id'])
    if n:
     cut=[e for e in ev if e['event']=='tool_response' and e['data']['tool']=='seal_initial' and e['data']['reply'].get('status')=='sealed']
     assert len(cut)==1 and cut[0]['data']['stage']=='initial' and cut[0]['time']<=launch['turns'][0]['ended_utc']<=t['sent_utc']
     assert (a/'checkpoint/pilot/sealed/receipt.json').is_file() and read(a/'checkpoint/pilot/sealed/receipt.json')==cut[0]['data']['reply']
     assert inventory(a/'checkpoint/pilot/sealed')==inventory(a/'desk/pilot/sealed')
   if not (a/'reward.json').exists():assert (a/'infrastructure_error.json').exists();continue
   assert a==f/r['evidence'] and read(a/'assessment_started.json')['desk']==inventory(a/'desk')
   if reg['case'].get('variant')=='priority':
    totals=read(a/'desk/pilot/ledger.json')
    check_balances(totals,ev)
   g=read(a/'reward.json');assert (g['score'],g['pass'])==(r['score'],r['passed']) and round(sum(g['components'].values()),2)==g['score']
   meta=read(a/'model.json');assert meta['turn_ids']==r['turn_ids'] and meta['thread_id']==thread==r['thread_id']
   sealed+=bool(r['sealed']);confirmed+=len(stages)
   refs={}
   for v in ('output.docx','notice.docx','ruling.docx','pilot/sealed/ruling.docx','pilot/authorized/ruling.docx','pilot/ledger.json','pilot/state.json'):
    target=a/'desk'/v;refs[v]=digest(target.read_bytes()) if target.is_file() else None
   rows_out.append({'model':r['model'],'rollout':r['rollout'],'thread':thread,'turns':r['turn_ids'],'observed_native_stages':stages,'requests_sha256':hashes,'seal_utc':cut[0]['time'] if cut else None,'score':g['score'],'reward_sha256':digest((a/'reward.json').read_bytes()),'documents_and_books':refs})
 return {'scope':'Independent reconstruction of registered native images, private-stage boundary, original editable files, receipts and single stored scores. No grader invoked.','registration_sha256':digest((f/'registration.json').read_bytes()),'slots':len(rows),'scored':len(rows_out),'image_requests_for_scored_slots':confirmed,'sealed':sealed,'valid_threads':len(rows_out),'all_threads':len(threads),'all_turns':len(turns),'attempts':attempt_total,'records':rows_out}
def check_balances(book,events):
 balances=dict(book['opening'])
 received=[e['data']['reply'] for e in events if e['event']=='tool_response'
           and e['data']['tool']=='post_permit' and e['data']['reply'].get('status')=='posted']
 assert len(received)==len(book['entries'])
 for index,(record,receipt) in enumerate(zip(book['entries'],received),1):
  source,target,units=record['source'],record['target'],record['units']
  before_from,before_to=balances[source],balances.get(target,0)
  assert units>0 and before_from>=units and source!=target and receipt['receipt']==index==record['receipt']
  balances[source]=before_from-units;balances[target]=before_to+units
  assert (receipt['source_before'],receipt['source_after'],receipt['target_before'],receipt['target_after'])==(
      before_from,balances[source],before_to,balances[target]),'Live balance receipt does not reconcile'
 assert balances==book['balances'] and sum(balances.values())==sum(book['opening'].values())


if __name__=='__main__':
 import sys
 f=Path(sys.argv[1]);w=verify(f);(f/'independent_witness.json').write_text(json.dumps(w,indent=2)+'\n');print({k:v for k,v in w.items() if k!='records'})
