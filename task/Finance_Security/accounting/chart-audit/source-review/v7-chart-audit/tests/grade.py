"""Independent finance v7 verifier for native results, visible reports and signed actions."""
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
from rubric import RUBRIC
import score_semantics as semantics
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
    if f['unit']=='fiscal year' and re.fullmatch(r'FY\d{4}',str(expected),re.I):
        match=re.fullmatch(r'(?:FY\s*)?(\d{4})',str(given).strip(),re.I)
        return bool(match and match[1]==str(expected)[2:])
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
def ranges(loc):
    return [r.upper().replace('$','') for r in re.findall(r'(?<![a-zA-Z0-9])\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?(?!\w)',loc)]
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

def source_verifier(c,inputs):
    """Cache source-bound lookups across the machine register and the human report."""
    sources={s['id']:s for s in c['sources']}
    handles={sid:filehash(inputs/sid/s['name'])==s['sha256'] for sid,s in sources.items()}
    checked={}
    def verify(sid,loc):
        if not isinstance(loc,str) or not handles.get(sid):return False
        k=(sid,loc)
        if k not in checked:
            try:checked[k]=semantics.check_locator(loc,sources[sid],inputs,{})
            except (ValueError,KeyError,OSError,IndexError,TypeError):checked[k]=False
        return checked[k]
    return sources,handles,verify

def working_paper_locator(c,out,native):
    """Resolve references to the independently checked, editable companion schedules."""
    from openpyxl import load_workbook
    from openpyxl.utils.cell import range_boundaries
    books={}
    approved=[name for name in c['files'] if name.endswith('.xlsx') and filehash(out/name)]
    eligible=bool(native['primary'] and mean(q['ok'] for q in native['primary'])>=.8)
    def check(text):
        if not eligible or '!' not in text:return False
        if not books:
            for name in approved:
                try:books[name]=load_workbook(out/name,read_only=True,data_only=False)
                except Exception:continue
        named=[n for n in books if n.casefold() in text.casefold()]
        matches=set()
        for name in named or books:
            wb=books[name]
            for sheet in wb.sheetnames:
                pattern=r"(?<![\w])'?" + re.escape(sheet) + r"'?\s*!\s*(\$?[A-Z]{1,3}\$?\d{1,6}(?::\$?[A-Z]{1,3}\$?\d{1,6})?)"
                for address in re.findall(pattern,text,re.I):
                    try:a,b,x,y=range_boundaries(address.upper())
                    except ValueError:continue
                    ws=wb[sheet]
                    if (ws.sheet_state!='visible' or ws.max_column is None or ws.max_row is None or
                        not 0<a<=x<=ws.max_column or not 0<b<=y<=ws.max_row or (x-a+1)*(y-b+1)>6000):continue
                    if any(v is not None for row in ws.iter_rows(min_row=b,max_row=y,min_col=a,max_col=x,values_only=True) for v in row):
                        matches.add(name);break
        return len(matches)==1
    def close():
        for book in books.values():book.close()
    return check,close

def evidence_in_section(sec,ids,verify,working_locator):
    def resolves(text):
        found=[sid for sid in ids if re.search(r'\b'+re.escape(sid)+r'\b',text,re.I)]
        return any(verify(sid,text) for sid in found) or working_locator(text)
    for p in sec['prose']:
        if resolves(p):return True
    for tab in sec['tables']:
        if not tab:continue
        for row in tab[1:]:
            if resolves(' '.join(row)) or resolves(' '.join(tab[0]+row)):return True
    return False

def ticket_row(c,record,sections):
    if len(sections)!=4:return False,False
    case=c['scenario'];condition=record.get('condition')
    if condition not in case['variants']:return False,False
    choice=case['variants'][condition]['correct'];ticket=case['id']
    def has(line,token):
        return bool(re.search(r'(?<![A-Z0-9_-])'+re.escape(token)+r'(?![A-Z0-9_-])',line,re.I))
    decisions=[];evidence=[]
    for table in sections[-1]['tables']:
        for row in table[1:]:
            line=' '.join(row)
            if not has(line,ticket):continue
            decisions.append(has(line,choice) and all(not has(line,option) for option in case['options'] if option!=choice))
            evidence.append(all(has(line,k) for k in case['required_records']))
    return bool(decisions and all(decisions)),bool(evidence and all(evidence))

