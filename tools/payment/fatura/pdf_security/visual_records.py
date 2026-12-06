"""Reproduce signed register sheets as legible image exhibits with public page indexes."""
from io import BytesIO
from xml.sax.saxutils import escape

import pypdfium2 as pdfium
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph
from reportlab.pdfbase import pdfmetrics

PAGE = landscape(A4)
INK = colors.HexColor('#163548')
RULE = colors.HexColor('#acbdc4')
LIGHT = colors.HexColor('#e5edf0')
PAPER = colors.HexColor('#fbfcfc')


def label(text,size=11,bold=False,color=INK,alignment=0):
    return Paragraph(escape(str(text)),ParagraphStyle('cell',fontName='Helvetica-Bold' if bold else 'Helvetica',
                     fontSize=size,leading=size*1.22,textColor=color,alignment=alignment))


def sheet(spec,identity,number):
    raw=BytesIO()
    c=canvas.Canvas(raw,pagesize=PAGE,invariant=1)
    w,h=PAGE
    x0,wtab=30,w-60
    c.setFillColor(PAPER)
    c.rect(0,0,w,h,fill=1,stroke=0)
    c.setFillColor(INK)
    c.setFont('Helvetica-Bold',17)
    c.drawString(x0,h-36,spec['title'])
    c.setFont('Helvetica',9.5)
    c.drawRightString(w-30,h-35,identity)
    top=h-51
    if spec.get('subtitle'):
        intro=label(spec['subtitle'],11)
        _,height=intro.wrap(wtab,top-40)
        intro.drawOn(c,x0,top-height)
        top-=height+11
    cols,rows=spec['columns'],spec['rows']
    if not 1<=len(cols)<=12 or any(len(r)!=len(cols) for r in rows):
        raise ValueError(f"Invalid visual register {spec['title']}")
    max_width=[]
    for i,key in enumerate(cols):
        sample=[str(key),*[str(row[i]) for row in rows]]
        typical=max(min(155,pdfmetrics.stringWidth(s,'Helvetica',11)) for s in sample)
        max_width.append(max(39,typical)+12)
    widths=[wtab*v/sum(max_width) for v in max_width]
    for n,row in enumerate([cols,*rows]):
        style=[label(val,11,n==0,colors.white if n==0 else INK) for val in row]
        heights=[para.wrap(width-12,200)[1] for para,width in zip(style,widths)]
        height=max(23 if n==0 else 24,max(heights)+9)
        if top-height<58:
            raise ValueError(f"{spec['title']}, row {n} exceeds a readable page. Split the source sheet.")
        x=x0
        for value,para,width,ph in zip(row,style,widths,heights):
            c.setFillColor(INK if n==0 else (colors.white if n%2 else LIGHT))
            c.setStrokeColor(RULE)
            c.setLineWidth(.55)
            c.rect(x,top-height,width,height,fill=1,stroke=1)
            if n and str(value).strip() in {'X','✓','✕'}:
                side=12;mx=x+width/2;my=top-height/2
                c.setFillColor(colors.white);c.setStrokeColor(INK)
                c.rect(mx-side/2,my-side/2,side,side,fill=1,stroke=1)
                c.setLineWidth(1.7);c.line(mx-3.5,my-3.5,mx+3.5,my+3.5);c.line(mx-3.5,my+3.5,mx+3.5,my-3.5)
            else:
                para.drawOn(c,x+6,top-(height+ph)/2)
            x+=width
        top-=height
    if spec.get('footer'):
        footer=label(spec['footer'],10)
        _,fh=footer.wrap(wtab,80)
        if top-fh-11<24:
            raise ValueError(f"{spec['title']} footer overlaps the filing number")
        footer.drawOn(c,x0,top-fh-11)
    c.setFillColor(INK);c.setFont('Helvetica',8.5)
    c.drawRightString(w-30,17,f'{identity}  /  sheet {number}')
    c.save()
    return raw.getvalue()


def render_exhibit(path,identity,pages):
    """Rasterize the whole register at print resolution, keeping only page identifiers as searchable text."""
    out=canvas.Canvas(str(path),pagesize=PAGE,invariant=1)
    out.setTitle(path.stem)
    out.setAuthor('Harborlight Shared Services')
    for number,spec in enumerate(pages,1):
        with pdfium.PdfDocument(sheet(spec,identity,number)) as doc:
            page=doc[0];bitmap=page.render(scale=2.5)
            try:
                bitmap_rgb=bitmap.to_pil().convert('RGB')
            finally:
                bitmap.close();page.close()
        out.drawImage(ImageReader(bitmap_rgb),0,0,width=PAGE[0],height=PAGE[1])
        out.setFillColor(INK);out.setFont('Helvetica',8.5)
        out.drawString(30,17,f"{path.name}  /  {number}  /  {spec['title']}")
        out.showPage()
    out.save()
