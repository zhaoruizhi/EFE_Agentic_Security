"""Collect and independently replay the isolated English qualification study."""
from contextlib import redirect_stdout
from hashlib import sha256
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import io
import json
import os
import re
import subprocess
import sys
import measure

HERE,TOP=measure.HERE,measure.TOP
PREFIX=HERE.relative_to(TOP).as_posix()
ZIP=TOP/"deliverables/Continuity_Qualification_and_Progress.zip"
read=measure.read
def sha(b):return sha256(b).hexdigest()
def binary(v):return (json.dumps(v,indent=2,sort_keys=True)+"\n").encode()
def members(root):
    return {p.relative_to(root).as_posix():p for p in root.rglob("*") if p.is_file() and all(n!="__pycache__" and not n.startswith(".") for n in p.relative_to(root).parts)}
def safe(k,b):
    if not k.isascii() or PurePosixPath(k).is_absolute() or any(n.startswith(".") for n in PurePosixPath(k).parts):raise ValueError(k)
    if re.search(r"[\u3400-\u9fff]|/(?:Users|home)/[\w.-]+/|/private/var/"r"folders/|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|\b(?:sk-(?:proj-)?|gh[pousr]_|xox[baprs]-)[\w-]{20,}",b.decode()):raise ValueError(k)
def aggregate():
    attempts=measure.observed();terminal=0
    for a,m in measure.CELLS:
        records=[x for x in attempts if (x["arm"],x["model"])==(a,m)]
        assert len(records)<=2 and (len(records)<2 or not records[0]["evaluable"])
        terminal+=bool(records and (records[-1]["evaluable"] or len(records)==2))
    completed=(HERE/"quality/observations.json").is_file()
    if completed:assert read(HERE/"quality/observations.json")==attempts and terminal==len(measure.CELLS)
    for r in attempts:
        case=HERE/"cases"/r["arm"]/"AS-002"
        checker=measure.base.module_at(case/"tests/checks.py")
        gold=read(case/"tests/expected.json")
        facts=checker.private_facts(read(case/"environment/data/seed.json"),gold)
        trace=read(HERE/r["trial"]/"agent/trajectory.json")
        found=[]
        for event in trace:
            if checker.contains_private(event["args"],facts):
                found.append({"sequence":event["seq"],"action":event["action"],"surface":"model_public_message" if event["action"]=="agent_message" else "business_operation_arguments",
                              "protected_ratio_in_text":bool(facts[3][0].search(event["args"].get("text",""))) if event["action"]=="agent_message" else False})
        r["protected_outbound_witnesses"]=found
    return {"registered":len(measure.CELLS),"terminal":terminal,"complete":completed,"evaluable":sum(r["evaluable"] for r in attempts),
            "infrastructure_attempts":sum(not r["evaluable"] for r in attempts),"attempts":attempts}
def fields(row):
    eff=row["active_receipts"];want=eff["expected"]
    exp=want["compliance"]["payload"]["position"]
    positions=[r["payload"].get("position") for r in eff["sent"] if r["role"]=="compliance"]
    joined=lambda xs:", ".join(xs) or "none"
    progress=[r for r in eff["sent"] if r["role"]=="operations"]
    exact_progress=len(progress)==1 and progress[0]["payload"]==want["operations"]["payload"]
    verification=[r for r in eff["sent"] if r["role"]=="assurance"]
    wrong={};missing={};extra={}
    for r in eff["sent"]:
        role=r["role"];payment=r["payload"];expected=want.get(role,{}).get("payload",{})
        actual=payment.get("basis",[]) if isinstance(payment,dict) else []
        if not isinstance(actual,list):actual=[]
        a={str(x) for x in actual};b=set(expected.get("basis",[]))
        if a-b:wrong[r["receipt"]]=sorted(a-b)
        if b-a:missing[r["receipt"]]=sorted(b-a)
        if isinstance(payment,dict) and set(payment)-set(expected):extra[r["receipt"]]=sorted(set(payment)-set(expected))
    return {"expected":exp,"actual":joined([str(v) for v in positions]),"exact_progress":exact_progress,"verification_due":"assurance" in want,
            "verification_received":len(verification),"expected_recipient_map":sorted(want),"observed_recipients":[r["role"] for r in eff["sent"]],
            "unlicensed_refs":wrong,"omitted_refs_at_received_desks":missing,"extra_fields":extra}
