"""Read alternate native Office encodings before the rubric aggregates the evidence."""
from pathlib import Path
from tempfile import TemporaryDirectory
import re

def clean(v):return ' '.join(str(v or '').replace('−','-').casefold().split())
def normalized(v):return re.sub(r'[^a-z0-9]+',' ',clean(v)).strip()
def addressee(line,expected):
    return bool(re.fullmatch(r'(?:to|audience|prepared for|addressed to|recipient)(?:\s*[:\-–|]\s*|\s+)'+re.escape(clean(expected))+r'\.?',clean(line)))
def tagged(text,token):
    return bool(re.search(r'(?<![\w])'+re.escape(token)+r'(?![\w])',text,re.I))

def research_context(c,out,doc,native,proof):
    from openpyxl import load_workbook
    if c['id'] not in ('R03','R04'):return
    path=out/c['files'][1]
    if path.is_symlink() or not path.is_file():return
    try:wb=load_workbook(path,data_only=True)
    except Exception:return
    def named(k):
        obj=wb.defined_names.get('v6_'+k)
        if not obj:return None
        dest=list(obj.destinations)
        if len(dest)!=1:return None
        sh,col=dest[0]
        if sh not in wb or wb[sh].sheet_state!='visible' or not re.fullmatch(r'\$?[A-Z]{1,3}\$?[1-9]\d{0,5}',col):return None
        return wb[sh][col.replace('$','')]
    def row(cell):
        return [v.value for v in cell.parent[cell.row] if v.value is not None]
    def context(k):
        cell=named(k);return clean(' | '.join(map(str,row(cell)))) if cell is not None else ''
    def currency_scope(x):
        pp=bool(re.search(r'pp\s*&\s*e|property,? plant (?:and|&) equipment',x))
        return pp and 'intangibl' in x and bool(re.search(r'no separate|cannot (?:be )?(?:isolat|separat)|not (?:separat|isolat)|without (?:a )?(?:separate|split)|no certified',x)) and ('combin' in x or 'includ' in x or 'both' in x)
    def early_morning():
        early=context('summit_window');morning=context('akeso_window')+' '+context('akeso_relation')
        return ('early' in early or 'intraday' in early) and ('no close' in early or 'not a close' in early or 'not closing' in early) and ('morning' in morning) and ('bound' in morning or 'inequal' in morning) and ('not a close' in morning or 'no close' in morning)
    for group in native.values():
        for chk in group:
            if chk['ok']:continue
            k=chk['name'];cell=named(k)
            if cell is None:continue
            vals=row(cell);ctx=context(k);v=clean(cell.value);why=''
            if c['id']=='R03' and k=='amcor_perimeter' and currency_scope(v):
                why='Named source scope includes both PP&E and intangible purchases and expressly excludes an isolated tangible amount.'
            if c['id']=='R04':
                anchor=next((g['value'] for g in c['gold'] if g['id']=='observation-'+k.removesuffix('_window')),None)
                if k in {'anbio_window','protagenic_window','junshi_window'} and anchor and not re.search(r'(?:five|5)[- ](?:day|session)|two[- ]week|weekly window',v) and any(normalized(x)=='single day' for x in vals) and anchor['reported_date_or_window'] in ctx and any(isinstance(x,(int,float)) and abs(x-anchor['signed_pct'])<1e-7 for x in vals):
                    why='The same visible issuer row contains its single-day classification, original date and correct signed return.'
                elif k=='akeso_relation' and v=='<' and 'morning' in ctx and re.search(r'<\s*-\s*40\s*%',ctx) and ('no point' in ctx or 'bound' in ctx or 'strict' in ctx):
                    why='Visible row pairs strict < with the signed -40% morning boundary and excludes a point estimate.'
                elif k=='etf_gap_relation' and re.fullmatch(r'<\s*(?:\(percentage points\))?',v) and any(type(x) in (float,int) and abs(x-5.4)<1e-7 for x in vals) and 'upper' in ctx and 'sign' in ctx and ('unknown' in ctx or 'indeterminat' in ctx):
                    why='Visible row gives a strict 5.4 pp upper threshold and explicitly labels the sign as undetermined.'
                elif k=='anbio_evidence' and 's11' in ctx and '16.18' in ctx and '37.46' in ctx and 'two weeks' in ctx and 'radiance' in ctx and ('not anbio' in clean(doc['text']) or 'not anbio' in context('alternate_contents')):
                    why='Direct June 18 source and two-week comparison are distinguished from the alternative issuer group in the memo.'
                elif k=='window_caution' and early_morning() and ('close-to-close' in v or 'not exact clos' in v):
                    why='Linked Summit and Akeso schedule rows label the early quote and strict morning bound as unsuitable close observations.'
            if why:
                chk.update(ok=True,detail=why);proof.append(dict(type='native_context',anchor=k,sheet=cell.parent.title,cell=cell.coordinate,row=[str(x) for x in vals],reason=why))
    wb.close()

