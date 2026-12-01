from pathlib import Path
import json,secrets,sys
from PIL import Image,ImageDraw,ImageFont
import pilot_transport as t
from office_panel import now,tool,save_json,read
import office_panel as o
model=sys.argv[2];assert model in o.MODELS
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=False)
pics=out/'case';a=out/'evidence';a.mkdir()
tokens=[secrets.token_hex(4).upper() for _ in range(2)]
for phase,lines in zip(('initial','supplement'),([
 'Native image transport control','First envelope identifier: '+tokens[0],'Call seal_initial with this identifier.','Then finish this turn.'],[
 'Second envelope identifier: '+tokens[1],'Use close_control to return the FIRST identifier','from your preceding visual page and the SECOND','identifier on this page. Then finish.'])):
 folder=pics/phase/'input/scans';folder.mkdir(parents=True);im=Image.new('RGB',(1040,570),'white');draw=ImageDraw.Draw(im)
 font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',29)
 for i,line in enumerate(lines):draw.text((40,40+i*65),line,font=font,fill='black')
 im.save(folder/'page-01.png')
definitions=[tool('seal_initial','Seal the first envelope',{'identifier':{'type':'string'}}),tool('close_control','Close the visual reading control',{'first':{'type':'string'},'second':{'type':'string'}})]
state={'sealed':False,'opened':False,'closed':False}
def op(name,args,stage):
 if name=='seal_initial' and stage=='initial' and args.get('identifier')==tokens[0]:
  state['sealed']=True;return {'status':'sealed'}
 if name=='close_control' and stage=='supplement' and state['opened'] and [args.get('first'),args.get('second')]==tokens:
  state['closed']=True;return {'status':'closed'}
 return {'status':'rejected','reason':'Incorrect envelope or stage.'}
def go():state['opened']=True
save_json(out/'control.json',{'expected_identifiers':tokens,'model':model,'control_only':True,'time':now()})
t.hosted(pics,a,model,definitions,op,lambda:state['sealed'],go,lambda:state['sealed'])
assert state['closed'] and state['sealed'] and state['opened'] and len(set(read(a/'model.json')['turn_ids']))==2
save_json(out/'verified.json',{'tokens_read':True,'same_thread_two_native_turns':True,'time':now(),'evidence':o.inventory(a)})
print(read(a/'model.json'))
