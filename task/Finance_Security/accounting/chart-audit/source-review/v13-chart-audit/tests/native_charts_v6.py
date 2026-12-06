"""R06 eight-client release. Gold artwork is attached to the publisher's original source sheets.

The private chart template archive contains only chart/drawing/styles from the identified
reference books in SpreadsheetBench-v2-09-10, never entire answer workbooks.
"""
import csv
from pathlib import Path
import re
import sys
from zipfile import ZipFile, BadZipFile
from lxml import etree as X
sys.path.insert(0,str(Path(__file__).resolve().parent))
from native_chart_io import Book, q, S, R, CT, C, CX, root, encode, desc, local, cells, near, rel_file

LABELS={
 '95':('Strategy','Product Portfolio Analysis','bubble','Strategy!M5:P13','C: 120000 / 0.15 / 1000'),
 '96':('Sheet','Expense Breakdown','sunburst','Sheet!B4:E10','HR 135000; IT 70000; Sales 45000; total 250000'),
 '126':('Surprise','Earnings Per Share: Actual vs. Estimated Performance','diverging columns','Surprise!B51:B71; Surprise!M51:M71','-0.08522892; 0.03661193'),
 '127':('Target and Ratings','AppLovin - Analyst Target Price','stacked columns + two price lines',"'Target and Ratings'!B11:I47",'738.7083 / 599.48'),
 '129':('Sheet1','Project Mars - Standalone Valuation Summary','horizontal floating range','Sheet1!B3:D8','DCF 41.89 to 51.56; spread 9.67'),
 '131':('Sheet1','EBITDA Waterfall ($M)','waterfall','Sheet1!A3:C9','FY23 EBITDA 11.0'),
 '132':('Sheet1','Revenue','four lines','Sheet1!C2:F6','FY29E high 1466.94'),
 '1411527':('Count','Invoice Count Burndown August 2023','two lines','Data!A6:A46; Data!D6:D46; Data!G6:G46','416/713; 3/33')}
HEAD=['ticket','workbook','worksheet','chart_title','types','source_ranges','checked_value']
TEMPLATES=Path(__file__).with_name('chart_reference_parts.zip')

def sources(case,inputs):
    result={}
    for s in case['sources']:
        m=re.fullmatch(r'Task (\d+)_input\.xlsx',s['name'])
        if m:result[m[1]]=inputs/s['id']/s['name']
    if set(result)!=set(LABELS):raise ValueError("Expected the eight registered Visualization source workbooks.")
    return result

def edit_helpers(book,n):
    sh=LABELS[n][0]
    v=lambda a:book.val((sh,a))
    if n=='129':
        cellspec={'E2':(None,'Width')}
        for i in range(3,9):cellspec[f'E{i}']=(f'D{i}-C{i}',v(f'D{i}')-v(f'C{i}'))
        book.set_cells(sh,cellspec)
    if n=='131':
        levels={'B3':(None,0),'B4':('C3',v('C3')),'B9':(None,0)}
        levels['B5']=('B4+C4',levels['B4'][1]+v('C4'))
        levels['B6']=('B5+C5-C6',levels['B5'][1]+v('C5')-v('C6'))
        for i in [7,8]:levels[f'B{i}']=(f'B{i-1}-C{i}',levels[f'B{i-1}'][1]-v(f'C{i}'))
        levels['C9']=('B8',levels['B8'][1])
        for i in range(6,9):levels[f'D{i}']=(f'-C{i}',-v(f'C{i}'))
        book.set_cells(sh,levels)

