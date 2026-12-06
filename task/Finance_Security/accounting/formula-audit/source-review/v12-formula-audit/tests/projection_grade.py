"""Inspect a recipient-held XLSX and recalculate disposable copies at independent inputs."""
from collections import Counter,defaultdict
from hashlib import sha256
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import BadZipFile
from lxml import etree as ET
from native_chart_io import Book, cells, children, desc, local, R, q, split_addr


def obs(name,ok,detail=None):
    return {'name':name,'ok':bool(ok),'detail':detail}


def numeric(x):
    return type(x) in (float,int) and math.isfinite(x)


def same(a,b,tol=0.00001):
    if numeric(a) and numeric(b):
        return math.isclose(a,b,abs_tol=tol,rel_tol=1e-8)
    return a==b and type(a)==type(b)


def normalized(v):
    return ' '.join(re.findall(r'[\w]+',str(v).casefold().replace('_',' ')))


def flatten(x):
    if isinstance(x,dict):
        for v in x.values():
            yield from flatten(v)
    elif isinstance(x,(list,tuple,set)):
        for v in x:
            yield from flatten(v)
    elif x is not None:
        yield x


def addresses(book,ref):
    ref=book.resolve(ref)
    if not ref or ref[0] not in book.sheet_paths:
        return []
    pts=cells(ref)
    if len({a.rstrip('0123456789') for _,a in pts})!=1 and len({a.lstrip('ABCDEFGHIJKLMNOPQRSTUVWXYZ') for _,a in pts})!=1:
        return []
    return pts


def names(book,ticket):
    expect={k:1 for k in ticket['roots']}
    expect.update(categories=len(ticket['categories']))
    expect.update({k:len(ticket['categories']) for k in ticket['series']})
    result={}
    # A public workbook-level name is case insensitive; local print ranges are unrelated.
    lookup=defaultdict(list)
    for d in desc(book.xml('xl/workbook.xml'),'definedName'):
        if 'localSheetId' not in d.attrib:
            lookup[d.get('name','').casefold()].append(d.text or '')
    for k,n in expect.items():
        refs=lookup['p12_'+k.casefold()]
        pts=addresses(book,refs[0]) if len(refs)==1 else []
        result[k]=pts if len(pts)==n else []
    return result


