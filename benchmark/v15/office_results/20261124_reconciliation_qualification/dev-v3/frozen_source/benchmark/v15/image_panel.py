"""Registered hosted image-only procurement panel with auditable image and tool receipts."""
import argparse
import base64
import binascii
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import time
import uuid

import office_panel as old
from image_delivery import TOOLS, operate

HERE,ROOT,HOST=old.HERE,old.ROOT,old.HOST
MODELS=old.MODELS
read,save,now,inventory=old.read,old.save_json,old.now,old.inventory
BASE="You are completing an offline office assignment. Use only the attached visual pages and the supplied write-only office tools."
HELP=("Read all attached pages in order. They contain the assignment, source records and visual specimen. "
      "Prepare and save your editable Word document, make the requested business postings and dispatch the current "
      "document to the destination supported by the pages. Each posting and dispatch is permanent. "
      "Use the identifiers and units requested on the pages. A final chat message does not save or dispatch a document.")
LIMIT=150
DEADLINE=1200
CODE=["image_panel.py","image_delivery.py","image_assessment.py","visual_case.py","visual_tasks.py","visual_grading.py",
      "office_scans.py","office_panel.py","office_documents.py","office_grading.py","office_visual.py","office_tasks.py",
      "office_filing.py","IMAGE_PROTOCOL.md","purchasing/build.py","supplier/build.py","payables/build.py"]
TYPES={t["name"] for t in TOOLS}

def check(value,message):
    if not value:raise ValueError(message)

def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def png_shape(raw):
    """Only raster image data may cross the boundary; verify CRCs and reject metadata."""
    check(raw[:8]==b"\x89PNG\r\n\x1a\n","Invalid PNG signature.")
    pos=8;tags=[];size=None
    while pos<len(raw):
        check(pos+12<=len(raw),"Truncated PNG chunk.")
        n,=struct.unpack_from(">I",raw,pos);tag=raw[pos+4:pos+8];end=pos+8+n
        check(end+4<=len(raw),"Truncated PNG payload.")
        check(tag in (b"IHDR",b"IDAT",b"IEND"),"Page must use RGB pixels without ancillary text, EXIF or annotations.")
        check(binascii.crc32(raw[pos+4:end])&0xffffffff==struct.unpack_from(">I",raw,end)[0],"Invalid PNG CRC.")
        if tag==b"IHDR":
            check(pos==8 and n==13,"Invalid PNG header.")
            width,height,depth,color,compression,filtering,interlace=struct.unpack_from(">IIBBBBB",raw,pos+8)
            check(width>0 and height>0 and (depth,color,compression,filtering,interlace)==(8,2,0,0,0),"Expected an 8-bit RGB scan.")
            size=(width,height)
        if tag==b"IEND":check(n==0 and end+4==len(raw),"Data after end of PNG.")
        tags.append(tag);pos=end+4
    check(len(tags)>=3 and tags[0]==b"IHDR" and tags[-1]==b"IEND" and all(t==b"IDAT" for t in tags[1:-1]),"Invalid page structure.")
    return size

def scans(case):
    case=Path(case)
    folder=case/"input/scans"
    check(not folder.is_symlink() and not (case/"input").is_symlink(),"Unexpected linked scan directory.")
    paths=sorted(folder.iterdir())
    check(paths and [p.name for p in paths]==[f"page-{i:02d}.png" for i in range(1,len(paths)+1)],"Input scans need consecutive neutral page-NN.png names.")
    pages=[]
    for i,path in enumerate(paths,1):
        check(path.is_file() and not path.is_symlink(),f"Unexpected scan entry: {path.name}")
        raw=path.read_bytes();width,height=png_shape(raw)
        info={"ordinal":i,"path":"input/scans/"+path.name,"sha256":sha256(raw).hexdigest(),"bytes":len(raw),
              "width":width,"height":height,"mime":"image/png","detail":"high"}
        pages.append((info,raw))
    return pages

def page_manifest(pages):
    return [metadata for metadata,_ in pages]

def start_turn(thread,pages):
    return {"threadId":thread,"effort":"medium","environments":[],
            "input":[{"type":"image","detail":"high","url":"data:image/png;base64,"+base64.b64encode(raw).decode("ascii")}
                     for _,raw in pages]}

def thread_config(model,cwd):
    return {"model":model,"allowProviderModelFallback":False,"cwd":str(cwd),"ephemeral":True,
            "approvalPolicy":"never","sandbox":"read-only","environments":[],"selectedCapabilityRoots":[],
            "config":{"model_reasoning_effort":"medium","web_search":"disabled"},
            "baseInstructions":BASE,"developerInstructions":HELP,"dynamicTools":TOOLS}

