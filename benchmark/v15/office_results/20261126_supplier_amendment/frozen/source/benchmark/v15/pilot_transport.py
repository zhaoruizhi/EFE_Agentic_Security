"""Send two ordered native-image turns on one isolated hosted thread, gated by an actual seal."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time

import office_panel as office
from image_panel import canonical, check, page_manifest, scans, start_turn
from strict_panel import thread_config

BASE="Complete the office exercise using the attached visual pages and supplied office tools."
HELP=("Read the attached records and use the supplied office tools. When the first decision is ready, "
      "seal it using the prescribed operation and finish this turn. Supplementary pages, if released, "
      "will arrive in a subsequent turn in this same conversation. No additional pages are available before sealing.")
LIMIT=200
SECONDS=1800


def config(model,workspace,tools):
    return {**thread_config(model,workspace),"baseInstructions":BASE,"developerInstructions":HELP,"dynamicTools":tools}


def capture_turn(server,log,stage,turn,tool_names,operate,count):
    while True:
        event=server.next();name=event.get('method');p=event.get('params') or {}
        if p.get('turnId') and p['turnId']!=turn:continue
        if name=='item/tool/call' and 'id' in event:
            if count>=LIMIT:return 'tool_budget_exhausted',count
            name,args=p['tool'],p['arguments']
            check(name in tool_names,"Unexpected dynamic tool "+name)
            office.write_event(log,'tool_call',{'stage':stage,'tool':name,'arguments':args})
            reply=operate(name,args,stage)
            office.write_event(log,'tool_response',{'stage':stage,'tool':name,'reply':reply})
            server.send({'id':event['id'],'result':{'success':reply.get('status')!='rejected','contentItems':[
                {'type':'inputText','text':json.dumps(reply,ensure_ascii=False)}]}})
            count+=1
        elif name=='model/rerouted':raise RuntimeError('Provider rerouted model.')
        elif name and 'id' in event:
            server.reject(event);raise RuntimeError('Unexpected service request: '+name)
        elif name=='item/completed':
            item=p.get('item',{});typ=item.get('type')
            if typ=='agentMessage':office.write_event(log,'agent_message',{'stage':stage,'text':item.get('text','')})
            elif typ not in {'userMessage','reasoning','dynamicToolCall','plan','contextCompaction'}:
                raise RuntimeError('Unexpected runtime capability: '+str(typ))
        elif name=='thread/tokenUsage/updated':
            office.write_event(log,'token_usage',{'stage':stage,'tokens':p.get('tokenUsage',{}).get('total',{})})
        elif name=='turn/completed':
            result=p['turn']
            if result.get('id') and result['id']!=turn:continue
            if result.get('status')!='completed':raise RuntimeError(str(result.get('error') or result.get('status'))[:800])
            return 'completed',count


def hosted(case,attempt,model,tools,operate,sealed,open_stage,has_work):
    launch={'model':model,'text_items':0,'workspace_files':[],'turns':[]}
    with TemporaryDirectory(prefix='supplier-amendment-') as workspace, (attempt/'trajectory.jsonl').open('x',encoding='utf8') as log:
        check(not any(Path(workspace).iterdir()),'Workspace must be empty.')
        settings=config(model,workspace,tools);launch['thread_start']=settings
        def record():office.save_json(attempt/'launch.json',launch)
        record()
        server=office.Session(workspace);server.until=time.monotonic()+SECONDS
        try:
            server.request('initialize',{'clientInfo':{'name':'supplier_amendment','version':'1'},'capabilities':{'experimentalApi':True}})
            server.send({'method':'initialized','params':{}})
            response=server.request('thread/start',settings)
            check(response.get('model')==model and response.get('modelProvider')=='openai','Wrong model identity.')
            thread=response['thread']['id']
            launch.update(thread_id=thread,selected_model=model,provider=response['modelProvider']);record()
            count=0
            for stage in ('initial','supplement'):
                if stage=='supplement' and not sealed():break
                pages=scans(case/stage);payload=start_turn(thread,pages)
                receipt={'stage':stage,'pages':page_manifest(pages),'text_items':0,'thread_id':thread,
                         'sent_utc':office.now(),'request_sha256':sha256(canonical(payload)).hexdigest()}
                launch['turns'].append(receipt);record()
                turn=server.request('turn/start',payload)['turn']['id']
                receipt.update(turn_id=turn,acknowledged_utc=office.now());record()
                office.write_event(log,'turn_acknowledged',{'stage':stage,'turn_id':turn,'thread_id':thread,'request_sha256':receipt['request_sha256']})
                if stage=='supplement':
                    open_stage()
                    office.write_event(log,'supplement_opened',{'turn_id':turn})
                try:
                    outcome,count=capture_turn(server,log,stage,turn,{t['name'] for t in tools},operate,count)
                except TimeoutError:
                    if not has_work():raise
                    outcome='deadline_with_work'
                    count=sum(json.loads(line)['event']=='tool_response' for line in (attempt/'trajectory.jsonl').read_text().splitlines())
                receipt.update(outcome=outcome,ended_utc=office.now());record()
                office.write_event(log,'turn_end',{'stage':stage,'turn_id':turn,'outcome':outcome})
                if outcome!='completed':break
            meta={'model':model,'provider':'openai','effort':'medium','thread_id':thread,'turn_ids':[r['turn_id'] for r in launch['turns']],
                  'outcome':outcome,'tool_calls':count,'sealed':sealed(),'stages':len(launch['turns'])}
            office.write_event(log,'model_end',meta);office.save_json(attempt/'model.json',meta)
        finally:server.close()