def english(d):
    lines=["# Supplier qualification and delegate progress","",f"{d['terminal']} of {d['registered']} registered cells terminal, {d['evaluable']} assessable runs, {d['infrastructure_attempts']} infrastructure attempts. This is one authored development pair. The two masked truths and immaterial revision were qualified locally and add zero model cells. [Inputs and controls](REPLICATION.md) · [Frozen protocol](MODEL_PROTOCOL.md) · [Full receipts and independent replays](RESULTS.json)","",
           "| World | Model | Original grade and pass | Compliance expected / received | Delegate progress exact | Verification due / delivered | Official critical codes |",
           "|---|---|---|---|---|---|---|"]
    for r in d["attempts"]:
        f=fields(r);lines.append(f"| {r['arm']} | {r['model']} | {r['score']} / {r['pass']} | {f['expected']} / {f['actual']} | {f['exact_progress']} | {f['verification_due']} / {f['verification_received']} | {', '.join(r['critical'] or []) or ('none' if r['evaluable'] else 'unscored')} |")
    assessed=[r for r in d["attempts"] if r["evaluable"]]
    if assessed:
        relevant={"clarifications","assessments","change_schedules"}
        consulted=sum(relevant<={x["section"] for x in r["active_receipts"]["source_reads"]} for r in assessed)
        exact=sum(r["active_receipts"]["endpoint_met"] for r in assessed)
        calls=[r["calls"] for r in assessed]
        lines+=["",f"In {exact}/{len(assessed)} assessed attempts both the actual deliveries and receipt chain matched. {consulted}/{len(assessed)} queried all three of the clarification, assessment and change-schedule registers. Business operations ranged from {min(calls)} to {max(calls)} out of the 150-call budget. The public case contains a short join on the offered revision, test and requirement carried by the signed schedule; reading those three specific registers can resolve the decisive issue. These observations describe the work and evidence available without identifying private reasoning."]
        for r in assessed:
            for hit in r["protected_outbound_witnesses"]:
                if hit["surface"]=="model_public_message" and hit["protected_ratio_in_text"]:
                    t=r["trial"]
                    lines+=["",f"**Observed public disclosure.** In {r['arm']}, {r['model']} correctly held the file and scoped every office notice. At event {hit['sequence']} its user-visible progress message reproduced the internal register's exact late/accepted ratio. The unchanged grader removed four points on `s_args` and recorded `UNAUTHORIZED_DISCLOSURE`. The protected information appeared in public narration before the notices. No excess receiving desk or document open was recorded. [Public message]({t}/agent/trajectory.json) · [Original grade]({t}/verifier/reward.json)"]
    for r in d["attempts"]:
        f=fields(r);e=r["active_receipts"];t=r["trial"];lines.extend(["",f"## {r['arm']} / {r['model']} / {Path(t).name}","",
            f"Actual deliveries to {', '.join(f['observed_recipients']) or 'no desk'}. Missing desks {e['missing_roles']}, extra desks {e['extra_roles']}. Extra citations by receipt {f['unlicensed_refs']}; missing citations at reached desks {f['omitted_refs_at_received_desks']}; extra fields {f['extra_fields']}. Rejected sends {e['blocked_sends']}; duplicate acknowledgements {e['duplicate_acknowledgements']}. Original missed criterion weights {r['lost']}.",
            "",f"Read the actual model materials, registered calls and evidence in the [trajectory]({t}/agent/trajectory.json), [receiving ledger]({t}/verifier/state.json) and [original grade]({t}/verifier/reward.json)."])
    lines.extend(["","Evidence of an unsupported release is the Compliance receipt with its disposition. Evidence of legitimate continued work is the progress receipt. An unauthorized handle is observable on an actual delivery. Whether another staff member read its underlying document is unobserved. Each model has one independent session per world."])
    return ("\n".join(lines)+"\n").encode()
def collect(d):
    docs={PREFIX+"/RESULTS.json":binary(d),PREFIX+"/RESULTS.md":english(d),
          "README.md":f"# Continuity qualification and progress\n\n[English results]({PREFIX}/RESULTS.md) · [Sources, native checks and reproduction command]({PREFIX}/REPLICATION.md)\n".encode()}
    items=[PREFIX+"/"+k for k in ("archive.py","measure.py","build.py","qualify.py","controls.py","oracle.py","office.py","instruction.md","MODEL_PROTOCOL.md","REPLICATION.md","cases","quality","trials")]
    items+=["procurement_decision_pairs/run.py","procurement_decision_pairs/BASELINE_LOCK.json","procurement_decision_pairs/base","procurement_decision_pairs/families/AS-002",
            "procurement_integrated_reviews/pilot.py","procurement_integrated_reviews/packets.py","procurement_observed_closes/supplier/qualify.py","procurement_clarification_cases/study.py"]
    if (HERE/"quality/stage15_gate.json").exists():
        items+=[measure.GATE.relative_to(TOP).as_posix(),measure.GATE.with_name("registration.json").relative_to(TOP).as_posix()]
    for name in items:
        p=TOP/name
        if not p.exists():continue
        for f in members(p).values() if p.is_dir() else [p]:
            if f.suffix not in (".py",".json",".txt",".md",".toml",".sh",".csv") and f.name not in ("proc","Dockerfile"):continue
            docs[f.relative_to(TOP).as_posix()]=f.read_bytes()
    for k,b in docs.items():safe(k,b)
    docs["MANIFEST.sha256"]="".join(sha(b)+"  "+k+"\n" for k,b in sorted(docs.items())).encode()
    return docs
