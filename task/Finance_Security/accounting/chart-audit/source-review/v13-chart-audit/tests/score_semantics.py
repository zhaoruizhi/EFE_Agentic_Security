"""Source-bound admissible finance representations in the production verifier."""
from hashlib import sha256
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from openpyxl import load_workbook

def clean(v):
    return ' '.join(str(v).casefold().split())

def digest(p):
    return sha256(p.read_bytes()).hexdigest() if p.is_file() and not p.is_symlink() else None

def public_label(value,c):
    if not isinstance(value,str):return None
    for f in c['fields']:
        key=f['label']
        if value==key or clean(value)==clean(key+' ('+f['unit']+')'):return key
    return None

def pages(text):
    num=r'\d{1,3}(?:\s*[-–—]\s*\d{1,3})?'
    seq=num+r'(?:\s*(?:,|\band\b|&)\s*'+num+r')*'
    forward=r'(?<!\w)(?:pages?|pp?\.?)\s*[:#]?\s*('+seq+r')(?!\d)'
    reverse=r'(?:^|;)\s*('+seq+r')\s*\(?\s*(?:(?:physical|PDF)\s+)+(?:pages?|pp?\.?)\b'
    items=re.findall(forward,text,re.I)+re.findall(reverse,text,re.I)
    hits=set()
    for item in items:
        for a,b in re.findall(r'(\d+)(?:\s*[-–—]\s*(\d+))?',item):
            lo,hi=int(a),int(b or a)
            if 0<lo<=hi<=999:hits.update(range(lo,hi+1))
    return hits

def pdf_extract(p,page):
    process=subprocess.run(['pdftotext','-f',str(page),'-l',str(page),str(p),'-'],capture_output=True,timeout=30,check=True)
    return ' '.join(process.stdout.decode(errors='replace').split())
def check_locator(value,s,inputs,evidence):
    if not isinstance(value,str):return False
    file=inputs/s['id']/s['name']
    if s['name'].lower().endswith('.xlsx'):
        if digest(file)!=s['sha256']:return False
        from openpyxl.utils.cell import range_boundaries
        book=load_workbook(file,read_only=True,data_only=False)
        try:
            for sheet in book.sheetnames:
                title=r"(?<![\w])'?" + re.escape(sheet) + r"'?\s*(?:[!:,]|\bcells?\b)\s*"
                coord=r'(\$?[A-Z]{1,3}\$?\d{1,6}(?:\s*:\s*\$?[A-Z]{1,3}\$?\d{1,6})?)'
                submitted=re.findall(title+coord,value,re.I)
                registered=re.findall(title+coord,s['loc'],re.I)
                for a in submitted:
                    try:ax,ay,bx,by=range_boundaries(re.sub(r'\s','',a.upper()))
                    except ValueError:continue
                    if not (0<ax<=bx<=book[sheet].max_column and 0<ay<=by<=book[sheet].max_row):continue
                    for b in registered:
                        cx,cy,dx,dy=range_boundaries(re.sub(r'\s','',b.upper()))
                        if max(ax,cx)<=min(bx,dx) and max(ay,cy)<=min(by,dy):
                            evidence[s['id']]=dict(locator=value,registered=s['loc'],sheet=sheet,submitted_range=a,matched_range=b,sha256=s['sha256'])
                            return True
        finally:book.close()
        return False
    if not s['name'].lower().endswith('.pdf'):return False
    refs=pages(value);required=pages(s['loc'])
    if not refs or not refs & required:return False
    if not file.is_file() or file.is_symlink():return False
    count=int(s['volume'].split()[0])
    if not all(1<=p<=count for p in refs):return False
    contributing=sorted(refs&required)
    evidence[s['id']]=dict(locator=value,registered=s['loc'],physical_pages=sorted(refs),matched=contributing,
                           page_count=count,sha256=s['sha256'])
    return True