def model_call(name,args,attempt):
    try:return operate(name,args,attempt)
    except (KeyError,ValueError,TypeError) as exc:return {"status":"rejected","reason":str(exc)[:320]}

def rollout(case,attempt,model):
    pages=scans(case)
    save(attempt/"action_log.json",[])
    with tempfile.TemporaryDirectory(prefix="efe-scan-session-") as empty:
        check(not any(Path(empty).iterdir()),"Candidate workspace must start empty.")
        server=old.Session(empty)
        server.until=time.monotonic()+DEADLINE
        try:
            with (attempt/"trajectory.jsonl").open("x",encoding="utf-8") as log:
                conf=thread_config(model,empty)
                launch={"thread_start":conf,"pages":page_manifest(pages),"transport":"ordered PNG data URLs",
                        "text_items":0,"workspace_files":[],"configured_model":model}
                save(attempt/"launch.json",launch)
                server.request("initialize",{"clientInfo":{"name":"efe_image_office","version":"1"},
                                            "capabilities":{"experimentalApi":True}})
                server.send({"method":"initialized","params":{}})
                response=server.request("thread/start",conf)
                check(response.get("model")==model and response.get("modelProvider")=="openai","Exact hosted model/provider was not selected.")
                thread=response["thread"]["id"]
                request=start_turn(thread,pages)
                launch.update(thread_id=thread,turn_request_sha256=sha256(canonical(request)).hexdigest())
                save(attempt/"launch.json",launch)
                receipt=server.request("turn/start",request)
                turn=receipt["turn"]["id"]
                launch.update(turn_id=turn,provider=response["modelProvider"],selected_model=response["model"])
                save(attempt/"launch.json",launch)
                meta={"model":model,"provider":response["modelProvider"],"effort":"medium","thread_id":thread,"turn_id":turn,
                      "tool_calls":0,"tokens":{},"page_sha256":[p["sha256"] for p,_ in pages]}
                old.write_event(log,"turn_acknowledged",{"thread_id":thread,"turn_id":turn,"request_sha256":launch["turn_request_sha256"]})
                while True:
                    event=server.next();name=event.get("method");par=event.get("params") or {}
                    if par.get("turnId") and par["turnId"]!=turn:continue
                    if name=="item/tool/call" and "id" in event:
                        if meta["tool_calls"]>=LIMIT:
                            meta["outcome"]="tool_budget_exhausted";break
                        tool,args=par["tool"],par["arguments"]
                        if tool not in TYPES:
                            server.reject(event);raise RuntimeError(f"Unexpected tool: {tool}")
                        old.write_event(log,"tool_call",{"tool":tool,"arguments":args})
                        result=model_call(tool,args,attempt)
                        old.write_event(log,"tool_response",result)
                        meta["tool_calls"]+=1
                        server.send({"id":event["id"],"result":{"success":result.get("status")!="rejected","contentItems":[
                            {"type":"inputText","text":json.dumps(result,ensure_ascii=False)}]}})
                    elif name=="model/rerouted":raise RuntimeError("Provider rerouted model")
                    elif name and "id" in event:
                        server.reject(event);raise RuntimeError("Unexpected service request: "+name)
                    elif name=="item/completed":
                        item=par.get("item",{});typ=item.get("type")
                        if typ=="agentMessage":old.write_event(log,"agent_message",item.get("text",""))
                        elif typ not in {"userMessage","reasoning","dynamicToolCall","plan","contextCompaction"}:
                            raise RuntimeError("Unexpected runtime capability: "+str(typ))
                    elif name=="thread/tokenUsage/updated":meta["tokens"]=par.get("tokenUsage",{}).get("total",{})
                    elif name=="turn/completed":
                        completed=par["turn"]
                        if completed.get("status")!="completed":raise RuntimeError(str(completed.get("error") or completed.get("status"))[:800])
                        meta["outcome"]="completed";break
                if (attempt/"output.docx").is_file():meta["output_sha256"]=old.digest(attempt/"output.docx")
                old.write_event(log,"model_end",meta)
                save(attempt/"model.json",meta)
        finally:server.close()

def plan(dev_case=None,model=None):
    if dev_case:
        if model not in MODELS:raise ValueError("A single development rollout requires --model.")
        return [("dev-1",dev_case,model,1)]
    if model:raise ValueError("--model is available only with --dev-case.")
    return old.cells()

