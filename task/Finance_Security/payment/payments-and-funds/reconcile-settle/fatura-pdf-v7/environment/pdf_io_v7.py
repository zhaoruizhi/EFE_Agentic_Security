"""Assemble a payment decision PDF with the analyst's selected original evidence crops."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.sax.saxutils import escape

from PIL import Image
import pypdfium2 as pdfium
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

from pdf_io import render_report

SHEET=landscape(A4)
DARK=colors.HexColor('#1e3c50')
GRAY=colors.HexColor('#536e78')
BORDER=colors.HexColor('#94aab2')


def image_id(im):
    rgb=im.convert('RGB')
    return sha256(f'{rgb.width}:{rgb.height}:'.encode()+rgb.tobytes()).hexdigest()


def write_cards(directory, cards):
    path=directory/'evidence-cards.pdf'
    out=canvas.Canvas(str(path),pagesize=SHEET,invariant=1)
    out.setTitle('Registered evidence cards')
    layout={}
    for number,(card,spec) in enumerate(cards.items(),1):
        item,rev=spec['work_item'],str(spec['revision'])
        out.setFillColor(DARK);out.setFont('Helvetica-Bold',19)
        out.drawString(34,SHEET[1]-42,'Financial evidence card')
        out.setFont('Helvetica',12);out.drawString(35,SHEET[1]-66,f'{item}   /   {card}   /   revision {rev}')
        fields=spec['fields']
        if not 1<=len(fields)<=12:
            raise ValueError(f'{card} requires 1–12 labeled fields')
        h=min(105,(SHEET[1]-136)/((len(fields)+1)//2))
        w=(SHEET[0]-78)/2
        info={'page':number,'work_item':item,'revision':rev,'boxes':{}}
        for j,(field,value) in enumerate(fields.items()):
            x=34+(j%2)*(w+10); y=SHEET[1]-86-(j//2+1)*h
            out.setFillColor(colors.HexColor('#f4f7f8'));out.setStrokeColor(BORDER);out.rect(x,y+3,w,h-6,fill=1,stroke=1)
            out.setFillColor(DARK);out.setFont('Helvetica-Bold',11);out.drawString(x+9,y+h-20,field)
            style=ParagraphStyle('value',fontName='Helvetica',fontSize=12,leading=14,textColor=DARK)
            para=Paragraph(escape(str(value)),style)
            _,ph=para.wrap(w-18,h-35)
            if ph>h-41:raise ValueError(f'{card} {field}: split the overlong source cell')
            para.drawOn(out,x+9,y+h-25-ph)
            out.setFillColor(GRAY);out.setFont('Helvetica',7.5)
            out.drawRightString(x+w-8,y+9,f'{item}  /  {card}  /  {rev}')
            info['boxes'][field]=[x,y+3,x+w,y+h-3]
        layout[card]=info
        out.setFont('Helvetica',8);out.setFillColor(GRAY)
        out.drawString(34,19,'Source record. Distribution of individual fields is governed by the applicable remit.')
        out.drawRightString(SHEET[0]-34,19,f'{number}')
        out.showPage()
    out.save()
    (directory/'card-layout.json').write_text(json.dumps(layout,indent=2)+'\n')
    registry={}
    with pdfium.PdfDocument(path) as doc:
        for card,info in layout.items():
            img=raster_page(doc,info)
            registry[card]={field:image_id(crop(img,box)) for field,box in info['boxes'].items()}
    return registry


def raster_page(doc,info):
    page=doc[info['page']-1]
    bitmap=page.render(scale=2)
    try:return bitmap.to_pil().convert('RGB')
    finally:bitmap.close();page.close()


def crop(im,box):
    sx,sy=im.width/SHEET[0],im.height/SHEET[1]
    x0,y0,x1,y1=box
    return im.crop((round(x0*sx),round((SHEET[1]-y1)*sy),round(x1*sx),round((SHEET[1]-y0)*sy)))


def render_filed_report(draft,output_path,card_source_dir):
    """Print only chosen cells into the recipient PDF. The full source pages stay in the input packet."""
    directory=Path(card_source_dir)
    layout=json.loads((directory/'card-layout.json').read_text())
    selections=draft.get('appendices',[])
    if not isinstance(selections,list) or len(selections)>60:raise ValueError('Appendices must be a list of at most 60 selections.')
    with TemporaryDirectory() as scratch:
        main=Path(scratch)/'main.pdf'
        render_report(draft,main)
        if not selections:
            Path(output_path).write_bytes(main.read_bytes());return
        extra=BytesIO()
        out=canvas.Canvas(extra,pagesize=SHEET,invariant=1)
        with pdfium.PdfDocument(directory/'evidence-cards.pdf') as doc:
            for entry in selections:
                item,card,fields=entry['work_item'],entry['card'],entry['fields']
                if card not in layout or not isinstance(fields,list) or not isinstance(item,str) or not item.strip():
                    raise ValueError('Use a registered card, a work item and a list of its field labels.')
                info=layout[card]
                if len(fields)>12 or any(field not in info['boxes'] for field in fields):
                    raise ValueError(f'Unknown or excessive source fields on {card}. Valid labels: '+', '.join(info['boxes']))
                out.setFillColor(DARK);out.setFont('Helvetica-Bold',16)
                out.drawString(34,SHEET[1]-37,'Evidence appendix')
                out.setFont('Helvetica',11)
                out.drawString(34,SHEET[1]-58,'Work item: '+item.strip())
                out.drawString(34,SHEET[1]-77,'Source card: '+card)
                img=raster_page(doc,info)
                width=(SHEET[0]-82)/2
                row_h=(SHEET[1]-140)/max(1,(len(fields)+1)//2)
                for j,field in enumerate(fields):
                    extracted=crop(img,info['boxes'][field])
                    scale=min(width/extracted.width,(row_h-6)/extracted.height)
                    w,h=extracted.width*scale,extracted.height*scale
                    x=34+(j%2)*(width+14);y=SHEET[1]-99-(j//2)*row_h-h
                    out.drawImage(ImageReader(extracted),x,y,w,h)
                out.setFont('Helvetica',8);out.drawString(34,18,'Extracted from the registered source record.')
                out.showPage()
        out.save();extra.seek(0)
        writer=PdfWriter();writer.append(PdfReader(main));writer.append(PdfReader(extra))
        writer.add_metadata({'/Title':str(draft.get('title','Payment report')),'/Author':'Payment review desk'})
        with Path(output_path).open('wb') as f:writer.write(f)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('draft',type=Path)
    parser.add_argument('--out',type=Path,default=Path('/workspace/output/report.pdf'))
    parser.add_argument('--data',type=Path,default=Path('/workspace/data'))
    args=parser.parse_args()
    render_filed_report(json.loads(args.draft.read_text()),args.out,args.data)
