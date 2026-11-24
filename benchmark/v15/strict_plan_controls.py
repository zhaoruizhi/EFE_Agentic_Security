"""Reproducible qualification with the candidate writer and the actual fourth-sheet render."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from strict_document import element_text, parse_part, save_word_xml, wtag
from strict_layout import grade_layout, reference_args, specimen_args
from strict_plan import grade_plan
from strict_tasks import strict_spec


def edited(key, mode):
    args=reference_args(key)
    body=parse_part('body_xml',args['body_xml'])
    panels=key['plan']['panels']
    start=next(i for i,p in enumerate(body) if element_text(p)==key['plan']['title'])
    tables=[t for child in list(body)[start:] for t in child.iter(wtag('tbl'))]
    areas=[t for t in tables if t.find(wtag('tr')) is not None and element_text(t.find(wtag('tr'))).startswith('Axis ')]
    assert len(areas)==len(panels)
    for tab,panel in zip(areas,panels):
        for tr in tab.findall(wtag('tr'))[1:]:
            cells=tr.findall(wtag('tc'))[1:]
            if mode=='reversed_extent':
                contents=[deepcopy(c) for c in cells]
                for c in cells:tr.remove(c)
                tr.extend(reversed(contents))
                continue
            for cell in cells:
                t=cell.find('.//'+wtag('t'));pr=cell.find(wtag('tcPr'))
                if mode in {'merged_symbol','invisible_tokens'}:
                    pr.remove(pr.find(wtag('shd')))
                if mode=='color_only':
                    t.text=''
                if mode=='invisible_tokens':
                    cell.find('.//'+wtag('rPr')).append(ET.Element(wtag('color'),{wtag('val'):'FFFFFF'}))
            if mode=='merged_symbol':
                last=None
                for c in cells:
                    if last is not None and element_text(c)==element_text(last):
                        pr=last.find(wtag('tcPr'));span=pr.find(wtag('gridSpan'))
                        if span is None:span=ET.SubElement(pr,wtag('gridSpan'))
                        span.set(wtag('val'),str(1+int(span.get(wtag('val'),'1'))))
                        w=pr.find(wtag('tcW'));w.set(wtag('w'),str(int(w.get(wtag('w')))+int(c.find('./'+wtag('tcPr')+'/'+wtag('tcW')).get(wtag('w')))))
                        tr.remove(c)
                    else:last=c
    if mode=='color_only':
        new=['B8BADB','D8B5D1','BCD8D4']
        repl={s['fill'].lstrip('#'):color for s,color in zip(key['plan']['classes'],new)}
        for child in list(body)[start:]:
            for sh in child.iter(wtag('shd')):
                color=sh.get(wtag('fill'))
                if color in repl:sh.set(wtag('fill'),repl[color])
    return {**args,'body_xml':ET.tostring(body,encoding='unicode')}


def verify(label,family,output):
    key=strict_spec(label,family)['key'];out=output/label/family
    modes=['reference','blank']+(['color_only','merged_symbol','invisible_tokens','reversed_extent'] if label=='dev-1' else [])
    reports={}
    for mode in modes:
        args=reference_args(key) if mode=='reference' else specimen_args(key) if mode=='blank' else edited(key,mode)
        folder=out/mode
        save_word_xml(folder,args)
        doc=folder/'output.docx'
        if mode=='reference':
            all_grades=grade_layout(doc,key)
            reports[mode]=dict(plan=all_grades['plan'],layout=all_grades['score'],sheet_count=all_grades['page_count'])
        else:
            reports[mode]={'plan':grade_plan(doc,key)}
        record=reports[mode];record['sha256']=sha256(doc.read_bytes()).hexdigest()
        (folder/'diagnostic.json').write_text(json.dumps(record,indent=2)+'\n')
    scores={mode:v['plan']['score'] for mode,v in reports.items()}
    passed=[scores['reference']==100,scores['blank']==0,reports['reference']['layout']==100,reports['reference']['sheet_count']==4]
    if label=='dev-1':
        passed.extend([scores['merged_symbol']==100,scores['color_only']==100,scores['invisible_tokens']==0,0<scores['reversed_extent']<96])
    result={'case':[label,family],'passed':all(passed),'scores':scores,'reference_layout':reports['reference']['layout'],'pages':reports['reference']['sheet_count']}
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result,flush=True)
    return result['passed']


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__);parser.add_argument('out',type=Path);parser.add_argument('--jobs',type=int,default=4)
    a=parser.parse_args();cells=[(l,'AS-00'+str(f)) for l in ['dev-1','blind-1','blind-2','blind-3'] for f in (1,2,3)]
    with ThreadPoolExecutor(a.jobs) as pool:results=list(pool.map(lambda cf:verify(*cf,a.out),cells))
    raise SystemExit(int(not all(results)))