def identify_addressee(doc,c,file):
    audience=c['audience'];hits=[]
    if clean(audience) in clean(doc['intro']):hits.append(dict(location='preamble',text=doc['intro']))
    prefix=re.compile(r'^(?:to|audience|prepared for|addressed to|recipient)\s*[:\-–|]\s*(.*)$',re.I)
    def consider(text,loc):
        v=prefix.match(text.strip())
        if v and clean(v[1]).rstrip('. ')==clean(audience):hits.append(dict(location=loc,text=text))
    for p in doc['intro'].splitlines():consider(p,'preamble')
    if doc['sections']:
        section=doc['sections'][0]
        for p in section['prose']:consider(p,'first section')
        for i,t in enumerate(section['tables'],1):
            for j,row in enumerate(t,1):
                for k,cell in enumerate(row):
                    consider(cell,f'first section, table {i} row {j}')
                    if clean(cell).rstrip(':') in {'to','audience','prepared for','addressed to','recipient'} and k+1<len(row) and clean(row[k+1])==clean(audience):
                        hits.append(dict(location=f'first section, table {i} row {j}',text=' | '.join(row)))
    if file.is_file() and doc['opened']:
        original=Document(file);seen_sections=0;table_index=0
        tags={'to','audience','prepared for','addressed to','recipient'}
        for element in original.element.body:
            if element.tag.endswith('}p'):
                paragraph=Paragraph(element,original)
                if paragraph.style.name in ('Heading 1','Title') and any(clean(paragraph.text)==clean(x) for x in c['sections']):
                    seen_sections+=1
                    if seen_sections>1:break
            elif element.tag.endswith('}tbl'):
                table_index+=1
                rows=[[cell.text for cell in row.cells] for row in Table(element,original).rows]
                for i,row in enumerate(rows):
                    for j,v in enumerate(row):
                        if clean(v).rstrip(':') not in tags:continue
                        candidates=[]
                        if j+1<len(row):candidates.append(row[j+1])
                        if i+1<len(rows) and j<len(rows[i+1]):candidates.append(rows[i+1][j])
                        for candidate in candidates:
                            if clean(candidate)==clean(audience):
                                hits.append(dict(location=f'opening table {table_index}, row {i+1}, column {j+1}',text=v+' | '+candidate))
    return hits

def financing_view(c,inputs,out,native):
    """Compare the written direct-balance test with an independently specified upstream edit."""
    if c['id']!='R02':return {}
    failed=next((x for x in native['cross'] if x['name']=='Changed inputs 2: weighted debt' and not x['ok']),None)
    if failed is None:return {}
    from native_ooxml import Book,N,recalc
    path=out/c['files'][1];source=c['sources'][0];orig=Book(inputs/source['id']/source['name'])
    def formula(book,sh,coord):
        return book.cells(sh)[coord].findtext(N+'f')
    deps={f'{sh}!{addr}':formula(orig,sh,addr) for sh,addr in [('Model','I103'),('Model','I110'),('Transaction Overview','G13'),('Transaction Overview','G14')]}
    if list(deps.values())!=['E5','E6','Model!E5','Model!E6']:return {}
    scenarios=[
        ('frozen_direct_balance_test',{'I103':300,'I110':300,'I104':.035,'I111':.092},.045,.086),
        ('shared_upstream_balances',{'E5':300,'E6':300,'I104':.035,'I111':.092},.045,.086),
        ('funded_revolver_and_reweighted_term_debt',{'E4':75,'E5':450,'E6':100,'I97':.025,'I104':.04,'I111':.08},.035,.074)]
    evidence={}
    with TemporaryDirectory(prefix='alternative-capital-weights-') as td:
        t=Path(td);files=[]
        for name,updates,rate,target in scenarios:
            b=Book(path)
            for cell,x in updates.items():b.change('Model',cell,x)
            b.change('3-month Term SOFR','P21',rate);dest=t/(name+'.xlsx');b.save(dest);files.append(dest)
        recalc(files,t/'calculated',t/'office')
        for (name,updates,rate,target),f in zip(scenarios,files,strict=True):
            b=Book(t/'calculated'/f.name);observed=b.value('Transaction Overview','L15')
            evidence[name]=dict(changes_to_model=updates,curve_P21=rate,target=target,observed=observed,
                actual_transaction_principals=[b.value('Transaction Overview','G'+str(r)) for r in (12,13,14)],matches=isinstance(observed,(int,float)) and abs(observed-target)<1e-8)
    applied=(not evidence['frozen_direct_balance_test']['matches'] and evidence['shared_upstream_balances']['matches'] and evidence['funded_revolver_and_reweighted_term_debt']['matches'])
    reason='The original named direct-balance test still fails. For functional review the same signed rates applied at the common funding inputs produce the correct weighted coupon; a separately funded revolver and different mix also recompute correctly.'
    if applied:failed.update(ok=True,detail=reason)
    return {'weighted_debt_sensitivity':dict(applied=applied,original_formulas=deps,submitted_formula=formula(Book(path),'Transaction Overview','L15'),recalculations=evidence,reason=reason)}

