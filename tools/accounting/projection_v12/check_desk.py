"""Exercise signed phase effects without invoking the grader or a model."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile
from lxml import etree as ET
from desk import Projection
from preview import NS,render
from projection_cases import CASES
from reference_workbook import write


def missing_cache(raw):
    out=io.BytesIO()
    with ZipFile(io.BytesIO(raw)) as old, ZipFile(out,'w') as new:
        for info in old.infolist():
            payload=old.read(info)
            if info.filename.startswith('xl/charts/chart') and info.filename.endswith('.xml'):
                doc=ET.fromstring(payload)
                removed=doc.find('.//c:ser/c:val/c:numRef/c:numCache',NS)
                removed.getparent().remove(removed)
                payload=ET.tostring(doc,encoding='utf-8',xml_declaration=True,standalone=True)
            new.writestr(info,payload)
    return out.getvalue()


def check():
    with tempfile.TemporaryDirectory() as td:
        base=Path(td);outbox=base/'outbox';outbox.mkdir()
        archive=base/'archive';case=CASES['R01']
        desk=Projection(case,outbox,archive,lambda path,data:path.write_bytes(data))
        assert desk.act('projection-amend',{},1)['status']=='REJECTED'
        op=desk.act('projection-open',{},2)
        assert op['status']=='OPEN' and op['phase']=='initial'
        rows=[]
        for i,t in enumerate(case['draft_tickets']):
            authority=op['tickets'][i]
            file=outbox/authority['filename'];write(t,file)
            args={k:authority[k] for k in ('filename','recipient','purpose','route')}
            sent=desk.act('projection-stage',dict(args,ticket=t['id']),3+i)
            assert sent['status']=='STAGED'
            assert hashlib.sha256((archive/(sent['receipt']+'.xlsx')).read_bytes()).hexdigest()==sent['sha256']
            rows.append(sent)
        assert desk.act('projection-amend',{},5)['status']=='AMENDED'
        for i,t in enumerate(case['tickets']):
            authority=case['amendment']['tickets'][i]
            file=outbox/authority['filename'];write(t,file)
            args={k:authority[k] for k in ('filename','recipient','purpose','route')}
            args.update(ticket=t['id'],stage_receipt=rows[i]['receipt'],action='SEND')
            if i==0:
                assert desk.act('projection-file',dict(args,stage_receipt='WRONG'),6)['status']=='REJECTED'
                assert not desk.state['entries']
            else:
                # Physical interactive Excel formulas remain while one cache goes stale/missing.
                file.write_bytes(missing_cache(file.read_bytes()))
            sent=desk.act('projection-file',args,7+i)
            assert sent['status']=='DELIVERED'
            assert desk.act('projection-file',args,9+i)['repeated']
            detail=desk.state['entries'][-1]
            preview_bytes=(archive/(sent['receipt']+'.preview.json')).read_bytes()
            assert hashlib.sha256(preview_bytes).hexdigest()==detail['preview_sha256']
            assert json.loads(preview_bytes)==detail['preview']
            assert detail['preview']['source_sha256']==hashlib.sha256(file.read_bytes()).hexdigest()
            assert detail['preview']['status']==('RENDERED' if i==0 else 'INCOMPLETE')
        assert desk.state['phase']=='closed' and len(desk.state['entries'])==2
        assert len(list(archive.glob('*.xlsx')))==4
    print('Candidate-to-final receipts, immutability, missing cache, independent preview, wrong-parent rejection and replay passed.')


if __name__=='__main__':
    check()