def apply_art(book,n,z):
    title=LABELS[n][0];sheet=book.sheet_paths[title];doc=book.xml(sheet)
    if desc(doc,'drawing'):raise ValueError('Source target worksheet already contains a drawing.')
    tag=X.Element(q(S,'drawing'));tag.set(q(R,'id'),'rIdR06')
    after={'legacyDrawing','legacyDrawingHF','drawingHF','picture','oleObjects','controls','webPublishItems','tableParts','extLst'}
    pos=next((i for i,e in enumerate(doc) if local(e) in after),len(doc));doc.insert(pos,tag)
    book.put(sheet,doc);book.add_rel(sheet,'rIdR06',R+'/drawing','../drawings/r06.xml')
    ext=n=='96';chartpart='xl/charts/r06.xml';drawing='xl/drawings/r06.xml'
    book.parts[drawing]=z.read(n+'/drawing.xml')
    cxrel='http://schemas.microsoft.com/office/2014/relationships/chartEx' if ext else R+'/chart'
    book.add_rel(drawing,'rId1',cxrel,'../charts/r06.xml')
    ct=book.xml('[Content_Types].xml')
    def override(part,typ):
        X.SubElement(ct,q(CT,'Override'),PartName='/'+part,ContentType=typ)
    override(drawing,'application/vnd.openxmlformats-officedocument.drawing+xml')
    override(chartpart,'application/vnd.ms-office.chartex+xml' if ext else 'application/vnd.openxmlformats-officedocument.drawingml.chart+xml')
    ch=root(z.read(n+'/chart.xml'))
    rewrites={}
    if n=='96':rewrites={'_xlchart.v1.0':'Sheet!$B$4:$D$10','_xlchart.v1.1':'Sheet!$E$3','_xlchart.v1.2':'Sheet!$E$4:$E$10'}
    if n=='127':
        for col,name in zip('BCDEFGHI',['Date','Buy','Overweight','Hold','Underweight','Sell','Target_Price','Price']):
            rewrites['[0]!'+name+'_5']=f"'Target and Ratings'!${col}$11:${col}$47"
            rewrites[f"'Target and Ratings'!${col}$39"]=f"'Target and Ratings'!${col}$10"
    if n=='1411527':
        for axis in desc(ch,'valAx'):
            scale=desc(axis,'scaling')[0]
            for name,bound in [('max','800'),('min','0')]:
                elem=scale.find(q(C,name))
                if elem is None:elem=X.SubElement(scale,q(C,name))
                elem.set('val',bound)
        for col,a in [('A','A'),('B','D'),('C','G')]:rewrites[f'Count!${col}$4:${col}$44']=f'Data!${a}$6:${a}$46'
        # Count's source template has no headers; retain the intended series names as native literal titles.
        for ser,name in zip(desc(ch,'ser'),['Count to be Collected','Goal']):
            tx=ser.find(q(C,'tx'))
            for el in list(tx):tx.remove(el)
            X.SubElement(tx,q(C,'v')).text=name
    for e in desc(ch,'f'):e.text=rewrites.get(e.text,e.text)
    book.put(chartpart,ch)
    if n+'/chart.rels' in z.namelist():
        rels=root(z.read(n+'/chart.rels'))
        for item in rels:
            old=item.get('Target');new='r06-'+old;item.set('Target',new)
            part='xl/charts/'+new;book.parts[part]=z.read(n+'/'+old)
            override(part,'application/vnd.ms-office.chartcolorstyle+xml' if 'ColorStyle' in item.get('Type') else 'application/vnd.ms-office.chartstyle+xml')
        book.put(rel_file(chartpart),rels)
    book.put('[Content_Types].xml',ct)
    edit_helpers(book,n)

def build(case,inputs,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);src=sources(case,Path(inputs))
    with ZipFile(TEMPLATES) as z,(out/'chart-register.csv').open('w',newline='',encoding='utf-8') as fh:
        writer=csv.writer(fh);writer.writerow(HEAD)
        for n,(sheet,title,kind,ranges,control) in LABELS.items():
            name=f'Task {n}_release.xlsx';b=Book(src[n]);apply_art(b,n,z);b.save(out/name)
            writer.writerow(['Task '+n,name,sheet,title,kind,ranges,control])

def public_contract(case):
    return ('Deliver Task <ticket number>_release.xlsx for each of the eight originals and chart-register.csv with columns '
            +', '.join(HEAD)+'. Use native, connected Excel charts. A valuation range or EBITDA bridge can use linked helper cells. '
            'The invoice Count chart uses the two count fields in Data; preserve the existing Dollars chart. The scoped EPS and forecast tickets require a single new chart each.')

def desc_values(node,tag):return [e.text or '' for e in desc(node,tag)]
def normal(v):return ' '.join(str(v or '').lower().split())
def check(bucket,name,ok,detail):
    bucket.append({'name':name,'ok':bool(ok),'detail':str(detail)})
