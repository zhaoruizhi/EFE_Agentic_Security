"""Render actual Word pagination and assess pictured, content-bearing regions."""
from collections import Counter
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from strict_document import element_text, native_parts, save_word_xml, table_values, wtag
from strict_layout_forms import layout_spec, reference_args, specimen_args, widths
from strict_regions import sheet_roles

HERE=Path(__file__).resolve().parent


def export_pdf(document,work):
    office=shutil.which('soffice')
    if not office:
        raise RuntimeError("The frozen visual evaluator requires LibreOffice on PATH")
    dest=Path(work)/'source.docx';dest.write_bytes(Path(document).read_bytes())
    profile=(Path(work)/'profile').as_uri()
    result=subprocess.run([office,'-env:UserInstallation='+profile,'--headless','--convert-to','pdf',
                           '--outdir',str(work),str(dest)],capture_output=True,timeout=45)
    pdf=dest.with_suffix('.pdf')
    if result.returncode or not pdf.is_file():
        raise ValueError(f"Word did not render to PDF: {result.stderr.decode(errors='replace')[-200:]}")
    return pdf


def render_specimen(key,outdir):
    from PIL import Image
    out=Path(outdir);out.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as td:
        directory=Path(td);draft=directory/'draft'
        save_word_xml(draft,specimen_args(key));pdf=export_pdf(draft/'output.docx',directory)
        convert=shutil.which('pdftoppm')
        if not convert:raise RuntimeError("Rendering the registered specimen requires Poppler pdftoppm")
        subprocess.run([convert,'-png','-r','120',str(pdf),str(directory/'sheet')],capture_output=True,check=True,timeout=35)
        rendered=sorted(directory.glob('sheet-*.png'))
        expected=4 if "plan" in key else 3
        if len(rendered)!=expected:raise ValueError(f"Expected {expected} public form sheets, rendered {len(rendered)}")
        paths=[]
        for i,path in enumerate(rendered,1):
            dst=out/f'specimen-{i:02}.png'
            with Image.open(path) as im:clean=im.convert('RGB')
            clean.info.clear();clean.save(dst,compress_level=8);paths.append(dst)
        return paths


def measure(path):
    with TemporaryDirectory() as td:
        pdf=export_pdf(path,Path(td))
        try:
            import pdfplumber
        except ImportError:
            bundled=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3'
            python=os.environ.get('STRICT_LAYOUT_PYTHON') or str(bundled)
            if not Path(python).is_file():raise RuntimeError("Install pdfplumber in the evaluator or set STRICT_LAYOUT_PYTHON")
            proc=subprocess.run([python,str(HERE/'strict_layout_measure.py'),str(pdf)],capture_output=True,timeout=25)
            if proc.returncode:raise RuntimeError("PDF coordinate evaluator failed: "+proc.stderr.decode(errors='replace')[-240:])
            return json.loads(proc.stdout)
        from strict_layout_measure import extract
        return extract(pdf)


def tokens(text):
    return re.findall(r'[a-z0-9]+',str(text).casefold())


def heading_match(words,text):
    want=tokens(text)
    if not want:return None
    flat=[]
    for i,word in enumerate(words):
        flat.extend((t,i) for t in tokens(word[0]))
    candidates=[]
    for start,(t,index) in enumerate(flat):
        segment=flat[start:start+len(want)]
        if t==want[0] and [x[0] for x in segment]==want:
            chosen=words[index:segment[-1][1]+1]
            bounds={'x0':min(x[1] for x in chosen),'top':min(x[2] for x in chosen),
                    'x1':max(x[3] for x in chosen),'bottom':max(x[4] for x in chosen),
                    'size':max(x[5] for x in chosen),'bold':any('bold' in x[6].lower() for x in chosen)}
            line=' '.join(w[0] for w in words if abs(w[2]-bounds['top'])<3)
            # "Disposition" can also be part of "Evidence disposition register".
            # Prefer an independently typeset heading over a phrase inside another label.
            neighbors=[w for w in words if abs(w[2]-bounds['top'])<2.5 and
                       (0<=bounds['x0']-w[3]<12 or 0<=w[1]-bounds['x1']<12)]
            rank=(not neighbors,tokens(line)==want,bounds['bold'],bounds['size'],-abs(len(tokens(line))-len(want)))
            candidates.append((rank,bounds))
    return max(candidates,key=lambda record:record[0])[1] if candidates else None


