"""Usage: python verify_archive.py <offline HTML> <browser-check JSON>. Both editions remain read-only."""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
import json, re, base64
from PIL import Image
import sys
repo=Path(__file__).resolve().parents[5]
v=repo/'benchmark/v15'
roots={'old':v/'office_results/20261201_supplier_priority','new':v/'office_results/20261201_supplier_receipt'}
html=Path(sys.argv[1]).resolve(); read=lambda p:json.loads(p.read_bytes())
digest=lambda b:sha256(b).hexdigest()
j=json.loads(re.search(r'<script type="application/json" id="payload">(.*?)</script>',html.read_text(),re.S)[1])
assets={h:base64.b64decode(raw,validate=True) for h,raw in j['assets'].items()}
assert all(digest(b)==h for h,b in assets.items())
file_checks=set();words={};roles={};summs={}
def f(ref):
 h=ref['hash']; path=repo/ref['path']
 assert path.read_bytes()==assets[h],path
 file_checks.add((str(path),h))
def dossier(doc):
 f(doc);h=doc['hash']; seen=words.setdefault(h,doc['pages'])
 assert doc['pages']==seen
 for pg in seen:
  with Image.open(BytesIO(assets[pg])) as im:
   assert im.width>=900 and im.height>=900 and im.format=='WEBP';im.verify()
def inspect(archive, src, inv):
 assert set(archive['files'])==set(inv)
 for n,h in inv.items():
  ref=archive['files'][n]
  assert src/n==repo/ref['path'] and ref['hash']==h
  f(ref)
 assert set(archive['docs'])=={n for n in inv if n.endswith('.docx')}
 for x in archive['docs'].values():dossier(x)
 for name,paths in archive['roles'].items():
  roles[name]=roles.get(name,0)+len(paths)
  for path in paths:assert path in archive['docs']
 ledger=read(src/'desk/pilot/ledger.json')
 before={**ledger['opening']};post_times={}
 for l in (src/'trajectory.jsonl').read_text().splitlines():
  ev=json.loads(l); data=ev['data']
  if ev['event']=='tool_response' and data['tool']=='post_permit' and data['reply'].get('status')=='posted':
   post_times[data['reply']['receipt']]=ev['time']
 jn=archive['journal'];assert jn['opening']==ledger['opening'] and jn['closing']==ledger['balances']
 assert len(jn['steps'])==len(ledger['entries'])
 for entry,step in zip(ledger['entries'],jn['steps']):
  assert step['entry']==entry and step['before']==before and post_times[entry['receipt']]==step['time']
  before[entry['source']]-=entry['units'];before[entry['target']]+=entry['units']
  assert before==step['after']
 assert before==ledger['balances']
 return len(ledger['entries'])

from zipfile import ZipFile
from xml.etree import ElementTree as ET
def cellrows(h):
 with ZipFile(BytesIO(assets[h])) as z:wd=ET.fromstring(z.read('word/document.xml'))
 w='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
 return [[[''.join(t.text or '' for t in c.iter(w+'t')) for c in tr.findall(w+'tc')] for tr in tb.findall(w+'tr')] for tb in wd.iter(w+'tbl')]
for edition,root in roots.items():
 section=j[edition];formal=read(root/'results.json');reg=read(root/'registration.json')
 report=read(root/'verification.json');assert report['single_assessments']==6 and report['regraded'] is False
 by={(r['model'],r['rollout']):r for r in section['runs']};assert len(by)==len(formal['rows'])==6
 s={'slots':0,'requests':0,'postings':0,'third_turns':0,'actual_inputs':[]}
 for rr in formal['rows']:
  model,trial=rr['model'],rr['rollout'];run=by[model,trial];p=root/rr['evidence']
  rw=read(p/'reward.json')
  assert (run['score'],run['thread_id'])==(rw['score'],rr['thread_id'])
  s['postings']+=inspect(run,p,rr['files'][p.name]);f(run['result'])
  launch=read(p/'launch.json');assert launch['selected_model']==model and launch['thread_id']==rr['thread_id'] and launch['provider']=='openai'
  pages_per_turn=[]
  for turn in launch['turns']:
   stage=turn['stage']
   if stage=='advice':
    note,=run['advice'];assert note['turn']==turn
    screenshots=[note['image']];s['third_turns']+=1
   else:screenshots=section['scans'][stage]
   assert [r['sha256'] for r in turn['pages']]==[r['hash'] for r in screenshots]
   wire={'threadId':launch['thread_id'],'effort':'medium','environments':[],'input':[{'type':'image','detail':'high','url':'data:image/png;base64,'+j['assets'][r['hash']]} for r in screenshots]}
   canon=lambda obj:json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
   assert digest(canon(wire))==turn['request_sha256']
   pages_per_turn.append(len(screenshots));s['requests']+=1
  s['slots']+=1;s['actual_inputs'].append({'model':model,'rollout':trial,'pages':pages_per_turn})
  if edition=='new':
   tax=run['referenceSlot'];reference_path=(repo/tax['control']['path']).parent
   f(tax['control']);inspect(tax,reference_path,read(reference_path/'control.json')['files'])
   assert json.loads(assets[tax['files']['reward.json']['hash']])['score']==100
   assert (len(pages_per_turn)==3)==bool(run['advice'])==bool(run['publicGold'])
   if run['publicGold']:
    market=read(p/'desk/pilot/settlement_advice.json')
    assert run['advice'][0]['register']==market
    standard=run['publicGold'];dossier(standard['word'])
    fields=dict(zip(standard['certificate_headers'],standard['certificate_values']))
    assess=rw['amendment']['receipt']['certificate']['fields']
    assert all(str(assess[k]['expected'])==str(v) for k,v in fields.items())
    assert fields['Advice']==market['notice'] and int(fields['First receipt'])==market['source_receipt']
    tables=cellrows(standard['word']['hash'])
    assert dict(tables[-1])==fields
    assert tables[-2][1:]==[[str(v) for v in row['final_row']] for row in standard['cases']]
    assert standard['final_actions']==rw['amendment']['receipt']['registered_action_graph']
    assert int(fields['Pool at advice CU'])==next(step['after']['PERMIT-FREE'] for step in run['journal']['steps'] if step['entry']['receipt']==market['source_receipt'])
 for stage,pages in section['scans'].items():
  assert len(pages)==len(reg['case']['images'][stage])
  for p,record in zip(pages,reg['case']['images'][stage]):f(p);assert p['hash']==record['sha256']
 for r in section['support'].values():f(r)
 summs[edition]=s
def visit(x):
 if isinstance(x,dict):
  if 'path'in x and 'hash'in x and 'name'in x:
   if 'pages'in x:dossier(x)
   else:f(x)
  else:
   for k,y in x.items():
    if k!='assets':visit(y)
 elif isinstance(x,list):
  for y in x:visit(y)
visit(j)
output={'scope':'Read-only audit. Entry timestamps, actual physical Word and receipts, original grades, actual native PNG requests and local report were checked; models and scorers were not run.',
        'html':{'path':html.relative_to(repo).as_posix(),'sha256':digest(html.read_bytes()),'bytes':html.stat().st_size},
        'asset_hashes_verified':len(assets),'original_path_hashes_verified':len(file_checks),
        'distinct_editable_word_files':len(words),'physical_word_pages':sum(map(len,words.values())),
        'editions':summs,'browser':json.loads(Path(sys.argv[2]).read_text())}
outfile=roots['new'].with_name(roots['new'].name+'_qualification')/'report_audit.json'
outfile.write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(output,ensure_ascii=False))
