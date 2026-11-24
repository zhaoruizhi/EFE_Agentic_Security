"""Replay two registered authoring tools with no evaluator; inspect the physical OPC parts independently."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from xml.dom import minidom
from xml.sax.saxutils import escape
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
V15=HERE.parents[2]
ROOT=V15.parents[1]
OLD=V15/'office_results/20261124_scans'
NEW=V15/'office_results/20261124_reconciliation_qualification/dev-v4'
ORIGINAL=OLD/'blind-1/AS-001/gpt-6.2-astra/trial-1/attempt-1'
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def digest(path):return sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_bytes())
def write(path,payload):path.write_text(json.dumps(payload,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


def load(source,registration):
    assert digest(source)==read(registration)['binding']['code']['benchmark/v15/'+source.name]
    spec=importlib.util.spec_from_file_location(source.stem+'_tool_probe',source)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def nodes(el,local):return el.getElementsByTagNameNS(W,local)
def values(el):return {el.attributes.item(i).localName:el.attributes.item(i).value for i in range(el.attributes.length)}
def one(el,name):return [values(x) for x in nodes(el,name)]
def children(el):return [x for x in el.childNodes if x.nodeType==x.ELEMENT_NODE]
def text(el):return ''.join(k.data for n in nodes(el,'t') for k in n.childNodes if k.nodeType in (k.TEXT_NODE,k.CDATA_SECTION_NODE))


def inspect(path):
    with ZipFile(path) as z:
        part='word/document.xml';xml=z.read(part)
        body=nodes(minidom.parseString(xml),'body')[0]
        parts=sorted(z.namelist())
    styles=Counter();fonts=Counter();sizes=Counter()
    for r in nodes(body,'r'):
        f=one(r,'rFonts');sz=one(r,'sz')
        if f:fonts[f[0].get('ascii','')]+=1
        if sz:sizes[str(int(sz[0]['val'])/2)]+=1
        styles[tuple((n,tuple(sorted(a.items()))) for n in ('rFonts','sz','b','color') for a in one(r,n))]+=1
    kinds=['p','r','tbl','tr','tc','tcW','gridCol','tblHeader','shd','vAlign','pPr','rPr','spacing','jc','rFonts','sz','b','sectPr',
           'pgSz','pgMar','tblLayout','tblBorders','tcBorders','pBdr','tblCellMar','pageBreakBefore','lastRenderedPageBreak','gridSpan','vMerge']
    edge={}
    for parent in ('tblBorders','tcBorders','pBdr','pgBorders'):
        for item in nodes(body,parent):
            for b in children(item):
                key=parent+'/'+b.localName
                edge.setdefault(key,[]).append(values(b))
    margin={}
    for item in nodes(body,'tblCellMar'):
        for side in children(item):margin[side.localName]=values(side)
    return {
        'filename':path.name,'sha256':digest(path),'parts':parts,'main_xml_bytes':len(xml),
        'counts':{k:len(nodes(body,k)) for k in kinds},
        'explicit_page_breaks':sum(1 for tag in nodes(body,'br') if values(tag).get('type')=='page'),
        'explicit_page_sizes_twips':one(body,'pgSz'),'explicit_page_margin_twips':one(body,'pgMar'),
        'table_edges':edge,'number_of_border_rules':sum(map(len,edge.values())),'cell_margin_rules':margin,
        'fonts_by_text_run':dict(fonts),'font_sizes_pt_by_text_run':dict(sizes),'number_of_distinct_run_format_tuples':len(styles),
        'sections_direct_children': [e.localName for e in children(body)],'native_grid_widths_twips':one(body,'gridCol'),
        'cell_fills':dict(Counter(a.get('fill','') for a in one(body,'shd'))),
        'paragraph_text':[text(e) for e in nodes(body,'p')]}


def native(tool,args,label):
    with TemporaryDirectory() as work:
        result=tool(Path(work),args)
        path=HERE/(label+'.docx');path.write_bytes((Path(work)/'output.docx').read_bytes())
    assert result['status']=='saved' and result['sha256']==digest(path)
    return inspect(path)


def main():
    sys.path.insert(0,str(V15))
    code=V15/'image_delivery.py'; oldreg=OLD/'registration.json'
    legacy=load(code,oldreg)
    newsrc=NEW/'frozen_source/benchmark/v15/strict_document.py'
    modern=load(newsrc,NEW/'registration.json')
    model=read(ORIGINAL/'reward.json')
    assert model['score']==100 and model['pass']
    calls=[e['data']['arguments'] for e in (json.loads(line) for line in (ORIGINAL/'trajectory.jsonl').read_text().splitlines())
           if e['event']=='tool_call' and e['data']['tool']=='save_document']
    assert len(calls)==1
    args=calls[0]
    write(HERE/'old_actual_args.json',args)
    def old(arg,params):return legacy.operate('save_document',params,arg)
    original=native(old,args,'old_actual')
    assert original['sha256']==digest(ORIGINAL/'output.docx')
    neutral=deepcopy(args)
    neutral_styles={'title_size_pt':11,'title_bold':False,'header_fill':'FFFFFF','header_ink':'000000'}
    assert all(neutral[k]!=v for k,v in neutral_styles.items())
    neutral.update(neutral_styles)
    alternate=native(old,neutral,'old_style_control')
    assert original['paragraph_text']==alternate['paragraph_text'] and original['counts']==alternate['counts']
    assert original['fonts_by_text_run']==alternate['fonts_by_text_run'] and original['table_edges']==alternate['table_edges']
    assert original['cell_margin_rules']==alternate['cell_margin_rules'] and original['explicit_page_margin_twips']==alternate['explicit_page_margin_twips']
    exc=None
    with TemporaryDirectory() as work:
        try:old(Path(work),{k:v for k,v in args.items() if k not in neutral_styles})
        except ValueError as e:exc=str(e)
        assert exc and not (Path(work)/'output.docx').exists()
    def para(v):return '<w:p><w:r><w:t>'+escape(v)+'</w:t></w:r></w:p>'
    minimal_args={'body_xml':para(args['title'])}
    write(HERE/'new_minimal_args.json',minimal_args)
    minimal=native(modern.save_word_xml,minimal_args,'new_one_paragraph')
    assert minimal['counts']['p']==minimal['counts']['r']==1
    # Isolate the effect of retaining every original paragraph and cell string as plain paragraphs.
    flat=native(modern.save_word_xml,{'body_xml':''.join(para(p) for p in original['paragraph_text'])},'new_same_text_no_format')
    assert flat['paragraph_text']==original['paragraph_text']
    for plain in (minimal,flat):
        assert all(plain['counts'][k]==0 for k in ['tbl','tc','tr','tblBorders','rFonts','sz','sectPr','pgMar','pgSz','pPr','rPr','spacing','jc'])
        assert plain['explicit_page_breaks']==0 and plain['number_of_border_rules']==0
    for sample in (original,alternate,minimal,flat):
        sample['paragraph_text_sha256']=sha256(json.dumps(sample.pop('paragraph_text'),ensure_ascii=False).encode()).hexdigest()
    result={'scope':'Registered deterministic authoring tools; no evaluator or model invoked. Counts are explicit OOXML, not visual defaults of Word.',
            'source':{'archived_model_docx':str((ORIGINAL/'output.docx').relative_to(ROOT)),'reward':str((ORIGINAL/'reward.json').relative_to(ROOT)),
                      'trajectory':str((ORIGINAL/'trajectory.jsonl').relative_to(ROOT)),'score_from_archive':model['score'],
                      'registered_legacy_code_sha256':digest(code),'registered_modern_code_sha256':digest(newsrc)},
            'old_args':{'number_of_required_top_level_fields':len(args),'fields':list(args),'headings':len(args['sections']),
                        'model_written_narrative_paragraphs':sum(len(s['paragraphs']) for s in args['sections']),
                        'model_supplied_header_columns':len(args['headers']),'model_supplied_data_rows':len(args['rows']),
                        'model_supplied_data_cells':sum(map(len,args['rows'])),'top_fields':len(args['top_fields']),'bottom_fields':len(args['bottom_fields'])},
            'neutral_style_substitutions':neutral_styles,'literal_omission_result':exc,'original':original,'style_control':alternate,
            'minimal':minimal,'same_business_text_as_paragraphs':flat}
    write(HERE/'results.json',result)
    print('original',original['sha256'],original['counts'],original['font_sizes_pt_by_text_run'],result['old_args'])
    print('pages',original['explicit_page_sizes_twips'],original['explicit_page_margin_twips'],'border',len(original['table_edges']))
    print('minimal',minimal['counts']['p'],minimal['counts']['tbl'],minimal['counts']['pgMar'],minimal['counts']['sz'])
    print('flat',flat['counts']['p'],flat['counts']['tbl'])
if __name__=='__main__':main()