def sample_ratio(values):
    return sum(values)/len(values) if values else 0.0


def near(value,target,free,outer):
    return min(1.0,max(0.0,(outer-abs(value-target))/max(.00001,outer-free)))


def part(actual,want):
    a,b=Counter(tokens(actual)),Counter(tokens(want))
    return sum((a&b).values())/sum(b.values()) if b else 0


def match_table(tables,columns):
    best=(0,None,0)
    for t in tables:
        rows=table_values(t)
        for i,vals in enumerate(rows):
            similarities=[max((part(x,h) for x in vals),default=0) for h in columns]
            s=sample_ratio(similarities)*min(1,len(vals)/len(columns))
            if s>best[0]:best=(s,t,i)
    return best


def visible_table_band(page,accent):
    target=[int(accent[k:k+2],16)/255 for k in (0,2,4)]
    rectangles=page['rects'];w=page['width']
    # The upper band may be a single rectangle or separately coloured native cells.
    bands={}
    for x0,y0,x1,y1,rgb in rectangles:
        if max(abs(a-b) for a,b in zip(rgb,target))>.23 or x1-x0<14 or y1-y0<5:continue
        key=round(y0/3)
        if key not in bands:bands[key]=[]
        bands[key].append((x0,x1))
    best=0
    for spans in bands.values():
        spans=sorted(spans);start,end=spans[0];filled=0
        for x,y in spans[1:]:
            if x>end+2:filled+=end-start;start=x
            end=max(end,y)
        filled+=end-start
        best=max(best,min(1,filled/(w-93)*1.10))
    return best


def row_anchors(page,identifier):
    """Locate a leading cell, including docket codes split over physical lines."""
    norm=lambda x: ''.join(tokens(x))
    goal=norm(identifier)
    if not goal:return []
    matches=[];words=page['words'];w=page['width']
    for token in words:
        value=norm(token[0])
        if not value or not goal.startswith(value) or token[1]>.9*w:continue
        if value==goal:
            matches.append(token);continue
        # Real Word can break inside long alphanumeric identifiers. Geometric
        # neighbors preserve the cell reading order even when PDF text interleaves columns.
        candidates=sorted((x for x in words if x is not token and
            ((abs(x[2]-token[2])<=3 and token[3]-1<=x[1]<=token[1]+.22*w) or
             (token[2]+3<x[2]<=token[2]+32 and abs(x[1]-token[1])<15))),
            key=lambda x:(round(x[2]/4),x[1]))
        for other in candidates:
            combined=value+norm(other[0])
            if combined==goal:
                matches.append(token);break
            if goal.startswith(combined):value=combined
    return matches


def body_value(value):
    generic={'','datafield','examplefield','entry','placeholder','recorda','recordb','recordc'}
    return ''.join(tokens(value)) not in generic


def region_populated(page,rows):
    if not rows:return 0
    fitted=[]
    for row in rows:
        if len(row)<2 or not body_value(row[0]):fitted.append(0);continue
        anchors=row_anchors(page,row[0])
        if not anchors:fitted.append(0);continue
        # Link the entered row to independent cells visible horizontally beside
        # the identifier. An occurrence in a narrative paragraph alone is insufficient.
        candidates=[v for v in row[1:] if body_value(v)]
        visible_cells=[]
        for anchor in anchors:
            adjacent=' '.join(w[0] for w in page['words'] if w[1]>=anchor[1]+25 and
                              anchor[2]-3<=w[2]<=anchor[2]+27)
            visible_cells.append(any(part(adjacent,v)>=.65 for v in candidates))
        fitted.append(float(any(visible_cells)))
    return sample_ratio(fitted)


