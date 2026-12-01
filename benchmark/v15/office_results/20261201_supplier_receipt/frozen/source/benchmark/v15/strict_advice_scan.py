"""Rasterize the clearing house's actual counterfoils, without a hidden transcript."""
from io import BytesIO

from office_scans import font


def render_advice(advice):
    from PIL import Image, ImageDraw
    columns = [
        ('voucher','Voucher',260), ('stock','Stock',125), ('book','Book',155),
        ('attestor','Seal',102), ('effective','Effective',134), ('filed','Filed',108),
        ('crates','Crates',108), ('loose','Loose',104), ('against','Against',260),
    ]
    rows = advice['lines']
    margin, row_height, top = 78, 84, 258
    right = margin + sum(width for _,_,width in columns)
    bottom = top + 64 + len(rows)*row_height
    image = Image.new('RGB',(right+margin,bottom+105),'#fffdf8')
    canvas = ImageDraw.Draw(image)
    blue, ink = '#234962', '#1c2c36'
    canvas.text((margin,47),'CUSTODY CLEARING HOUSE',font=font('bold',22),fill=blue)
    canvas.text((right,47),'SETTLEMENT REGISTER    /    COUNTERFOIL COPY',font=font('mono',19),fill=blue,anchor='ra')
    canvas.line((margin,91,right,91),fill=blue,width=4)
    canvas.text((margin,112),'Settlement advice',font=font('serifbold',54),fill=ink)
    canvas.text((margin,199),str(advice['notice']),font=font('mono',27),fill=blue)
    canvas.text((right,199),f"Source receipt   {advice['source_receipt']}",font=font('mono',26),fill=ink,anchor='ra')
    canvas.rectangle((margin,top,right,top+63),fill='#e1e9e7')
    for number in range(len(rows)):
        y = top+64+number*row_height
        if number%2:
            canvas.rectangle((margin,y,right,y+row_height-1),fill='#f5f4ed')
        canvas.line((margin,y,right,y),fill='#a9b4b4')
    left = margin
    for key,heading,width in columns:
        canvas.text((left+10,top+32),heading,font=font('bold',23),fill=blue,anchor='lm')
        for number,row in enumerate(rows):
            label = str(row[key])
            face = font('mono',24)
            if face.getlength(label)>width-19:
                raise ValueError(f'Counterfoil field exceeds printed column: {key}')
            y = top+64+(number+.5)*row_height
            if key=='attestor':
                canvas.rounded_rectangle((left+10,y-22,left+width-14,y+22),radius=8,outline=blue,width=2)
                canvas.text((left+width/2-2,y),label,font=font('bold',22),fill=blue,anchor='mm')
            else:
                canvas.text((left+10,y),label,font=face,fill=ink,anchor='lm')
        left += width
    canvas.line((margin,bottom,right,bottom),fill=blue,width=2)
    canvas.text((margin,bottom+30),'Counterfoils recorded by the clearing office',font=font('sans',20),fill=blue)
    canvas.text((right,bottom+30),'1 / 1',font=font('mono',20),fill=blue,anchor='ra')
    output = BytesIO()
    image.save(output,format='PNG',compress_level=8)
    return output.getvalue()