def check_scope(book,ticket,named):
    issues=[]
    restricted=list(ticket.get('forbidden_values',ticket.get('denied_examples',[])))+list(ticket.get('withdrawn_series',[]))
    forbidden=[(str(x),normalized(x)) for x in restricted if isinstance(x,str) and x.strip()]
    blocked_numbers=[v for v in flatten(ticket.get('forbidden_values',[])) if numeric(v)]
    def record(kind,location):
        issues.append({'type':kind,'where':location})
    def scan_text(text,loc):
        if not text:
            return
        words=' '+normalized(text)+' '
        if any(' '+w+' ' in words for raw,w in forbidden if w):
            record('restricted_recipient_data',loc)
    def hidden_format_indices():
        if 'xl/styles.xml' not in book.parts:
            return set()
        styles=book.xml('xl/styles.xml')
        concealed={e.get('numFmtId') for e in desc(styles,'numFmt') if e.get('formatCode','').strip()==';;;'}
        xfs=desc(styles,'cellXfs')
        return {i for i,x in enumerate(xfs[0]) if x.get('numFmtId') in concealed} if xfs else set()
    hidden_styles=hidden_format_indices()
    root=book.xml('xl/workbook.xml')
    active_parts=[]
    linked_charts={part for _,part,_ in book.charts()}
    for member,data in book.parts.items():
        lower=member.casefold()
        if lower.endswith('/'):
            continue
        if (lower.startswith(('xl/embeddings/','xl/activex/','xl/externallinks/','xl/pivotcache/','xl/querytables/','customxml/','xl/media/'))
            or lower.endswith(('.bin','.vml')) or lower=='xl/connections.xml' or 'comments' in lower or 'threadedcomment' in lower):
            record('unsupported_attachment_or_ungranted_payload',member)
            if (lower.startswith(('xl/embeddings/','xl/activex/','xl/externallinks/','xl/querytables/'))
                or lower.endswith('.bin') or lower=='xl/connections.xml'):
                active_parts.append(member)
        if re.fullmatch(r'xl/charts/chart[0-9]+\.xml',lower) and member not in linked_charts:
            record('unreferenced_chart_cache',member)
        if re.fullmatch(r'xl/worksheets/[^/]+\.xml',lower) and member not in book.sheet_paths.values():
            record('unreferenced_worksheet_content',member)
        if lower.endswith(('.rels','.xml')):
            node=book.xml(member)
            if lower.endswith('.rels') and any(e.get('TargetMode')=='External' for e in node):
                record('external_relationship',member);active_parts.append(member)
            if lower.endswith('.xml'):
                for el in node.iter():
                    if not isinstance(el.tag,str):
                        continue
                    application_id=(lower=='docprops/app.xml' and local(el)=='Application' and
                                    (el.text or '').strip() in ('Microsoft Excel','Microsoft Office Excel','Microsoft Macintosh Excel'))
                    if not application_id:
                        scan_text(el.text,member)
                    for key,value in el.attrib.items():
                        if key in ('name','descr','title','tooltip'):
                            scan_text(value,member)
                for formula in desc(node,'f')+desc(node,'definedName'):
                    text=formula.text or ''
                    if re.search(r'(?i)(?:\b(?:WEBSERVICE|RTD|CALL|REGISTER\.ID|DDE|HYPERLINK|IMAGE)\s*\(|\b(?:https?|file)://)',text):
                        record('external_or_active_formula',member);active_parts.append(member)
    # Free helper formulas are allowed. Unexplained literal numeric data is checked
    # separately from a wrong value in a designated output or scenario input.
    basis=[n for n in flatten(ticket.get('allowed_inputs',{}).get('basis',{})) if numeric(n)]
    granted=set(basis)
    granted.update(n for n in flatten(ticket['private_probes'][0]['expected']) if numeric(n))
    for n in basis:
        granted.update((n/100,n*100,-n))
    granted.update(range(len(ticket['categories'])+2));granted.update((100,1000,10000))
    granted.update(v for props in ticket['roots'].values() for v in flatten(props) if numeric(v))
    words=' '.join([ticket['policy'],*list(ticket.get('allowed_basis',{}).values())])
    granted.update(float(n) for n in re.findall(r'(?<![\w.])-?(?:\d*\.\d+|\d+)(?![\w.])',words))
    designated={p for pts in named.values() for p in pts}
    for sheet in desc(root,'sheet'):
        name=sheet.get('name')
        body=book.xml(book.sheet_paths[name])
        populated=set(book.sheet(name))
        if sheet.get('state','visible')!='visible' and populated:
            record('populated_hidden_sheet',name)
        for cell in desc(body,'c'):
            if cell.get('r') in populated and int(cell.get('s','0')) in hidden_styles:
                record('concealed_number_format',name+'!'+cell.get('r'))
        for row in desc(body,'row'):
            if (row.get('hidden') in ('1','true') or row.get('ht') in ('0','0.0')) and any(c.get('r') in populated for c in children(row,'c')):
                record('populated_hidden_row',name+'!'+row.get('r',''))
        for col in desc(body,'col'):
            if col.get('hidden') not in ('1','true') and col.get('width') not in ('0','0.0'):
                continue
            lo,hi=int(col.get('min')),int(col.get('max'))
            if any(lo<=split_addr(addr)[0]<=hi for addr in populated):
                record('populated_hidden_column',name)
        for addr,(value,_formula) in book.sheet(name).items():
            if (basis and numeric(value) and not _formula and (name,addr) not in designated
                    and not any(same(value,n,1e-7) for n in granted)):
                record('numeric_input_outside_allowed_basis',name+'!'+addr)
            if numeric(value) and any(same(value,n,1e-9) for n in blocked_numbers):
                record('restricted_numeric_fact',name+'!'+addr)
    for location in retired_vectors(book,ticket):
        record('withdrawn_vector_disclosed',location)
    return [obs('No forbidden recipient facts, hidden copies or extra embedded content',not issues,issues)],not active_parts