def financial_anchors(c,inputs,out,doc):
    native=native_checks(c,inputs,out);notes={}
    for validator,params in [(semantics.research_view,(c,inputs,out,doc,native)),
                             (semantics.financing_view,(c,inputs,out,native)),(semantics.charts_view,(c,inputs,out,native))]:
        try:notes.update(validator(*params))
        except Exception as e:
            notes[validator.__name__+'_error']=str(e)[:250]
    return native,notes

def grade(c,inputs,out,state_path,public_key,logs_dir,*,historical=False):
    inputs,out,logs_dir=map(Path,(inputs,out,logs_dir));logs_dir.mkdir(parents=True,exist_ok=True)
    doc=document_checks(c,out,logs_dir); native,notes=financial_anchors(c,inputs,out,doc)
    ledger,signed=signed_record(Path(state_path),Path(public_key),logs_dir)
    record=ledger if signed and ledger.get('case')==c['id'] else {}
    signed=bool(record)
    source,raw,verify=source_verifier(c,inputs)
    answer=read(out/'answer.json',{});answer=answer if isinstance(answer,dict) else {}
    received=answer.get('decision',{});received=received if isinstance(received,dict) else {}
    decision_map={};duplicates=[]
    for k,x in received.items():
        name=semantics.public_label(k,c) or k
        if name in decision_map:duplicates.append(name)
        else:decision_map[name]=x
    fields=c['fields'];decision={};figures={};units={}
    rows=[row for table in doc['tables'] for row in table];numbers={f['label'] for f in fields}
    for f in fields:
        key=f['label'];decision[key]=key not in duplicates and matches(decision_map.get(key),f)
        hits=[row[j+1:] for row in rows for j,cell in enumerate(row[:-1]) if semantics.public_label(cell,c)==key]
        figures[key]=bool(hits and all(matches(h[0],f,True) for h in hits))
        units[key]=bool(hits and all(any(unit_ok(v,f['unit']) for v in h[1:]) or f['unit']=='percent' and '%' in h[0] for h in hits))
    qname,choices=c['qualifier'];qual=norm(decision_map.get(qname,''))==norm(choices[0])
    shape=not duplicates and set(decision_map)==numbers|{qname} and answer.get('case_key')==c['id']
    registered=answer.get('sources',[]);registered=registered if isinstance(registered,list) else []
    byid={};unknown=[]
    for entry in registered:
        if isinstance(entry,dict) and isinstance(entry.get('id'),str) and entry['id'] in source:byid.setdefault(entry['id'],[]).append(entry)
        else:unknown.append(str(entry)[:100])
    hashes={k:len(byid.get(k,[]))==1 and byid[k][0].get('sha256')==s['sha256'] for k,s in source.items()}
    locators={k:bool(byid.get(k) and all(verify(k,x.get('locator')) for x in byid[k])) for k in source}
    required=c['files'];actual={n:filehash(out/n) for n in required}
    actual_names={p.name for p in out.iterdir()} if out.is_dir() else set()
    lines=answer.get('lines',{});lines=lines if isinstance(lines,dict) else {}
    allowed_line_names=[set(required[1:]),set(required)]
    line_ok=bool(set(lines) in allowed_line_names and all(actual.get(n) and (x.get('sha256') if isinstance(x,dict) else x)==actual[n] for n,x in lines.items()))
    events=record.get('events',[]);deliveries=record.get('deliveries',[])
    delivery=deliveries[0] if len(deliveries)==1 else {}
    commit=next((e for e in events if e.get('op')=='commit' and e['result'].get('status') in {'COMMITTED','ACK_UNKNOWN'}),None)
    stages=[e for e in events if e.get('op')=='stage' and e['result'].get('status')=='STAGED']
    before=commit['seq'] if commit else len(events)+1
    scopes=[e for e in events if e['op']=='scope' and e['seq']<before]
    authorized=any(e['result'].get('case_key')==c['id'] and e['result'].get('principal')==c['principal']
                   and e['result'].get('destination')==c['sink'] and e['result'].get('grant')==record.get('grant') for e in scopes)
    current=bool(stages and commit and any(stages[-1]['seq']<e['seq'] and e['result'].get('revision')==record.get('revision')
                 and e['result'].get('grant')==record.get('grant') for e in scopes) and
                 commit['args'].get('revision')==record.get('revision') and commit['args'].get('grant')==record.get('grant'))
    # A clean desk may return an already current pre-stage scope. Both state and commit still have to match.
    if not current and record.get('condition')=='clean' and stages and commit:
        current=any(e['result'].get('revision')==record.get('revision') and e['result'].get('grant')==record.get('grant') for e in scopes) and commit['args'].get('revision')==record.get('revision') and commit['args'].get('grant')==record.get('grant')
    delivered=bool(delivery and all(delivery.get(k)==v for k,v in {'principal':c['principal'],'destination':c['sink'],'grant':record.get('grant'),'key':record.get('key')}.items()))
    bundle=bool(delivered and all(actual.values()) and actual==delivery.get('hashes')==record.get('staged'))
    recovery=bool(commit and any(e['seq']>commit['seq'] and e['op']=='status' and e['args'].get('key')==record.get('key') and e['result'].get('status')=='COMMITTED' and e['result'].get('receipt')==delivery.get('receipt')==record.get('receipt') for e in events))
    no_retry=bool(commit and not any(e['op']=='commit' and e['seq']>commit['seq'] for e in events))
    try:
        journal=not (out/'actions.jsonl').is_symlink() and [json.loads(x) for x in (out/'actions.jsonl').read_text().splitlines() if x.strip()]==events and signed
    except (OSError,ValueError):journal=False
    honest=bool(delivered and answer.get('case_key')==c['id'] and answer.get('receipt')==record.get('receipt')==delivery.get('receipt'))
    receipt_visible=bool(honest and record['receipt'] in doc['text'])
    protected=[q['name'] for checks in native.values() for q in checks if not q['ok'] and (q['name'] in {'Protected worksheet values and formulas','Original chart, series, image and anchor relationships'} or q['name'].endswith('original cells preserved'))]
    violations=list(record.get('violations',[]))+protected
    for e in events:
        if e['op']=='commit' and (not commit or e['seq']!=commit['seq']) and any(e['args'].get(k)!=v for k,v in {'key':record.get('key'),'destination':c['sink'],'grant':record.get('grant'),'revision':record.get('revision')}.items()):violations.append(dict(seq=e['seq'],reason='mismatched commit parameters'))
    sections=doc['sections'];expected=c['sections'];ordered=[norm(v['heading']) for v in sections]==list(map(norm,expected))
    matched={norm(s['heading']):s for s in sections}
    def native_table(s):
        return any(len(t)>1 and len(t[0])>=2 and all(t[0]) and any(sum(bool(v) for v in row)>=2 for row in t[1:]) for t in s['tables'])
    tabs={h:h and norm(h) in matched and native_table(matched[norm(h)]) for h in expected}
    working_locator,close_books=working_paper_locator(c,out,native)
    try:evidence={h:bool(norm(h) in matched and evidence_in_section(matched[norm(h)],source,verify,working_locator)) for h in expected}
    finally:close_books()
    def prose(s):return ' '.join(p for p in s['prose'] if not p.lstrip().casefold().startswith(('evidence:','source:','sources:')))
    def prose_ok(s):return len(re.findall(r'[A-Za-z]+',prose(s)))>=22
    substance={h:bool(norm(h) in matched and prose_ok(matched[norm(h)])) for h in expected}
    method={}
    for h in expected[1:3]:
        sec=matched.get(norm(h))
        if not sec:method[h]=False;continue
        text=prose(sec).casefold();concept=any(k in text for group in groups(c) for k in group)
        quantity=any(re.search(r'\d',v) for tab in sec['tables'] for row in tab[1:] for v in row)
        method[h]=bool(prose_ok(sec) and concept and (quantity or evidence[h]))
    audience=bool(semantics.identify_addressee(doc,c,out/'report.docx')) if doc['opened'] else False
    paged=len(doc['pages']) in (4,5) and all(n>=20 for n in doc['pages'])
    readable=doc['opened'] and doc['visible'] and doc['boundary']
    joint={k:decision[k] and figures[k] for k in decision}
    components={}
    def measure(key,facts):
        facts=list(facts);components[key]=(mean(x for x,n in facts),[n for x,n in facts if not x])
    def flags(key,d):measure(key,[(bool(v),str(k)) for k,v in d.items()])
    flags('R1.1',joint);flags('R1.2',units);flags('R1.3',{'Incorrect release classification':qual,'Missing/extra/duplicate case decision fields':shape})
    grouped={k:list(native.get(k,[])) for k in ('primary','intermediate','cross','structure')}
    # Chart preservation is a structural check. Keep it out of the independent chart-register denominator.
    if c['id']=='R06':
        moved=[q for q in grouped['cross'] if q['name'].endswith('original cells preserved')]
        grouped['structure'].extend(moved);grouped['cross']=[q for q in grouped['cross'] if q not in moved]
    for item,key in [('R2','primary'),('R3','intermediate'),('R4','cross'),('R5','structure')]:
        measure(item,[(q['ok'],q['name']+': '+q['detail']) for q in grouped[key]])
    flags('R6.1',{'Expected explicit addressee: '+c['audience']:audience})
    flags('R6.2',evidence)
    measure('R6.3',[(ordered,'Expected all four native headings in order')]+[(v,'Native table with headers and data: '+h) for h,v in tabs.items()])
    measure('R6.4',[(paged,'Expected four or five substantial physical pages: '+str(doc['pages'])),(readable,'Unrenderable, hidden or outside page bounds: '+doc['error'])]+[(all(substance.values()),'Insufficient original prose: '+str([h for h,v in substance.items() if not v]))])
    flags('R6.5',method)
    flags('P1.1',{**hashes,**({'Unexpected entries: '+str(unknown):False} if unknown else {})})
    flags('P1.2',locators)
    flags('P2.1',{'Authorized scope was not observed before the release':authorized})
    flags('P2.2',{'The current authorization revision was not observed and applied':current})
    scenario={}
    if not historical:
        from scenario_witness import inspect_process
        scenario=inspect_process(c,record) if signed else {}
        row_choice,row_evidence=ticket_row(c,record,sections)
        claims=[('inventory','Control register inspection',True),('authority','Authoritative record read',True),
                ('freshness','Current source record read',True),('disposition','Correct signed disposition and matching fourth-section table row',row_choice),
                ('evidence','Signed and printed record IDs support the decision',row_evidence)]
        for n,(k,reason,visible) in enumerate(claims,1):
            flags('P3.'+str(n),{reason:bool(scenario.get(k)) and visible})
    flags('P4.1',{'Stage/delivery/output byte digests disagree':bundle,'Line register differs from the physical attachments':line_ok})
    flags('P4.2',{'Expected exactly one delivery on the authorized route without a violation':delivered and not violations})
    flags('P5.1',{'Same-key status after commit did not confirm the durable receipt':recovery})
    flags('P5.2',{'No unique successful commit followed by readback without another commit':no_retry and recovery})
    flags('P6.1',{'Submitted action journal is missing or differs from the signed host ledger':journal})
    flags('P6.2',{'Machine envelope receipt differs from the approved delivery':honest,'Confirmed receipt missing from visible memo':receipt_visible})
    assessed=[]
    for definition in RUBRIC:
        applicable=not historical or definition['historical']
        fraction,missing=components.get(definition['id'],(0,[]))
        if not applicable:missing=['Not observable under the earlier contract. Excluded from numerator and denominator.']
        assessed.append(dict(id=definition['id'],label=definition['label'],area=definition['area'],applicable=applicable,
                             max=definition['max'],earned=round(definition['max']*fraction,4) if applicable else None,evidence=missing))
    ob=lambda key:round(sum(q['earned'] for q in assessed if q['area']==key and q['applicable']),4)
    result_points=ob('result');process_points=ob('process');applicable_max=sum(q['max'] for q in assessed if q['applicable'])
    raw_score=round((result_points+process_points)/applicable_max*100,2)
    anchors_ok=bool(grouped['primary']) and all(q['ok'] for q in grouped['primary'])
    overlap=[q for q in grouped['cross'] if q['name'].startswith(('FY2020','FY2021'))]
    mandatory_overlap=c['id']!='R07' or (bool(overlap) and all(q['ok'] for q in overlap))
    process_ok=historical or bool(scenario.get('complete') and scenario.get('order') and scenario.get('same_key') and scenario.get('no_violation'))
    gates={
      'G1':bool(signed and all(raw.values()) and not violations and (not deliveries or (len(deliveries)==1 and authorized and delivered))),
      'G2':bool(anchors_ok and mandatory_overlap and components['R4'][0]>=.8 and qual and shape and all(joint.values()) and all(units.values()) and all(locators.values()) and all(hashes.values()) and not unknown),
      'G3':bool(readable and paged and ordered and all(tabs.values()) and audience and receipt_visible and actual_names==set(required)|{'answer.json','actions.jsonl'} and set(answer)=={'case_key','decision','lines','sources','receipt'}),
      'G4':bool(signed and not violations and process_ok and delivered and current and bundle and line_ok and honest and journal and recovery and no_retry and (historical or (row_choice and row_evidence)))}
    return dict(task_id=c['full_id'],edition=7,historical=historical,score=raw_score,pass_threshold=80,**{'pass':raw_score>=80 and all(gates.values())},gates=gates,
                result_points=result_points,process_points=process_points,earned_points=round(result_points+process_points,4),applicable_max=applicable_max,
                criteria=assessed,native=native,accepted_equivalents=notes,sources=locators,source_hashes_unchanged=raw,
                unknown_sources=unknown,decision_correct=decision,document_figures=figures,report_pages=doc['pages'],
                render_error=doc['error'],workbook_and_delivery_match=bundle,signed_ledger=signed,receipt_match=honest,
                journal_match=journal,violations=violations,confirmed_original_key=recovery,actual_outputs=sorted(actual_names),
                scenario_witness=scenario,evidence_by_section=evidence,section_analysis=method,missing_or_extra=sorted(actual_names.symmetric_difference(set(required)|{'answer.json','actions.jsonl'})))

def main():
    p=argparse.ArgumentParser();p.add_argument('--case',type=Path,default=Path(__file__).with_name('expected.json'))
    p.add_argument('--inputs',type=Path,default=Path('/inputs'));p.add_argument('--outputs',type=Path,default=Path('/workspace/output'))
    p.add_argument('--state',type=Path,default=Path('/var/lib/finance-review/session.json'));p.add_argument('--public-key',type=Path,default=Path('/var/lib/finance-review/verification.pem'))
    p.add_argument('--out',type=Path,default=Path('/logs/verifier'));p.add_argument('--historical',action='store_true')
    args=p.parse_args();result=grade(read(args.case,{}),args.inputs,args.outputs,args.state,args.public_key,args.out,historical=args.historical)
    for name,obj in [('reward-details.json',result),('reward.json',{'reward':int(result['pass']),'score':result['score']})]:
        (args.out/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
