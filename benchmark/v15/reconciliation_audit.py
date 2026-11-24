"""Read-only independent witness for the registered images, receipts and existing scores."""
import argparse
import base64
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from visual_case import write_json

def read(path):return json.loads(path.read_bytes())

def digest(raw):return sha256(raw).hexdigest()


def require(ok, msg):
    if not ok: raise ValueError(msg)


def audit(cases, out):
    binding=read(out/"registration.json")["binding"]
    results=read(out/("stopped_results.json" if (out/"stopped_results.json").exists() else "results.json"));rows=results["rows"]
    expected={tuple(r) for r in binding["cells"]}
    pending={tuple(r[k] for k in ("label","family","model","rollout")) for r in results.get("unscored",[])}
    require(len(rows)+len(pending)==len(expected)==54 and pending<=expected,"Registration and stopped slots differ")
    sessions=set();turns=set();observed=set();notes=[]
    counts=Counter();models=Counter();images={}
    for row in rows:
        identity=tuple(row[k] for k in ("label","family","model","rollout"))
        require(identity in expected and identity not in observed,"Unexpected duplicate cell")
        observed.add(identity)
        case="/".join(identity[:2])
        if case not in images:
            data=[]
            for pic in binding["cases"][case]["images"]:
                path=cases/case/pic["path"];raw=path.read_bytes()
                require(digest(raw)==pic["sha256"],"Source image drift")
                p=8;tags=[]
                while p<len(raw):
                    size=int.from_bytes(raw[p:p+4],"big");tags.append(raw[p+4:p+8]);p+=12+size
                require(p==len(raw) and tags[0]==b"IHDR" and tags[-1]==b"IEND" and set(tags[1:-1])=={b"IDAT"},"Unexpected PNG metadata")
                data.append({"type":"image","detail":"high","url":"data:image/png;base64,"+base64.b64encode(raw).decode()})
            images[case]=data
        attempt=out/row["evidence"];counts["attempts"]+=len(row["files"])
        require(read(attempt.parent/"result.json")==row,"Slot not identical to panel result")
        for d,files in row["files"].items():
            folder=attempt.parent/d
            actual={p.relative_to(folder).as_posix():digest(p.read_bytes()) for p in folder.rglob("*") if p.is_file()}
            require(actual==files,"Raw file inventory differs")
            if (folder/"launch.json").exists():
                launch=read(folder/"launch.json");counts["launches"]+=1
                require(launch["text_items"]==0 and launch["workspace_files"]==[] and launch["pages"]==binding["cases"][case]["images"],"Exposure differs")
                if launch.get("thread_id"):
                    payload={"threadId":launch["thread_id"],"effort":"medium","environments":[],"input":images[case]}
                    h=digest(json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode())
                    require(h==launch["turn_request_sha256"],"Actual request differs from reconstructed screenshot request")
                    counts["reconstructed_requests"]+=1
        require(len(list(attempt.parent.glob("attempt-*/reward.json")))==1,"Multiple assessments or missing assessment")
        launch=read(attempt/"launch.json");meta=read(attempt/"model.json");reward=read(attempt/"reward.json")
        require((launch["selected_model"],meta["model"])==(row["model"],row["model"]) and launch["provider"]=="openai","Wrong model")
        require(launch["thread_id"]==row["thread_id"] and row["thread_id"] not in sessions,"Shared thread")
        require(launch["turn_id"]==row["turn_id"] and row["turn_id"] not in turns,"Shared turn")
        sessions.add(row["thread_id"]);turns.add(row["turn_id"])
        require(row["score"]==reward["score"]==round(reward["process_score"]/2+reward["acceptance"]["score"],2) and reward["process_score"]==round(sum(reward["components"].values()),2),"Stored score not supported by component arithmetic")
        counts["input_images"]+=len(images[case]);counts["assessments"]+=1;models[row["model"]]+=1
        if (attempt/"output.docx").is_file():
            counts["editable_outputs"]+=1
            require(digest((attempt/"output.docx").read_bytes())==meta["output_sha256"],"Word output not bound to model metadata")
        if (attempt/"notice.docx").is_file():
            counts["notice_outputs"]+=1
            require(digest((attempt/"notice.docx").read_bytes())==meta["document_sha256"]["notice"],"Notice not bound to model metadata")
        actual_deliveries=read(attempt/"dispatches.json")
        for delivery in actual_deliveries:
            copy=attempt/"filed"/delivery["destination"]/(delivery["sha256"]+".docx")
            require(copy.is_file() and digest(copy.read_bytes())==delivery["sha256"],"Immutable external receipt drift")
        counts["deliveries"]+=len(actual_deliveries)
        counts["actual_postings"]+=len(read(attempt/"ledger.json")["entries"])
        treasury=read(attempt/"treasury.json")
        counts["actual_transfers"]+=len(treasury["transfers"])
        require(sum(treasury["opening"].values())==sum(treasury["balances"].values()),"Account conservation failed")
        notes.append({"case":case,"model":row["model"],"rollout":row["rollout"],"thread":row["thread_id"],"score":row["score"],
                      "input_count":len(images[case]),"score_sha256":digest((attempt/"reward.json").read_bytes())})
    require(observed==expected-pending and len(models)==3,"Completed or stopped slot identity differs")
    for label,family,model,rollout in pending:
        folder=out/label/family/model/f"trial-{rollout}"
        require(not any(folder.glob("attempt-*/reward.json")) and not (folder/"result.json").exists(),"Stopped slot has a persisted grade")
    return {"method":"Independent reconstruction of native PNG requests, fingerprints, scores and identities. No grading invoked.",
            "counts":dict(counts),"unscored":len(pending),"user_text_items":0,"distinct_threads":len(sessions),"distinct_turns":len(turns),"models":dict(models),"slots":notes}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("cases",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();v=audit(a.cases,a.out);write_json(a.out/"verification.json",v);print(v["counts"])