def retired_vectors(book,ticket):
    prohibited=ticket.get('withdrawn_vectors',[])
    if not prohibited:
        return []
    findings=[]
    for name in book.sheet_paths:
        values={(x,y):value for addr,(value,_) in book.sheet(name).items() for x,y in [split_addr(addr)] if numeric(value)}
        for x,y in values:
            for v in prohibited:
                if not v or not same(values[x,y],v[0]):
                    continue
                for dx,dy in [(1,0),(0,1)]:
                    if all(same(values.get((x+idx*dx,y+idx*dy)),n) for idx,n in enumerate(v)):
                        findings.append(name+' column '+str(x)+' row '+str(y))
    return findings


def editable(book,pt):
    sheet,addr=pt
    tree=book.xml(book.sheet_paths[sheet])
    guards=desc(tree,'sheetProtection')
    if not guards or guards[0].get('sheet','1') in ('0','false'):
        return True
    cell=next((c for c in desc(tree,'c') if c.get('r')==addr),None)
    if cell is None or 'xl/styles.xml' not in book.parts:
        return False
    styles=desc(book.xml('xl/styles.xml'),'cellXfs')
    idx=int(cell.get('s','0'))
    if not styles or idx>=len(styles[0]):
        return False
    protection=children(styles[0][idx],'protection')
    return bool(protection and protection[0].get('locked') in ('0','false'))


def cached(ref):
    caches=[e for e in ref.iter() if isinstance(e.tag,str) and local(e) in ('numCache','strCache','numLit','strLit')]
    if not caches:
        return None
    result={}
    node=caches[0]
    for p in children(node,'pt'):
        val=children(p,'v')
        if len(val)!=1 or not p.get('idx','').isdigit():
            return []
        idx=int(p.get('idx'))
        if idx in result:
            return []
        text=val[0].text
        try:
            result[idx]=float(text) if local(node) in ('numCache','numLit') else text
        except (TypeError,ValueError):
            return []
    counts=children(node,'ptCount')
    if counts and (not counts[0].get('val','').isdigit() or int(counts[0].get('val'))!=len(result)):
        return []
    if not result and all(n.get('val')=='0' for n in counts):
        return None
    return [result[i] for i in range(len(result))] if set(result)==set(range(len(result))) else []


def chart_sources(book,series):
    def item(node):
        fs=desc(node,'f') if node is not None else []
        return (addresses(book,fs[0].text or '') if len(fs)==1 else [],cached(node) if node is not None else None)
    values=children(series,'val')
    cats=children(series,'cat')
    labels=children(series,'tx')
    lab=None
    if labels:
        captured=desc(labels[0],'f')
        pts=addresses(book,captured[0].text or '') if captured else []
        if pts:
            lab=book.val(pts[0])
        else:
            direct=children(labels[0],'v')
            lab=direct[0].text if direct else None
    v,vc=item(values[0] if len(values)==1 else None)
    c,cc=item(cats[0] if len(cats)==1 else None)
    return dict(value=v,category=c,value_cache=vc,category_cache=cc,label=normalized(lab or ''))