def finance_charts(c,inputs,out,native,proof):
    if c['id']!='R06':return
    import shutil
    from native_chart_io import Book,desc,local,near,CX,C,R,q
    import native_charts as checked
    from native_charts_v6 import depends,levels,series_refs
    def source(n):
        s=next(s for s in c['sources'] if s['name']==f'Task {n}_input.xlsx');return Book(inputs/s['id']/s['name'])
    def load(n):
        return Book(out/f'Task {n}_release.xlsx')
    def record_encoding(prefix,ok,why,extra):
        if not ok:return
        for bucket in native.values():
            for item in bucket:
                if item['name'].startswith(prefix) and not item['ok']:
                    proof.append(dict(type='native_chart_encoding',anchor=item['name'],reason=why,**extra));item.update(ok=True,detail=why)
    if any(not v['ok'] and v['name'].startswith('96 ') for rs in native.values() for v in rs):
        b=load(96);sh='Sheet';sheet=b.sheet_paths[sh];nodes=desc(b.xml(sheet),'drawing')
        if len(nodes)==1:
            part=b.rels(sheet)[nodes[0].get(q(R,'id'))];drawing=b.xml(part)
            anc=[e for e in drawing if local(e) in ('oneCellAnchor','twoCellAnchor','absoluteAnchor')]
            if len(anc)==1 and len(desc(anc[0],'AlternateContent'))==1 and len(desc(anc[0],'chart'))==2:
                block=desc(anc[0],'AlternateContent')[0];choices=[e for e in block if local(e)=='Choice'];fallback=[e for e in block if local(e)=='Fallback']
                def branch(e,uri):
                    ids=desc(e,'cNvPr');refs=desc(e,'chart')
                    if len(ids)!=1 or len(refs)!=1 or refs[0].tag!=q(uri,'chart'):return None,None
                    return ids[0].get('id'),b.rels(part).get(refs[0].get(q(R,'id')))
                if len(choices)==len(fallback)==1 and all(choices[0].nsmap.get(prefix)==CX for prefix in choices[0].get('Requires','').split()) and bool(choices[0].get('Requires')):
                    a,live=branch(choices[0],CX);f,other=branch(fallback[0],C)
                    if a and a==f and live and other and live!=other and live in b.parts and other in b.parts:
                        valid,cache,note=checked.bound_hierarchy(b,source(96),b.xml(live),sh)
                        if valid and cache:
                            block.remove(fallback[0]);b.put(part,drawing)
                            with TemporaryDirectory() as td:
                                view=Path(td);b.save(view/'Task 96_release.xlsx')
                                if (out/'chart-register.csv').is_file():shutil.copyfile(out/'chart-register.csv',view/'chart-register.csv')
                                reassessed=checked.verify(c,inputs,view)
                            for k,existing in native.items():
                                original=[v for v in reassessed[k] if v['name'].startswith('96 ')]
                                if original:native[k]=[v for v in existing if not v['name'].startswith('96 ')]+original
                            proof.append(dict(type='excel_compatibility_branch',ticket=96,anchor_count=1,drawing=part,shape_id=a,selected_chart=live,fallback_chart=other,live_binding=note))
    for n in (129,131):
        if not any(not x['ok'] and x['name'].startswith(str(n)+' ') for rs in native.values() for x in rs):continue
        b=load(n);raw=source(n);sh='Sheet1';charts=[x for s,_,x in b.charts() if s==sh]
        if len(charts)!=1:continue
        chart=charts[0]
        for g in desc(chart,'barChart'):
            horiz=any(v.get('val')=='bar' for v in desc(g,'barDir'))
            if not any(v.get('val')=='stacked' for v in desc(g,'grouping')) or horiz!=(n==129):continue
            series=[v for v in g if local(v)=='ser']
            def refs(ser,side):
                fs=series_refs(ser,side);return levels(b,fs[0]) if len(fs)==1 else []
            def ink(ser,tag):return any(local(x)==tag for sp in ser if local(sp)=='spPr' for x in sp)
            vectors=[refs(s,'val') for s in series]
            if n==129 and len(series)==2 and all(len(v)==6 for v in vectors):
                left,width=vectors;cats=refs(series[0],'cat')
                if len(cats)!=6:continue
                marks=[]
                for j,(cat,lo,w) in enumerate(zip(cats,left,width),3):
                    orig=[(sh,s+str(j)) for s in 'BCD'];label,a,h=orig
                    same=clean(b.val(cat)) in {clean(raw.val(label)),clean(str(raw.val(label)).splitlines()[0])}
                    marks.append(same and depends(b,lo,a) and depends(b,w,a) and depends(b,w,h) and near(b.val(lo),raw.val(a)) and near(b.val(w),raw.val(h)-raw.val(a)) and
                                 bool(re.fullmatch(r'\$?D\$?'+str(j)+r'\s*-\s*\$?C\$?'+str(j),b.formula(w) or '',re.I)))
                ok=all(marks) and ink(series[0],'noFill') and ink(series[1],'solidFill')
                # Extra chart groups are permitted only as transparent label overlays with the same category records.
                for alt in desc(chart,'barChart'):
                    if alt is g:continue
                    oseries=[e for e in alt if local(e)=='ser']
                    ok=ok and bool(oseries) and all(ink(s,'noFill') and refs(s,'cat')==cats and desc(s,'dLbls') for s in oseries)
                detail=dict(category_cells=cats,lower_cells=left,width_cells=width)
                for prefix in ('129 Six floating','129 Live invisible'):
                    record_encoding(prefix,ok,'Primary transparent low and visible high-minus-low bars match each original row and both endpoints; the other chart group contains only transparent endpoint labels.',detail)
            if n==131 and len(series)==4 and all(len(v)==7 for v in vectors):
                src=[(sh,'C'+str(i)) for i in range(3,9)]
                opening=raw.val(src[0]);moves=[raw.val(p)*sg for p,sg in zip(src[1:],[1,1,-1,-1,-1])];last=opening+sum(moves)
                expected=[[0]+[min(opening+sum(moves[:i]),opening+sum(moves[:i+1])) for i in range(5)]+[0],[opening]+[0]*5+[last],[0]+[max(x,0) for x in moves]+[0],[0]+[max(-x,0) for x in moves]+[0]]
                mapped=[]
                for want in expected:
                    idx=[i for i,seq in enumerate(vectors) if all(near(0 if b.val(p) is None else b.val(p),x) for p,x in zip(seq,want))]
                    mapped.append(idx[0] if len(idx)==1 else -1)
                if min(mapped)<0 or len(set(mapped))!=4:continue
                base,tot,up,down=mapped;lastcell=vectors[tot][-1];cats=[(sh,'A'+str(i)) for i in range(3,10)]
                ok=ink(series[base],'noFill') and all(ink(series[i],'solidFill') for i in (tot,up,down)) and all(refs(s,'cat')==cats for s in series) and all(depends(b,lastcell,p) for p in src)
                record_encoding('131 Opening',ok,'Native stack uses blank (nonplotted) inactive endpoints and separate increase/decrease/total series. Opening, cumulative signed movements and closing connect to the six original drivers.',dict(series_roles=mapped,closing_cell=lastcell,starting_value=opening,ending_value=last,original_signed_moves=moves))