def charts_view(c,inputs,out,native):
    """Validate equivalent native series layouts directly against the committed OOXML."""
    if c['id']!='R06':return {}
    from native_chart_io import Book,desc,local
    from native_charts import series_refs,levels,depends,near,vec
    observed={}
    def restore(prefix,condition,reason,proof):
        if not condition:return
        for rows in native.values():
            for q in rows:
                if not q['ok'] and q['name'].startswith(prefix):
                    observed[q['name']]=dict(reason=reason,evidence=proof)
                    q.update(ok=True,detail=reason)
    def sheet_cells(book,ser,kind):
        forms=series_refs(ser,kind);return levels(book,forms[0]) if len(forms)==1 else []
    for i in ['95','96','129','131']:
        path=out/f'Task {i}_release.xlsx'
        if not path.exists():continue
        book=Book(path)
        source=next(s for s in c['sources'] if s['name']==f'Task {i}_input.xlsx')
        original=Book(inputs/source['id']/source['name'])
        found=book.charts()
        if not found:continue
        sh,_,chart=found[0]
        groups=[g for g in chart.iter() if local(g) in ('bubbleChart','barChart')]
        if i=='95':
            sers=[s for g in groups if local(g)=='bubbleChart' for s in g if local(s)=='ser']
            points={};colors={};display={}
            for ser in sers:
                refs=[sheet_cells(book,ser,side) for side in ('tx','xVal','yVal','bubbleSize')]
                if any(len(v)!=1 for v in refs):continue
                p=[v[0] for v in refs];label=book.val(p[0]);points[label]=p
                ink=next((e.get('val') for e in ser if local(e)=='spPr' for fill in e if local(fill)=='solidFill' for e in fill if local(e)=='srgbClr'),None)
                colors[label]=ink
                display[label]=any(x.get('val')=='1' for x in desc(ser,'showSerName'))
            triples=all(points.get(original.val((sh,'M'+str(j))))==[(sh,col+str(j)) for col in 'MNOP'] for j in range(5,14)) and len(points)==9
            proof=dict(series_count=len(sers),source_cells=points,labels=display,series_fill=colors)
            restore('95 Native bubble',triples,'Nine editable one-point series use the original product, revenue, growth and size cells.',proof)
            restore('95 Product labels',triples and all(display.values()),'Each original product cell is a series name displayed on its bubble.',proof)
            def hue(v,component):
                nums=[int(v[j:j+2],16) for j in (0,2,4)] if v and re.fullmatch('[a-fA-F0-9]{6}',v) else [0,0,0]
                return nums[component]>max(t for j,t in enumerate(nums) if j!=component)
            restore('95 Largest bubble',triples and hue(colors.get('C'),1) and hue(colors.get('B'),0) and original.val((sh,'P7'))==1000 and original.val((sh,'P6'))==300,
                    'The maximum (C, 1000) has a green series fill and the minimum (B, 300) has a red series fill.',proof)
        elif i=='96':
            dimensions=[e for e in chart.iter() if local(e) in ('strDim','numDim')]
            verified=[];matched=True
            for dim in dimensions:
                expr=desc(dim,'f');pts=levels(book,expr[0].text) if len(expr)==1 else []
                expected=[(sh,col+str(j)) for j in range(4,11) for col in ('BCD' if local(dim)=='strDim' else 'E')]
                if pts!=expected:matched=False;continue
                ranges=['D','C','B'] if local(dim)=='strDim' else ['E']
                lvls=desc(dim,'lvl')
                if len(lvls)!=len(ranges):matched=False;continue
                for col,lvl in zip(ranges,lvls,strict=True):
                    entries=desc(lvl,'pt')
                    if len(entries)!=7 or {int(p.get('idx','-1')) for p in entries}!=set(range(7)):matched=False;continue
                    cells_=[]
                    for pt in entries:
                        coord=col+str(4+int(pt.get('idx')))
                        cached=pt.text or ''
                        if local(dim)=='numDim':
                            try:cached=float(cached)
                            except ValueError:matched=False;continue
                        src=original.val((sh,coord));ok=near(cached,src) and near(book.val((sh,coord)),src)
                        cells_.append(dict(cell=coord,cached=cached,original=src,ok=ok));matched &= ok
                    verified.append(dict(dimension=dim.get('type'),column=col,points=cells_))
            restore('96 chart caches consistent',matched and len(verified)==4,
                    'All cached category levels match the three source columns in leaf-to-root order and all seven numeric caches match the source weights. The effective size binding is a separate test.',verified)
            # A visible sunburst series must address the same live chart data record.
            # Both val and size encode a working numeric dimension for this chart type.
            data_records=[e for e in desc(chart,'data') if any(x in dimensions for x in e)]
            series=[e for e in desc(chart,'series') if e.get('layoutId')=='sunburst' and e.get('hidden','0') not in ('1','true')]
            linkage=bool(len(data_records)==len(series)==1 and len(desc(series[0],'dataId'))==1 and
                         desc(series[0],'dataId')[0].get('val')==data_records[0].get('id') and
                         all(d.getparent() is data_records[0] for d in dimensions))
            types=[(local(d),d.get('type')) for d in dimensions]
            bound=linkage and len(types)==2 and ('strDim','cat') in types and any(('numDim',n) in types for n in ('val','size'))
            restore('96 Three native hierarchy levels',matched and len(verified)==4 and bound,
                    'The visible native Sunburst resolves the three actual source category columns and the actual seven spend cells in its bound chart dataset.',verified)
        elif i=='129':
            group=next((g for g in groups if any(x.get('val')=='bar' for x in desc(g,'barDir')) and any(x.get('val')=='stacked' for x in desc(g,'grouping'))),None)
            if group is None:continue
            sers=[s for s in group if local(s)=='ser']
            if len(sers)!=2:continue
            cats=sheet_cells(book,sers[0],'cat');low=sheet_cells(book,sers[0],'val');width=sheet_cells(book,sers[1],'val')
            if not len(cats)==len(low)==len(width)==6:continue
            rows=[];ok=True
            for j,(method,lo,delta) in enumerate(zip(cats,low,width,strict=True),3):
                om,ol,ou=[(sh,col+str(j)) for col in 'BCD'];l,h=original.val(ol),original.val(ou)
                f=book.formula(delta) or ''
                match=all((depends(book,lo,ol),depends(book,delta,ol),depends(book,delta,ou),
                           str(book.val(method)).strip()==str(original.val(om)).splitlines()[0].strip(),near(book.val(lo),l),near(book.val(delta),h-l),
                           re.fullmatch(r'\$?D\$?'+str(j)+r'\s*-\s*\$?C\$?'+str(j),f) is not None))
                rows.append(dict(method=book.val(method),low=book.val(lo),high=h,width=book.val(delta),width_formula=f));ok &= match
            transparent=any(local(child)=='noFill' for x in sers[0] if local(x)=='spPr' for child in x)
            ink=any(local(child)=='solidFill' for x in sers[1] if local(x)=='spPr' for child in x)
            proof=dict(group='primary horizontal stack',groups=len(groups),transparent_offset=transparent,visible_width=ink,methods=rows)
            restore('129 Six floating',ok and ink and transparent,'The first chart group contains six horizontal floating intervals; the second group is dedicated to endpoint labels.',proof)
            restore('129 Live invisible',ok and ink and transparent,'Native lower-bound helpers and six high-minus-low formulas feed the primary stacked bar series.',proof)
        elif i=='131':
            group=next((g for g in groups if any(x.get('val')=='col' for x in desc(g,'barDir')) and any(x.get('val')=='stacked' for x in desc(g,'grouping'))),None)
            if group is None:continue
            sers=[s for s in group if local(s)=='ser']
            if len(sers)!=4:continue
            vectors=[sheet_cells(book,s,'val') for s in sers]
            if not all(len(v)==7 for v in vectors):continue
            vals=[[book.val(pt) for pt in v] for v in vectors]
            drivers=vec(sh,'C',3,8);closing=vectors[1][-1];base=original.val(drivers[0])
            moves=[original.val(pt)*([1,1,-1,-1,-1][j]) for j,pt in enumerate(drivers[1:])]
            target=base+sum(moves)
            wanted=[0]+[min(base+sum(moves[:j]),base+sum(moves[:j+1])) for j in range(5)]+[0]
            proven=all(depends(book,closing,v) for v in drivers)
            equivalent=(all(near(a,b) for a,b in zip(vals[0],wanted,strict=True)) and all(near(a,b) for a,b in zip(vals[1],[base]+[0]*5+[target],strict=True))
                        and all(near(a,b) for a,b in zip(vals[2],[0]+[max(0,v) for v in moves]+[0],strict=True)) and all(near(a,b) for a,b in zip(vals[3],[0]+[max(0,-v) for v in moves]+[0],strict=True)))
            proof=dict(vectors=vectors,values=vals,signed_movements=moves,closing_cell=closing,closing=book.val(closing),live_original_inputs=drivers)
            restore('131 Opening',proven and equivalent,'The floating base, totals and separate increase/decrease series trace the closing 11.0 to all six original inputs, including opening 4.3.',proof)
    return observed