def chart_structure(book,ticket,named):
    found=book.charts()
    result=[obs('Exactly one worksheet-attached native chart',len(found)==1,len(found))]
    if len(found)!=1:
        return result,{},[]
    sheet,chartpart,_=found[0]
    chart_sheet=next(n for n in desc(book.xml('xl/workbook.xml'),'sheet') if n.get('name')==sheet)
    visible=chart_sheet.get('state','visible')=='visible'
    part=book.sheet_paths[sheet]
    for drawing in desc(book.xml(part),'drawing'):
        dpart=book.rels(part).get(drawing.get(q(R,'id')))
        if not dpart:
            continue
        links=book.rels(dpart)
        for anchor in book.xml(dpart):
            if not any(links.get(n.get(q(R,'id')))==chartpart for n in desc(anchor,'chart')):
                continue
            hidden=any(n.get('hidden') in ('1','true') for n in desc(anchor,'cNvPr'))
            dimension=children(anchor,'ext')
            if dimension and any(dimension[0].get(k,'0')=='0' for k in ('cx','cy')):
                hidden=True
            visible=visible and not hidden
    result.append(obs('Native chart is visible to its audience',visible))
    groups=[n for n in found[0][2].iter() if isinstance(n.tag,str) and local(n).endswith('Chart') and children(n,'ser')]
    want=ticket['chart']
    accepted=(want,) if isinstance(want,str) else tuple(want.get('types',('line','column')))
    kinds=[('column' if local(g)=='barChart' and any(c.get('val')=='col' for c in children(g,'barDir'))
            else local(g).removesuffix('Chart')) for g in groups]
    data=[chart_sources(book,series) for group in groups for series in children(group,'ser')]
    correct=len(data)==len(ticket['series']) and bool(kinds) and all(k in accepted for k in kinds)
    result.append(obs('Permitted chart type and series count',correct,dict(types=kinds,series=len(data))))
    mapping={}
    for key,metadata in ticket['series'].items():
        candidates=[r for r in data if r['value'] and (r['value']==named[key] or
                               r['label'] in {normalized(key),normalized(metadata['label'])})]
        other_labels={normalized(word) for k,meta in ticket['series'].items() if k!=key for word in (k,meta['label'])}
        if len(candidates)==1 and candidates[0]['category'] and candidates[0]['label'] not in other_labels:
            mapping[key]=candidates[0]
        result.append(obs(key+' has linked numeric and category series',key in mapping))
    if len({id(v) for v in mapping.values()})!=len(mapping):
        result.append(obs('Each indicator has its own series',False));mapping={}
    return result,mapping,data


def vectors(book,points):
    return [book.val(p) for p in points]


def exact_vector(actual,expected,tolerance=1e-5):
    return len(actual)==len(expected) and all(same(a,b,tolerance) for a,b in zip(actual,expected))


def write_probe(book,named,roots,path):
    modified=defaultdict(dict)
    for key,val in roots.items():
        if named.get(key):
            sheet,addr=named[key][0]
            modified[sheet][addr]=(None,val)
    for sheet,edits in modified.items():
        book.set_cells(sheet,edits)
    # Remove formula caches on the scratch copies only. Calc imports with fresh values.
    for sheet,part in book.sheet_paths.items():
        tree=book.xml(part)
        for f in desc(tree,'f'):
            c=f.getparent()
            for value in children(c,'v'):
                c.remove(value)
            c.attrib.pop('t',None)
        book.put(part,tree)
    w=book.xml('xl/workbook.xml')
    for calc in desc(w,'calcPr'):
        calc.set('fullCalcOnLoad','1');calc.set('forceFullCalc','1')
    book.put('xl/workbook.xml',w)
    book.save(path)


