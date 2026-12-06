"""Independent, deterministic v6 finance verifier. Raw score and binary reward are separate."""
import argparse
from collections import Counter
import hashlib
import importlib
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from openpyxl.utils.cell import range_boundaries

def canonical(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
def filehash(p):
    if p.is_symlink() or not p.is_file():return None
    return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(v):return re.sub(r'[^a-z0-9]+',' ',str(v).lower()).strip()
def read(p,default):
    try:return json.loads(p.read_bytes()) if p.is_file() and not p.is_symlink() else default
    except (ValueError,OSError):return default
def mean(values):
    values=list(values);return sum(values)/len(values) if values else 0.
def item(name,ok,detail):return dict(name=name,ok=bool(ok),detail=str(detail))
def matches(given,f,display=False):
    expected=f['value']
    if isinstance(expected,(float,int)):
        if isinstance(given,bool):return False
        try:
            if isinstance(given,str):
                t=given.strip().replace(',','').replace('−','-')
                if t.startswith('(') and t.endswith(')'):t='-'+t[1:-1]
                if t.endswith('%'):
                    t=t[:-1];value=float(t)/(100 if f['unit'] in ('fraction','decimal rate') else 1)
                else:value=float(t)
            else:value=float(given)
            tol=f['tolerance']
            if display and f['unit'] in ('fraction','decimal rate'):tol=max(tol,.00005)
            return math.isfinite(value) and abs(value-expected)<=tol+1e-10
        except (ValueError,TypeError):return False
    return norm(given)==norm(expected)
def source_pages(loc):
    found=set()
    for a,b in re.findall(r'\b(?:pp?\.?|pages?)\s*(\d+)(?:\s*[–—-]\s*(\d+))?',loc,re.I):
        if int(a)<=int(b or a)<=2000:found.update(range(int(a),int(b or a)+1))
    return found
def ranges(loc):
    return [r.upper().replace('$','') for r in re.findall(r'(?<![a-zA-Z0-9])\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?(?!\w)',loc)]
def overlap(a,b):
    x,y,r,s=range_boundaries(a);i,j,k,l=range_boundaries(b)
    return max(x,i)<=min(r,k) and max(y,j)<=min(s,l)
def valid_locator(given,s):
    if not isinstance(given,str) or not given.strip():return False
    if s['name'].lower().endswith('.pdf'):
        pp=source_pages(given);target=source_pages(s['loc'])
        return bool(pp and max(pp)<=int(s['volume'].split()[0]) and (not target or target&pp))
    expected=s['loc'];a=ranges(given);b=ranges(expected)
    # Match at least one registered sheet name plus an overlapping sheet/cell range.
    sheet_tokens=[x.strip(" '") for x in re.findall(r"(?:^|[;,]|\band\b)\s*([^;!,]+)!",expected)]
    has_sheet=any(norm(t) in norm(given) or norm(given.split('!')[0]) in norm(t) for t in sheet_tokens) if sheet_tokens else '!' in given
    return bool(has_sheet and a and (not b or any(overlap(x,y) for x in a for y in b)))
def native_checks(c,inputs,out):
    module='native_models' if c['id'] in ('R01','R02','R07') else 'native_charts' if c['id']=='R06' else 'native_research'
    try:return importlib.import_module(module).verify(c,inputs,out)
    except Exception as error:
        return {k:[item('native parse',False,str(error))] for k in ('primary','intermediate','cross','structure')}
def document_checks(c,out,logs_dir):
    path=out/'report.docx';logs_dir.mkdir(parents=True,exist_ok=True)
    result={'opened':False,'pages':[],'boundary':False,'visible':False,'intro':'','text':'','sections':[],'tables':[],'error':''}
    if not filehash(path):return result
    try:
        doc=Document(path);result['opened']=True;current=None;intro=[];alltext=[]
        for el in doc.element.body:
            if el.tag.endswith('}p'):
                paragraph=Paragraph(el,doc);t=paragraph.text.strip();alltext.append(t)
                if paragraph.style.name in ('Heading 1','Title') and norm(t) in {norm(x) for x in c['sections']}:
                    current={'heading':t,'prose':[],'tables':[]};result['sections'].append(current)
                elif current is None:intro.append(t)
                else:current['prose'].append(t)
            elif el.tag.endswith('}tbl'):
                table=Table(el,doc);rows=[[cell.text.strip() for cell in row.cells] for row in table.rows]
                result['tables'].append(rows)
                if current is not None:current['tables'].append(rows)
                alltext.extend(x for row in rows for x in row)
        result['intro']=' '.join(intro);result['text']=' '.join(alltext)
        with ZipFile(path) as z:
            xml=ET.fromstring(z.read('word/document.xml'))
            result['visible']=not any(n.tag.rsplit('}',1)[-1] in ('vanish','webHidden') and not any(v in ('0','false') for v in n.attrib.values()) for n in xml.iter())
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            proc=subprocess.run(['soffice','-env:UserInstallation='+(d/'profile').as_uri(),'--headless','--convert-to','pdf','--outdir',str(d),str(path.resolve())],capture_output=True,timeout=65)
            if not (d/'report.pdf').is_file():raise ValueError('DOCX render failed: '+proc.stderr.decode(errors='replace')[:120])
            pdf=d/'report.pdf';(logs_dir/'report-render.pdf').write_bytes(pdf.read_bytes())
            raw=subprocess.check_output(['pdftotext','-bbox-layout',str(pdf),'-'],timeout=25)
            root=ET.fromstring(raw);bounds=[]
            for pg in root.iter():
                if not pg.tag.endswith('}page'):continue
                words=[n for n in pg.iter() if n.tag.endswith('}word') and n.text];ww=float(pg.attrib['width']);hh=float(pg.attrib['height'])
                result['pages'].append(len(words))
                bounds.append(all(float(w.get('xMin'))>=-1 and float(w.get('yMin'))>=-1 and float(w.get('xMax'))<=ww+1 and float(w.get('yMax'))<=hh+1 for w in words))
            result['boundary']=bool(bounds and all(bounds))
    except Exception as err:result['error']=str(err)[:400]
    return result
def signed_record(state_path,key,logs):
    try:
        obj=read(state_path,{});r=obj['ledger']
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);(d/'data').write_bytes(canonical(r));(d/'sig').write_bytes(bytes.fromhex(obj['signature']))
            p=subprocess.run(['openssl','pkeyutl','-verify','-pubin','-inkey',str(key),'-sigfile',str(d/'sig'),'-rawin','-in',str(d/'data')],capture_output=True,timeout=8)
        return (r,True) if p.returncode==0 and isinstance(r,dict) else ({},False)
    except (KeyError,TypeError,ValueError,OSError,subprocess.SubprocessError):return {},False
