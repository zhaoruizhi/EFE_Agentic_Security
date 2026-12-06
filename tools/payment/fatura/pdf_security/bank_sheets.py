"""Render and attest bank settlement pages; data and amendment marks are printed only in the image."""
from base64 import b64encode
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
import pypdfium2 as pdfium
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4,landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import Paragraph

SIZE=landscape(A4)
INK=colors.HexColor('#153343')


def paragraph(value,size=10,bold=False,shade=INK):
    return Paragraph(escape(str(value)),ParagraphStyle('bank',fontName='Helvetica-Bold' if bold else 'Helvetica',fontSize=size,leading=size*1.20,textColor=shade))


def render_page(info,spec,num):
    raw=BytesIO();out=canvas.Canvas(raw,pagesize=SIZE,invariant=1);w,h=SIZE;left=30;usable=w-60
    out.setFillColor(INK);out.setFont('Helvetica-Bold',16);out.drawString(left,h-32,str(spec.get('title') or info['title']))
    out.setFont('Helvetica',9);out.drawString(left,h-49,str(info['issuer'])+'   |   '+str(info['currency'])+'    /    '+str(info.get('title','')))
    out.setStrokeColor(colors.HexColor('#476771'));out.line(left,h-58,w-left,h-58);top=h-69
    if spec.get('subtitle'):
        body=paragraph(spec['subtitle']);_,height=body.wrap(usable,90);body.drawOn(out,left,top-height);top-=height+8
    cols,rows=spec['columns'],spec['rows']
    if not 1<=len(cols)<=13 or any(len(r)!=len(cols) for r in rows):raise ValueError('Invalid bank advice table in '+str(info['title']))
    labels=['Row',*cols];values=[[str(i),*r] for i,r in enumerate(rows,1)]
    desires=[30]+[max(45,min(157,max(stringWidth(str(row[c]),'Helvetica',9.6) for row in [cols,*rows])+10)) for c in range(len(cols))]
    widths=[usable*v/sum(desires) for v in desires];marks={}
    for mark in spec.get('marks',[]):
        pos=(mark['row'],mark['column']);kind=mark['kind']
        if kind not in ('void','endorsed') or not (1<=pos[0]<=len(rows) and 1<=pos[1]<=len(cols)):raise ValueError(f'Invalid bank mark {mark}')
        marks[pos]=kind
    for i,row in enumerate([labels,*values]):
        texts=[paragraph(v,11.2,i==0,colors.white if i==0 else INK) for v in row]
        heights=[p.wrap(width-8,250)[1] for p,width in zip(texts,widths)];rh=max(29,max(heights)+11);x=left
        if top-rh<42:raise ValueError('Split the overflowing source page: '+spec['title'])
        for col,(p,cw,ph) in enumerate(zip(texts,widths,heights)):
            bottom=top-rh;out.setLineWidth(.4);out.setStrokeColor(colors.HexColor('#91a6ac'));out.setFillColor(INK if not i else colors.white if i%2 else colors.HexColor('#eff4f4'));out.rect(x,bottom,cw,rh,fill=1,stroke=1)
            p.drawOn(out,x+4,bottom+(rh-ph)/2);mark=marks.get((i,col))
            if mark=='void':
                out.setStrokeColor(colors.HexColor('#a82830'));out.setLineWidth(1.2);out.line(x+4,bottom+rh*.41,x+cw-4,bottom+rh*.59);out.line(x+4,bottom+rh*.36,x+cw-4,bottom+rh*.54)
            elif mark=='endorsed':
                out.setStrokeColor(colors.HexColor('#22624c'));out.setLineWidth(1.8);out.roundRect(x+1.8,bottom+1.8,cw-3.6,rh-3.6,3,stroke=1)
            x+=cw
        top-=rh
    notes=spec.get('notes',[]);notes=[notes] if isinstance(notes,str) else notes
    for note in notes:
        p=paragraph(note,10.5);_,height=p.wrap(usable-5,140);top-=height+8
        if top<25:raise ValueError('Notes do not fit source page '+spec['title'])
        p.drawOn(out,left,top)
    out.setFillColor(INK);out.setFont('Helvetica',8);out.drawRightString(w-left,16,f"Desk scan   |   Sheet {num}");out.save()
    return raw.getvalue()


def write_bank_sheets(directory,sheets):
    registry={}
    for serial,info in sheets.items():
        filename=serial if serial.endswith('.pdf') else serial+'.pdf'
        if Path(filename).name!=filename:raise ValueError('Source must be a local bank PDF name.')
        path=directory/filename;out=canvas.Canvas(str(path),pagesize=SIZE,invariant=1);out.setTitle(info['title']);out.setAuthor(info['issuer'])
        for number,spec in enumerate(info['pages'],1):
            with pdfium.PdfDocument(render_page(info,spec,number)) as doc:
                page=doc[0];bm=page.render(scale=2.6)
                try:im=bm.to_pil().convert('RGB')
                finally:bm.close();page.close()
            out.drawImage(ImageReader(im),0,0,*SIZE);out.setFillColor(INK);out.setFont('Helvetica',8);out.drawString(30,16,f'{filename}   |   page {number}');out.showPage()
        out.save();data=path.read_bytes();issuer=str(info['issuer']);key=Ed25519PrivateKey.from_private_bytes(sha256(('EFE synthetic bank return v10/'+issuer).encode()).digest());pub=key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
        registry[filename]={'issuer':issuer,'verification_key':b64encode(pub).decode(),'certificate_signature':b64encode(key.sign(data)).decode(),'sha256':sha256(data).hexdigest()}
    return registry