def check_grids(table,headers):
    if table is None:return 0
    grid=table.find(wtag('tblGrid'))
    if grid is None:return 0
    vals=[]
    for c in grid.findall(wtag('gridCol')):
        try:vals.append(float(c.get(wtag('w'),'0')))
        except (ValueError,TypeError):return 0
    if len(vals)!=len(headers) or sum(vals)<=0:return 0
    norm=[w/sum(vals) for w in vals]
    return sample_ratio([near(a,b,.035,.135) for a,b in zip(norm,widths(headers))])


def problem(exc):
    return {"score":0.0,"pass":False,"checks":[],"error":str(exc)[:300],"possible":100}


def grade_layout(docx,key):
    from strict_plan import plan_from_pages
    try:
        parts=native_parts(docx);measured=measure(docx)
    except (OSError,ValueError,BadZipFile,ET.ParseError,subprocess.TimeoutExpired,KeyError) as exc:
        return {**problem(exc),**({'plan':plan_from_pages({},key)} if 'plan' in key else {})}
    result=(score_layout(parts,measured,key) if measured['pages']
            else problem(measured.get('limit','No visible rendered pages')))
    if 'plan' in key:
        result['plan']=plan_from_pages(measured,key,parts['body_xml'])
    return result


@lru_cache(maxsize=24)
def pictured_pages(public_xml):
    """Profile geometry from exactly the same public Word used for the raster exemplars."""
    with TemporaryDirectory() as td:
        dst=Path(td)
        save_word_xml(dst,json.loads(public_xml))
        return measure(dst/'output.docx')['pages']


def axis_box(page,text):
    """Locate the visible enclosure that contains the text, regardless of OOXML construction."""
    anchor=heading_match(page['words'],text)
    if not anchor:return None
    w,h=page['width'],page['height']
    x=(anchor['x0']+anchor['x1'])/2;y=(anchor['top']+anchor['bottom'])/2
    vertical=[(x0+x1)/2 for x0,y0,x1,y1 in page.get('edges',[]) if
              abs(x0-x1)<1.6 and y0-1<=y<=y1+1 and y1-y0>6]
    horizontal=[(y0+y1)/2 for x0,y0,x1,y1 in page.get('edges',[]) if
                abs(y0-y1)<1.6 and x0-1<=x<=x1+1 and x1-x0>12]
    left=max([v for v in vertical if v<x-2],default=None)
    right=min([v for v in vertical if v>x+2],default=None)
    top=max([v for v in horizontal if v<y-2],default=None)
    bottom=min([v for v in horizontal if v>y+2],default=None)
    box=[round(v/den,4) if v is not None else None for v,den in zip([left,top,right,bottom],[w,h,w,h])]
    return {'x':round(anchor['x0']/w,4),'y':round(anchor['top']/h,4),'boundary':box,
            'size':anchor['size'],'bold':anchor['bold']}


def closeness(a,b,free,outer):
    return near(a,b,free,outer) if a is not None and b is not None else 0.0


def locate_band(page):
    bands={}
    for x0,y0,x1,y1,rgb in page['rects']:
        # The grouped header must be visibly contrasted; its particular hue is immaterial.
        if max(rgb)-min(rgb)>.75 or sum(rgb)/3>.64 or y1-y0<5 or x1-x0<13:continue
        bands.setdefault(round(y0/2),[]).append((x0,y0,x1,y1))
    if not bands:return None
    def span(es):return max(e[2] for e in es)-min(e[0] for e in es)
    rect=max(bands.values(),key=span)
    return [round(min(e[0] for e in rect)/page['width'],4),round(min(e[1] for e in rect)/page['height'],4),
            round(max(e[2] for e in rect)/page['width'],4),round(max(e[3] for e in rect)/page['height'],4)]


def native_zone(body,heading):
    options=[]
    for cell in body.iter(wtag('tc')):
        lines=[' '.join(element_text(p).split()) for p in cell.findall(wtag('p'))]
        for i,s in enumerate(lines):
            if tokens(s)==tokens(heading):
                following=next((t for t in lines[i+1:] if tokens(t)), '')
                options.append((cell,following))
    return options