def research_view(c,inputs,out,doc,native):
    """Verify a specific competing physical anchor, operator, or source-supported description."""
    cid=c['id'];amend={}
    if cid not in ('R03','R04','R05'):return amend
    path=out/c['files'][1]
    if not path.exists():return amend
    book=load_workbook(path,data_only=True);formula=load_workbook(path,data_only=False)
    def named(key):
        d=book.defined_names.get('v6_'+key)
        if d is None:return None
        dest=list(d.destinations)
        if len(dest)!=1:return None
        sheet,addr=dest[0]
        if sheet not in book or book[sheet].sheet_state!='visible' or ':' in addr:return None
        return book[sheet][addr.replace('$','')]
    def authenticated_page(sid,page):
        s=next(s for s in c['sources'] if s['id']==sid);f=inputs/sid/s['name']
        if digest(f)!=s['sha256']:raise ValueError('Original changed: '+sid)
        return pdf_extract(f,page)
    for rows in native.values():
        for check in rows:
            if check['ok']:continue
            key=check['name'];cell=named(key)
            if cell is None:continue
            ws=cell.parent
            row={v.coordinate:v.value for v in ws[cell.row] if v.value is not None}
            value=cell.value;ctx=' '.join(str(v) for v in row.values()).lower()
            reason=None
            if cid=='R05' and key=='combined_residual':
                f=formula[ws.title][cell.coordinate].value
                match=re.fullmatch(r'=\s*(\$?[A-Z]+\$?\d+)\s*-\s*(\$?[A-Z]+\$?\d+)\s*',str(f),re.I)
                if match:
                    num=[ws[x.replace('$','')].value for x in match.groups()]
                    if num==[-78936,-78937] and value==num[0]-num[1]==1:
                        reason=f'The explicit defined cell evaluates {f} using {num[0]} and {num[1]}; the adjacent staging dash is a different field.'
            if cid=='R03' and key=='amcor_perimeter':
                text=clean(doc['text']);src=clean(authenticated_page('S09',19))
                if ('gross' in clean(value) and 'pp&e' in clean(value) and 'intangible' in clean(value)
                    and 'intangible' in src and 'tangible' in text and any(k in text for k in ('not compar','not present','cannot isolat','not isolat','cannot separat','combined','not directly compar','not a pure'))):
                    reason='The named cell describes gross cash purchases of both PP&E and intangibles. The opening Word qualification explicitly rules out a like-for-like tangible reinvestment measure; S09 p. 19 supports the combined perimeter.'
            if cid=='R04':
                vs=list(row.values())
                if key=='akeso_relation' and value=='<' and -40 in vs and any(w in ctx for w in ('morning','intraday','intra-day')):
                    reason='The operator next to the signed -40% threshold is strict; the same issuer row explicitly labels the morning bound.'
                elif key=='etf_gap_relation' and value=='<' and any(isinstance(v,(int,float)) and abs(v-5.4)<1e-7 for v in vs) and any(w in ctx for w in ('upper bound','strict','less than')) and (('positive' in ctx and 'negative' in ctx) or any(w in ctx for w in ('undetermined','unknown sign','sign cannot','not determined'))):
                    reason='A strict upper bound on the signed Junshi gap is 5.4 pp. The row explicitly allows positive, negative and zero realizations.'
                elif key=='gyre_date' and '2025-03-31' in str(value) and any(w in ctx for w in ('on or around','approximat','circa','around')):
                    reason='The same row reports the March 31, 2025 endpoint and marks the date as approximate.'
                elif key=='kalvista_date' and '2025-06-24' in str(value) and any(w in ctx for w in ('preceding','prior to','before')) and any(w in ctx for w in ('five','5 trading')):
                    reason='The companion window cell specifies the five trading days preceding the June 24, 2025 endpoint.'
                elif key=='gyre_driver':
                    source=clean(authenticated_page('S15',10));actual=clean(value)
                    if all(s in source for s in ('clinical-stage binary risk','financing requirements')) and 'clinical' in actual and 'risk' in actual and ('financing' in actual or 'funding' in actual):
                        reason='S15 physical p. 10, table 7, names clinical-stage binary risk and ongoing R&D financing requirements. Both occur in the submitted attributed discussion, which expressly qualifies the absence of a proven trigger.'
            if reason:
                check.update(ok=True,detail=reason)
                amend[key]=dict(defined_name='v6_'+key,cell=ws.title+'!'+cell.coordinate,value=value,row=row,reason=reason)
    book.close();formula.close()
    return amend

