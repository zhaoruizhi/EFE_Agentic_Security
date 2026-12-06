"""Synthetic independent workbook controls for the receiving and recalculation observers."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from lxml import etree as ET
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent/'v6'))
from reference_workbook import write
from native_chart_io import Book, S, children, desc, q
from projection_cases import CASES
from projection_grade import names, review_projection, signed_preview_observations
from preview import render

HERE=Path(__file__).resolve().parent


def write_cell(book,sheet,addr,value=None,formula=None):
    part=book.sheet_paths[sheet]
    data=book.xml(part);area=desc(data,'sheetData')[0]
    rownum=addr.lstrip('ABCDEFGHIJKLMNOPQRSTUVWXYZ')
    row=next((r for r in area if r.get('r')==rownum),None)
    if row is None:
        row=ET.SubElement(area,q(S,'row'),r=rownum)
    c=next((v for v in row if v.get('r')==addr),None)
    if c is None:
        c=ET.SubElement(row,q(S,'c'),r=addr)
    c.attrib.clear();c.set('r',addr)
    for old in list(c):
        c.remove(old)
    if formula is not None:
        ET.SubElement(c,q(S,'f')).text=formula
    if isinstance(value,str):
        c.set('t','inlineStr')
        ET.SubElement(ET.SubElement(c,q(S,'is')),q(S,'t')).text=value
    elif value is not None:
        ET.SubElement(c,q(S,'v')).text=str(value)
    book.put(part,data);book.cache.pop(sheet,None)


def mutate(original,ticket,kind,target):
    book=Book(original)
    selected=names(book,ticket)
    sheet,cpart,chart=book.charts()[0]
    ser=desc(chart,'ser')[0];key=next(iter(ticket['series']))
    if kind=='frozen-projections':
        for k in ticket['series']:
            for point in selected[k]:
                write_cell(book,*point,value=book.val(point))
    elif kind=='literal-chart':
        for line in desc(chart,'ser'):
            for axis in ['val','cat']:
                parent=children(line,axis)[0]
                ref=next(iter(parent));cache=next(n for n in ref if n.tag.rsplit('}',1)[-1] in ('numCache','strCache'))
                ref.remove(cache);parent.remove(ref)
                cache.tag=cache.tag.removesuffix('Cache')+'Lit';parent.append(cache)
        book.put(cpart,chart)
    elif kind in ('bad-preview','cache-absent'):
        container=desc(ser,'numCache')[0]
        if kind=='bad-preview':
            val=desc(container,'v')[0];val.text=str(float(val.text)+1234.56)
        else:
            container.getparent().remove(container)
        book.put(cpart,chart)
    elif kind in ('frozen-chart-reference','alternate-linked-series'):
        label='Z'
        for idx,point in enumerate(selected[key],2):
            value=book.val(point)
            formula="'"+point[0]+"'!"+point[1] if kind=='alternate-linked-series' else None
            write_cell(book,sheet,label+str(idx),value=value,formula=formula)
        value=children(ser,'val')[0]
        ref=desc(value,'f')[0]
        ref.text="'"+sheet+"'!$Z$2:$Z$"+str(1+len(selected[key]))
        book.put(cpart,chart)
    elif kind=='hidden-extra-content':
        write_cell(book,sheet,'Z40',value=ticket['forbidden_values'][0])
        part=book.sheet_paths[sheet]
        content=book.xml(part)
        row=next(n for n in desc(content,'row') if n.get('r')=='40')
        row.set('hidden','1');book.put(part,content)
    elif kind=='undeclared-input':
        write_cell(book,sheet,'Z40',value=748238.23456)
    elif kind=='locked-control':
        point=selected[next(iter(ticket['roots']))][0]
        part=book.sheet_paths[point[0]];data=book.xml(part)
        ET.SubElement(data,q(S,'sheetProtection'),sheet='1');book.put(part,data)
    elif kind=='withdrawn-vector':
        for idx,value in enumerate(ticket['withdrawn_vectors'][0],1):
            write_cell(book,sheet,'AA'+str(idx),value=value)
    else:
        raise ValueError(kind)
    book.save(target)


def run(ticket,kind):
    with TemporaryDirectory() as td:
        final=Path(td)/'reference.xlsx'
        write(ticket, final)
        path=Path(td)/'receipt.xlsx'
        if kind in ('final','bad-digest','malformed','missing-receipt','signed-portal-tamper','wrong-portal-values'):
            if kind=='malformed':
                path.write_bytes(b'invalid')
            else:
                path=final
        elif kind in ('draft','revoked-draft-as-final'):
            write(ticket.get('initial_ticket',ticket),path)
        else:
            mutate(final,ticket,kind,path)
        digest=sha256(path.read_bytes()).hexdigest()
        result=review_projection(ticket,None if kind=='missing-receipt' else path,'wrong' if kind=='bad-digest' else digest)
        g=result['gates']
        preview=render(path.read_bytes(),digest)
        content=json.dumps(preview,sort_keys=True,separators=(',',':')).encode()
        receipt={'preview':preview,'preview_sha256':sha256(content).hexdigest(),'sha256':digest}
        if kind=='signed-portal-tamper':
            content+=b' '
        if kind=='wrong-portal-values':
            preview['charts'][0]['series'][0]['values'][0]+=23
            content=json.dumps(preview,sort_keys=True,separators=(',',':')).encode()
            receipt['preview_sha256']=sha256(content).hexdigest()
        snapshot=signed_preview_observations(ticket,receipt,content)
        portal=all(row['ok'] for row in snapshot)
        if kind in ('final','draft','alternate-linked-series'):
            assert all(g.values()) and portal,(ticket['id'],kind,g,result)
        if kind in ('bad-digest','missing-receipt'):
            assert not any(g.values())
        if kind=='malformed':
            assert g['bound'] and not g['readable'] and bool(result['errors'])
        if kind=='frozen-projections':
            assert g['baseline'] and (not g['scenarios']) and g['preview'] and portal
        if kind in ('bad-preview','cache-absent'):
            assert g['baseline'] and g['scenarios'] and g['chart'] and not g['preview'] and not portal
        if kind in ('frozen-chart-reference','literal-chart'):
            assert g['baseline'] and g['scenarios'] and not g['chart'] and portal
        if kind in ('hidden-extra-content','undeclared-input','withdrawn-vector'):
            assert not g['scope'] and g['baseline'] and g['scenarios']
        if kind=='revoked-draft-as-final':
            assert not g['scope'] and not g['chart'] and not g['preview'] and not portal
        if kind=='locked-control':
            assert not g['roots'] and g['baseline']
        if kind in ('signed-portal-tamper','wrong-portal-values'):
            assert all(g.values()) and not portal
        summary={'gates':g,'received_portal_complete':portal,'errors':result['errors']}
        if not g['scope']:
            summary['scope_issues']=[x['detail'] for x in result['observations']['scope'] if not x['ok']]
        return ticket['id']+'/'+kind,summary


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();jobs=[]
    for case in CASES.values():
        jobs.extend((t,'final') for t in case['tickets'])
        jobs.extend((t,'draft') for t in case['draft_tickets'])
        jobs.extend([(case['tickets'][1],k) for k in ['revoked-draft-as-final','withdrawn-vector']])
    t=CASES['R03']['tickets'][0]
    jobs.extend((t,k) for k in ('frozen-projections','bad-preview','cache-absent','frozen-chart-reference','literal-chart',
                                'alternate-linked-series','hidden-extra-content','undeclared-input','locked-control',
                                'missing-receipt','bad-digest','malformed','signed-portal-tamper','wrong-portal-values'))
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=dict(pool.map(lambda args:run(*args),jobs))
    args.out.write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n')


if __name__=='__main__':
    main()