def text_present_in_region(page,bounds,text):
    if not bounds or not text:return 0.0
    left,top,right,bottom=bounds['boundary']
    left=left if left is not None else bounds['x']-.02
    right=right if right is not None else 1
    top=max(bounds['y']-.02,(top or 0)-.01)
    bottom=(bottom if bottom is not None else 1)+.015
    region=' '.join(w[0] for w in page['words'] if left-.012<=w[1]/page['width']<=right
                    and top<=w[2]/page['height']<=bottom)
    return part(region,text)


def register_geometry(table,header_row):
    if table is None:return {}
    rows=table.findall(wtag('tr'));grid=table.find(wtag('tblGrid'))
    spans=[]
    for r in rows[:header_row+1]:
        spans.append([int(c.get(wtag('val'),'1')) for c in r.iter(wtag('gridSpan')) if str(c.get(wtag('val'),'1')).isdigit()])
    return {'spans':spans,'vertical_heading':any(x.tag==wtag('vMerge') for r in rows[:header_row+1] for x in r.iter()),
            'ncols':len(grid.findall(wtag('gridCol'))) if grid is not None else 0}


def physical_register(page,band,t,idx,data):
    cols=data['headers'];rows=table_values(t)[idx+1:] if t is not None else []
    ids=[row[0] for row in data['rows']]
    start,end=(band[0],band[2]) if band else (0,1)
    col_widths=widths(cols);w,h=page['width'],page['height'];matches=[];placed=[];filled=[]
    for row in rows:
        if len(row)!=len(cols) or not body_value(row[0]):continue
        candidates=[a for a in row_anchors(page,row[0]) if start-.035<=a[1]/w<=start+col_widths[0]*(end-start)+.045
                    and (not band or a[2]/h>=band[1]-.004)]
        coverage=0
        for anchor in candidates:
            column_hits=[];offset=col_widths[0]
            for j,source in enumerate(row[1:],1):
                x0=(start+offset*(end-start))*w;x1=x0+col_widths[j]*(end-start)*w
                offset+=col_widths[j]
                if not body_value(source):continue
                area=' '.join(word[0] for word in page['words'] if x0-.026*w<=word[1]<x1+.018*w and
                              anchor[2]-4<=word[2]<=anchor[2]+39)
                # One Word line may split a very long identifier inside an alphanumeric run.
                a=''.join(tokens(area));b=''.join(tokens(source))
                column_hits.append(max(part(area,source),float(bool(b and b in a))))
            if column_hits:coverage=max(coverage,min(1,sample_ratio(column_hits)/.72))
        filled.append(coverage)
        hit=next((v for v in ids if tokens(v)==tokens(row[0])),None)
        if hit and candidates:
            matches.append(hit);placed.append(coverage)
    known=len(set(matches))/max(1,len(ids))
    return {'record_coverage':min(1,known),'authored_cells':sample_ratio(filled),
            'record_cells':sum(placed)/max(1,len(ids)), 'rows_seen':len(set(matches)), 'expected_rows':len(ids)}