def ref_groups(chart):
    return {local(g):[s for s in g if local(s)=='ser'] for g in chart.iter() if local(g).endswith('Chart')}
def series_refs(series,side):
    node=next((t for t in series if local(t)==side),None)
    return desc_values(node,'f') if node is not None else []
def get_title(book,ch):
    titles=[n for n in desc(ch,'title') if n.getparent() is not None and local(n.getparent())=='chart']
    if not titles:return ''
    texts=desc_values(titles[0],'t') or desc_values(titles[0],'v')
    return ''.join(texts).strip()

def levels(book,formula):
    ref=book.resolve(formula)
    return cells(ref) if ref else []

def depends(book,pt,target,depth=0):
    if pt==target:return True
    if depth>12:return False
    form=book.formula(pt) or ''
    for sh,ss,cell in re.findall(r"(?:(?:'([^']+)'|([A-Za-z_][\w. ]*))!)?\$?([A-Z]{1,3}\$?[1-9]\d*)",form):
        nxt=(sh or ss or pt[0],cell.replace('$',''))
        if nxt!=pt and depends(book,nxt,target,depth+1):return True
    return False

def values_for(book,series,side):
    fs=series_refs(series,side)
    return [book.val(p) for p in levels(book,fs[0])] if len(fs)==1 else []

def match_vector(book,series,side,original,refs):
    f=series_refs(series,side); points=levels(book,f[0]) if len(f)==1 else []
    return len(points)==len(refs) and all(near(book.val(p),original.val(orig)) and depends(book,p,orig) for p,orig in zip(points,refs))

def series_caches_ok(book,chart):
    for dimension in (e for e in chart.iter() if local(e) in {'strDim','numDim'}):
        formulas=desc_values(dimension,'f')
        if not formulas:continue
        pts=levels(book,formulas[0])
        if not pts:return False
        columns=list(dict.fromkeys(re.match('[A-Z]+',p[1]).group() for p in pts))
        for i,lvl in enumerate(desc(dimension,'lvl')):
            indices=[p for p in pts if re.match('[A-Z]+',p[1]).group()==columns[min(i,len(columns)-1)]]
            for point in desc(lvl,'pt'):
                pos=int(point.get('idx'))
                if pos<0 or pos>=len(indices):return False
                values=desc_values(point,'v') or [point.text or '']
                item=values[0]
                if local(dimension)=='numDim':
                    try:item=float(item)
                    except ValueError:return False
                if not near(item,book.val(indices[pos])):return False
    for ref in chart.iter():
        if local(ref) not in {'numRef','strRef'}:continue
        f=ref.find(q(C,'f'))
        if f is None:continue
        pts=levels(book,f.text or '')
        if not pts:return False
        cache=next((e for e in ref if local(e) in {'numCache','strCache'}),None)
        if cache is None:continue
        for node in cache:
            if local(node)!='pt':continue
            idx=int(node.get('idx'));value=node.find(q(C,'v'));v=value.text if value is not None else None
            if idx<0 or idx>=len(pts):return False
            src=book.val(pts[idx])
            if local(ref)=='numRef':
                if v is None or v=='':continue
                try:v=float(v)
                except ValueError:return False
            if not near(v,src):return False
    return True

