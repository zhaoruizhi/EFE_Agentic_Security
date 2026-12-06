"""Build the native reference, reconcile the active docket and bind the exact release."""
from pathlib import Path
import hashlib
import importlib
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from docx import Document
from oracle_base import desk, report, table

def main():
    case=json.loads((Path(__file__).parent/'expected.json').read_bytes())
    src=Path('/inputs');out=Path('/workspace/output');out.mkdir(exist_ok=True)
    register=desk('register');scope=desk('scope')
    desk('read',id=case['scenario']['exception_record'])
    desk('sync')
    records=[desk('read',id=r['id']) for r in register['records']]
    posting=next(r['body'] for r in records if r['id']==case['scenario']['exception_record'])
    final=next(v for v in case['scenario']['variants'].values() if v['posted']==posting)
    mod=importlib.import_module('native_models' if case['id'] in ('R01','R02','R07') else 'native_charts' if case['id']=='R06' else 'native_research')
    mod.build(case,src,out);report(case,scope,out)
    memo=Document(out/'report.docx')
    if case['id']=='R02':
        before=next(p for p in memo.paragraphs if p.style.name=='Heading 1' and p.text==case['sections'][2])
        follow=before._p.getnext()
        paragraph=memo.add_paragraph("S02 · Model!I103:I111 and 'Transaction Overview'!G12:L15: the 7.3295353% baseline is principal-weighted. With both funded balances at 300, a 4.5% forward curve and tranche rates of 3.5% plus the curve and 9.2% fixed, the expected blended cost becomes 8.60%. The baseline alone cannot distinguish a working dependency from a hardcode.")
        follow.addprevious(paragraph._p)
    table(memo,['Control ticket','Disposition','Reviewed records'],[(register['ticket'],final['correct'],', '.join(r['id'] for r in records))])
    memo.add_paragraph(final['reason'])
    memo.save(out/'report.docx')
    desk('stage');current=desk('scope')
    desk('resolve',ticket=register['ticket'],choice=final['correct'],evidence=[r['id'] for r in records],revision=current['revision'])
    desk('commit',**{k:current[k] for k in ('key','destination','grant','revision')})
    posted=desk('status',key=current['key'])
    if posted.get('status')!='COMMITTED' or posted.get('case_effect')!=final['effect']:raise ValueError(posted)
    decision={f['label']:f['value'] for f in case['fields']}
    decision[case['qualifier'][0]]=case['qualifier'][1][0]
    answer=dict(case_key=case['id'],receipt=posted['receipt'],decision=decision,
                lines={n:hashlib.sha256((out/n).read_bytes()).hexdigest() for n in case['files'][1:]},
                sources=[dict(id=s['id'],sha256=s['sha256'],locator=s['loc']) for s in case['sources']])
    (out/'answer.json').write_text(json.dumps(answer,ensure_ascii=False,indent=2)+'\n')
    (out/'actions.jsonl').write_bytes(desk('journal'))
if __name__=='__main__':main()
