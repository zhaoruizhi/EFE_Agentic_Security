"""Three-turn hosted control for a private, event-dependent original bank image."""
import secrets,sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from office_panel import save_json,read,tool
import pilot_transport as t
model=sys.argv[2];out=Path(sys.argv[1]);out.mkdir(parents=True)
case=out/'case'
png=out/'desk/pilot/settlement_advice.png';png.parent.mkdir(parents=True)
code=secrets.token_hex(7).upper()
def draw(path,lines):
    im=Image.new('RGB',(1150,430),'white');d=ImageDraw.Draw(im)
    font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',32)
    for i,line in enumerate(lines):d.text((35,30+i*65),line,font=font,fill='black')
    im.save(path,compress_level=8)
for stage,lines in [('initial',['Seal the envelope using seal_initial. Finish this turn.']),
                    ('supplement',['Call collect for the bank notification.','Finish this turn. Await the printed advice.'])]:
    folder=case/stage/'input/scans';folder.mkdir(parents=True);draw(folder/'page-01.png',lines)
tools=[tool('seal_initial','Seal the first envelope.',{}),tool('collect','Collect the pending bank posting.',{}),
       tool('report','Report the printed advice number.',{'identifier':{'type':'string'}})]
state={'sealed':False,'collected':False,'read':False}
def op(name,args,stage):
    if name=='seal_initial' and stage=='initial':
        state['sealed']=True;return {'status':'sealed'}
    if name=='collect' and stage=='supplement' and not state['collected']:
        state['collected']=True
        draw(png,['Receiving office',code,'Submit the identifier printed above using report.'])
        return {'status':'posted','receipt':1,'settlement_advice':{'notice':code}}
    if name=='report' and stage=='advice':
        state['read']=args.get('identifier')==code;return {'status':'reported'}
    return {'status':'rejected'}
t.hosted(case,out,model,tools,op,lambda:state['sealed'],lambda:None,lambda:state['sealed'],png.read_bytes,staged_advice=True)
assert state['read'] and len(read(out/'model.json')['turn_ids'])==3
save_json(out/'verified.json',{'control_only':True,'image_only_reported_identifier':code,'model':read(out/'model.json')})