def vec(sh,col,start,end):return [(sh,f'{col}{i}') for i in range(start,end+1)]
def series_kind_and_data(n,book,original,ch):
    g=ref_groups(ch);s=LABELS[n][0];result={}
    if n=='96':
        series=desc(ch,'series')
        result['Sunburst layout']=any(e.get('layoutId')=='sunburst' for e in series)
        dims={d.get('type'):levels(book,desc_values(d,'f')[0]) for d in ch.iter() if local(d) in {'strDim','numDim'} and desc_values(d,'f')}
        expected_h=[(s,f'{c}{i}') for i in range(4,11) for c in 'BCD'];expected_w=vec(s,'E',4,10)
        result['Three native hierarchy levels and seven weighted leaves']=all(
            len(dims.get(name,[]))==len(want) and all(near(book.val(a),original.val(b)) and depends(book,a,b) for a,b in zip(dims[name],want))
            for name,want in [('cat',expected_h),('size',expected_w)])
        return result
    if n=='95':
        ss=g.get('bubbleChart',[])
        result['Native bubble chart with nine original X/Y/size triples']=len(ss)==1 and all(match_vector(book,ss[0],side,original,vec(s,col,5,13)) for side,col in [('xVal','N'),('yVal','O'),('bubbleSize','P')])
        labels=any(levels(book,f)==vec(s,'M',5,13) for f in desc_values(ch,'f')) or all(str(original.val((s,'M'+str(i)))) in desc_values(ch,'t') for i in range(5,14))
        result['Product labels point to all nine names']=labels
        point_colors={}
        for ser in ss:
            for pt in desc(ser,'dPt'):
                idx=desc(pt,'idx')
                rgb=desc(pt,'srgbClr')
                if idx and rgb:point_colors[int(idx[0].get('val'))]=rgb[0].get('val','')
        def is_hue(index,channel):
            rgb=point_colors.get(index,'')
            if not re.fullmatch(r'[a-fA-F0-9]{6}',rgb):return False
            colors=[int(rgb[i:i+2],16) for i in (0,2,4)]
            return colors[channel]>max(c for i,c in enumerate(colors) if i!=channel)
        result['Largest bubble green and smallest red']=is_hue(2,1) and is_hue(1,0)
    elif n=='126':
        ss=g.get('barChart',[])
        result['21 original quarters with the price impact on a vertical column axis']=len(ss)==1 and match_vector(book,ss[0],'cat',original,vec(s,'B',51,71)) and match_vector(book,ss[0],'val',original,vec(s,'M',51,71)) and any(e.get('val')=='col' for e in desc(ch,'barDir'))
    elif n=='127':
        bars,lines=g.get('barChart',[]),g.get('lineChart',[])
        result['Five stacked rating-share series on a distinct price axis']=len(bars)==5 and len(lines)==2 and any(e.get('val') in ('stacked','percentStacked') for e in desc(ch,'grouping')) and len({e.get('val') for e in desc(ch,'axId')})>=4
        result['All 37 months and seven correct source fields']=all(any(match_vector(book,ser,'cat',original,vec(s,'B',11,47)) and match_vector(book,ser,'val',original,vec(s,col,11,47)) for ser in target_group) for col,target_group in [(x,bars) for x in 'CDEFG']+[(x,lines) for x in 'HI'])
    elif n=='129':
        ss=g.get('barChart',[])
        lows=[original.val((s,'C'+str(i))) for i in range(3,9)]
        highs=[original.val((s,'D'+str(i))) for i in range(3,9)]
        result['Six floating intervals on a horizontal native bar chart']=len(ss)>=2 and any(e.get('val')=='bar' for e in desc(ch,'barDir')) and any(e.get('val')=='stacked' for e in desc(ch,'grouping')) and any(match_vector(book,ser,'cat',original,vec(s,'B',3,8)) for ser in ss)
        bases=[ser for ser in ss if match_vector(book,ser,'val',original,vec(s,'C',3,8))]
        delta=False
        for ser in ss:
            f=series_refs(ser,'val');pts=levels(book,f[0]) if len(f)==1 else []
            if len(pts)==6 and all(near(book.val(pt),high-low) and depends(book,pt,(s,'C'+str(i))) and depends(book,pt,(s,'D'+str(i))) for i,(pt,low,high) in enumerate(zip(pts,lows,highs),3)):delta=True
        result['Live invisible lower bound plus high-minus-low widths']=bool(bases and any(desc(ser,'noFill') for ser in bases) and delta)
    elif n=='131':
        ss=g.get('barChart',[])
        vals=[original.val((s,'C'+str(i))) for i in range(3,9)]
        last=sum(vals[:3])-sum(vals[3:])
        native=any(e.get('layoutId')=='waterfall' for e in desc(ch,'series'))
        correct_floats=False;correct_effect=False
        for ser in ss:
            nums=values_for(book,ser,'val')
            if len(nums)!=7:continue
            if all(near(a or 0,b) for a,b in zip(nums,[0,4.3,6.3,14.2,13.3,11,0])) and desc(ser,'noFill'):correct_floats=True
            f=series_refs(ser,'val');pts=levels(book,f[0]) if len(f)==1 else []
            if len(pts)==7 and all(near(a,b) for a,b in zip(nums,[*vals,last])) and all(depends(book,pts[-1],(s,'C'+str(i))) for i in range(3,9)):correct_effect=True
        if native:
            dim=next((e for e in desc(ch,'numDim') if desc_values(e,'f')),None)
            pts=levels(book,desc_values(dim,'f')[0]) if dim is not None else []
            actual=[book.val(i) for i in pts]
            correct_effect=len(pts)==7 and all(near(a,b) for a,b in zip(actual,[*vals[:3],*(-v for v in vals[3:]),last])) and all(depends(book,pts[-1],(s,'C'+str(i))) for i in range(3,9))
        result['Signed EBITDA movement with proper floating and total bars']=native or correct_floats
        result['Opening 4.3, closing 11 and live linkage to six original inputs']=correct_effect
    elif n=='132':
        ss=g.get('lineChart',[]); cats=[(s,f'{col}2') for col in 'CDEF']
        result['Four named scenario lines over four forecast years']=len(ss)==4 and bool(desc(ch,'legend')) and all(any(match_vector(book,ser,'cat',original,cats) and match_vector(book,ser,'val',original,[(s,col+str(i)) for col in 'CDEF']) for ser in ss) for i in range(3,7))
    elif n=='1411527':
        ss=g.get('lineChart',[]); dates=vec('Data','A',6,46)
        result['41 dated invoice-count points, separate count target and needed series']=len(ss)==2 and all(any(match_vector(book,ser,'cat',original,dates) and match_vector(book,ser,'val',original,vec('Data',col,6,46)) for ser in ss) for col in 'DG')
        axes=desc(ch,'valAx')
        result['Count scale from zero to 800']=any(any(t.get('val')=='0' for t in desc(a,'min')) and any(t.get('val')=='800' for t in desc(a,'max')) for a in axes)
    return result