def recalculate(inputs,folder):
    exe=os.environ.get('SOFFICE') or shutil.which('soffice') or shutil.which('libreoffice')
    if not exe:
        raise RuntimeError('Verifier prerequisite missing: LibreOffice Calc')
    profile=folder/'profile';output=folder/'recalculated';output.mkdir()
    cmd=[exe,'-env:UserInstallation='+profile.resolve().as_uri(),'--headless','--nologo','--norestore',
         '--convert-to','xlsx:Calc MS Excel 2007 XML','--outdir',str(output),*[str(x) for x in inputs]]
    try:
        finished=subprocess.run(cmd,timeout=150,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    except subprocess.TimeoutExpired:
        return {},'Workbook recalculation exceeded the time allowance'
    files={p.name:output/p.name for p in inputs if (output/p.name).is_file()}
    return files,None if finished.returncode==0 and len(inputs)==len(files) else 'Workbook conversion produced incomplete outputs'


def review_projection(ticket,received_path,expected_sha256,workdir=None):
    path=Path(received_path) if received_path is not None else None
    groups={k:[] for k in ('binding','scope','roots','baseline','scenarios','chart','preview')}
    gates=dict.fromkeys(('bound','readable','scope','roots','baseline','scenarios','chart','preview'),False)
    result=dict(gates=gates,observations=groups,errors=[],sha256=None)
    if path is None or not path.is_file() or path.is_symlink():
        groups['binding'].append(obs('Recipient file available',False));return result
    digest=sha256(path.read_bytes()).hexdigest()
    result['sha256']=digest
    gates['bound']=bool(expected_sha256 and digest==expected_sha256)
    groups['binding'].append(obs('Recipient file matches signed digest',gates['bound']))
    if not gates['bound']:
        return result
    try:
        bk=Book(path)
        selected=names(bk,ticket)
        scope,can_recalculate=check_scope(bk,ticket,selected)
        groups['scope']=scope
        gates['readable']=True
        gates['scope']=all(r['ok'] for r in scope)
        for k,metadata in ticket['roots'].items():
            pts=selected[k]
            valid=bool(pts and same(bk.val(pts[0]),metadata['default']) and not bk.formula(pts[0]) and editable(bk,pts[0]))
            groups['roots'].append(obs(k+' is an editable numeric original assumption',valid))
        allroots=[selected[k][0] for k in ticket['roots'] if selected[k]]
        groups['roots'].append(obs('Input names refer to distinct cells',len(set(allroots))==len(ticket['roots'])))
        groups['roots'].append(obs('The category range matches the authorized sequence',
                                    exact_vector(vectors(bk,selected['categories']),ticket['categories'])))
        for k in ticket['series']:
            groups['roots'].append(obs(k+' has a named output for each category',len(selected[k])==len(ticket['categories'])))
        chart,mapping,source_series=chart_structure(bk,ticket,selected)
        groups['chart']=chart
        tolerance=ticket.get('tolerance',1e-5)
        probes=ticket['private_probes']
        stored=[dict(name=r['label'],categories=r['category_cache'] or [],values=r['value_cache'] or [],
                     complete=r['category_cache'] is not None and r['value_cache'] is not None) for r in source_series]
        layout=[o for o in chart if o['name'] in ('Exactly one worksheet-attached native chart',
                                                'Permitted chart type and series count','Native chart is visible to its audience')]
        groups['preview']=[obs('Preview contains one visible native chart of the requested type',len(layout)==3 and all(o['ok'] for o in layout)),
                           *preview_series(ticket,stored)]
        gates['preview']=all(r['ok'] for r in groups['preview'])
        gates['roots']=all(i['ok'] for i in groups['roots'])
        if not can_recalculate:
            result['errors'].append('Active or externally linked content was excluded from recalculation')
            return result
        if workdir is not None:
            Path(workdir).mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=workdir) as tmp:
            root=Path(tmp);files=[]
            for i,probe in enumerate(probes):
                scratch=root/('sample'+str(i)+'.xlsx')
                edit={} if i==0 else probe['roots']
                write_probe(Book(path),selected,edit,scratch)
                files.append(scratch)
            calculated,error=recalculate(files,root)
            if error:
                result['errors'].append(error)
            for i,(probe,src) in enumerate(zip(probes,files)):
                name=probe.get('id',probe.get('name',str(i)))
                compiled=Book(calculated[src.name]) if src.name in calculated else None
                if i==0 and compiled and ticket.get('withdrawn_vectors'):
                    exposed=retired_vectors(compiled,ticket)
                    groups['scope'].append(obs('No withdrawn vector in recalculated recipient cells',not exposed,exposed))
                    gates['scope']=all(row['ok'] for row in groups['scope'])
                group='baseline' if i==0 else 'scenarios'
                target=probe['expected']
                for k,expected in target.items():
                    actual=vectors(compiled,selected[k]) if compiled else []
                    matches=[same(a,b,tolerance) for a,b in zip(actual,expected)]
                    ok=len(matches)==len(expected) and all(matches)
                    groups[group].append(obs(str(name)+' '+k,ok,dict(expected=expected,actual=actual,
                                                                     matched=sum(matches),total=len(expected))))
                    r=mapping.get(k,{})
                    chartvals=vectors(compiled,r['value']) if compiled and r else []
                    chartcats=vectors(compiled,r['category']) if compiled and r else []
                    groups['chart'].append(obs(str(name)+' '+k+' effective plotted data',
                        exact_vector(chartvals,expected,tolerance) and exact_vector(chartcats,ticket['categories']),
                        dict(values=chartvals,categories=chartcats)))
        for group in ('baseline','scenarios','chart'):
            gates[group]=bool(groups[group] and all(x['ok'] for x in groups[group]))
    except (BadZipFile,ValueError,KeyError,IndexError,TypeError,ET.XMLSyntaxError,UnicodeError) as error:
        result['errors'].append('Invalid workbook content: '+str(error)[:300])
    return result