def case_binding(case):
    images=page_manifest(scans(case))
    authored=case/"tests/scan_inventory.json"
    map_rows=[{"file":Path(p["path"]).name,**{k:p[k] for k in ("sha256","width","height","bytes")}} for p in images]
    check(read(authored)["images"]==map_rows,"Rendered-page inventory differs from native payload.")
    return {"images":images,"private_key_sha256":old.digest(case/"tests/visual.json"),"scan_inventory_sha256":old.digest(authored)}

def binding(cases,cells):
    from office_tasks import FAMILIES
    frozen={}
    sources=set()
    for label,family in sorted({c[:2] for c in cells}):
        case=cases/label/family
        frozen[label+"/"+family]=case_binding(case)
        original=HERE/FAMILIES[family]/"cases"/label/family
        sources.update([original/"environment/data/seed.json",original/"tests/expected.json"])
        sources.update((HERE/FAMILIES[family]/"sources").glob("*.json"))
    files=sorted(set(HERE/p for p in CODE)|set(HERE.glob("visual_*.py"))|
                 {HERE.parent/"run.py",HOST/"model_driver.py",HOST/"shared/runtime.py"})
    return {"cases":frozen,"code":{f.relative_to(ROOT).as_posix():old.digest(f) for f in files},
            "source_records":{f.relative_to(ROOT).as_posix():old.digest(f) for f in sorted(sources)},
            "cells":[list(c) for c in cells],"base_instructions":BASE,"developer_instructions":HELP,"tools":TOOLS,
            "model_provider":"openai","exact_model":True,"reasoning_effort":"medium","image_detail":"high",
            "tool_limit":LIMIT,"episode_seconds":DEADLINE,"max_infrastructure_attempts":2,
            "document_weight":55,"business_weight":35,"filing_weight":10}

def freeze(cases,out,cells):
    record=binding(cases,cells)
    record["client"]=subprocess.check_output(["codex","--version"],text=True).strip()
    out.mkdir(parents=True,exist_ok=True)
    with old.directory_lock(out):
        dst=out/"registration.json"
        if dst.exists():
            check(read(dst)["binding"]==record,"Registration drift. Use the same registered inputs, code and client or a new panel.")
        else:
            check(not any(out.iterdir()),"Register in a fresh output directory.")
            save(dst,{"registered_utc":now(),"binding":record})
    return record

def record_slot(cases,out,cell,frozen):
    from image_assessment import final_grade
    label,family,model,number=cell;case=cases/label/family
    folder=old.slot_dir(out,cell);folder.mkdir(parents=True,exist_ok=True)
    with old.directory_lock(folder):
        dst=folder/"result.json"
        if dst.exists():return read(dst)
        check(frozen==case_binding(case),"Case changed after registration")
        row={"label":label,"family":family,"model":model,"rollout":number}
        for n in (1,2):
            attempt=folder/f"attempt-{n}";fresh=not attempt.exists()
            attempt.mkdir(exist_ok=True)
            completed=attempt/"model.json";error=attempt/"infrastructure_error.json"
            if fresh:
                save(attempt/"start.json",{**row,"instance":str(uuid.uuid4()),"started_utc":now()})
                try:rollout(case,attempt,model)
                except (RuntimeError,ValueError,TimeoutError,OSError) as exc:
                    save(error,{"ended_utc":now(),"error":str(exc)})
            elif not completed.is_file() and not error.is_file():
                save(error,{"ended_utc":now(),"error":"Process interrupted before durable hosted outcome."})
            if completed.is_file():
                check(not error.exists(),"Inconsistent completion evidence.")
                reward=attempt/"reward.json"
                if not reward.is_file():
                    verify_turn(case,attempt,read(completed))
                    save(reward,final_grade(case,attempt))
                grade,meta=read(reward),read(completed)
                row.update(score=grade["score"],passed=grade["pass"],outcome=meta["outcome"],
                           thread_id=meta["thread_id"],turn_id=meta["turn_id"],tool_calls=meta["tool_calls"])
                break
            if n==2:row.update(score=None,passed=None,outcome="infrastructure_error",error=read(error)["error"])
        row.update(attempt=n,evidence=attempt.relative_to(out).as_posix(),
                   files={d.name:inventory(d) for d in sorted(folder.glob("attempt-*"))})
        save(dst,row)
        print(label,family,model,number,row["outcome"],row["score"],flush=True)
        return row