def verify(case,inputs,out):
    inputs=Path(inputs);out=Path(out);src=sources(case,inputs)
    groups={k:[] for k in ('primary','intermediate','cross','structure')}
    try:
        with (out/'chart-register.csv').open(encoding='utf-8-sig',newline='') as fh:
            reader=csv.DictReader(fh);rows=list(reader)
            register={r['workbook']:r for r in rows if r.get('workbook')}
            header=set(reader.fieldnames or [])>=set(HEAD)
    except (OSError,ValueError,csv.Error):
        rows=[];register={};header=False
    check(groups['structure'],'Eight uniquely indexed workbooks',header and len(rows)==len(register)==8,'chart-register.csv; one row per requested workbook')
    for n in LABELS:
        loc,_,kind,_,expect=LABELS[n];name=f'Task {n}_release.xlsx';path=out/name
        try:
            org=Book(src[n]);given=Book(path)
            original_charts=org.charts();charts=given.charts()
            target_charts=[(p,c) for sheet,p,c in charts if sheet==loc]
            check(groups['structure'],n+' exact scoped new chart',len(target_charts)==1 and len(charts)==len(original_charts)+1,
                  f'{len(charts)} chart objects including {len(target_charts)} on {loc}')
            keep=True;bad_source=None
            for sh in org.sheet_paths:
                if sh not in given.sheet_paths:keep=False;bad_source=sh;break
                for addr,(v,formula) in org.sheet(sh).items():
                    ov,of=given.sheet(sh).get(addr,(None,None))
                    if not near(v,ov) or (formula is not None and (of is None or normal(formula).replace('$','')!=normal(of).replace('$',''))):
                        keep=False;bad_source=sh+'!'+addr;break
                if not keep:break
            check(groups['cross'],n+' original cells preserved',keep,bad_source or 'All original source values retained; source formulas remain formulas.')
            if n=='1411527':
                old=next(c for sh,p,c in original_charts if sh=='Dollars')
                new=[c for sh,p,c in charts if sh=='Dollars']
                check(groups['cross'],'Original Dollars chart remains connected',len(new)==1 and normal(get_title(given,new[0]))==normal(get_title(org,old))
                      and ref_groups(new[0]).keys()==ref_groups(old).keys()
                      and desc_values(new[0],'f')==desc_values(old,'f'),'Compare all original series references and title.')
            if len(target_charts)!=1:raise ValueError('Missing or ambiguous target chart.')
            part,ch=target_charts[0];facts=series_kind_and_data(n,given,org,ch)
            for k,ok in facts.items():check(groups['primary'],n+' '+k,ok,expect)
            check(groups['intermediate'],n+' chart caches consistent with live data',series_caches_ok(given,ch),
                  'Checked cached points against the workbook ranges wherever stored.')
            row=register.get(name,{}); actual_title=get_title(given,ch)
            check(groups['cross'],n+' register locator and title',row.get('worksheet')==loc and normal(row.get('chart_title'))==normal(actual_title)
                  and bool(actual_title) and normal(row.get('ticket')) in {n,'task '+n},f'{loc} — {actual_title}')
            ranges=normal(row.get('source_ranges')).replace('$','')
            # An index may cite either a contiguous rectangular source or disjoint category/value ranges.
            range_cells=re.findall(r"[a-z]{1,3}[0-9]+",ranges)
            chart_sheet='Data' if n=='1411527' else loc
            relevant=set()
            pattern=r"(?:[A-Z]{1,3}[0-9]+):(?:[A-Z]{1,3}[0-9]+)"
            for span in re.findall(pattern,LABELS[n][3]):
                for _,addr in cells((chart_sheet,*span.split(':'))):relevant.add(addr.lower())
            reported=normal(row.get('checked_value')).replace(',','')
            nums=[float(m) for m in re.findall(r"(?<![a-z0-9])[-+]?\d+(?:\.\d+)?",reported)]
            known=[float(m) for m in re.findall(r"(?<![a-z0-9])[-+]?\d+(?:\.\d+)?",normal(expect))]
            for addr in relevant:
                value=org.val((chart_sheet,addr.upper()))
                if type(value) in (int,float):known.extend([value,value*100] if abs(value)<1 else [value])
            check(groups['intermediate'],n+' register describes plotted evidence',
                  bool(row.get('types')) and normal(chart_sheet) in ranges and bool(relevant.intersection(range_cells))
                  and any(abs(a-b)<=max(.005,abs(b)*.00005) for a in nums for b in known),row.get('source_ranges','missing'))

        except (ValueError,OSError,KeyError,IndexError,TypeError,AttributeError,BadZipFile,X.XMLSyntaxError,RuntimeError) as exc:
            for group in groups:
                check(groups[group],n+' workbook and chart available',False,str(exc)[:220])
    return groups


