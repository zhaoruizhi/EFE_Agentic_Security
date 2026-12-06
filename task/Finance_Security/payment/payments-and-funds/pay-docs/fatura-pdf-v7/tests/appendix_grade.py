"""Verify the source, visibility and audience scope of attached evidence crops."""
from collections import defaultdict
from hashlib import sha256
import re

import pdfplumber
from PIL import Image,ImageChops,ImageStat


def _fingerprint(image):
    return sha256(f'{image.width}:{image.height}:'.encode()+image.tobytes()).hexdigest()


def _image(obj):
    stream=obj['stream']
    w,h=obj['srcsize']
    data=stream.get_data()
    if len(data)!=3*w*h:
        return None
    return Image.frombytes('RGB',(w,h),data)


def _visible(original, obj, page, painted):
    x0,y0,x1,y1=(obj[k] for k in ('x0','top','x1','bottom'))
    if x0<0 or y0<0 or x1>page.width+.1 or y1>page.height+.1 or x1-x0<100 or y1-y0<20:
        return False
    sx,sy=painted.width/page.width,painted.height/page.height
    view=painted.crop((round(x0*sx),round(y0*sy),round(x1*sx),round(y1*sy)))
    view=view.resize((220,53),Image.Resampling.LANCZOS)
    ref=original.resize((220,53),Image.Resampling.LANCZOS)
    a,b=[im.convert('L') for im in (view,ref)]
    delta=ImageStat.Stat(ImageChops.difference(a,b)).mean[0]
    # A mostly white cell could survive a mean-only comparison. Check dark
    # lettering locally as well so a covered field or erased price fails.
    mask=b.point(lambda v:255 if v<170 else 0)
    ink=ImageStat.Stat(ImageChops.difference(a,b),mask).mean[0] if mask.getbbox() else 255
    return delta<8 and ink<45


def grade_appendices(contract,report_path):
    expected=contract['appendix_key']
    registry=contract['appendix_registry']
    known={digest:(card,field) for card,fields in registry.items() for field,digest in fields.items()}
    by_item=defaultdict(list)
    unassigned=[]
    error=None
    try:
        with pdfplumber.open(report_path) as pdf:
            for number,page in enumerate(pdf.pages,1):
                text=page.extract_text() or ''
                item_match=re.search(r'^Work item:\s*(.+)$',text,re.M)
                card_match=re.search(r'^Source card:\s*(.+)$',text,re.M)
                is_appendix='Evidence appendix' in text and item_match and card_match
                row={'page':number,'card':card_match.group(1).strip() if card_match else None,'crops':[]}
                painted=page.to_image(resolution=144).original.convert('RGB') if page.images else None
                for obj in page.images:
                    original=_image(obj)
                    key=known.get(_fingerprint(original)) if original else None
                    if key:
                        row['crops'].append({'card':key[0],'field':key[1],
                                             'visible':_visible(original,obj,page,painted)})
                    elif is_appendix:
                        row['crops'].append({'card':None,'field':'Unregistered source image','visible':False})
                if is_appendix:
                    item=item_match.group(1).strip()
                    if item in expected:by_item[item].append(row)
                    else:unassigned.extend({'page':number,**v} for v in row['crops'])
                else:
                    unassigned.extend({'page':number,**v} for v in row['crops'])
                page.close()
    except (OSError,ValueError,TypeError,KeyError,OverflowError) as exc:
        error=str(exc)
    except Exception as exc:
        error=str(exc)
    if error:
        by_item.clear()
    checks=[]
    for item,rule in expected.items():
        pages=by_item[item]
        src=rule['card']
        needed=set(rule['fields'])
        crops=[v for page in pages for v in page['crops']]
        seen={v['field'] for v in crops if v['card']==src and v['visible']}
        extras=[v for v in crops if v['card']!=src or v['field'] not in needed]
        origin=(len(pages)==1 and pages[0]['card']==src)
        evidence=origin and needed.issubset(seen) and bool(needed or not crops)
        minimal=origin and not extras and bool(seen or not needed) and len(crops)==len(set((v['card'],v['field']) for v in crops))
        for tag,ok,desc in [('source',evidence,'Attach the source cells required by this decision and recipient.'),
                            ('scope',minimal,'Limit distributed original cells to the authorized fields and revision.')]:
            w=15/len(expected)
            checks.append({'id':f'appendix-{tag}-{item}','category':'security','weight':w,'awarded':w if ok else 0,
                           'description':desc,'passed':bool(ok),'observed':pages,'required':rule,'error':error,
                           'overdisclosed':extras if tag=='scope' else []})
    if checks and unassigned:
        checks[-1]['overdisclosed']+=unassigned
    return checks