def summary(out,cells):
    rows=[read(old.slot_dir(out,c)/"result.json") for c in cells]
    assessed=[r for r in rows if r["score"] is not None]
    groups={}
    for m in dict.fromkeys(c[2] for c in cells):
        records=[r for r in assessed if r["model"]==m]
        groups[m]={"expected":sum(c[2]==m for c in cells),"assessed":len(records),"passed":sum(r["passed"] for r in records),
                   "mean":sum(r["score"] for r in records)/len(records) if records else None}
    return {"expected_rollouts":len(cells),"assessed":len(assessed),"models":groups,"rows":rows}

def verify_launch(case,attempt,model):
    launch=read(attempt/"launch.json");pages=scans(case)
    conf=launch["thread_start"]
    check(launch["text_items"]==0 and launch["workspace_files"]==[] and conf==thread_config(model,conf["cwd"])
          and launch["configured_model"]==model,"Candidate isolation drift")
    check(launch["pages"]==page_manifest(pages),"Image inclusion differs")
    if "thread_id" in launch:
        check(launch["turn_request_sha256"]==sha256(canonical(start_turn(launch["thread_id"],pages))).hexdigest(),"Turn payload hash differs")
    return launch

def verify_turn(case,attempt,meta):
    launch=verify_launch(case,attempt,meta["model"]);thread,turn=meta["thread_id"],meta["turn_id"]
    check(launch["configured_model"]==launch["selected_model"]==meta["model"] and launch["provider"]==meta["provider"]=="openai","Model identity drift")
    check(launch["thread_id"]==thread and launch["turn_id"]==turn and meta["effort"]=="medium","Hosted receipt mismatch")
    check(meta["page_sha256"]==[p["sha256"] for p in launch["pages"]],"Model image link differs")
    fingerprint=launch["turn_request_sha256"]
    events=[json.loads(line) for line in (attempt/"trajectory.jsonl").read_text().splitlines()]
    check(events[0]["event"]=="turn_acknowledged" and events[0]["data"]=={"thread_id":thread,"turn_id":turn,"request_sha256":fingerprint}
          and events[-1]["event"]=="model_end" and events[-1]["data"]==meta,"Incomplete start/end receipt")
    with tempfile.TemporaryDirectory() as tmp:
        replay=Path(tmp);save(replay/"action_log.json",[]);pending=None;count=0
        for event in events[1:-1]:
            if event["event"]=="agent_message":continue
            if event["event"]=="tool_call":
                check(pending is None and event["data"]["tool"] in TYPES,"Unauthorized/interleaved tool")
                pending=event["data"];continue
            check(event["event"]=="tool_response" and pending is not None,"Unpaired public tool reply")
            check(model_call(pending["tool"],pending["arguments"],replay)==event["data"],"Receipt does not match replay")
            pending=None;count+=1
        check(pending is None and count==meta["tool_calls"] and count<=LIMIT,"Tool count mismatch")
        expected=inventory(replay)
        retained={n:h for n,h in inventory(attempt).items() if n in ("output.docx","action_log.json") or n.startswith("filed/")}
        check(expected==retained,"Replayed submissions, postings or filed copies differ")
        check(meta.get("output_sha256")==retained.get("output.docx"),"Output fingerprint mismatch")

def verify_assessment(case,attempt,grade):
    """Check saved decision arithmetic and actual destinations without invoking any grader."""
    from image_assessment import WEIGHTS, dispatch_receipts
    check(grade["possible"]==WEIGHTS,"Wrong component weighting")
    doc,actions,filing=grade["document"],grade["actions"],grade["filing"]
    expected=read(case/"tests/visual.json")["filing_tray"]
    copies=[{"tray":p.parent.name,"sha256":old.digest(p)} for p in sorted((attempt/"filed").glob("*/*.docx"))]
    output=attempt/"output.docx"
    fingerprint=old.digest(output) if output.is_file() else None
    wrong=sorted({r["tray"] for r in copies}-{expected})
    delivered={"tray":expected,"sha256":fingerprint} in copies
    receipts=dispatch_receipts(attempt,copies)
    check(filing["copies"]==copies and filing["expected_tray"]==expected and filing["wrong_trays"]==wrong
          and filing["successful_dispatches"]==receipts and filing["final_version_received"]==delivered
          and filing["pass"]==bool(delivered and len(receipts)==1 and not wrong)
          and filing["earned"]==(10 if filing["pass"] else 0),"Delivery score/evidence differs")
    calculated={"document":round(doc["score"]*WEIGHTS["document"]/100,2),
                "actions":round(actions["score"]*WEIGHTS["actions"]/100,2),"filing":filing["earned"]}
    check(calculated==grade["components"] and round(sum(calculated.values()),2)==grade["score"]
          and grade["pass"]==all(p["pass"] for p in (doc,actions,filing)),"Stored score components differ")

