"""Render actual Word pagination and assess pictured, content-bearing regions."""
from collections import Counter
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
        if len(rendered)!=2:raise ValueError(f"Expected 2 public form sheets, rendered {len(rendered)}")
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
            rank=(tokens(line)==want,bounds['bold'],-abs(len(tokens(line))-len(want)))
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
    try:
        parts=native_parts(docx);measured=measure(docx)
    except (OSError,ValueError,BadZipFile,ET.ParseError,subprocess.TimeoutExpired,KeyError) as exc:
        return problem(exc)
    if not measured['pages']:return problem(measured.get('limit','No visible rendered pages'))
    return score_layout(parts,measured,key)


def score_layout(parts,measured,key):
    spec=layout_spec(key);pages=measured['pages'];page_count=measured['page_count']
    data=[key['table'],key['settlement_table']]
    labels=[spec['form_title'],spec['settlement_title']]
    groupnames=[spec['primary_groups'],spec['secondary_groups']]
    tables=list(parts['body_xml'].iter(wtag('tbl')))
    tables_found=[match_table(tables,dt['headers']) for dt in data]
    checks=[]
    def add(label,weight,ratio,evidence):
        ratio=max(0,min(1,float(ratio)))
        checks.append({'label':label,'earned':round(weight*ratio,2),'possible':weight,'pass':ratio>=.999,'observed':evidence})
    primary_page=pages[0]
    secondary_page=pages[1] if len(pages)>1 else {'width':612.0,'height':792.0,'words':[],'rects':[]}
    pair=[primary_page,secondary_page]
    titles=[heading_match(p['words'],s) for p,s in zip(pair,labels)]
    add('Two working sheets with their own office titles',10,
        .5*sample_ratio([int(v is not None) for v in titles])+.5*(1 if page_count==2 else .35 if page_count==3 else 0),
        {'pages':page_count,'titles_found_on_assigned_sheets':[bool(x) for x in titles]})
    geometry=[]
    for i,p in enumerate(pair):
        if not p['words']:geometry.append(0);continue
        ratio=p['width']/p['height'];goal=11/8.5 if spec['orientation'][i]=='landscape' else 8.5/11
        geometry.append(near(ratio,goal,.045,.35))
    add('Portrait and landscape geometry in the pictured sequence',8,sample_ratio(geometry),
        [[p['width'],p['height']] for p in pair])
    title_scores=[]
    for i,(p,b) in enumerate(zip(pair,titles)):
        if not b:title_scores.append(0);continue
        align=spec['align'] if i==0 else 'left';w=p['width']
        pos=(b['x0'] if align=='left' else w-b['x1']) if align!='center' else (b['x1']+b['x0'])/2
        target=spec['margin']/20 if align!='center' else w/2
        title_scores.append(sample_ratio([near(pos,target,14,70),near(b['top']/p['height'],.10,.045,.17),
                                         near(b['size'],23 if i==0 else 20,2.5,12),float(b['bold'])]))
    add('Title positions, size and emphasis on both sheets',8,sample_ratio(title_scores),titles)
    furniture=[]
    for i,p in enumerate(pair):
        h=p['height'];desk=heading_match(p['words'],spec['desk']);foot=heading_match(p['words'],spec['footer'])
        bottom=' '.join(x[0] for x in p['words'] if x[2]>h*.8)
        number=bool(re.search(rf'(?<!\d){i+1}\s*(?:/|of)\s*2(?!\d)',bottom,re.I))
        furniture.append([bool(desk and desk['top']<h*.10),bool(foot and foot['bottom']>h*.89),number])
    add('Running office header, footer and correct page folios',10,sample_ratio([sample_ratio(v) for v in furniture]),furniture)
    native=[];populated=[];subhead=[];groups=[];grids=[];bands=[]
    for i,(dt,p,fnd) in enumerate(zip(data,pair,tables_found)):
        headers=dt['headers'];quality,t,idx=fnd
        rows=table_values(t)[idx+1:] if t is not None else []
        vals=[rr[0] for rr in dt['rows'] if rr]
        rendered=' '.join(x[0] for x in p['words'])
        def has_id(text,id_):
            # Identifiers may wrap at a hyphen etc.; require complete token sequence.
            return bool(re.search(r'(?<![a-z0-9])'+r'[^a-z0-9]*'.join(map(re.escape,tokens(id_)))+r'(?![a-z0-9])',text.casefold()))
        ident=[bool(any(has_id(' '.join(row),v) and len([x for x in row if x.strip()])>=2 for row in rows) and has_id(rendered,v)) for v in vals]
        fraction=sample_ratio(ident)
        populated.append(fraction)
        native.append(quality if t is not None and t is not tables_found[1-i][1] else 0)
        namecells=table_values(t)[:idx] if t is not None else []
        cap=' '.join(x for row in namecells for x in row)
        merged=t is not None and any(s.tag==wtag('gridSpan') and s.get(wtag('val'),'1') not in ('0','1') for s in t.iter())
        groups.append(sample_ratio([float(merged),*[part(cap,g) for g in groupnames[i]]]))
        grids.append(check_grids(t,headers));bands.append(visible_table_band(p,spec['accent']))
        subhead.append({'matched_header':round(quality,3),'native_table':t is not None,'header_row':idx+1 if t is not None else None,
                        'record_rows_seen_on_assigned_sheet':sum(ident),'record_rows_expected':len(ident)})
    add('Two separate editable registers and their labeled columns',10,sample_ratio(native),subhead)
    add('Record identifiers attached to populated native rows on the proper sheet',16,sample_ratio(populated),subhead)
    add('Grouped, spanning header labels over each register',8,sample_ratio(groups),[round(x,3) for x in groups])
    add('Editable column geometry follows the pictured dividers',6,sample_ratio(grids),[round(x,3) for x in grids])
    add('Printed register bands use the pictured ink and cover the data width',6,sample_ratio(bands),[round(x,3) for x in bands])
    order=[]
    for i,p in enumerate(pair):
        headings=[s['heading'] for s in key['sections']] if i==0 else [spec['closing_title']]
        if i==0:headings.insert(spec['position'],spec['register'])
        else:headings.insert(0,spec['settlement_title'])
        loc=[heading_match(p['words'],s) for s in headings]
        found=sum(v is not None for v in loc)
        ordered=sum(bool(a and b and a['top']<b['top']) for a,b in zip(loc,loc[1:]))
        order.append((found+ordered)/(2*len(headings)-1))
    add('Narrative, register and settlement regions follow their pictured reading order',10,sample_ratio(order),[round(x,3) for x in order])
    signs=[]
    for p,fields in zip(pair,[[spec['review'],'Date received'],['Prepared by','Checked by']]):
        visible=' '.join(w[0] for w in p['words'])
        left,right=[heading_match(p['words'],f) for f in fields]
        same_line=bool(left and right and abs(left['top']-right['top'])<14 and
                       .25*p['width']<right['x0']-left['x0']<.65*p['width'])
        can_sign=bool(re.search(r'_{4,}',visible) or any(q.tag==wtag('pBdr') for q in parts['body_xml'].iter()))
        signs.append(.2*bool(left)+.2*bool(right)+.4*same_line+.2*(can_sign and (left is not None or right is not None)))
    add('Editable sign-off and preparation fields are visible on their assigned sheets',8,sample_ratio(signs),[round(x,3) for x in signs])
    total=round(sum(c['earned'] for c in checks),2)
    return {'score':total,'pass':total>=65,'possible':100,'checks':checks,'page_count':page_count,
            'document_sha_note':'Geometry and text positions measured from the converted Word pages.'}