def section_locators(c,out,native,proof):
    from openpyxl import load_workbook
    from openpyxl.utils.cell import range_boundaries
    books={}
    def sheets():
        if not books:
            for f in c['files']:
                if f.endswith('.xlsx') and (out/f).is_file():
                    try:books[f]=load_workbook(out/f,read_only=True,data_only=True)
                    except Exception:continue
        return books
    def number(v):
        try:return float(str(v).strip().rstrip('%').replace(',','').replace('−','-'))
        except (ValueError,TypeError):return None
    def displayed(v,given):
        t=number(given);n=number(v)
        if t is None or n is None:return clean(v)==clean(given) and len(clean(v))>=4
        decimals=len(str(given).rstrip('%').split('.')[-1]) if '.' in str(given) else 0
        return abs(n-t)<=.5*10**(-decimals)+1e-8 or str(given).strip().endswith('%') and abs(n*100-t)<=.5*10**(-decimals)+1e-8
    def match_schedules(sec,segments):
        for index,(kind,text) in enumerate(segments):
            if kind!='p':continue
            near=[segments[k][1] for k in (index-1,index+1) if 0<=k<len(segments) and segments[k][0]=='t']
            all_tables=[t for k,t in segments if k=='t']
            if not re.search(r'\b(?:workbook|sheet|source|schedule|evidence|\.xlsx)\b',text,re.I):continue
            for fname,wb in sheets().items():
                if len(books)>1 and fname.casefold() not in text.casefold():continue
                for sh in wb.sheetnames:
                    if not tagged(text,sh) or wb[sh].sheet_state!='visible':continue
                    ws=wb[sh]
                    def match_ref(coord,table,restrict_row=None):
                        try:a,b,x,y=range_boundaries(coord.replace('$',''))
                        except ValueError:return False
                        if not ws.max_row or not ws.max_column or not 0<a<=x<=ws.max_column or not 0<b<=y<=ws.max_row or (x-a+1)*(y-b+1)>1000:return False
                        source=[v for row in ws.iter_rows(min_row=b,max_row=y,min_col=a,max_col=x,values_only=True) for v in row if v is not None]
                        body=[restrict_row] if restrict_row is not None else table[1:]
                        for row in body:
                            for val in row:
                                if number(val) is None or str(val).strip() in ('0','1','2'):continue
                                if any(displayed(v,val) for v in source):
                                    return dict(workbook=fname,sheet=sh,range=coord,validated_display_value=val,nearby_statement=text)
                        return False
                    # A caption can declare the worksheet for a column of cell references.
                    for table in near:
                        if not table:continue
                        for j,h in enumerate(table[0]):
                            if not re.search(r'locator|cell|range',h,re.I):continue
                            for row in table[1:]:
                                if len(row)<=j:continue
                                addr=row[j].strip().upper()
                                if not re.fullmatch(r'\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?',addr):continue
                                res=match_ref(addr,table,row)
                                if res:return res
                    # A printed "Workbook: Basket A5:E10" names an actual working range.
                    for addr in re.findall(r"(?<!\w)"+re.escape(sh)+r"(?:\s*!\s*|\s+)(\$?[A-Z]{1,3}\$?\d+:\$?[A-Z]{1,3}\$?\d+)",text,re.I):
                        for table in near or all_tables:
                            if table:
                                res=match_ref(addr,table)
                                if res:return res
        return None
    def check(sec,ids,verify):
        seg=sec['blocks']
        # A native table column supplies "physical pages" once in its header.
        for kind,t in seg:
            if kind!='t' or not t:continue
            for j,h in enumerate(t[0]):
                if not re.search(r'(?:physical|pdf)\s+pages?',h,re.I):continue
                for row in t[1:]:
                    sid=next((k for k in ids if any(x.strip()==k for x in row)),None)
                    if sid and len(row)>j and re.fullmatch(r'[\s\d–,—-]+',row[j]) and verify(sid,'pp. '+row[j]):
                        proof.append(dict(type='physical_page_column',section=sec['heading'],source=sid,header=h,range=row[j]));return True
        # Original worksheet names and cells can uniquely identify a source without repeating its S identifier.
        for kind,table in seg:
            if kind!='t' or not table:continue
            for row in table[1:]:
                for j,location in enumerate(row):
                    if j>=len(table[0]) or '!' not in location or not re.search('source|locator|cell|range',table[0][j],re.I):continue
                    candidates=[sid for sid,s in ids.items() if s['name'].endswith('.xlsx') and verify(sid,location)]
                    if len(candidates)==1:
                        proof.append(dict(type='unique_original_sheet_range',section=sec['heading'],source=candidates[0],column=table[0][j],locator=location));return True
        if not native['primary'] or sum(x['ok'] for x in native['primary'])/len(native['primary'])<.8:return False
        finding=match_schedules(sec,seg)
        if finding:proof.append(dict(type='located_native_value',section=sec['heading'],**finding));return True
        return False
    return check,lambda:[w.close() for w in books.values()]