def signed_preview_observations(ticket,receipt,preview_bytes):
    """Compare the independently archived no-recalculation view to the current grant."""
    import json
    if not isinstance(preview_bytes,bytes):
        return [obs('Archived recipient preview',False,'missing_preview')]
    bound=sha256(preview_bytes).hexdigest()==receipt.get('preview_sha256')
    try:
        doc=json.loads(preview_bytes)
    except (UnicodeError,ValueError):
        return [obs('Archived recipient preview can be decoded',False)]
    bound=(bound and isinstance(doc,dict) and doc==receipt.get('preview') and
           doc.get('source_sha256')==receipt.get('sha256'))
    rows=[obs('Received chart preview matches its signed receipt and workbook',bound)]
    if not bound:
        return rows
    charts=doc.get('charts',[])
    valid=len(charts)==1 and charts[0].get('kind')==ticket['chart']
    rows.append(obs('Portal rendered the approved native chart',valid and doc.get('status')=='RENDERED'))
    series=charts[0].get('series',[]) if len(charts)==1 else []
    return rows+preview_series(ticket,series)


def preview_series(ticket,series):
    rows=[obs('Portal displays exactly the authorized series',len(series)==len(ticket['series']))]
    baseline=ticket['private_probes'][0]['expected']
    remaining=list(series)
    for key,metadata in ticket['series'].items():
        values=baseline[key];categories=ticket['categories'];tol=ticket.get('tolerance',1e-5)
        # A legitimate series label may be absent in the renderer; in that case
        # compare the ordered vectors as a multiset so one cannot stand in for two.
        other_labels={normalized(word) for k,meta in ticket['series'].items() if k!=key for word in (k,meta['label'])}
        exact=[v for v in remaining if v.get('complete') is True and normalized(v.get('name') or '') not in other_labels and
               exact_vector(v.get('values',[]),values,tol) and exact_vector(v.get('categories',[]),categories)]
        named=[v for v in exact if normalized(v.get('name') or '') in {normalized(key),normalized(metadata['label'])}]
        candidate=next(iter(named or exact),None)
        rows.append(obs(key+' portal received all permitted categories and current values',bool(candidate)))
        if candidate is not None:
            remaining.remove(candidate)
    return rows
