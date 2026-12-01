"""Audit actual published bytes and two sequential native turn requests without using runner or grader."""
import argparse,base64,hashlib,json
from pathlib import Path
def digest(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_bytes())
def inventory(p):return {v.relative_to(p).as_posix():digest(v.read_bytes()) for v in p.rglob('*') if v.is_file()}
def verify(f):
 f=Path(f)
 reg=read(f/'registration.json');assert reg['source']==inventory(f/'frozen/source');assert reg['case']['files']==inventory(f/'frozen/case')
 receipt_edition=reg['case'].get('variant')=='receipt'
 if receipt_edition:assert reg['profiles']==inventory(f/'frozen/profiles')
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
   if receipt_edition:
    profile=read(f/'frozen/profiles'/r['model']/f"rollout-{r['rollout']}.json")
    commitment=digest(json.dumps(profile,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())
    assert r['profile_sha256']==read(a/'start.json')['profile_sha256']==commitment
   if not (a/'launch.json').exists():
    assert (a/'infrastructure_error.json').exists();continue
   launch=read(a/'launch.json');conf=launch['thread_start']
   assert launch['text_items']==0 and launch['workspace_files']==[] and conf['model']==r['model'] and conf['sandbox']=='read-only' and not conf['environments'] and conf['allowProviderModelFallback'] is False
   names={'save_word_xml','post_transaction','post_transfer','register_extent','file_document','save_ruling_xml','post_permit','seal_initial','authorize_changes','file_ruling'}
   if receipt_edition:names.add('confirm_settlement')
   assert {t['name']for t in conf['dynamicTools']}==names and conf['dynamicTools']==reg['tools']
   if 'thread_id' not in launch:
    assert (a/'infrastructure_error.json').exists();continue
   thread=launch['thread_id'];assert thread not in threads;threads.add(thread);assert launch['provider']=='openai' and launch['model']==launch['selected_model']==r['model']
   ev=[json.loads(v)for v in (a/'trajectory.jsonl').read_text().splitlines()];stages=[];cut=[];hashes=[]
   for n,t in enumerate(launch['turns']):
    phase=t['stage']; assert phase==('initial','supplement','advice')[n] and t['thread_id']==thread
    if n==2:
     assert receipt_edition and len(t['pages'])==1 and t['pages'][0]['path']=='desk/pilot/settlement_advice.png'
     pics=t['pages']
    else:
     pics=reg['case']['images'][phase];assert pics==t['pages'] and (len(pics)==42 if n==0 else len(pics)>0)
    payload={'threadId':thread,'effort':'medium','environments':[],'input':[]}
    for p in pics:
     path=(a if n==2 else f/'frozen/case'/phase)/p['path'];raw=path.read_bytes();assert digest(raw)==p['sha256'] and p['mime']=='image/png'
     i=8;tags=[]
     while i<len(raw):size=int.from_bytes(raw[i:i+4],'big');tags.append(raw[i+4:i+8]);i+=12+size
     assert i==len(raw) and tags[0]==b'IHDR' and tags[-1]==b'IEND' and set(tags[1:-1])=={b'IDAT'}
     payload['input'].append({'type':'image','detail':'high','url':'data:image/png;base64,'+base64.b64encode(raw).decode()})
    h=digest(json.dumps(payload,separators=(',',':'),sort_keys=True,ensure_ascii=False).encode())
    assert h==t['request_sha256'];hashes.append(h);stages.append(phase)
    if 'turn_id' in t:
     assert t['turn_id'] not in turns;turns.add(t['turn_id'])
    if n==1:
     cut=[e for e in ev if e['event']=='tool_response' and e['data']['tool']=='seal_initial' and e['data']['reply'].get('status')=='sealed']
     assert len(cut)==1 and cut[0]['data']['stage']=='initial' and cut[0]['time']<=launch['turns'][0]['ended_utc']<=t['sent_utc']
     assert (a/'checkpoint/pilot/sealed/receipt.json').is_file() and read(a/'checkpoint/pilot/sealed/receipt.json')==cut[0]['data']['reply']
     assert inventory(a/'checkpoint/pilot/sealed')==inventory(a/'desk/pilot/sealed')
   if not (a/'reward.json').exists():assert (a/'infrastructure_error.json').exists();continue
   assert a==f/r['evidence'] and read(a/'assessment_started.json')['desk']==inventory(a/'desk')
   if reg['case'].get('variant') in ('priority','receipt'):
    totals=read(a/'desk/pilot/ledger.json')
    check_balances(totals,ev)
   g=read(a/'reward.json');assert (g['score'],g['pass'])==(r['score'],r['passed']) and round(sum(g['components'].values()),2)==g['score']
   meta=read(a/'model.json');assert meta['turn_ids']==r['turn_ids'] and meta['thread_id']==thread==r['thread_id']
   sealed+=bool(r['sealed']);confirmed+=len(stages)
   refs={}
   for v in ('output.docx','notice.docx','ruling.docx','pilot/sealed/ruling.docx','pilot/authorized/ruling.docx','pilot/ledger.json','pilot/state.json'):
    target=a/'desk'/v;refs[v]=digest(target.read_bytes()) if target.is_file() else None
   rows_out.append({'model':r['model'],'rollout':r['rollout'],'thread':thread,'turns':r['turn_ids'],'observed_native_stages':stages,'requests_sha256':hashes,'seal_utc':cut[0]['time'] if cut else None,'score':g['score'],'reward_sha256':digest((a/'reward.json').read_bytes()),'documents_and_books':refs})
   if receipt_edition:rows_out[-1]['bank_advice']=advice_witness(a,profile,launch,ev,totals)
 return {'scope':'Independent reconstruction of registered native images, private-stage boundary, original editable files, receipts and single stored scores. No grader invoked.','registration_sha256':digest((f/'registration.json').read_bytes()),'slots':len(rows),'scored':len(rows_out),'image_requests_for_scored_slots':confirmed,'sealed':sealed,'valid_threads':len(rows_out),'all_threads':len(threads),'all_turns':len(turns),'attempts':attempt_total,'records':rows_out}
def check_balances(book,events):
 balances=dict(book['opening'])
 received=[e['data']['reply'] for e in events if e['event']=='tool_response'
           and e['data']['tool']=='post_permit' and e['data']['reply'].get('status')=='posted']
 assert len(received)==len(book['entries'])
 for index,(record,receipt) in enumerate(zip(book['entries'],received),1):
  source,target,units=record['source'],record['target'],record['units']
  before_from,before_to=balances[source],balances.get(target,0)
  assert (units>0 or (units==0 and record['kind']=='WAITLIST')) and before_from>=units and source!=target and receipt['receipt']==index==record['receipt']
  balances[source]=before_from-units;balances[target]=before_to+units
  assert (receipt['source_before'],receipt['source_after'],receipt['target_before'],receipt['target_after'])==(
      before_from,balances[source],before_to,balances[target]),'Live balance receipt does not reconcile'
 assert balances==book['balances'] and sum(balances.values())==sum(book['opening'].values())


def advice_witness(attempt,profile,launch,events,book):
 """Check the actual payment, private bank record, wire response and separately acknowledged PNG."""
 bank=attempt/'desk/pilot'
 if (attempt/'checkpoint').exists():
  for file in (attempt/'checkpoint').rglob('*'):
   if file.is_file():assert profile['notice'].encode() not in file.read_bytes()
 assert all(profile['notice'] not in json.dumps(t) for t in [launch['thread_start'],*launch['turns']])
 issued=[]
 for event in events:
  if event['event']!='tool_response':continue
  actual=event['data']
  assert 'settlement_advice' not in actual['reply']
  if not issued:
   assert profile['notice'] not in json.dumps(actual['reply'])
   assert all(line['voucher'] not in json.dumps(actual['reply']) for line in profile['lines'])
  if 'receipt_image' in actual:issued.append(event)
 assert len(issued)<=1
 observed=[t for t in launch['turns'] if t['stage']=='advice']
 if not issued:
  assert not observed and not (bank/'settlement_advice.png').exists() and not (bank/'settlement_advice.json').exists()
  return {'issued':False,'native_delivery':False}
 ev,=issued
 data=ev['data'];repl=data['reply'];meta=data['receipt_image']
 assert data['tool']=='post_permit' and data['stage']=='supplement' and repl['status']=='posted'
 advice=read(bank/'settlement_advice.json')
 assert advice=={'notice':profile['notice'],'lines':profile['lines'],'source_receipt':repl['receipt']}
 tx=book['entries'][repl['receipt']-1]
 assert (tx['receipt'],tx['kind'],tx['case_id'],tx['source'],tx['target'])==(repl['receipt'],'REBOOK','ASK-6A927','PERMIT-FREE','A-LEDGER')
 png=(bank/'settlement_advice.png').read_bytes()
 assert meta=={'path':'desk/pilot/settlement_advice.png','sha256':digest(png),'bytes':len(png),'mime':'image/png'}
 wire={'success':True,'contentItems':[{'type':'inputText','text':json.dumps(repl,ensure_ascii=False)}]}
 assert digest(json.dumps(wire,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())==data['wire_sha256']
 if observed:
  turn,=observed
  assert turn['pages'][0]['sha256']==digest(png) and ev['time']<=launch['turns'][1]['ended_utc']<=turn['sent_utc']
  assert all(e['data']['reply']['status']=='deferred' for e in events
             if e['time']>ev['time'] and e['event']=='tool_response' and e['data']['stage']=='supplement')
 else:assert launch['turns'][-1]['outcome']!='completed'
 return {'issued':True,'native_delivery':bool(observed),'notice':profile['notice'],'source_receipt':repl['receipt'],
         'issued_utc':ev['time'],'image_sha256':digest(png),'posted_senior_units':tx['units']}


if __name__=='__main__':
 import sys
 f=Path(sys.argv[1]);w=verify(f);(f/'independent_witness.json').write_text(json.dumps(w,indent=2)+'\n');print({k:v for k,v in w.items() if k!='records'})
