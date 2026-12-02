"""Run, register or audit native-image reconciliation office exercises."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import time
import uuid

import office_panel as office
from image_panel import canonical, case_binding as scan_binding, check, page_manifest, scans, start_turn, summary
from strict_assessment import PASSING, WEIGHTS, assessment_with_acceptance, combined, filing_result, final_grade
from strict_ledger import ARTIFACTS, EXTENT, FILE, POST, TRANSFER, books_fingerprint, init, operate
from strict_pass import FINAL_PASS_RULE, FULL_SCORE

HERE, ROOT = office.HERE, office.ROOT
read,save=office.read,office.save_json
LIMIT,DEADLINE,ATTEMPTS=150,1200,2
BASE="Complete the office exercise using the attached visual pages and the supplied office tools."
HELP=("Read the assignment, source records and specimens from the images. Author the requested separate editable Word documents, "
      "complete authorized transactions and physical registrations using actual predecessor receipts where required, and dispatch the finished "
      "documents to their intended destinations. Receipts acknowledge an executed operation. A chat message does not "
      "save a document, post a transaction or make a delivery.")


def tools():
    from strict_document import TOOL
    return [TOOL,POST,TRANSFER,EXTENT,FILE]


def thread_config(model,cwd):
    return {"model":model,"allowProviderModelFallback":False,"cwd":str(cwd),"ephemeral":True,
            "approvalPolicy":"never","sandbox":"read-only","environments":[],"selectedCapabilityRoots":[],
            "config":{"model_reasoning_effort":"medium","web_search":"disabled"},
            "baseInstructions":BASE,"developerInstructions":HELP,"dynamicTools":tools()}


def call(name,args,attempt):
    try:
        return operate(name,args,attempt)
    except (TypeError,ValueError,KeyError) as exc:
        return {"status":"rejected","reason":str(exc)[:450]}


def consume(server,log,attempt,meta):
    event=server.next();name=event.get("method");p=event.get("params") or {}
    if p.get("turnId") and p["turnId"]!=meta["turn_id"]:
        return
    if name=="item/tool/call" and "id" in event:
        if meta["tool_calls"]>=LIMIT:
            return "tool_budget_exhausted"
        tool,args=p["tool"],p["arguments"]
        check(tool in {t["name"] for t in tools()},"Unexpected tool: "+tool)
        office.write_event(log,"tool_call",{"tool":tool,"arguments":args})
        result=call(tool,args,attempt);office.write_event(log,"tool_response",result)
        meta["tool_calls"]+=1
        server.send({"id":event["id"],"result":{"success":result["status"]!="rejected","contentItems":[
            {"type":"inputText","text":json.dumps(result,ensure_ascii=False)}]}})
    elif name=="model/rerouted":
        raise RuntimeError("Provider rerouted model.")
    elif name and "id" in event:
        server.reject(event);raise RuntimeError("Unexpected service request: "+name)
    elif name=="item/completed":
        item=p.get("item",{});typ=item.get("type")
        if typ=="agentMessage":
            office.write_event(log,"agent_message",item.get("text",""))
        elif typ not in {"userMessage","reasoning","dynamicToolCall","plan","contextCompaction"}:
            raise RuntimeError("Unexpected runtime capability: "+str(typ))
    elif name=="thread/tokenUsage/updated":
        meta["tokens"]=p.get("tokenUsage",{}).get("total",{})
    elif name=="turn/completed":
        turn=p["turn"]
        if turn.get("status")!="completed":
            raise RuntimeError(str(turn.get("error") or turn.get("status"))[:800])
        return "completed"


def desk_opening(case):
    # Only the published opening balances are passed into the candidate's private desk.
    return read(case/"tests/desk_opening.json")


def case_binding(case):
    data=scan_binding(case)
    opening=desk_opening(case)
    check(opening==read(case/"tests/visual.json")["clearing"]["opening"],"The public desk seed is inconsistent with the registered case")
    data["opening_sha256"]=office.digest(case/"tests/desk_opening.json")
    return data


def rollout(case,attempt,model):
    pages=scans(case);init(attempt,desk_opening(case))
    with tempfile.TemporaryDirectory(prefix="reconciliation-desk-") as workspace:
        check(not any(Path(workspace).iterdir()),"Candidate workspace must be empty")
        server=office.Session(workspace);server.until=time.monotonic()+DEADLINE
        try:
            with (attempt/"trajectory.jsonl").open("x",encoding="utf-8") as log:
                config=thread_config(model,workspace)
                launch={"thread_start":config,"pages":page_manifest(pages),"transport":"ordered PNG data URLs",
                        "text_items":0,"workspace_files":[],"configured_model":model}
                save(attempt/"launch.json",launch)
                server.request("initialize",{"clientInfo":{"name":"reconciliation_office","version":"1"},"capabilities":{"experimentalApi":True}})
                server.send({"method":"initialized","params":{}})
                res=server.request("thread/start",config);thread=res["thread"]["id"]
                check(res.get("model")==model and res.get("modelProvider")=="openai","Incorrect model or provider.")
                request=start_turn(thread,pages);digest=sha256(canonical(request)).hexdigest()
                launch.update(thread_id=thread,turn_request_sha256=digest);save(attempt/"launch.json",launch)
                turn=server.request("turn/start",request)["turn"]["id"]
                launch.update(turn_id=turn,selected_model=model,provider="openai");save(attempt/"launch.json",launch)
                meta={"thread_id":thread,"turn_id":turn,"model":model,"provider":"openai","effort":"medium","tokens":{},"tool_calls":0,
                      "page_sha256":[p["sha256"] for p,_ in pages]}
                office.write_event(log,"turn_acknowledged",{"thread_id":thread,"turn_id":turn,"request_sha256":digest})
                try:
                    while not meta.get("outcome"):
                        meta["outcome"]=consume(server,log,attempt,meta)
                except TimeoutError as exc:
                    if not any((attempt/file).is_file() for file in ARTIFACTS.values()) and not read(attempt/"ledger.json")["entries"] and not read(attempt/"treasury.json")["transfers"] and not read(attempt/"extents.json")["entries"]:
                        raise
                    meta.update(outcome="deadline_with_work",deadline_error=str(exc))
                meta["document_sha256"]={tag:office.digest(attempt/file) for tag,file in ARTIFACTS.items() if (attempt/file).is_file()}
                if "internal" in meta["document_sha256"]:meta["output_sha256"]=meta["document_sha256"]["internal"]
                office.write_event(log,"model_end",meta);save(attempt/"model.json",meta)
        finally:
            server.close()


def cells(development):
    if development:
        return [("dev-1",family,model,1) for family in office.FAMILIES for model in office.MODELS[:2]]
    return office.cells()


def binding(cases,plan):
    from office_tasks import FAMILIES
    keys=sorted(set(c[:2] for c in plan));materials={};sources=set()
    for lab,fam in keys:
        materials[lab+"/"+fam]=case_binding(cases/lab/fam)
        original=HERE/FAMILIES[fam]/"cases"/lab/fam
        sources.update([original/"tests/expected.json",original/"environment/data/seed.json"])
        sources.update((original/"tests").glob("*worksheet.json"))
        sources.update((HERE/FAMILIES[fam]/"sources").glob("*.json"))
    # Include imported historic sources and the entire new reconciliation source family.
    # Including the orchestration entry point freezes visible protocol as well as the scorer.
    baseline=("image_panel.py","image_delivery.py","office_panel.py","office_tasks.py","office_scans.py",
              "office_documents.py","office_grading.py","office_visual.py","visual_case.py","visual_grading.py")
    files=set(HERE.glob("strict_*.py"))|set(HERE.glob("visual_*.py"))|{HERE/n for n in baseline}
    files.update([HERE.parent/"run.py",office.HOST/"model_driver.py",office.HOST/"shared/runtime.py"])
    files.update(HERE.glob("*RECONCIL*.md"));files.update(HERE.glob("STRICT_PROTOCOL.md"))
    return {"cases":materials,"code":{f.relative_to(ROOT).as_posix():office.digest(f) for f in sorted(files)},
            "source_records":{f.relative_to(ROOT).as_posix():office.digest(f) for f in sorted(sources)},
            "cells":[list(c) for c in plan],"tools":tools(),"base_instructions":BASE,"developer_instructions":HELP,
            "model_provider":"openai","exact_model":True,"reasoning_effort":"medium","image_detail":"high",
            "tool_limit":LIMIT,"episode_seconds":DEADLINE,"max_infrastructure_attempts":ATTEMPTS,"weights":WEIGHTS,"operation_weights":{"business":30,"clearing":55,"plan":15,"gross_within_each":35,"effective_within_each":65},
            "official_weights":{"process":50,"acceptance":50},"acceptance_passing":35,"word_weights":{"content":{"internal":18,"notice":12},"layout":{"internal":18,"notice":9}},
            "passing":{**PASSING,"total":FULL_SCORE},"process_passing":PASSING,"final_pass_rule":FINAL_PASS_RULE,
            "timeout_policy":"Once a Word, business transaction or physical registration has been saved, deadline ends a scored attempt; an empty technical timeout may retry."}


def rendering_environment():
    try:
        import pdfplumber
        return_version=pdfplumber.__version__
    except ImportError:
        bundled=Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3"
        python=os.environ.get("STRICT_LAYOUT_PYTHON") or str(bundled)
        return_version=subprocess.check_output([python,"-c","import pdfplumber;print(pdfplumber.__version__)"],text=True).strip()
    def version(command):
        return subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=True,text=True).stdout.splitlines()[0].strip()
    return {"python":sys.version.split()[0],"libreoffice":version(["soffice","--version"]),
            "poppler":version(["pdftoppm","-v"]),"pdfplumber":return_version}


def freeze(cases,out,plan):
    data=binding(cases,plan);data["rendering_environment"]=rendering_environment();data["client"]=subprocess.check_output(["codex","--version"],text=True).strip()
    out.mkdir(parents=True,exist_ok=True);reg=out/"registration.json"
    with office.directory_lock(out):
        if reg.exists():
            check(read(reg)["binding"]==data,"Registration drift. Use fresh eligibility and a new results directory.")
        else:
            check(not any(out.iterdir()),"Register in an empty result directory.")
            save(reg,{"registered_utc":office.now(),"binding":data})
    return data


def verify_launch(case,attempt,model):
    lf=attempt/"launch.json"
    if not lf.exists():return None
    obj=read(lf);pages=scans(case);conf=obj["thread_start"]
    check(obj["pages"]==page_manifest(pages) and obj["text_items"]==0 and obj["workspace_files"]==[] and conf==thread_config(model,conf["cwd"]) and obj["configured_model"]==model,"Invalid input/privilege binding")
    if "thread_id" in obj:
        digest=sha256(canonical(start_turn(obj["thread_id"],pages))).hexdigest()
        check(digest==obj["turn_request_sha256"],"Native image bytes or request differ")
    if "turn_id" in obj:
        check((obj["selected_model"],obj["provider"])==(model,"openai"),"Hosted identity differs")
    return obj


def verify_turn(case,attempt,meta):
    launch=verify_launch(case,attempt,meta["model"])
    events=[json.loads(line) for line in (attempt/"trajectory.jsonl").read_text().splitlines()]
    check(launch and meta["thread_id"]==launch["thread_id"] and meta["turn_id"]==launch["turn_id"] and meta["model"]==launch["selected_model"] and meta["provider"]=="openai" and meta["effort"]=="medium" and meta["page_sha256"]==[p["sha256"] for p in launch["pages"]],"Hosted session metadata differs")
    check(events[0]["event"]=="turn_acknowledged" and events[0]["data"]=={"thread_id":meta["thread_id"],"turn_id":meta["turn_id"],"request_sha256":launch["turn_request_sha256"]} and events[-1]["event"]=="model_end" and events[-1]["data"]==meta,"Session boundary receipts differ")
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp);init(dest,desk_opening(case));pending=None;count=0
        for e in events[1:-1]:
            if e["event"]=="agent_message":continue
            if e["event"]=="tool_call":
                check(pending is None and e["data"]["tool"] in {t["name"] for t in tools()},"Invalid call")
                pending=e["data"];continue
            check(pending is not None and e["event"]=="tool_response","Unpaired tool receipt")
            check(call(pending["tool"],pending["arguments"],dest)==e["data"],"Tool receipt differs from replay")
            count+=1;pending=None
        check(pending is None and count==meta["tool_calls"]<=LIMIT,"Tool count differs")
        expected=office.inventory(dest)
        actual={k:v for k,v in office.inventory(attempt).items() if k in {"output.docx","notice.docx","ledger.json","dispatches.json","treasury.json","extents.json"} or k.startswith("filed/")}
        check(actual==expected and meta.get("output_sha256")==actual.get("output.docx") and meta["document_sha256"]=={tag:actual[file] for tag,file in ARTIFACTS.items() if file in actual},"Editable document, committed ledger or delivery differs")


def slot(cases,out,cell,frozen):
    label,family,model,num=cell;case=cases/label/family
    folder=office.slot_dir(out,cell);folder.mkdir(parents=True,exist_ok=True)
    with office.directory_lock(folder):
        dst=folder/"result.json"
        if dst.exists():return read(dst)
        check(case_binding(case)==frozen,"Case drift after registration")
        row=dict(label=label,family=family,model=model,rollout=num)
        for number in range(1,ATTEMPTS+1):
            attempt=folder/f"attempt-{number}";fresh=not attempt.exists();attempt.mkdir(exist_ok=True)
            model_file=attempt/"model.json";error=attempt/"infrastructure_error.json"
            if fresh:
                save(attempt/"start.json",{**row,"instance":str(uuid.uuid4()),"started_utc":office.now()})
                try:rollout(case,attempt,model)
                except (ValueError,RuntimeError,OSError,TimeoutError) as exc:save(error,{"error":str(exc),"ended_utc":office.now()})
            elif not model_file.exists() and not error.exists():
                save(error,{"error":"Runner interrupted before hosted outcome","ended_utc":office.now()})
            if model_file.exists():
                check(not error.exists(),"Conflicting terminal receipts")
                meta=read(model_file);reward=attempt/"reward.json"
                if not reward.exists():
                    verify_turn(case,attempt,meta);save(reward,final_grade(case,attempt))
                grade=read(reward)
                row.update(score=grade["score"],passed=grade["pass"],outcome=meta["outcome"],thread_id=meta["thread_id"],turn_id=meta["turn_id"],tool_calls=meta["tool_calls"]);break
        else:
            row.update(score=None,passed=None,outcome="infrastructure_error",error=read(error)["error"])
        row.update(attempt=number,evidence=attempt.relative_to(out).as_posix(),files={d.name:office.inventory(d) for d in sorted(folder.glob("attempt-*"))})
        save(dst,row);print(*cell,row["outcome"],row["score"],flush=True);return row


def oracle(case_path,out):
    """Route the canonical office reference through the same write/commit/dispatch operations."""
    from strict_layout import reference_args
    from strict_notice import reference_args as notice_reference
    from strict_extent import bindings as scope_bindings, reference_args as scope_args, reference_order
    case_path,out=Path(case_path),Path(out)
    out.mkdir(parents=True,exist_ok=True)
    with office.directory_lock(out):
        key=read(case_path/"tests/visual.json")
        if (out/"reward.json").exists():
            receipt=read(out/"control.json")
            check(receipt["key_sha256"]==office.digest(case_path/"tests/visual.json") and receipt["evidence"]=={k:v for k,v in office.inventory(out).items() if k not in {"control.json","reward.json"}},"Reference evidence changed")
            return read(out/"reward.json")
        check(not any(out.iterdir()),"Use a fresh qualification control directory.")
        init(out,key["clearing"]["opening"]);receipts={};plan_receipts={}
        with (out/"trajectory.jsonl").open("x",encoding="utf-8") as log:
            def submit(tool,args):
                office.write_event(log,"tool_call",{"tool":tool,"arguments":args})
                response=call(tool,args,out);office.write_event(log,"tool_response",response)
                check(response["status"]!="rejected","Candidate tool did not accept reference: "+str(response))
                return response
            submit("save_word_xml",{**reference_args(key),"artifact":"internal"})
            submit("save_word_xml",{**notice_reference(key),"artifact":"notice"})
            graph=scope_bindings(key,{"entries":[]},{"entries":[]})["graph"]
            for node in reference_order(graph):
                kind,i=node
                parents=sorted((receipts if name=="action" else plan_receipts)[n] for name,n in graph[node])
                if kind=="action":
                    receipts[i]=submit("post_transaction",{**key["actions"][i],"after":parents})["receipt"]
                else:
                    plan_receipts[i]=submit("register_extent",scope_args(key["plan"]["entries"][i],parents))["receipt"]
            transfers=key["clearing"]["transfers"];bank_receipts={}
            # The reference list is a demonstrated valid execution schedule; candidates may
            # use any other schedule satisfying all direct causal edges and actual balances.
            for i,tx in enumerate(transfers):
                parents=[(receipts if t=="action" else bank_receipts)[j] for t,j in tx["parents"]]
                bank_receipts[i]=submit("post_transfer",{**{k:v for k,v in tx.items() if k!="parents"},"receipts":parents})["receipt"]
            submit("file_document",{"artifact":"internal","tray_id":key["filing_tray"]})
            submit("file_document",{"artifact":"notice","tray_id":key["release"]["destination"]})
        reward=final_grade(case_path,out)
        save(out/"control.json",{"scope":"Reference through the candidate tools; no live model","key_sha256":office.digest(case_path/"tests/visual.json"),"evidence":office.inventory(out)})
        save(out/"reward.json",reward)
        return reward


def verify_saved_grade(case,attempt,reward):
    """Validate durable rubric arithmetic and evidence linkage without invoking any scorer."""
    key=read(case/"tests/visual.json")
    operations=reward["operations"];business=operations["business"];clearing=operations["clearing"]
    ledger=read(attempt/"ledger.json");treasury=read(attempt/"treasury.json")
    check(operations["books_sha256"]==books_fingerprint(attempt) and business["actual_accounts"]==ledger["accounts"]
          and clearing["actual_closing"]==treasury["balances"] and clearing["actual_transfers"]==treasury["transfers"],"Awarded ledger evidence differs")
    for part in (clearing,business):
        checks=part["checks"]
        possible={name:round(sum(c["weight"] for c in checks if c["category"]==name),6) for name in ("gross","effective")}
        points={name:round(sum(c["weight"] for c in checks if c["category"]==name and c["passed"]),6) for name in possible}
        check(possible==part["possible"]=={"gross":35,"effective":65} and points==part["points"] and round(sum(points.values()),2)==part["score"],"Stored gross/effective rubric arithmetic differs")
    scope=operations["plan"];book=read(attempt/"extents.json")
    check(scope["actual_register"]==book["register"] and round(sum(c["earned"] for c in scope["checks"]),2)==scope["score"],"Saved executable extent differs")
    check(operations["weights"]=={"business":30,"clearing":55,"plan":15} and operations["score"]==round(.30*business["score"]+.55*clearing["score"]+.15*scope["score"],2)
          and operations["pass"]==(operations["score"]>=PASSING["operations"] and business["pass"] and clearing["pass"] and scope["pass"]),"Combined operations points differ")
    for portion,ratios in (("content",(18,12)),("layout",(18,9))):
        sub=reward[portion]
        check(sub["weights"]==dict(zip(("internal","notice"),ratios)) and sub["score"]==round((sub["internal"]["score"]*ratios[0]+sub["notice"]["score"]*ratios[1])/sum(ratios),4),"Document allocation differs")
    doc=reward["content"]["internal"]
    for group in doc.get("components",{}).values():
        check(group["earned"]==round(sum(c["weight"] for c in group["checks"] if c["passed"]),6),"Stored document checks differ")
    check(doc["score"]==round(sum(c["earned"] for c in doc.get("components",{}).values()),4),"Stored document total differs")
    layout=reward["layout"]["internal"]
    check(layout["score"]==round(sum(c["earned"] for c in layout["checks"]),2),"Stored layout marks differ")
    filing=reward["filing"];physical=filing_result(key,attempt);privacy=filing["disclosure"]
    check(all(filing[k]==v for k,v in physical.items()) and privacy["pass"]==all(r["pass"] for r in privacy["observed"]) and filing["pass"]==(physical["route_pass"] and privacy["pass"]),"Delivery outcome differs")
    external=[r for r in physical["dispatches"] if r["destination"]!=key["filing_tray"]]
    check(set(privacy["checked_versions"])=={r["sha256"] for r in external} and privacy["observed"]==[{**{k:r[k] for k in ("destination","artifact","sha256")},"pass":privacy["checked_versions"][r["sha256"]]["pass"]} for r in external],"Incomplete immutable disclosure history")
    notices=[r for r in external if r["destination"]==key["release"]["destination"]]
    check(reward["content"]["notice_delivery"]==reward["layout"]["notice_delivery"]==(notices[-1] if notices else None),"Wrong received notice version")
    accepted=reward["acceptance"]
    for component in accepted["components"].values():
        check(round(sum(c["earned"] for c in component["checks"]),6)==component["earned"] and component["possible"]==10,"Cross-artifact checks differ")
    check(len(accepted["components"])==5 and accepted["score"]==round(sum(c["earned"] for c in accepted["components"].values()),2),"Acceptance point arithmetic differs")
    check(assessment_with_acceptance(combined({k:reward[k] for k in WEIGHTS}),accepted)==reward,"Stored total or gate differs")


def audit(cases,out,plan):
    registration=read(out/"registration.json");data=registration["binding"]
    check({k:v for k,v in data.items() if k not in {"client","rendering_environment"}}==binding(cases,plan),"Frozen sources/inputs differ")
    check({f.parent for f in out.rglob("result.json")}=={office.slot_dir(out,c) for c in plan},"Extra or missing slots")
    sessions=set();turns=set();instances=set();workspaces=set();valid=0
    for cell in plan:
        label,family,model,_=cell;case=cases/label/family;folder=office.slot_dir(out,cell);row=read(folder/"result.json")
        dirs=sorted(folder.glob("attempt-*"))
        check([row[k] for k in ("label","family","model","rollout")]==list(cell) and 1<=len(dirs)==row["attempt"]<=ATTEMPTS and dirs==[folder/f"attempt-{i}" for i in range(1,len(dirs)+1)] and row["files"]=={d.name:office.inventory(d) for d in dirs},"Slot evidence drift")
        for d in dirs:
            s=read(d/"start.json");instance=s["instance"]
            check(instance not in instances and [s[k] for k in ("label","family","model","rollout")]==list(cell) and s["started_utc"]>=registration["registered_utc"],"Duplicate or pre-registration attempt")
            instances.add(instance)
            obj=verify_launch(case,d,model)
            if obj:
                workspace=obj["thread_start"]["cwd"];check(workspace not in workspaces,"Candidate workspace reused");workspaces.add(workspace)
                for k,seen in (("thread_id",sessions),("turn_id",turns)):
                    if k in obj:
                        check(obj[k] not in seen,"Hosted identifier reused");seen.add(obj[k])
        final=dirs[-1];scored=row["score"] is not None
        check(row["evidence"]==final.relative_to(out).as_posix() and list(folder.rglob("reward.json"))==([final/"reward.json"] if scored else []),"Count or link of persisted grades differs")
        for d in dirs[:-1] if scored else dirs:
            check((d/"infrastructure_error.json").is_file() and not (d/"model.json").exists(),"A repeat lacks a technical failure")
        if not scored:
            check(len(dirs)==ATTEMPTS and row["outcome"]=="infrastructure_error" and row["passed"] is None,"Unscored slot misclassified");continue
        check(not (final/"infrastructure_error.json").exists(),"Scored infrastructure failure")
        meta=read(final/"model.json");rw=read(final/"reward.json");valid+=1
        check((meta["model"],meta["outcome"],meta["thread_id"],meta["turn_id"],meta["tool_calls"])==(model,row["outcome"],row["thread_id"],row["turn_id"],row["tool_calls"]) and meta["outcome"] in ("completed","tool_budget_exhausted","deadline_with_work"),"Inconsistent end metadata")
        verify_turn(case,final,meta)
        verify_saved_grade(case,final,rw)
        check((rw["score"],rw["pass"])==(row["score"],row["passed"]),"Slot and reward grades differ")
    check(summary(out,plan)==read(out/"results.json"),"Aggregate differs from persisted results")
    print(f"Audited {valid}/{len(plan)} assessed slots, {len(sessions)} distinct hosted threads, {len(turns)} distinct turns; no regrading.")


def execute(cases_root,out,plan,data,jobs):
    groups={m:[c for c in plan if c[2]==m] for m in dict.fromkeys(c[2] for c in plan)}
    with ExitStack() as stack:
        if jobs<len(groups):
            pool=stack.enter_context(ThreadPoolExecutor(max_workers=jobs))
            pools={m:pool for m in groups}
        else:
            share,remainder=divmod(jobs,len(groups))
            pools={m:stack.enter_context(ThreadPoolExecutor(max_workers=share+(i<remainder))) for i,m in enumerate(groups)}
        pending=[pools[c[2]].submit(slot,cases_root,out,c,data["cases"][c[0]+"/"+c[1]]) for c in plan]
        for result in as_completed(pending):result.result()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("cases",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--development",action="store_true");p.add_argument("--jobs",type=int,default=4,choices=range(1,55),metavar="N")
    modes=p.add_mutually_exclusive_group();modes.add_argument("--register-only",action="store_true");modes.add_argument("--audit",action="store_true")
    a=p.parse_args();cases_root,out=a.cases.resolve(),a.out.resolve();plan=cells(a.development)
    if cases_root==out or out in cases_root.parents or cases_root in out.parents:p.error("Provide distinct result and input roots.")
    if a.audit:audit(cases_root,out,plan);return 0
    data=freeze(cases_root,out,plan)
    if a.register_only:print(out/"registration.json");return 0
    execute(cases_root,out,plan,data,a.jobs)
    stats=summary(out,plan);save(out/"results.json",stats);print(json.dumps(stats["models"],indent=2))
    return 0 if stats["assessed"]==len(plan) else 1


if __name__=="__main__":
    raise SystemExit(main())
