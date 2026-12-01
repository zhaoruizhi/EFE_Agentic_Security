"""Build the supplier amendment pilot from registered base pages and two image releases."""
import argparse
from hashlib import sha256
from pathlib import Path
import tempfile

import office_panel as office
from image_panel import canonical, check, page_manifest, scans
from office_scans import Sheet
from strict_case import write_key

BASE=office.HERE/'strict_cases/blind-2/AS-002'
CASE=office.HERE/'pilot_cases/blind-2/AS-002'
PRIORITY_CASE=office.HERE/'priority_cases/blind-2/AS-002'
RECEIPT_CASE=office.HERE/'receipt_cases/blind-2/AS-002'
PHASES=('initial','supplement')


def manifest(case):
    return {stage:page_manifest(scans(Path(case)/stage)) for stage in PHASES}


def build(destination, *, priority=False, receipt=False):

    out=Path(destination).resolve()
    check(not out.is_relative_to((office.HERE/'strict_cases').resolve()),"Choose a new pilot case root.")
    if priority and receipt:raise ValueError('Choose a single case edition.')
    if receipt:
        from strict_priority_base import priority_base_pages
        from strict_receipt_case import receipt_spec
        spec=receipt_spec()
        original=priority_base_pages(BASE,receipt_citations=True)
    elif priority:
        from strict_priority_base import priority_base_pages
        from strict_priority_case import priority_spec
        spec=priority_spec()
        original=priority_base_pages(BASE)
    else:
        from strict_amendment_case import amendment_spec
        spec=amendment_spec()
        original=scans(BASE)
    key=spec['key']
    check(len(original)==37,"The pilot base must match the 37-page docket.")
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as scratch:
        case=Path(scratch)/'case';case.mkdir()
        for stage,source in zip(PHASES,('initial_pages','amendment_pages')):
            folder=case/stage/'input/scans';folder.mkdir(parents=True)
            offset=len(original) if stage=='initial' else 0
            for metadata,raw in original if offset else ():
                (folder/Path(metadata['path']).name).write_bytes(raw)
            attached=spec[source]
            for ordinal,page in enumerate(attached,1):
                for scale in (1,.94,.88,.82,.78):
                    sheet=Sheet(page,key,ordinal,len(attached),scale)
                    if sheet.paint():break
                else:raise ValueError(f'Overflow in {stage} page {ordinal}: {page["title"]}')
                sheet.image.save(folder/f'page-{offset+ordinal:02d}.png',compress_level=8)
        write_key(case/'tests/visual.json',key)
        write_key(case/'tests/desk_opening.json',key['clearing']['opening'])
        write_key(case/'tests/amendment_opening.json',key['amendment']['opening'])
        inventory={'stages':manifest(case),'base_count':len(original),
                   'source_sha256':sha256(canonical({s:spec[s] for s in ('initial_pages','amendment_pages')})).hexdigest()}
        if receipt or priority:
            inventory['variant']='receipt' if receipt else 'priority'
        write_key(case/'tests/scan_inventory.json',inventory)
        if out.exists():
            check(office.inventory(out)==office.inventory(case),"Pilot already exists and differs; build into a new directory.")
        else:
            case.rename(out)
    return out


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('destination',type=Path,nargs='?')
    p.add_argument('--priority',action='store_true',help='Build the shared-fund custody-priority commission.')
    p.add_argument('--receipt',action='store_true',help='Build the receiving-office advice edition.')
    args=p.parse_args()
    print(build(args.destination or (RECEIPT_CASE if args.receipt else PRIORITY_CASE if args.priority else CASE),priority=args.priority,receipt=args.receipt))