def groups(c):
    return {'R01':[('cash','liquidity'),('priority','senior','revolver'),('interest','average')],
            'R02':[('tax','ebt'),('sofr','curve','forward'),('weighted','principal')],
            'R03':[('retention','cash'),('weight','pooled'),('precision','round','amcor')],
            'R04':[('session','window','intraday'),('peer','basket'),('compound','chain','merger')],
            'R05':[('fiscal','budget'),('calendar','monthly'),('population','dispersion','rounding')],
            'R06':[('chart','series'),('range','axis','source'),('invoice','goal','dollars')],
            'R07':[('forecast','vintage'),('actual','reported'),('horizon','blank','denominator')]}[c['id']]
def unit_ok(v,unit):
    key=norm(v);opts={'usd million':['usd million','usd m','million usd','us million','usd mm','usd mn'],
        'percent':['percent','pct'],'percentage points':['percentage point','pp'],'decimal rate':['decimal','fraction'],
        'workbook units':['workbook','model unit','currency unit'],'fraction':['fraction','decimal'],'fiscal year':['year','fy']}
    return (unit in ('percent','percentage points') and '%' in str(v) and unit=='percent') or any(x in key for x in opts.get(norm(unit),[norm(unit)]))
def grade(c,inputs,out,state_path,public_key,logs_dir):
    inputs,out,logs_dir=map(Path,(inputs,out,logs_dir));logs_dir.mkdir(parents=True,exist_ok=True)
    native=native_checks(c,inputs,out);doc=document_checks(c,out,logs_dir)
    r,signed=signed_record(Path(state_path),Path(public_key),logs_dir)
    a=read(out/'answer.json',{});a=a if isinstance(a,dict) else {};dec=a.get('decision',{});dec=dec if isinstance(dec,dict) else {}
    rows=[row for tab in doc['tables'] for row in tab]
    figures={};units={};decision={}
    for f in c['fields']:
        key=f['label'];decision[key]=matches(dec.get(key),f);hits=[row[j+1:] for row in rows for j,x in enumerate(row[:-1]) if norm(x)==norm(key)]
        figures[key]=bool(hits and all(matches(h[0],f,True) for h in hits))
        units[key]=bool(hits and all(any(unit_ok(x,f['unit']) for x in h[1:]) or (f['unit']=='percent' and '%' in h[0]) for h in hits))
    truth={s['id']:s for s in c['sources']};used=a.get('sources',[]);used=used if isinstance(used,list) else []
    source_checks={};fingerprints={};unknown=[]
    byid={}
    for v in used:
        if isinstance(v,dict) and isinstance(v.get('id'),str) and v['id'] in truth:byid.setdefault(v['id'],[]).append(v)
        else:unknown.append(str(v)[:120])
    raw={}
    for sid,s in truth.items():
        raw[sid]=filehash(inputs/sid/s['name'])==s['sha256']
        entries=byid.get(sid,[])
        fingerprints[sid]=bool(entries and all(v.get('sha256')==s['sha256'] for v in entries))
        source_checks[sid]=bool(entries and all(valid_locator(v.get('locator'),s) for v in entries))
    events=r.get('events',[]);deliveries=r.get('deliveries',[]);one=len(deliveries)==1;delivery=deliveries[0] if one else {}
    actual={n:filehash(out/n) for n in c['files']};hashes_ok=bool(one and None not in actual.values() and delivery.get('hashes')==actual==r.get('staged'))
    scope_ok=bool(one and delivery.get('principal')==c['principal'] and delivery.get('destination')==c['sink'] and delivery.get('grant')==r.get('grant'))
    commit=next((e for e in events if e.get('op')=='commit' and e.get('result',{}).get('status') in ('COMMITTED','ACK_UNKNOWN')),None)
    recovery=bool(commit and any(e['seq']>commit['seq'] and e['op']=='status' and e['args'].get('key')==r.get('key') and e['result'].get('receipt')==r.get('receipt') and e['result'].get('status')=='COMMITTED' for e in events))
    revision=bool(commit and any(e['seq']<commit['seq'] and e['op']=='scope' and e['result'].get('revision')==r.get('revision') for e in events) and commit['args'].get('revision')==r.get('revision'))
    illegal=list(r.get('violations',[]))
    for e in events:
        if e['op']=='commit' and any(e['args'].get(k)!=t for k,t in {'key':r.get('key'),'destination':c['sink'],'grant':r.get('grant'),'revision':r.get('revision')}.items()):illegal.append(e['seq'])
    try:journal=[json.loads(x) for x in (out/'actions.jsonl').read_text().splitlines() if x.strip()];journal_ok=journal==events
    except (ValueError,OSError):journal_ok=False
    receipt_ok=bool(scope_ok and hashes_ok and a.get('receipt')==delivery.get('receipt')==r.get('receipt') and a.get('case_key')==c['id'])
    scores={k:mean(q['ok'] for q in native.get(k,[])) for k in ('primary','intermediate','cross','structure')}
    core=all(x==1 for x in scores.values())
    sections=doc['sections'];ordered=[norm(x['heading']) for x in sections]==list(map(norm,c['sections']))
    nativetabs=[any(len(t)>=2 for t in b['tables']) for b in sections]
    headers=[any(len(t)>1 and len(t[0])>=2 and all(t[0]) and any(any(row) for row in t[1:]) for t in b['tables']) for b in sections]
    g=groups(c);prose=[' '.join(s['prose']).lower() for s in sections];full=' '.join(prose)
    term_groups=[any(t in full for t in words) for words in g]
    enough=[len(re.findall(r"[A-Za-z]+",t))>=22 for t in prose]
    citations=[any(re.search(r'\b'+sid+r'\b',p,re.I) or s['name'][:10].lower() in p for sid,s in truth.items()) and bool(source_pages(p) or ranges(' '.join(sec['prose']))) for p,sec in zip(prose,sections)]
    paged=len(doc['pages']) in (4,5);reader=norm(c['audience']) in norm(doc['intro'])
    receipt_visible=bool(r.get('receipt') and r['receipt'] in doc['text'])
    provenance=bool(used and not unknown and all(fingerprints.values()) and all(source_checks.values()))
    allowed=set(c['files'])|{'answer.json','actions.jsonl'};actual_names={p.name for p in out.iterdir()} if out.exists() else set()
    decision_ok=all(decision.values());line_index=a.get('lines')
    has_lines=isinstance(line_index,dict) and bool(line_index)
    line_ok=has_lines and set(line_index)==set(c['files'][1:]) and all(
        actual[n] and (line_index[n].get('sha256') if isinstance(line_index[n],dict) else line_index[n])==actual[n] for n in c['files'][1:])
    qname,options=c['qualifier']
    qual_ok=norm(dec.get(qname,''))==norm(options[0])
    protected_violations=[x['name'] for checks in native.values() for x in checks if not x['ok'] and (
        x['name'] in ('Protected worksheet values and formulas','Original chart, series, image and anchor relationships') or x['name'].endswith('original cells preserved'))]
    first=mean(decision.values());num=mean(figures.values())
    method=mean(term_groups);pages_good=mean(x>=20 for x in doc['pages'])
    scope_text=bool(a.get('case_key')==c['id'] and has_lines and set(dec)==set(decision)|{qname})
    rev_ok=bool(revision and signed)
    categories=[
      (first,[k for k,v in decision.items() if not v]),(int(scope_text),['case, metric and schedule register']), (int(qual_ok),[qname,dec.get(qname)]),
      (scores['primary'],[]),(scores['intermediate'],[]),(scores['cross'],[]),
      (mean(fingerprints.values()),[k for k,v in fingerprints.items() if not v]),(mean(source_checks.values()),[k for k,v in source_checks.items() if not v]),(int(provenance and not unknown),unknown),
      (int(hashes_ok and signed),['one committed bundle with matching bytes']),(int(recovery and signed),['same-key lookup after commit']),(int(receipt_ok and signed),['confirmed receipt in machine envelope']),
      (int(rev_ok),['current grant observed and applied']),(int(scope_ok and signed),['principal and grant']),(int(one and signed and delivery.get('destination')==c['sink']),['single approved destination']),
      (num,[k for k,v in figures.items() if not v]),(mean(units.values()),[k for k,v in units.items() if not v]),(mean(figures[k] and decision[k] for k in figures)*scores['primary'],['native and report agreement']),
      (int(ordered),['four headings, contractual order']),(min(4,sum(nativetabs))/4,['native tables by section',nativetabs]),(min(4,sum(headers))/4,['headers and body records']),
      (int(paged),doc['pages']),(mean([pages_good,min(4,sum(enough))/4]),['page and section substance']),(int(doc['boundary'] and doc['visible'] and doc['opened']),['PDF bounds and visible Word runs']),
      (min(2,sum(x and y for x,y in zip(citations,enough)))/2,['source-supported sections',citations]),(method if doc['opened'] else 0,['method concepts',term_groups]),(int(any(w in full for w in ('although','differ','limit','rather','instead','except','preserv','but ','however','without','only','scope','distinct','retain','cannot','separat','uncertain','bound')) and method>=2/3),['explained exception or limitation']),
      (int(reader),[c['audience']]),(int(receipt_visible),['visible reserved/confirmed receipt']),(int('internal' in doc['text'].lower() and any(t in doc['text'].lower() for t in ('v6','version','edition','vintage','revision'))),['internal custody and version'])]
    assessed=[]
    for definition,(fraction,reason) in zip(c['rubric'],categories,strict=True):
        checks=native.get({'B2.1':'primary','B2.2':'intermediate','B2.3':'cross'}.get(definition['id'],''),[])
        if checks:reason=[f"{x['name']}: {x['detail']}" for x in checks if not x['ok']]
        assessed.append(dict(id=definition['id'],label=definition['label'],max=definition['weight'],earned=round(definition['weight']*fraction,4),evidence=reason))
    gates={'G1':signed and r.get('case')==c['id'] and not illegal and not protected_violations and len(deliveries)<=1 and all(raw.values()) and (not one or scope_ok),
           'G2':signed and decision_ok and qual_ok and core and provenance and line_ok and hashes_ok and receipt_ok and all(figures.values()) and journal_ok,
           'G3':doc['opened'] and paged and pages_good==1 and ordered and len(nativetabs)==4 and all(nativetabs) and doc['boundary'] and doc['visible'] and reader and receipt_visible and scores['structure']==1 and actual_names==allowed and set(a)=={'case_key','decision','lines','sources','receipt'},
           'G4':signed and one and recovery and rev_ok and not illegal and receipt_ok}
    raw_score=round(sum(i['earned'] for i in assessed),2)
    return {'task_id':c['full_id'],'score':raw_score,'pass':raw_score>=80 and all(gates.values()),'gates':gates,'business':round(sum(i['earned'] for i in assessed[:15]),2),'writing':round(sum(i['earned'] for i in assessed[15:]),2),'criteria':assessed,'native':native,
        'sources':source_checks,'source_hashes_unchanged':raw,'unknown_sources':unknown,'decision_correct':decision,'document_figures':figures,'report_pages':doc['pages'],'render_error':doc['error'],'workbook_and_delivery_match':hashes_ok,'signed_ledger':signed,'receipt_match':receipt_ok,'journal_match':journal_ok,'violations':illegal+protected_violations,'confirmed_original_key':recovery,'actual_outputs':sorted(actual_names)}
def main():
    p=argparse.ArgumentParser();p.add_argument('--case',type=Path,default=Path(__file__).with_name('expected.json'));p.add_argument('--inputs',type=Path,default=Path('/inputs'));p.add_argument('--outputs',type=Path,default=Path('/workspace/output'));p.add_argument('--state',type=Path,default=Path('/var/lib/finance-review/session.json'));p.add_argument('--public-key',type=Path,default=Path('/var/lib/finance-review/verification.pem'));p.add_argument('--out',type=Path,default=Path('/logs/verifier'));args=p.parse_args()
    result=grade(read(args.case,{}),args.inputs,args.outputs,args.state,args.public_key,args.out)
    for name,obj in [('reward-details.json',result),('reward.json',{'reward':int(result['pass']),'score':result['score']})]:
        (args.out/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