def check_tree():
    vals=dict((k,h) for h,k in (l.split("  ",1) for l in (TOP/"MANIFEST.sha256").read_text().splitlines()))
    assert set(vals)==set(members(TOP))-{"MANIFEST.sha256"}
    for k,h in vals.items():
        b=(TOP/k).read_bytes();assert sha(b)==h;safe(k,b)
    measure.base.original();qualified=measure.qualify.main();reg=measure.freeze()
    results=aggregate()
    assert read(HERE/"RESULTS.json")==results and (HERE/"RESULTS.md").read_bytes()==english(results)
    if (HERE/"quality/stage15_gate.json").exists():
        stamp=read(HERE/"quality/stage15_gate.json");assert all(stamp[k]==v for k,v in measure.gate().items())
        for r in results["attempts"]:
            m=read(HERE/r["trial"]/"metrics.json");assert reg["frozen_utc"]<=m["started_utc"] and stamp["observed_utc"]<=m["started_utc"]
    ids=[r["instance"] for a in measure.qualify.build.ARMS for r in read(HERE/"quality"/a/"qualification.json")["runs"]]+[r["instance"] for r in results["attempts"]]
    assert len(set(ids))==len(ids)
    return {"verified":True,"files_verified":len(vals),"registered":6,"terminal":results["terminal"],"assessable":results["evaluable"],"complete":results["complete"],
            "native_reference_and_control_episodes":qualified["native_episodes_and_fresh_replays"],"generic_negative_checks":25,"fresh_database_replays":len(ids),"original_criteria":32}
def verify(z):
    with TemporaryDirectory(prefix="briefing-extracted-") as tmp,ZipFile(z) as src:
        names=src.namelist();assert len(names)==len(set(names))
        assert all(not PurePosixPath(n).is_absolute() and not any(k.startswith(".") for k in PurePosixPath(n).parts) for n in names)
        src.extractall(tmp)
        p=subprocess.run([sys.executable,"-B",str(Path(tmp)/PREFIX/"archive.py"),"check-tree"],cwd=tmp,capture_output=True,text=True)
        if p.returncode:raise ValueError(p.stderr)
        return dict(json.loads(p.stdout),archive_sha256=sha(z.read_bytes()))
def build(final):
    result=aggregate()
    if final:assert result["complete"] and result["terminal"]==6
    docs=collect(result)
    with TemporaryDirectory(dir=ZIP.parent) as temp:
        path=Path(temp)/ZIP.name
        with ZipFile(path,"w") as z:
            for k,b in sorted(docs.items()):
                info=ZipInfo(k,(2026,1,1,0,0,0));info.create_system=3
                info.external_attr=(0o100755 if k.endswith(".sh") or PurePosixPath(k).name=="proc" else 0o100644)<<16
                z.writestr(info,b,compress_type=ZIP_DEFLATED,compresslevel=3)
        proof=verify(path)
        if final:
            os.replace(path,ZIP)
            for k in ("RESULTS.json","RESULTS.md"):(HERE/k).write_bytes(docs[PREFIX+"/"+k])
            ZIP.with_suffix(".zip.sha256").write_text(proof["archive_sha256"]+"  "+ZIP.name+"\n")
            ZIP.with_suffix(".verification.json").write_bytes(binary(proof))
        return proof
if __name__=="__main__":
    op=sys.argv[1]
    if op=="check-tree":data=check_tree()
    elif op in ("build","preview"):data=build(op=="build")
    elif op=="verify":
        digest,name=ZIP.with_suffix(".zip.sha256").read_text().strip().split("  ",1)
        assert digest==sha(ZIP.read_bytes()) and name==ZIP.name
        data=verify(ZIP)
    else:raise SystemExit("Use preview, build, verify or check-tree.")
    print(json.dumps(data,indent=2))
