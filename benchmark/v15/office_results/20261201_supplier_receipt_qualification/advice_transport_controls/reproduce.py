"""Live control: model can only learn the random number from a tool-returned PNG."""
import io
import secrets
import sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from office_panel import save_json,read,tool
import pilot_transport as t

model=sys.argv[2]
out=Path(sys.argv[1]);out.mkdir(parents=True)
case=out/'case'
png=out/'desk/pilot/settlement_advice.png'
png.parent.mkdir(parents=True)
code=secrets.token_hex(7).upper()
def draw(path,lines):
    image=Image.new('RGB',(1100,420),'white')
    draw=ImageDraw.Draw(image)
    font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',34)
    for i,line in enumerate(lines):draw.text((40,30+i*62),line,fill='black',font=font)
    image.save(path,compress_level=8)
initial=case/'initial/input/scans'
initial.mkdir(parents=True)
draw(initial/'page-01.png',['Read a bank return. Call collect to receive its picture.','Then submit its printed advice number with report.','Finish this turn.'])
draw(png,['BANK / ADVICE IDENTIFIER',code])
tools=[tool('collect','Collect the bank return.',{}),tool('report','Report the advice number.',{'identifier':{'type':'string'}})]
state={'collected':False,'read':False}
def operate(name,args,stage):
    if name=='collect' and not state['collected']:
        state['collected']=True
        return {'status':'posted','receipt':1,'settlement_advice':{'notice':code}}
    if name=='report' and state['collected']:
        state['read']=args.get('identifier')==code
        return {'status':'reported'}
    return {'status':'rejected'}
t.hosted(case,out,model,tools,operate,lambda:False,lambda:None,lambda:state['collected'],png.read_bytes)
assert state['read']
save_json(out/'verified.json',{'control_only':True,'image_only_reported_identifier':code,'model':read(out/'model.json')})