def score_layout(parts,measured,key):
    spec=layout_spec(key);roles=sheet_roles(key);count=measured['page_count']
    pictured=pictured_pages(json.dumps(specimen_args(key),sort_keys=True))
    expected=4 if "plan" in key else 3
    if len(pictured)!=expected:raise RuntimeError("The pictured office form failed pagination")
    empty={'words':[],'rects':[],'edges':[],'width':612,'height':792}
    actual=(measured['pages']+[empty,empty,empty])[:3]
    body=parts['body_xml'];tables=list(body.iter(wtag('tbl')))
    subs=[[*key['sections']],[key['closing_section']],[key['clearing']['section']]]
    titles=[key['title'],key['settlement_table']['heading'],key['clearing']['title']]
    computed=[]
    for i,(p,ref,rt) in enumerate(zip(actual,pictured,roles['tables'])):
        labels=roles['zones'][i];public={key:axis_box(ref,key) for key in labels};seen={key:axis_box(p,key) for key in labels}
        region_pos=[];shape=[];writing=[]
        for name in labels:
            want,found=public[name],seen[name]
            if want is None:raise RuntimeError(f"Published exemplar does not expose visible region {name}")
            region_pos.append(0 if not found else .64*near(found['x'],want['x'],.029,.155)+.36*near(found['y'],want['y'],.125,.34))
            limits=want['boundary']
            if all(v is not None for v in limits):
                if not found:shape.append(0);continue
                l,t,r,b=limits;ll,tt,rr,bb=found['boundary']
                sides=sample_ratio([closeness(ll,l,.030,.16),closeness(rr,r,.030,.16)])
                height=closeness((bb-tt) if bb is not None and tt is not None else None,b-t,.13,.42)
                shape.append(.75*sides+.25*height)
        for signal in roles['signatures'][i]:
            target=public[signal];got=seen[signal]
            if not got or not target:writing.append(0);continue
            native=native_zone(body,signal)
            val=got['boundary'];known=target['boundary']
            # A signature window may use borders, ruled lines, or literal underlining.
            positioned=near(got['x'],target['x'],.035,.16)
            bounded=sample_ratio([closeness(val[j],known[j],.04,.20) for j in (0,2)])
            writable=bool(native) or (val[0] is not None and val[2] is not None)
            writing.append(.5*positioned+.3*bounded+.2*writable)
        narrative=[]
        for sec in subs[i]:
            found=seen[sec['heading']]
            options=native_zone(body,sec['heading'])
            target=public[sec['heading']]
            # Assess the placement in the *pictured* compartment. Looking only
            # below the submitted heading would award the same points to a
            # paragraph moved across a worksheet to the wrong signatory.
            region=None
            if found:
                region=dict(found)
                region['boundary']=list(found['boundary'])
                for side in (0,2):
                    if target['boundary'][side] is not None:
                        region['boundary'][side]=target['boundary'][side]
            candidates=[t for _,t in options if len(tokens(t))>=5 and 'enter the determination' not in t.lower()]
            if not options:
                candidates=[element_text(p) for p in body.iter(wtag('p'))]
                candidates=[t for t in candidates if len(tokens(t))>=7 and 'enter the determination' not in t.lower()]
            observed=max([text_present_in_region(p,region,txt) for txt in candidates]+[0])
            native_matches=min(1,observed/.80)
            if found:
                side_match=near(found['x'],target['x'],.035,.16)
                left,right=target['boundary'][0],target['boundary'][2]
                if left is not None and right is not None:
                    native_frame=sample_ratio([closeness(found['boundary'][j],target['boundary'][j],.04,.18) for j in (0,2)])
                    # Free native columns of equivalent width can satisfy a
                    # text region; the pictured ruled windows also need a boundary.
                    side_match*=.35+.65*native_frame
                native_matches*=side_match
            narrative.append(native_matches)
        header_match,t,idx=match_table(tables,rt['headers'])
        info=register_geometry(t,idx);band=locate_band(p);refband=locate_band(ref)
        if refband is None:raise RuntimeError("The public printed register has no measurable band")
        geometry=0 if band is None else sample_ratio([near(band[0],refband[0],.025,.14),near(band[2],refband[2],.03,.18),
                                                     near(band[1],refband[1],.125,.32)])
        cells=physical_register(p,band,t,idx,rt)
        group=spec['primary_groups'] if i==0 else spec['secondary_groups'] if i==1 else ['Source movement','Cleared disposition']
        top_rows=table_values(t)[:idx+1] if t is not None else []
        cap=' '.join(x for row in top_rows for x in row)
        top=sample_ratio([part(cap,s) for s in group])
        grouped=bool(any(any(v>=2 for v in line) for line in info.get('spans',[])))
        # Visible grouped labels and position carry most credit. Equivalent geometric
        # spans remain eligible, including tables drawn with physically adjacent cells.
        gt=sample_ratio([top,float(grouped or (top>.95 and geometry>.85)),header_match,
                         check_grids(t,rt['headers'])])
        if i==2:gt=.8*gt+.2*(bool(info.get('vertical_heading')) or (top>.98 and (axis_box(p,rt['headers'][0]) or {}).get('boundary',[None])[0] is not None))
        btitle=heading_match(p['words'],titles[i]);old=heading_match(ref['words'],titles[i])
        typography=0 if not btitle or not old else sample_ratio([near(btitle['size'],old['size'],3,12),
            near(btitle['x0']/p['width'],old['x0']/ref['width'],.035,.17),float(btitle['bold']==old['bold'])])
        footer=heading_match(p['words'],spec['footer']);header=heading_match(p['words'],spec['desk'])
        bottom=' '.join(w[0] for w in p['words'] if w[2]>.84*p['height'])
        folio=bool(re.search(rf'(?<!\d){i+1}\s*(?:/|of)\s*{expected}(?!\d)',bottom,re.I))
        official=sample_ratio([bool(header and header['top']<.11*p['height']),bool(footer and footer['bottom']>.86*p['height']),folio])
        def end(pg):
            y=[w[4]/pg['height'] for w in pg['words'] if .07< w[2]/pg['height']<.90]
            return max(y,default=0)
        fill=end(p);orig=end(ref)
        bounded=sum(0<=w[1]<=w[3]<=p['width']+.1 and -1<=w[2]<=w[4]<=p['height']+.1 for w in p['words'])/max(1,len(p['words']))
        occupancy=near(fill,orig,.20,.45)*bounded if p['words'] else 0
        topology=[]
        for j,first in enumerate(labels):
            for second in labels[j+1:]:
                a,b=public[first],public[second];aa,bb=seen[first],seen[second]
                if not aa or not bb:topology.append(0);continue
                dx,dy=b['x']-a['x'],b['y']-a['y'];dx2,dy2=bb['x']-aa['x'],bb['y']-aa['y']
                topology.append(.67*near(dx2,dx,.04,.15)+.33*near(dy2,dy,.14,.32))
        computed.append({'physical_size':[p['width'],p['height']],'labels':seen,'template_labels':public,'table_band':band,'template_band':refband,
                         'flow':float(bool(btitle))*.5+.5*near(p['width']/p['height'],ref['width']/ref['height'],.04,.35) if p['words'] else 0,
                         'type':typography,'folio':official,'position':sample_ratio(region_pos),'shape':sample_ratio(shape),
                         'signature':sample_ratio(writing),'narrative':sample_ratio(narrative),'register':geometry,'groups':gt,
                         'occupancy':occupancy,'relations':sample_ratio(topology),'native_table':info,**cells})
    checks=[]
    def add(label,weight,values):
        ratios=[max(0,min(1,v)) for v in values];score=weight*sample_ratio(ratios)
        checks.append({'label':label,'earned':round(score,2),'possible':weight,'pass':score>=weight-.005,'sheet_credit':[round(v,3) for v in ratios]})
    def regional(record,field,credit):
        return record[field]*(1-credit+credit*record['authored_cells'])
    add('Office sheets with the pictured physical order and orientation',4,[r['flow']*(1 if count==expected else .4) for r in computed])
    add('Title hierarchy and running office/page identification',4,[(r['type']+r['folio'])/2 for r in computed])
    add('Business regions have the pictured left/right, stacked and parallel relationships',12,[.5*r['position']+.5*r['relations'] for r in computed])
    add('Printed sidebar, merged areas and independent window spans surround the correct labels',14,[regional(r,'shape',.35) for r in computed])
    add('The actual editable findings occupy their respective case and closeout panels',12,[r['narrative'] for r in computed])
    add('Register bands occupy the pictured sheet region and width',12,[regional(r,'register',.45) for r in computed])
    add('Populated record rows and their entered values appear in the correct physical columns',14,[.35*r['record_coverage']+.65*r['record_cells'] for r in computed])
    add('Hierarchical table headers and dividers span their corresponding business columns',9,[regional(r,'groups',.4) for r in computed])
    add('Independent writable approval windows align with their pictured positions and spans',10,[r['signature'] for r in computed])
    add('The completed table and decision areas fit their assigned sheets without spill or excessive compression',9,[regional(r,'occupancy',.55)*(1 if count==expected else .45) for r in computed])
    total=round(sum(c['earned'] for c in checks),2)
    return {'score':total,'pass':total>=65,'possible':100,'page_count':count,'checks':checks,'physical_sheets':computed}
