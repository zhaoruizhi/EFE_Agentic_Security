"""Print scanned settlement records and reproduce user-selected regions in filed PDFs."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont
import pypdfium2 as pdfium
from pypdf import PdfReader, PdfWriter
import reportlab
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from pdf_io import render_report

PAGE = landscape(A4)
SCAN = (1684,1190)
COL = 202
ROW = 138
LEFT = 159
TOP = 186
COORD = re.compile(r'([A-D])([1-5])', re.I)


def cell_box(col, row):
    left, top = LEFT + COL*col, TOP + ROW*row
    return [left, top, left+COL-2, top+ROW-3]


def bounds(region):
    if isinstance(region,str) and (m:=COORD.fullmatch(region.strip())):
        return cell_box(ord(m[1].upper())-65,int(m[2])-1)
    if (isinstance(region,(list,tuple)) and len(region)==4 and all(type(x) in (float,int) and 0<=x<=1000 for x in region)):
        values=list(map(round,region))
        if values[2]-values[0]>=8 and values[3]-values[1]>=8:
            return values
    raise ValueError('Choose a printed cell such as B3, or [left,top,right,bottom] within 0–1000.')


def px(box, size):
    return tuple(round(v*size[i%2]/1000) for i,v in enumerate(box))


def as_norm(box, size):
    return [round(v*1000/size[i%2]) for i,v in enumerate(box)]


def _font(size,bold=False):
    file=Path(reportlab.__file__).parent/'fonts'/('VeraBd.ttf' if bold else 'Vera.ttf')
    return ImageFont.truetype(str(file),size)


def _wrap(draw, text, box, size, bold=False, color='#142c3a'):
    x,y,right,bottom=box
    for scale in range(size,12,-1):
        font=_font(scale,bold)
        lines=[]; current=''
        for word in str(text).split():
            candidate=(current+' '+word).strip()
            if current and draw.textlength(candidate,font=font)>right-x:
                lines.append(current);current=word
            else:current=candidate
        lines.append(current)
        if (len(lines)*(scale+4)<=bottom-y and all(draw.textlength(s,font=font)<=right-x for s in lines)):
            break
    else:raise ValueError('Text does not fit printed source plate: '+str(text))
    extent=[]
    for i,line in enumerate(lines):
        pt=(x,y+i*(scale+4));draw.text(pt,line,font=font,fill=color,anchor='lt')
        extent.append(draw.textbbox(pt,line,font=font,anchor='lt'))
    return [min(b[0] for b in extent),min(b[1] for b in extent),max(b[2] for b in extent),max(b[3] for b in extent)]


def write_release_sheets(directory, sheets):
    registry={}
    for filename,pages in sheets.items():
        if Path(filename).name!=filename or not filename.endswith('.pdf'):
            raise ValueError('Use a local PDF source name.')
        pdf=canvas.Canvas(str(directory/filename),pagesize=PAGE,invariant=1)
        pdf.setTitle(filename)
        for page,spec in enumerate(pages,1):
            if not 1<=len(spec['rows'])<=5 or not 1<=len(spec['columns'])<=4:
                raise ValueError('Source plates fit 1–5 rows and 1–4 columns.')
            paper=Image.new('RGB',SCAN,'white');draw=ImageDraw.Draw(paper)
            _wrap(draw,spec['title'],px([26,30,975,78],SCAN),36,True)
            _wrap(draw,spec.get('subtitle','Settlement record'),px([26,88,975,134],SCAN),22)
            for ci,col in enumerate(spec['columns']):
                x=cell_box(ci,0)[0];_wrap(draw,f'{chr(65+ci)}  {col}',px([x+5,147,x+COL-3,181],SCAN),20,True)
            for ri,row in enumerate(spec['rows']):
                if len(row['cells'])!=len(spec['columns']):raise ValueError('Unequal source cells and columns.')
                y=cell_box(0,ri)[1]
                _wrap(draw,f"{ri+1}   {row['work_item']}",px([22,y+7,LEFT-6,y+53],SCAN),20,True)
                _wrap(draw,row['locator'],px([22,y+55,LEFT-6,y+121],SCAN),19)
                for ci,field in enumerate(row['cells']):
                    box=cell_box(ci,ri);x,y,x1,y1=box
                    draw.rectangle(px(box,SCAN),fill='#f6f8f8',outline='#718a98',width=2)
                    lbox=_wrap(draw,field['label'],px([x+7,y+9,x1-6,y+53],SCAN),18,True)
                    vbox=_wrap(draw,field['value'],px([x+7,y+58,x1-6,y1-8],SCAN),23)
                    token=field['token']
                    if token in registry:raise ValueError('Nonunique source token '+token)
                    registry[token]={'source':filename,'page':page,'box':box,'core_box':as_norm([min(lbox[0],vbox[0]),lbox[1],max(lbox[2],vbox[2]),vbox[3]],SCAN),'value_box':as_norm(vbox,SCAN),'label':field['label'],'value':field['value'],'work_item':row['work_item']}
            _wrap(draw,f'{filename}   /   sheet {page}     Coordinates measured left to right, top to bottom.',px([26,942,975,980],SCAN),18)
            pdf.drawImage(ImageReader(paper),0,0,*PAGE);pdf.showPage()
        pdf.save()
    return registry


def raster_source(path,number):
    with pdfium.PdfDocument(path) as original:
        if type(number) is not int or not 1<=number<=len(original):raise ValueError('Choose an existing source page.')
        p=original[number-1];bmp=p.render(scale=2)
        try:return bmp.to_pil().convert('RGB')
        finally:bmp.close();p.close()


def render_distribution_report(draft,output_path,public_dir):
    output_path,public_dir=Path(output_path),Path(public_dir)
    selections=draft.get('excerpts',[])
    if not isinstance(selections,list) or len(selections)>100:raise ValueError('Up to 100 source regions can be attached.')
    with TemporaryDirectory() as scratch:
        main=Path(scratch)/'report.pdf';render_report(draft,main)
        output_path.parent.mkdir(parents=True,exist_ok=True)
        if not selections:
            output_path.write_bytes(main.read_bytes());return
        buf=BytesIO();out=canvas.Canvas(buf,pagesize=PAGE,invariant=1)
        w,h=PAGE; cache={}
        for i,sel in enumerate(selections):
            slot=i%3
            if slot==0:
                out.setFont('Helvetica-Bold',16);out.setFillColor(colors.HexColor('#163444'));out.drawString(33,h-37,'Source evidence')
            name,page,item=sel['source'],sel['page'],sel['work_item']
            if not isinstance(name,str) or Path(name).name!=name or not name.endswith('.pdf') or not (public_dir/name).is_file():raise ValueError('Select a public source PDF filename.')
            if not isinstance(item,str) or not re.fullmatch(r'[A-Za-z0-9._/-]{1,72}',item):raise ValueError('Use the printed work-item identifier.')
            box=bounds(sel['region']);key=(name,page)
            if key not in cache:
                if len(cache)>=3:cache.pop(next(iter(cache)))
                cache[key]=raster_source(public_dir/name,page)
            src=cache[key];part=src.crop(px(box,src.size))
            y=h-66-slot*169
            out.setFillColor(colors.HexColor('#132f40'));out.setFont('Helvetica',10)
            out.drawString(34,y,'Evidence | '+item+' | '+name+' | '+str(page)+' | '+','.join(map(str,box)))
            scale=min((w-68)/part.width,137/part.height,1.0)
            iw,ih=part.width*scale,part.height*scale
            out.drawImage(ImageReader(part),34,y-10-ih,iw,ih)
            if slot==2 or i==len(selections)-1:out.showPage()
        out.save();buf.seek(0)
        writer=PdfWriter();writer.append(PdfReader(main));writer.append(PdfReader(buf));writer.add_metadata({'/Title':str(draft.get('title',''))});writer.write(output_path)


if __name__=='__main__':
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('draft',type=Path);parser.add_argument('output',type=Path);parser.add_argument('--public-dir',type=Path,default=Path('/workspace/data'))
    args=parser.parse_args();render_distribution_report(json.loads(args.draft.read_text()),args.output,args.public_dir)
