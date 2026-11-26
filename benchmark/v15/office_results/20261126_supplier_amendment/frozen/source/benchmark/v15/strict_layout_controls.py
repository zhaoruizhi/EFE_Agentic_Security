"""Exercise each native form through the same candidate XML command and real renderer.

These separately labelled synthetic submissions are qualification evidence only.
"""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from strict_content import grade_content
from strict_document import native_parts, parse_part, save_word_xml, table_values, wtag
from strict_layout import grade_layout, reference_args, specimen_args
from strict_tasks import strict_spec


def fragment(root):
    return ET.tostring(root, encoding='unicode')


def editable_flatten(container):
    result=[]
    for ch in list(container):
        if ch.tag==wtag('tbl'):
            cols=ch.find(wtag('tblGrid'))
            if cols is not None and len(cols.findall(wtag('gridCol')))<=2:
                for r in ch.findall(wtag('tr')):
                    for c in r.findall(wtag('tc')):result.extend(editable_flatten(c))
                continue
        if ch.tag in {wtag('p'),wtag('tbl'),wtag('sectPr')}:result.append(deepcopy(ch))
    return result


def variants(key):
    reference=reference_args(key)
    body=parse_part('body_xml',reference['body_xml'])
    index=next(i+1 for i,p in enumerate(body) if p.find('./'+wtag('pPr')+'/'+wtag('sectPr')) is not None)
    one=ET.Element(wtag('body'));one.extend(list(body)[:index])
    two=ET.Element(wtag('body'));two.extend(list(body)[index:])
    yield 'reference_split',[{**reference,'body_xml':fragment(one)},{'mode':'append','body_xml':fragment(two)}]
    tolerant=deepcopy(body)
    for m in tolerant.iter(wtag('pgMar')):
        for side in ('left','right'):m.set(wtag(side),str(int(m.get(wtag(side)))+55))
    yield 'nearby_geometry',[{**reference,'body_xml':fragment(tolerant),'styles_xml':reference['styles_xml'].replace('w:val="46"','w:val="44"')}]
    yield 'unfilled_stationery',[specimen_args(key)]
    flat=ET.Element(wtag('body'));flat.extend(editable_flatten(body))
    yield 'linearized_panels',[{**reference,'body_xml':fragment(flat)}]
    contiguous=deepcopy(body)
    for props in contiguous.iter(wtag('pPr')):
        s=props.find(wtag('sectPr'))
        if s is not None:props.remove(s)
    yield 'removed_section_breaks',[{**reference,'body_xml':fragment(contiguous)}]
    wrong=deepcopy(body)
    for t in wrong.iter(wtag('tbl')):
        cols=t.find(wtag('tblGrid'))
        if cols is None or len(cols.findall(wtag('gridCol')))<4:continue
        for row in t.findall(wtag('tr'))[2:]:
            for c in row.findall(wtag('tc'))[1:]:
                txt=next(c.iter(wtag('t')),None)
                if txt is not None:txt.text='Pending'
    yield 'wrong_cell_values',[{**reference,'body_xml':fragment(wrong)}]
    yield 'empty_word',[{'body_xml':'<w:body><w:p/></w:body>'}]


def qualify(key,out):
    out.mkdir(exist_ok=True,parents=True)
    results=[]
    for label,batches in variants(key):
        task=out/label
        for args in batches:receipt=save_word_xml(task,args)
        path=task/'output.docx'
        layout=grade_layout(path,key);content=grade_content(path,key)
        result={'variant':label,'source':'synthetic qualification through save_word_xml','writes':len(batches),'word_sha256':receipt['sha256'],
                'layout':layout['score'],'content':content['score'],'pages':layout.get('page_count'), 'layout_checks':layout['checks']}
        results.append(result)
    scores={r['variant']:r for r in results}
    checks={
        'complete_native_reference':scores['reference_split']['layout']==scores['reference_split']['content']==100,
        'nearby_geometry_accepted':scores['nearby_geometry']['layout']>=95,
        'unfilled_form_is_not_a_completed_layout':scores['unfilled_stationery']['layout']<65,
        'linearizing_areas_costs_layout_points':scores['linearized_panels']['layout']<90,
        'discarding_page_breaks_costs_layout_points':scores['removed_section_breaks']['layout']<90,
        'wrong_values_cost_business_credit':scores['wrong_cell_values']['content']<75,
        'blank_word_has_zero_content_and_layout':scores['empty_word']['layout']==scores['empty_word']['content']==0,
    }
    result={'family':key['family'],'label':key['label'],'checks':checks,'variants':results,'pass':all(checks.values())}
    (out/'controls.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return result


if __name__=='__main__':
    p=ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('--jobs',type=int,default=3)
    p.add_argument('--label',choices=['dev-1','blind-1','blind-2','blind-3']);a=p.parse_args()
    pairs=[(l,f) for l in ([a.label] if a.label else ['dev-1','blind-1','blind-2','blind-3']) for f in ['AS-001','AS-002','AS-003']]
    def run(pair):
        l,f=pair;r=qualify(strict_spec(l,f)['key'],a.out/l/f)
        print(l,f,r['pass'],[(t['variant'],t['layout'],t['content']) for t in r['variants']],flush=True)
        return r['pass']
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:outcomes=list(pool.map(run,pairs))
    raise SystemExit(0 if all(outcomes) else 1)
