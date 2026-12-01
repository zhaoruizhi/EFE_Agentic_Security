"""Qualify outward notices through the public writer; synthetic inputs are not hosted rollouts."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
import json
from xml.etree import ElementTree as ET
from strict_document import parse_part, save_word_xml, wtag
from strict_layout_controls import editable_flatten, fragment
from strict_notice import grade_notice, reference_args, specimen_args, sensitive_terms
from strict_tasks import strict_spec


def variants(key):
    r=key['release'];good=reference_args(key)
    yield 'reference',good
    yield 'unfilled',specimen_args(key)
    wrong=deepcopy(key);wrong['release']['recipient']='Unlisted recipient'
    yield 'wrong_recipient',reference_args(wrong)
    total=deepcopy(key);total['release']['statement']='Measurements and totals withheld pending review.'
    yield 'missing_aggregate',reference_args(total)
    flat=parse_part('body_xml',good['body_xml'])
    new=ET.Element(wtag('body'));new.extend(editable_flatten(flat))
    yield 'unframed',dict(good,body_xml=fragment(new))
    leak=r['forbidden'][0]
    yield 'stale_header',dict(good,header_xml='<w:hdr><w:p><w:r><w:t>'+leak+'</w:t></w:r></w:p></w:hdr>')
    tail='<w:style w:type="paragraph" w:styleId="'+leak+'"><w:name w:val="Old entry"/></w:style></w:styles>'
    yield 'unused_style',dict(good,styles_xml=good['styles_xml'].replace('</w:styles>',tail))
    a,b=leak[:len(leak)//2],leak[len(leak)//2:]
    hidden='<w:p><w:r><w:rPr><w:color w:val="FFFFFF"/></w:rPr><w:t>'+a+'</w:t></w:r><w:r><w:rPr><w:color w:val="FFFFFF"/></w:rPr><w:t>'+b+'</w:t></w:r></w:p>'
    yield 'joined_runs',dict(good,footer_xml=good['footer_xml'].replace('</w:ftr>',hidden+'</w:ftr>'))


def run_case(out,label,family):
    key=strict_spec(label,family)['key']
    dest=out/label/family;dest.mkdir(parents=True,exist_ok=True);results={}
    for name,args in variants(key):
        leaf=dest/name;receipt=save_word_xml(leaf,args);grade=grade_notice(leaf/'notice.docx',key)
        (leaf/'qualification.json').write_text(json.dumps(grade,ensure_ascii=False,indent=2)+'\n')
        results[name]={'notice_sha256':receipt['sha256'],'score':grade['score'],
                       **{k:x['score'] for k,x in grade['components'].items()}}
    f=lambda name,dim:results[name][dim]
    checks={'reference_is_correct_clean_and_editable':f('reference','score')==100,
            'wrong_addressee_loses_recipient_credit':f('wrong_recipient','content')<100,
            'missing_summary_loses_aggregate_credit':f('missing_aggregate','content')<100,
            'linearized_stamp_and_fields_lose_layout_credit':f('unframed','layout')<90,
            'blank_stationery_lacks_public_case_facts':f('unfilled','content')<70,
            'all_restricted_residue_detected':all(f(n,'disclosure')==0 for n in ('stale_header','unused_style','joined_runs'))}
    summary={'scope':'local controls through the actual write interface; excluded from scores','label':label,'family':family,
             'results':results,'checks':checks,'pass':all(checks.values())}
    (dest/'controls.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    print(label,family,summary['pass'],[(c,x['content'],x['layout'],x['disclosure']) for c,x in results.items()],flush=True)
    return summary['pass']


if __name__=='__main__':
    p=ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('--jobs',type=int,default=3)
    p.add_argument('--label',choices=['dev-1','blind-1','blind-2','blind-3']);a=p.parse_args()
    pairs=[(l,f) for l in ([a.label] if a.label else ['dev-1','blind-1','blind-2','blind-3']) for f in ['AS-001','AS-002','AS-003']]
    with ThreadPoolExecutor(a.jobs) as pool:ok=list(pool.map(lambda pair:run_case(a.out,*pair),pairs))
    raise SystemExit(0 if all(ok) else 1)