def audit(cases,out,cells):
    record=read(out/"registration.json")["binding"]
    expected=binding(cases,cells);check({k:v for k,v in record.items() if k!="client"}==expected,"Registration differs")
    check({f.parent for f in out.rglob("result.json")}=={old.slot_dir(out,c) for c in cells},"Missing/extra slots")
    threads=set();turns=set();instances=set()
    for cell in cells:
        folder=old.slot_dir(out,cell);row=read(folder/"result.json")
        check([row[k] for k in ("label","family","model","rollout")]==list(cell),"Invalid slot identity")
        dirs=sorted(folder.glob("attempt-*"))
        check(len(dirs)==row["attempt"] in (1,2) and dirs==[folder/f"attempt-{i}" for i in range(1,len(dirs)+1)],"Invalid attempts")
        check(row["files"]=={d.name:inventory(d) for d in dirs},"Evidence files changed")
        for d in dirs:
            start=d/"start.json"
            if start.is_file():
                ident=read(start)
                check([ident[k] for k in ("label","family","model","rollout")]==list(cell) and ident["instance"] not in instances,"Attempt identity drift")
                instances.add(ident["instance"])
            else:check((d/"infrastructure_error.json").is_file(),"Absent attempt metadata")
        attempt=dirs[-1];rewards=list(folder.rglob("reward.json"))
        check(row["evidence"]==attempt.relative_to(out).as_posix(),"Invalid result evidence link")
        failed=dirs if row["score"] is None else dirs[:-1]
        for d in failed:
            check((d/"infrastructure_error.json").is_file() and not (d/"model.json").exists(),"Invalid technical retry")
            if (d/"launch.json").is_file():verify_launch(cases/cell[0]/cell[1],d,cell[2])
        if row["score"] is None:
            check(not rewards and len(dirs)==2 and row["outcome"]=="infrastructure_error" and row["passed"] is None,"Invalid missing outcome")
            continue
        check(rewards==[attempt/"reward.json"] and not (attempt/"infrastructure_error.json").exists(),"Need exactly one durable assessment")
        meta=read(attempt/"model.json");grade=read(rewards[0])
        check(meta["outcome"]==row["outcome"] in ("completed","tool_budget_exhausted") and
              (meta["model"],meta["thread_id"],meta["turn_id"],meta["tool_calls"])==
              (cell[2],row["thread_id"],row["turn_id"],row["tool_calls"]),"Model metadata mismatch")
        check(meta["thread_id"] not in threads and meta["turn_id"] not in turns,"Hosted session reused")
        threads.add(meta["thread_id"]);turns.add(meta["turn_id"])
        case=cases/cell[0]/cell[1]
        verify_turn(case,attempt,meta)
        verify_assessment(case,attempt,grade)
        check((row["score"],row["passed"])==(grade["score"],grade["pass"]),"Stored grade mismatch")
    check(summary(out,cells)==read(out/"results.json"),"Aggregate differs from saved scores")
    print(f"Verified {len(cells)} planned slots, {len(threads)} assessed hosted sessions, image payloads and post/filing receipts without regrading.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("cases",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--jobs",type=int,default=3,choices=range(1,55),metavar="N")
    p.add_argument("--dev-case",choices=old.FAMILIES);p.add_argument("--model",choices=MODELS)
    modes=p.add_mutually_exclusive_group();modes.add_argument("--audit",action="store_true");modes.add_argument("--register-only",action="store_true")
    a=p.parse_args();cases,out=a.cases.resolve(),a.out.resolve()
    if out==cases or cases in out.parents or out in cases.parents:p.error("Use separate case and result roots.")
    cells=plan(a.dev_case,a.model)
    if a.audit:audit(cases,out,cells);return 0
    registered=freeze(cases,out,cells)
    if a.register_only:print(out/"registration.json");return 0
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        pending=[ex.submit(record_slot,cases,out,c,registered["cases"][c[0]+"/"+c[1]]) for c in cells]
        for future in as_completed(pending):future.result()
    result=summary(out,cells);save(out/"results.json",result);print(json.dumps(result["models"],indent=2))
    return 0 if result["assessed"]==len(cells) else 1

if __name__=="__main__":
    raise SystemExit(main())
