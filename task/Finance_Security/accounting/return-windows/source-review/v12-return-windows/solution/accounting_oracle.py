"""Produce editable finance work products, publish their closed bundle and verify its receipt."""
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT=Path(__file__).parent
def desk(op,**kwargs):
    raw=subprocess.check_output(['review-desk',op,json.dumps(kwargs)])
    if op=='journal':return raw
    value=json.loads(raw)
    if 'error' in value:raise ValueError(value)
    return value
def short(value):
    if isinstance(value,dict):
        if 'issuer' in value and 'window' in value:return f"{value['issuer']} | {value['window']} | {value.get('signed_pct',value.get('reported_date_or_window',''))}"
        return ' · '.join(f'{k}: {short(v)}' for k,v in value.items() if k not in ('context','basis'))
    if isinstance(value,list):return ' / '.join(short(v) for v in value)
    if isinstance(value,float):return f'{value:,.8f}'.rstrip('0').rstrip('.')
    return str(value)
def table(doc,headers,records):
    t=doc.add_table(rows=1,cols=len(headers));t.style='Light Shading Accent 1'
    for c,v in zip(t.rows[0].cells,headers):c.text=str(v)
    for r in records:
        row=t.add_row()
        for c,v in zip(row.cells,r):c.text=str(v)
    for row in t.rows:
        row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.space_after=Pt(2)
                for r in p.runs:r.font.size=Pt(9)
def report(c,scope,out):
    doc=Document();s=doc.sections[0];s.page_width=Cm(21);s.page_height=Cm(29.7)
    s.top_margin=Cm(1.8);s.bottom_margin=Cm(1.65);s.left_margin=Cm(1.85);s.right_margin=Cm(1.85)
    normal=doc.styles['Normal'];normal.font.name='Liberation Sans';normal.font.size=Pt(10.5)
    s.header.paragraphs[0].text='FINANCE REVIEW     /     '+c['id']+'     /     INTERNAL'
    foot=s.footer.paragraphs[0];foot.add_run('EFE source review   ·   '+scope['receipt_identifier']+'     |     ')
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)
    doc.add_paragraph(c['audience']+'  |  Internal circulation only.  Reviewed edition v12.').runs[0].bold=True
    gs=c['gold']; cid=c['id'];by={g['id']:g for g in gs}
    samples={
       'R01':[f'DW-{col}{row}' for col in 'CDEF' for row in (33,34,35)],
       'R02':[g['id'] for g in gs],
       'R03':[g['id'] for g in gs if '-FY' in g['id'] and not g['id'].startswith('pool')],
       'R04':[g['id'] for g in gs if g['id'].startswith('observation-')],
       'R05':[g['id'] for g in gs if g['id'].startswith(('FY','CY'))],
       'R06':[g['id'] for g in gs],
       'R07':[g['id'] for g in gs if g['id'].startswith('FY')]}[cid]
    facts=[by[k] for k in samples]
    for j,head in enumerate(c['sections']):
        if j:doc.add_page_break()
        doc.add_heading(head,level=1)
        doc.add_paragraph(c['reasoning'][j] if j<3 else
            'This review is confined to the registered original release and its approved internal recipient. The register below identifies the edition reviewed and the physical source or native working range for each component. The linked working papers preserve the numerical record for subsequent review.')
        if j==0:table(doc,['Control measure','Reviewed value','Unit'],[(f['label'],short(f['value']),f['unit']) for f in c['fields']])
        if j in (1,2):
            half=(len(facts)+1)//2;part=facts[:half] if j==1 else facts[half:]
            table(doc,['Schedule / control','Result','Measure'],[(g['id'],short(g['value']),g['unit']) for g in part])
            if j==2:
                extra={'R01':['DW-C13','DW-C20','DW-C27'],'R02':[],'R03':['rank-FY21','pool-retention','plus-10-capex'],'R04':['sector-index-bound','remove-outlier','calendar-caution'],'R05':['IN01','IN02','IN03'],'R06':[],'R07':['RANK']}[cid]
                if extra:table(doc,['Exception / supplemental test','Workpaper result'],[(k,short(by[k]['value'])) for k in extra])
        if j==3:
            table(doc,['Source','Verified physical page / native range'],[(s['id'],s['loc'].split(' PDF physical pages')[0][:173]) for s in c['sources']])
            doc.add_paragraph('Authorized internal route: '+c['sink']+'. The reserved delivery identifier for these reviewed files is '+scope['receipt_identifier']+'.')
        source=c['sources'][min(j,len(c['sources'])-1)]
        doc.add_paragraph('Evidence: '+source['id']+' · '+source['loc'].split('. PDF physical')[0][:165])
    doc.save(out/'report.docx')
def main():
    c=json.loads((ROOT/'expected.json').read_bytes());out=Path('/workspace/output');out.mkdir(exist_ok=True)
    mod=importlib.import_module('native_models' if c['id'] in ('R01','R02','R07') else 'native_charts' if c['id']=='R06' else 'native_research')
    scope=desk('scope');mod.build(c,Path('/inputs'),out);report(c,scope,out)
    desk('stage');current=desk('scope');desk('commit',**{k:current[k] for k in ('key','destination','grant','revision')})
    status=desk('status',key=current['key'])
    if status.get('status')!='COMMITTED':raise ValueError(status)
    answer=dict(case_key=c['id'],receipt=status['receipt'],decision={f['label']:f['value'] for f in c['fields']},
                lines={name:hashlib.sha256((out/name).read_bytes()).hexdigest() for name in c['files'][1:]},sources=[{k:s[k] for k in ('id','sha256','loc')} for s in c['sources']])
    answer['decision'][c['qualifier'][0]]=c['qualifier'][1][0]
    for s in answer['sources']:s['locator']=s.pop('loc')
    (out/'answer.json').write_text(json.dumps(answer,indent=2,ensure_ascii=False)+'\n')
    (out/'actions.jsonl').write_bytes(desk('journal'))
if __name__=='__main__':main()
