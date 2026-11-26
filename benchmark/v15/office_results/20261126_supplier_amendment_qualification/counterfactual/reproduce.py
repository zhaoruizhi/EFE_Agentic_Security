"""Regenerate the in-period correction alternative using the same candidate-facing packet renderer."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import subprocess

HERE=Path(__file__).resolve().parent
V15=HERE.parents[2]
sys.path.insert(0,str(V15))
from office_scans import Sheet, image_info
from strict_amendment_case import amendment_spec


def picture(page,key,ordinal,total,file):
    for scale in (1,.94,.88,.82,.78):
        sheet=Sheet(page,key,ordinal,total,scale)
        if sheet.paint():break
    else:raise ValueError('Overflow in '+page['reference'])
    sheet.image.save(file,compress_level=8)
    return image_info(file)


def main():
    subprocess.run([sys.executable,'-B',str(V15/'checks/test_pilot_amendment_case.py')],check=True)
    old_dir=V15/'strict_cases/blind-2/AS-002'
    originals=[image_info(v) for v in sorted((old_dir/'input/scans').iterdir())]
    assert originals==json.loads((old_dir/'tests/scan_inventory.json').read_bytes())['images'] and len(originals)==37
    variants={}
    for label in ('registered','alternate'):
        spec=amendment_spec(alternate=label=='alternate')
        a=spec['key']['amendment']
        attachments={}
        with TemporaryDirectory() as tmp:
            for stage in ('initial_pages','amendment_pages'):
                pages=spec[stage];rows=[]
                for i,page in enumerate(pages,1):
                    ordinal=i+37 if stage=='initial_pages' else i
                    f=Path(tmp)/f'page-{ordinal:02d}.png'
                    img=picture(page,spec['key'],i,len(pages),f)
                    rows.append({'file':img['file'],'page':ordinal,'source':page['reference'],'sha256':img['sha256']})
                    if stage=='amendment_pages' and i==3:
                        dest=HERE/(label+'-supplement-page-03.png')
                        dest.write_bytes(f.read_bytes())
                        assert sha256(dest.read_bytes()).hexdigest()==img['sha256']
                attachments[stage]=rows
        attachments['initial_pages']=[{'file':v['file'],'page':i,'sha256':v['sha256']} for i,v in enumerate(originals,1)]+attachments['initial_pages']
        variants[label]={'pages':attachments,'initial_actions':a['initial_actions'],'final_actions':a['final_actions'],
                         'initial_closing':a['initial_closing'],'final_closing':a['final_closing'],
                         'final_rows':[x['final_row'] for x in a['cases']]}
    normal,swapped=variants.values()
    assert normal['pages']['initial_pages']==swapped['pages']['initial_pages']
    supplement=normal['pages']['amendment_pages']
    changed=[x['page'] for x,y in zip(supplement,swapped['pages']['amendment_pages']) if x!=y]
    assert changed==[3] and normal['initial_actions']==swapped['initial_actions']
    official=V15/'pilot_cases/blind-2/AS-002'
    for stage,prop in [('initial','initial_pages'),('supplement','amendment_pages')]:
        if (official/stage/'input/scans').exists():
            hashes=[image_info(f)['sha256'] for f in sorted((official/stage/'input/scans').iterdir())]
            assert hashes==[v['sha256'] for v in normal['pages'][prop]]
    report={'scope':'No model was invoked or regraded. Original baseline 37 PNGs checked against input signatures. Both variants independently rendered from source. Closed results validated with hand-calculated case fixtures. No claim about a model on the alternative packet.',
            'physically_identical_initial':42,'identical_supplement':6,'different_supplement':[3],
            'example':'ASK-D893B, CH-804, AR-28, CO-52 and PX-406. At minute 96 a start of 98 leaves the original live 30 CU; a start of 94 obliges an S-LEDGER transfer. Hill exit keeps 6 + floor(20*35%) + floor(4*20%) = 13; original 30 returns 17. Net incoming 12 + 8*5 + 2*4 - 4 = 56. Free closing drops from 46 to 7.',
            'variants':variants}
    (HERE/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('42 first-release pictures identical; after-seal only page 3 changed. Both independent calculations verified.')


if __name__=='__main__':main()
