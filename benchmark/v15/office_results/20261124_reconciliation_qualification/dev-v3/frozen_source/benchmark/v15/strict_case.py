"""Freeze or reproduce the strict image-only assignments without touching earlier dockets."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from office_scans import Sheet, image_info, _publish
from strict_tasks import strict_spec

HERE=Path(__file__).resolve().parent
CANONICAL=HERE/'strict_cases'


def canonical_json(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()


def write_key(path,key):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(key,sort_keys=True,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


def public_identifiers(key):
    return {k:key[k] for k in ('label','family','title','layout') } | {
        'headers':key['table']['headers'],'sections':[s['heading'] for s in key['sections']],
        'settlement_heading':key['settlement_table']['heading'],'settlement_headers':key['settlement_table']['headers'],
        'closing_heading':key['closing_section']['heading']}


def build(case_dir,label,family,render=False):
    spec=strict_spec(label,family)
    pages,key=spec['pages'],spec['key']
    case=Path(case_dir)
    canonical=CANONICAL/label/family
    if case.resolve().is_relative_to((HERE/'office_cases').resolve()):
        raise ValueError('Historical image registrations are immutable')
    from strict_layout_forms import specimen_args
    from strict_notice import specimen_args as notice_specimen
    digest=sha256(canonical_json([pages,public_identifiers(key),specimen_args(key),notice_specimen(key)])).hexdigest()
    if render:
        from strict_layout import render_specimen
        from strict_notice import render_specimen as render_notice
        from PIL import Image

        case.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=case) as tmp:
            tmp=Path(tmp); assets=tmp/'scans'; assets.mkdir()
            total=len(pages)+4
            for position,page in enumerate(pages,1):
                for scale in (1.0,.94,.88,.82,.78):
                    sheet=Sheet(page,key,position,total,scale)
                    if sheet.paint():break
                else:
                    raise ValueError(f'{label}/{family} page {position}: content overflows at minimum size')
                sheet.image.save(assets/f'page-{position:02d}.png',compress_level=8)
            pictures=render_specimen(key,tmp/'specimen')+[render_notice(key,tmp/'notice')]
            if len(pictures)!=4:
                raise ValueError('Three internal sheets and one restricted outward sheet are required')
            for position,source in enumerate(pictures,len(pages)+1):
                with Image.open(source) as image: clean=image.convert('RGB')
                clean.info.clear()
                clean.save(assets/f'page-{position:02d}.png',compress_level=8)
            manifest={'source_sha256':digest,'images':[image_info(p) for p in sorted(assets.glob('*.png'))]}
            _publish(assets,case,manifest)
    else:
        manifest=json.loads((canonical/'tests/scan_inventory.json').read_bytes())
        inputs=canonical/'input/scans'
        actual=[image_info(p) for p in sorted(inputs.iterdir())]
        if actual!=manifest['images'] or manifest['source_sha256']!=digest or len(actual)!=len(pages)+4:
            raise ValueError(f'Strict scan master differs from its registered source: {canonical}')
        if case.resolve()!=canonical.resolve(): _publish(inputs,case,manifest)
    write_key(case/'tests/visual.json',key)
    write_key(case/'tests/desk_opening.json',key['clearing']['opening'])
    return case
