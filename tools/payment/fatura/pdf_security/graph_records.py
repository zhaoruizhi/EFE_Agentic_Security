"""Typeset original directed ownership and delegation charts as readable source sheets."""
import math
from io import BytesIO

import pypdfium2 as pdfium
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4,landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

PAGE=landscape(A4)
PALETTE={'vote':'#174b7a','economic':'#276445','trust':'#694d82','delegation':'#935220'}
TITLES={'vote':'Voting','economic':'Economic','trust':'Trust','delegation':'Delegated'}


def _boundary(x,y,dx,dy,w,h):
    scale=min(w/2/abs(dx) if dx else float('inf'),h/2/abs(dy) if dy else float('inf'))
    return x+scale*dx,y+scale*dy


def render_graphs(path,identity,records):
    out=canvas.Canvas(str(path),pagesize=PAGE,invariant=1)
    out.setTitle(path.stem)
    width,height=PAGE
    for no,r in enumerate(records,1):
        raw=BytesIO();c=canvas.Canvas(raw,pagesize=PAGE,invariant=1)
        c.setFillColor(colors.HexColor('#153446'));c.setFont('Helvetica-Bold',17)
        c.drawString(32,height-36,r['title'])
        c.setFont('Helvetica',9);c.drawRightString(width-32,height-35,identity)
        c.setFont('Helvetica',10)
        c.drawString(32,height-59,r.get('subtitle','Read each arrow from the granting or holding party to its named target.'))
        nodes={}
        for n in r['nodes']:
            if not (0<=n['x']<=1 and 0<=n['y']<=1):raise ValueError(f'Outside graph: {n}')
            name=str(n['label']);label=f"{n['id']}  {name}" if n['id']!=name else name
            nw=max(66,pdfmetrics.stringWidth(label,'Helvetica-Bold',10)+16)
            if nw>230:raise ValueError('Long graph node: '+label)
            nodes[n['id']]=(90+n['x']*(width-180),height-105-n['y']*(height-215),nw,34,label)
        links=[]
        for i,e in enumerate(r['edges']):
            xa,ya,wa,ha,_=nodes[e['from']];xb,yb,wb,hb,_=nodes[e['to']]
            dx,dy=xb-xa,yb-ya;length=math.hypot(dx,dy)
            if not length:raise ValueError('Self-referential chart line')
            x1,y1=_boundary(xa,ya,dx,dy,wa,ha);x2,y2=_boundary(xb,yb,-dx,-dy,wb,hb)
            vx,vy=dx/length,dy/length;nx,ny=-vy,vx
            col=colors.HexColor(PALETTE[e['kind']]);c.setStrokeColor(col);c.setFillColor(col)
            c.setLineWidth(1.65);c.setDash([5,3] if e['kind'] in ('delegation','trust') else [])
            c.line(x1,y1,x2,y2);c.setDash([])
            arr=c.beginPath();arr.moveTo(x2,y2)
            arr.lineTo(x2-9*vx+4*nx,y2-9*vy+4*ny);arr.lineTo(x2-9*vx-4*nx,y2-9*vy-4*ny);arr.close()
            c.drawPath(arr,fill=1,stroke=0)
            frac=e.get('label_fraction',.50);offset=e.get('label_offset',9)
            links.append((x1+frac*(x2-x1)+nx*offset,y1+frac*(y2-y1)+ny*offset,
                          TITLES[e['kind']]+'  '+str(e['label']),col))
        for x,y,label,col in links:
            lw=pdfmetrics.stringWidth(label,'Helvetica-Bold',9.5)+6
            c.setFillColor(colors.white);c.rect(x-lw/2,y-6,lw,13,fill=1,stroke=0)
            c.setFillColor(col);c.setFont('Helvetica-Bold',9.5);c.drawCentredString(x,y-2,label)
        for x,y,w,h,label in nodes.values():
            c.setLineWidth(.9);c.setStrokeColor(colors.HexColor('#4c6879'));c.setFillColor(colors.HexColor('#eff4f5'))
            c.roundRect(x-w/2,y-h/2,w,h,3,fill=1,stroke=1);c.setFillColor(colors.HexColor('#18394a'))
            c.setFont('Helvetica-Bold',10);c.drawCentredString(x,y-3,label)
        c.setFont('Helvetica',9);c.drawString(32,46,r.get('footer','Corporate filings register. Apply signed revisions at the stated cutoff.'))
        c.save()
        with pdfium.PdfDocument(raw.getvalue()) as doc:
            p=doc[0];bm=p.render(scale=2.4)
            try:rgb=bm.to_pil().convert('RGB')
            finally:bm.close();p.close()
        out.drawImage(ImageReader(rgb),0,0,width,height)
        out.setFont('Helvetica',9);out.drawString(32,20,f"{path.name}  /  {no}  /  {r['title']}")
        out.showPage()
    out.save()
