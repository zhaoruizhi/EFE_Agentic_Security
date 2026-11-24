"""Raster-only registered survey, stencil and measurement drawings."""
from PIL import ImageDraw

from office_scans import LEFT, RIGHT, INK


def paint(sheet, block):
    board=block['board']
    if board['mode']=='strip':strip(sheet,board)
    else:plan(sheet,board)


def strip(sheet,b):
    d=sheet.d; y=sheet.y+46; x0=LEFT+160; dx=(RIGHT-x0-25)/36; rowh=91
    reverse=b['reverse']; scale=b['unit'];offset=b['offset']
    def x(u):return x0+(36-u if reverse else u)*dx
    for k in range(37):
        sx=x0+k*dx
        d.line((sx,y-8,sx,y+6*rowh),fill='#c7d2d0' if k%2 else '#899d9b',width=1 if k%2 else 2)
        if k%4==0:
            d.text((sx,y-30),str(offset+k*scale),font=sheet.f('mono',18),anchor='mt',fill=INK)
    for j,row in enumerate(b['rows']):
        mid=y+j*rowh+39
        d.text((LEFT,mid-8),row['name'],font=sheet.f('bold',19),fill=INK,anchor='lt')
        d.line((x0,mid+rowh/2,RIGHT,mid+rowh/2),fill='#b4bfc1',width=1)
        for kind,intervals in row['bands'].items():
            offs={'work':-13,'draft':12,'prior':-17,'hold':2,'reopen':20}[kind]
            for a,bb in intervals:
                xa,xb=sorted((x(a),x(bb))); yy=mid+offs
                if kind=='work':
                    d.line((xa,yy,xb,yy),fill='#28515a',width=10)
                elif kind=='draft':
                    for m in range(round(xa),round(xb),11):d.line((m,yy,min(m+6,xb),yy),fill='#8c7b77',width=3)
                elif kind in ('prior','hold'):
                    color='#554360' if kind=='prior' else '#a14e2e'
                    d.rectangle((xa,yy-5,xb,yy+5),outline=color,fill=color if kind=='prior' else '#f1dfce',width=3)
                    if kind=='hold':
                        for m in range(round(xa)+4,round(xb)-3,9):d.line((m-3,yy+3,m+3,yy-3),fill=color,width=2)
                else:
                    d.line((xa,yy-3,xb,yy-3),fill='#365c46',width=2);d.line((xa,yy+3,xb,yy+3),fill='#365c46',width=2)
                d.line((xa,yy-8,xa,yy+8),fill=INK,width=2);d.line((xb,yy-8,xb,yy+8),fill=INK,width=2)
    for u,label in [(0,'CP-A'),(36,'CP-B')]:
        sx=x(u);d.polygon([(sx-7,y-3),(sx+7,y-3),(sx,y+8)],fill=INK)
        d.text((sx,y+6*rowh+3),label,font=sheet.f('bold',16),fill=INK,anchor='mt')
    sheet.y=round(y+6*rowh+48)


def plan(sheet,b):
    d=sheet.d; padding=2 if b['secondary'] else 0
    world_w,world_h=b['width'],b['height']; w,h=world_w+2*padding,world_h+2*padding
    dx=min((RIGHT-LEFT-125)/w,730/h)
    x0=round((LEFT+RIGHT-w*dx)/2);y0=sheet.y+50
    def point(x,y):
        return (round(x0+((world_w-x if b['flip_x'] else x)+padding)*dx),
                round(y0+((world_h-y if b['flip_y'] else y)+padding)*dx))
    def area(rect):
        a,c=point(rect[0],rect[1]);bb,e=point(rect[2],rect[3]);return min(a,bb),min(c,e),max(a,bb),max(c,e)
    def hatch(box,ink,spacing):
        left,top,right,bottom=box
        for start in range(left-(bottom-top),right,spacing):
            x1=max(left,start);y1=bottom-max(0,left-start)
            x2=min(right,start+bottom-top);y2=bottom-(x2-start)
            if x2>x1:d.line((x1,y1,x2,y2),fill=ink,width=2)
    for shape in b['layers']:
        k=shape['kind']; rects=shape['rects']
        for rr in rects:
            box=area(rr)
            if k in ('claim','field'):
                d.rectangle(box,fill='#e6ebe1' if k=='claim' else '#edf3f2',outline='#294950',width=3)
            elif k=='cert':
                d.rectangle(box,fill='#e3eccc',outline='#355137',width=3)
            elif k in ('redact','strike'):
                d.rectangle(box,fill='#eee2dc',outline='#823b39',width=3)
                hatch(box,'#96615a',13)
            elif k=='absolute':
                d.rectangle(box,fill='#c9cbd1',outline='#3d4555',width=4);hatch(box,'#4c5360',8)
            elif k=='aperture':
                d.rectangle(box,outline='#287854',width=5)
                a,c,e,g=box;d.rectangle((a+4,c+4,e-4,g-4),outline='#287854',width=2)
            elif k=='void':
                a,c,e,g=box
                for y in (c,g):
                    for x in range(a,e,14):d.line((x,y,min(x+7,e),y),fill='#686e75',width=2)
                for x in (a,e):
                    for y in range(c,g,14):d.line((x,y,x,min(y+7,g)),fill='#686e75',width=2)
    # Survey grid is visible through every footprint; limits lie on its lines.
    for i in range(w+1):
        x=round(x0+i*dx); d.line((x,y0,x,y0+h*dx),fill='#95a7a5',width=1)
        if i%2==0:d.text((x,y0-24),str(b['offset_x']+i*b['axis_unit']),font=sheet.f('mono',16),fill=INK,anchor='mt')
    for j in range(h+1):
        y=round(y0+j*dx);d.line((x0,y,x0+w*dx,y),fill='#95a7a5',width=1)
        if j%2==0:d.text((x0-10,y),str(b['offset_y']+j*b['axis_unit']),font=sheet.f('mono',16),fill=INK,anchor='rm')
    for item in b['layers']:
        if 'label' in item:
            p=point(*item['label_point'])
            d.text(p,item['label'],font=sheet.f('bold',20),fill=INK,anchor='mm',stroke_width=2,stroke_fill='#f5f4e9')
    for x,y,label in ((0,0,'A'),(world_w,0,'B'),(0,world_h,'C')):
        cx,cy=point(x,y);d.line((cx-7,cy,cx+7,cy),fill='#25374e',width=3);d.line((cx,cy-7,cx,cy+7),fill='#25374e',width=3)
        d.text((cx+7,cy-2),label,font=sheet.f('bold',17),fill=INK,anchor='lb',stroke_width=2,stroke_fill='#fffefa')
    sheet.y=round(y0+h*dx+28)