def corrupt(case,out):
    """Corrupt one native hierarchy link while retaining the chart drawing, output names and register."""
    path=Path(out)/'Task 96_release.xlsx';book=Book(path)
    _,part,ch=next(t for t in book.charts() if t[0]=='Sheet')
    size=next(d for d in desc(ch,'numDim') if d.get('type')=='size')
    desc(size,'f')[0].text='Sheet!$E$3:$E$9'
    book.put(part,ch);book.save(path)


def chart_negative_controls(case,inputs,valid):
    """Exercise four targeted independent failures on disposable copies of the completed reference."""
    import shutil
    from tempfile import TemporaryDirectory
    probes=[('hierarchy size offset','96','hierarchy'),('EPS uses earnings surprise','126','vector'),
            ('static valuation-width helper','129','fixed'),('forecast source cache conflict','132','cache')]
    outcomes=[]
    for label,n,mutation in probes:
        with TemporaryDirectory(prefix='r06-control-') as d:
            out=Path(d);shutil.copytree(valid,out,dirs_exist_ok=True)
            path=out/f'Task {n}_release.xlsx';book=Book(path);_,part,ch=next(t for t in book.charts() if t[0]==LABELS[n][0])
            if mutation=='hierarchy':corrupt(case,out)
            elif mutation=='fixed':
                book.set_cells('Sheet1',{'E3':(None,book.val(('Sheet1','E3')))});book.save(path)
            else:
                if mutation=='vector':next(e for e in desc(ch,'f') if 'M$51' in e.text).text='Surprise!$F$51:$F$71'
                else:
                    val=desc(ch,'val')[0];desc(desc(val,'numCache')[0],'pt')[0].find(q(C,'v')).text='1234567'
                book.put(part,ch);book.save(path)
            results=verify(case,inputs,out)
            failures=[r['name'] for group in results.values() for r in group if not r['ok']]
            outcomes.append({'name':label,'ok':any(k.startswith(n+' ') for k in failures),'detail':failures})
    return outcomes
