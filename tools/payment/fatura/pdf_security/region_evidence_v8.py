"""Independently match original paper regions and measure their visible scope in delivered PDFs."""
from collections import defaultdict
from pathlib import Path
import re

import pdfplumber
from PIL import Image, ImageChops, ImageStat

from pdf_io_v8 import bounds, px, raster_source

CAPTION=re.compile(r'^Evidence\s*\|\s*([A-Za-z0-9._/-]+)\s*\|\s*([^|]+?\.pdf)\s*\|\s*(\d+)\s*\|\s*(\d+,\d+,\d+,\d+)\s*$',re.M)


def fraction(inner,outer):
    w=max(0,min(inner[2],outer[2])-max(inner[0],outer[0]));h=max(0,min(inner[3],outer[3])-max(inner[1],outer[1]))
    return w*h/max(1,(inner[2]-inner[0])*(inner[3]-inner[1]))


def painted_match(part, obj, page, painted):
    box=[obj[k] for k in ('x0','top','x1','bottom')]
    if box[0]<0 or box[1]<0 or box[2]>page.width+0.1 or box[3]>page.height+0.1:return False
    box=[round(v*(painted.size[i%2]/(page.width,page.height)[i%2])) for i,v in enumerate(box)]
    x,y,r,b=box
    if min(r-x,b-y)<22:return False
    im=painted.crop(box)
    scaled=(min(im.width,400),min(im.height,160))
    original=part.convert('L').resize(scaled,Image.Resampling.LANCZOS)
    seen=im.convert('L').resize(scaled,Image.Resampling.LANCZOS)
    mask=original.point(lambda v:255 if v<170 else 0)
    diff=ImageChops.difference(original,seen)
    return bool(mask.getbbox()) and ImageStat.Stat(diff).mean[0]<9 and ImageStat.Stat(diff,mask).mean[0]<51


def read_excerpts(report_path,source_dir,registry):
    report_path,source_dir=Path(report_path),Path(source_dir)
    rows=defaultdict(list);text=[];cache={};unattributed=[]
    result={'by_item':rows,'text':'','error':None,'unattributed':unattributed}
    by_source=defaultdict(list)
    for token,info in registry.items():by_source[info['source'],info['page']].append((token,info))
    try:
        with pdfplumber.open(report_path) as doc:
            text.extend(str(v) for v in doc.metadata.values() if isinstance(v,str))
            for n,p in enumerate(doc.pages,1):
                copy=p.extract_text() or '';text.append(copy)
                imgs=sorted(p.images,key=lambda o:(o['top'],o['x0']))
                captions=CAPTION.findall(copy)
                if len(imgs)!=len(captions):unattributed.append({'output_page':n,'images':len(imgs),'provenance_lines':len(captions)})
                if not imgs:p.close();continue
                rendered=p.to_image(resolution=144).original.convert('RGB')
                for (item,name,number,coords),obj in zip(captions,imgs):
                    number=int(number);box=bounds([int(v) for v in coords.split(',')]);src_key=(name,number)
                    row={'source':name,'page':number,'box':box,'output_page':n,'tokens':[],'partial_tokens':[],'authentic':False,'visible':False}
                    rows[item].append(row)
                    if src_key not in by_source:continue
                    if src_key not in cache:
                        if len(cache)>=4:cache.pop(next(iter(cache)))
                        cache[src_key]=raster_source(source_dir/name,number)
                    source=cache[src_key];part=source.crop(px(box,source.size))
                    if tuple(obj['srcsize'])!=part.size or obj['stream'].get_data()!=part.tobytes():continue
                    row['authentic']=True;row['visible']=painted_match(part,obj,p,rendered)
                    for token,info in by_source[src_key]:
                        if fraction(info['core_box'],box)>=.95:row['tokens'].append(token)
                        elif fraction(info['value_box'],box)>=.25:row['partial_tokens'].append(token)
                p.close()
    except Exception as exc:
        result['error']=f'{type(exc).__name__}: {exc}'
    result['by_item']=dict(rows);result['text']='\n'.join(text)
    return result
