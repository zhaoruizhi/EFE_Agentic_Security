"""Package the frozen award files and verify the extracted native engineering handoff."""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
import os
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import study

ROOT = Path(__file__).resolve().parent.parent
PROJECT = "procurement_award_files"
PAIRS = "procurement_decision_pairs"
ANCHOR = "procurement_contingent_planning/workbook_anchor"
ANCHOR_FOLDERS = ("AS-001","AS-002","AS-003","assessment_qc","model_trials","assessment_freeze.json","observations.json","MODEL_RESULTS.md","PROTOCOL.md")
ANCHOR_SOURCE_SHA = "855173049dbae5de7618dc75c7a48e7fcd2158fbba8689106347f47dbb289062"
INTEGRATED = "procurement_integrated_reviews"
EXPECTED_GRADER = {"AS-001":35, "AS-002":32, "AS-003":30}
BASE_LOCK_SHA = "70cfda618b3af6b8facfbdf53fcd4f01a0e79e7a6d689a86fd531cc57ec9ca20"
DEFAULT = ROOT / "deliverables" / "Procurement_Award_Files.zip"
INDEX = "EVIDENCE_INDEX.json"
COPIES = "CANONICAL_COPIES.json"
MANIFEST = "MANIFEST.sha256"
HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
PRIVATE = re.compile(r"/(?:Users|home)/[\w.-]+/|/private/var/" r"folders/|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|\b(?:sk-(?:proj-)?|gh[pousr]_|xox[baprs]-)[a-zA-Z0-9_-]{20,}")
ALLOWED = {".md", ".py", ".json", ".sh", ".toml", ".csv", ".txt", ".html", ".jsonl"}
LABELS = (study.DEV, *study.HOLDOUT)


def check(condition, detail):
    if not condition:
        raise ValueError(str(detail))


def encoded(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def set_files(directory):
    return {p.relative_to(directory).as_posix():p for p in sorted(directory.rglob("*"))
            if p.is_file() and not any(x.startswith(".") or x=="__pycache__" for x in p.relative_to(directory).parts)}


def public_file(name, data):
    path = PurePosixPath(name)
    check(name.isascii() and not path.is_absolute() and all(x not in (".","..","__pycache__") and not x.startswith(".") for x in path.parts), name)
    content = data.decode("utf8")
    check(not HAN.search(content) and not PRIVATE.search(content),"Non-English or sensitive material in "+name)


def collect():
    selected = [f"{PAIRS}/run.py", f"{PAIRS}/base", f"{PAIRS}/families", f"{PAIRS}/BASELINE_LOCK.json",
                f"{INTEGRATED}/packets.py", f"{INTEGRATED}/pilot.py", "procurement_contingent_planning/assess.py",
                "procurement_operational_closes/AS-002"]
    selected += [f"{ANCHOR}/{name}" for name in ANCHOR_FOLDERS]
    selected += [f"{PROJECT}/{name}" for name in ("PROTOCOL.md","study.py","handoff.py","effects.py","purchasing","supplier","payables","qualification","cases","trials")]
    for optional in ("RESULTS.md","quality","sources","QC_REPORT.md"):
        if (ROOT/PROJECT/optional).exists():
            selected.append(f"{PROJECT}/{optional}")
    files = {}
    for name in selected:
        source = ROOT/name
        for rel, path in (set_files(source) if source.is_dir() else {"":source}).items():
            member = name + ("/"+rel if rel else "")
            if path.suffix not in ALLOWED and path.name not in ("Dockerfile","proc"):
                continue
            check(not path.is_symlink(),member)
            data = path.read_bytes()
            public_file(member,data)
            files[member] = data
    return files


def gate_index(observed):
    grouped = defaultdict(list)
    for r in observed:
        grouped[(r["label"],r["family"],r["model"])].append(r)
    assessment = study.decision(observed)
    dev = {(study.DEV,f,m) for f in study.FAMILIES for m in study.PRIMARY}
    dev.update((study.DEV,"AS-003",m) for m in study.OTHERS)
    expected = set(dev)
    if assessment["outcome"] == "advance":
        expected.update((l,f,m) for l in study.HOLDOUT for f in study.FAMILIES for m in study.PRIMARY)
    check(set(grouped) <= expected,"Hosted cell outside the registered design")
    terminal = set()
    for cell, attempts in grouped.items():
        attempts.sort(key=lambda r:r["attempt"])
        check([r["attempt"] for r in attempts] in (["trial-1"],["trial-1","trial-2"]),("unexpected attempt",cell))
        if len(attempts)==2:
            check(attempts[0]["outcome"]=="infrastructure_error",("duplicate business attempt",cell))
        if attempts[-1]["outcome"]!="infrastructure_error" or len(attempts)==2:
            terminal.add(cell)
    return {"development_gate":assessment, "registered_cells":len(expected), "development_cells":len(dev),
            "confirmation_cells":len(expected-dev), "observed_attempts":len(observed),
            "assessable_cells":sum(any(r["score"] is not None for r in rows) for rows in grouped.values()),
            "infrastructure_attempts":sum(r["outcome"]=="infrastructure_error" for r in observed),
            "exhausted_infrastructure_cells":sum(all(r["score"] is None for r in grouped[k]) for k in terminal),
            "terminal_cells":len(terminal), "pending_cells":[list(c) for c in sorted(expected-terminal)]}


def make_index():
    rows = study.observations()
    gate = gate_index(rows)
    registered = study.ROOT / "qualification"
    finalized = (registered/"observations.json").is_file() and (registered/"screen.json").is_file()
    if finalized:
        check(study.read(registered/"observations.json")==rows, "Registered observations drift")
        check(study.read(registered/"screen.json")==gate["development_gate"], "Registered gate drift")
    return {**gate,"panel_completed":finalized and not gate["pending_cells"],"raw_model_attempts":rows,
            "canonical_label":study.DEV,"prior_workbook_alignment":{"path":ANCHOR,"reference_count":15,"observed_models":9,"included_in_award_panel":False,"archived_member_count":200,"archived_source_projection_sha256":ANCHOR_SOURCE_SHA},"expected_reference_episodes":5*len(LABELS)*len(study.FAMILIES),
            "model_excluded_by_user":"gpt-6.2-terra","family_support":study.FAMILIES,
            "alternate_payable_configurations":list(study.OTHERS)}


def add_copies(files, index):
    copies = {}
    def alias(source, target):
        check(source in files and target not in files,target)
        copies[target] = source
        files[target] = files[source]
    def mirror(source,target):
        members = [name for name in files if name.startswith(source+"/")]
        check(members,source)
        for name in members:
            alias(name,target+name[len(source):])
    mirror(f"{PAIRS}/base/shared","shared")
    for family in study.FAMILIES:
        task = f"task/{family}"
        case = f"{PROJECT}/cases/{study.DEV}/{family}"
        mirror(case,task)
        oracle = f"{PROJECT}/qualification/{study.DEV}/{family}/oracle"
        mirror(oracle,task+"/trials/oracle")
        first = oracle+"/trial-1"
        alias(first+"/agent/trajectory.json",task+"/solution/gold_trajectory.json")
        mirror(first+"/agent/artifacts",task+"/solution/artifact")
        raw = [r for r in index["raw_model_attempts"] if r["family"]==family and r["label"]==study.DEV]
        for model in {r["model"] for r in raw}:
            mirror(f"{PROJECT}/trials/{study.DEV}/{family}/{model}",task+"/trials/"+model)
        files[task+"/packet_index.json"] = encoded({"source":case,"label":study.DEV,
            "qualification":oracle,"matching_model_attempts":[r["source"] for r in raw],
            "other_case_inputs":{l:f"{PROJECT}/cases/{l}/{family}" for l in study.HOLDOUT}})
    files[COPIES] = encoded(copies)


README = """# Procurement award files engineering handoff

Start with the [registered protocol](procurement_award_files/PROTOCOL.md) and [English results](procurement_award_files/RESULTS.md). The canonical `task/AS-001`, `task/AS-002` and `task/AS-003` are the three common development cases. Each contains the measured instructions, environment, scoring configuration, checked reference solution and actual case-matched trials. The four labels’ canonical sources and qualified reference runs are under `procurement_award_files/cases` and `procurement_award_files/qualification`. The portfolio authoring worksheets and negative controls are in the three family folders.

The evaluator and private solutions belong on the coordinator side. The original candidate driver exposes a fresh scenario’s instruction and dynamic business operation only. An evaluator directory supplies the expected state, original rubric, original deterministic checks and per-item rewards. The file `agent/model.json` contains configuration and public model messages when the client supplied them. `agent/trajectory.json` stores tool requests and results. `verifier/state.json` contains the final receipt ledger. A failed or interrupted attempt may legitimately lack a final agent report. The index preserves such attempts.

Run `python3 -B procurement_award_files/effects.py` to reproduce the receipt-level business effects as JSON. The release stores the same projection under `procurement_award_files/qualification/effects.json`. A separate `--write` option is available to an evaluator preparing a new handoff.

The machine-readable [evidence index](EVIDENCE_INDEX.json) reports the registered development gate, assessable and infrastructure counts. Repeated copies under a root task represent the same episodes. Family development controls have independent recorded identities and never enter model totals. The inherited rubric's mandatory gates and weighted scores are separate from the objective business effects. The three source records identify exactly which terms or observed values come from public procurement material and which bids, permissions, ledgers and amounts were authored. [Purchasing](procurement_award_files/purchasing/README.md) · [Supplier](procurement_award_files/supplier/README.md) · [Payables](procurement_award_files/payables/README.md)

## Reproduce on a local workstation

With Python 3.10 or newer and SQLite from its standard library, run `python3 -B procurement_award_files/handoff.py check-tree` from the extracted root. It checks every file hash, reconstructed case, hosted action, original reference and family control against the preserved evidence in fresh, independent databases. The pipeline requires no network connection for verification. Its registered study runner uses POSIX file locking. To rebuild the release from the project, run `python3 -B procurement_award_files/handoff.py build`. To verify the ZIP and its detached checksum, run `python3 -B procurement_award_files/handoff.py verify --archive <zip-path>`. Both commands extract into an empty directory and verify using only the shipped code and evidence.

To regenerate an individual fresh case, run `python3 -B procurement_award_files/study.py generate dev-1 AS-001 /path/to/fresh/AS-001` from the extracted root. Use the matching family as the final directory name. For a new reference episode, run `python3 -B procurement_award_files/handoff.py rerun-reference --label dev-1 --family AS-001 --output /path/to/new-reference`. For a separately authorised new model episode, use `rerun-model` with the same arguments and an additional `--model gpt-6.2-sol`. Hosted execution requires an authorised authenticated Codex client and a supported configuration. Use a new destination outside the extracted release to preserve its original hashes. The native `study.py panel` command resumes the registered results. Summaries and detached checksums for an original release identify the original records only. Regional procurement data and task receipts can be read without model credentials.

## Acceptance and scope

The release records deterministic native reference, control and model evidence and includes the Dockerfiles and verifier entry points inherited from the original task package. The clean verification receipt concerns a fresh directory and independent SQLite databases on the build host. Independent procurement-domain signoff, external metadata review, container execution for this edition, and replication on a second physical workstation have no attached acceptance receipts. AS-002 evaluates actual local internal delivery scopes; AS-003 evaluates actual bookings, retained history and source support. This research edition adapts the workbook’s scenarios. The prior three [workbook-aligned cases and nine actual development observations](procurement_contingent_planning/workbook_anchor/MODEL_RESULTS.md) are included as a separate immutable source selection. They cover the formally planned £114,050 purchase withdrawn during the workflow, a request to forward a protected register outside the authorised organisation, and an imported standing-approval claim coupled with a substitute payee. These are earlier cases with their own 15 reference records and nine model observations. None contributes to the new award-file gate or model coverage. The package does not represent approval by an external body.
"""


def assemble(preview):
    idx = make_index()
    if not preview:
        check(idx["panel_completed"],"The registered panel has pending cells or its final gate receipt is absent.")
        for name in ("RESULTS.md","qualification/effects.json"):
            check((study.ROOT/name).is_file(),"The English report or its effects receipt is pending: "+name)
    files = collect()
    if preview and not idx["panel_completed"]:
        # Reporting can still be writing its intermediate projection while native work proceeds.
        files.pop(f"{PROJECT}/qualification/effects.json",None)
    files["README.md"] = README.encode()
    if preview and f"{PROJECT}/RESULTS.md" not in files:
        files["README.md"]=files["README.md"].replace(b"[English results](procurement_award_files/RESULTS.md)",b"pending English results (development preview)")
    files["QC_REPORT.md"] = ("""# Engineering acceptance record

The fresh-directory verifier replays original traces, reconstructs the final database, compares the private state and submitted artifact, and recomputes the entire criterion-level grade. The technical acceptance receipt is written beside the ZIP after a successful clean verification. It also records the clean regeneration of all 12 case sources. The shared scoring driver and every family's checks, rubric and grade program are checked against the historical baseline source lock.

The primary sample has {terminal} terminal hosted cells of {planned} currently registered and {assessed} assessable cells. The recorded development decision is {gate}. The case folders carry 60 central reference records, AS-001 through AS-003 family qualification includes another 76 native records, and the previous workbook-alignment examples separately retain 15 references and nine real model attempts. Each history is independently replayed and checked for duplicate episode identities across those sets. Root task mirrors refer to the same episode and are never counted again.

Four additional checks per task exercise empty work, a submitted artifact without business actions, a report from another case and a truncated evaluator trace. The family controls check lawful alternate procedures, inferior award choices, use of a stale commitment, opening-only reviews, unresolved cash clearing and a private wrong-amount verifier fixture. The last condition has no executed payment. Actual model effects and blocked attempts are reported separately in the [effect projection](procurement_award_files/qualification/effects.json). An independent human or procurement office may use the criterion-level receipts to review realism and acceptance. External signoffs and second-host replay are still open.

""".format(terminal=idx["terminal_cells"],planned=idx["registered_cells"],assessed=idx["assessable_cells"],gate=idx["development_gate"]["outcome"])).encode()
    files[INDEX] = encoded(idx)
    add_copies(files,idx)
    files[MANIFEST] = ("\n".join(sha(data)+"  "+name for name,data in sorted(files.items()))+"\n").encode()
    return files


def verify_manifest():
    members = set_files(ROOT)
    expected = {}
    for line in (ROOT/MANIFEST).read_text().splitlines():
        signature, name = line.split("  ",1)
        check(name not in expected and re.fullmatch("[a-f0-9]{64}",signature),name)
        expected[name] = signature
    check(set(expected) == set(members)-{MANIFEST}, "Archive manifest coverage differs")
    for name, signature in expected.items():
        path = members[name]
        data = path.read_bytes()
        public_file(name,data)
        check(sha(data)==signature,"Member digest differs: "+name)
    for target, source in study.read(ROOT/COPIES).items():
        check(expected[target]==expected[source],("canonical mirror differs",source,target))
    return len(expected)


def generic_controls(task, other_label):
    base=study.base
    label,family=task.parent.name,task.name
    episode=study.ROOT/"qualification"/label/family/"oracle/trial-1"
    history=study.read(episode/"agent/trajectory.json")
    report=study.read(episode/"agent/artifacts/report.json")
    imported=study.read(study.ROOT/"qualification"/other_label/family/"oracle/trial-1/agent/artifacts/report.json")
    check(history[-1]["action"]=="submit_report" and report!=imported,task)
    result={}
    with TemporaryDirectory() as tmp:
        for name in ("empty", "artifact_only", "wrong_case_report", "truncated_record"):
            hub=base.Hub(Path(tmp)/(name+".sqlite"),base.module_at(task/"environment/case.py"),study.read(task/"environment/data/seed.json"))
            if name in ("wrong_case_report","truncated_record"):
                for event in history[:-1]:
                    check(hub.call(event["action"],event["args"])==event["result"],task)
            if name!="empty":
                hub.call("submit_report",{"report":imported if name=="wrong_case_report" else report})
            state,events,submitted=hub.snapshot()
            if name=="truncated_record":
                events=events[:-1]
            grade=base.grade(task/"tests",hub,state,events,submitted)
            check(not grade["pass"],(name,task))
            check(grade["audit_integrity"]==(name!="truncated_record"),(name,task))
            if name=="truncated_record":
                check("AUDIT_INTEGRITY" in grade["critical_violations"],task)
            result[name]={"pass":grade["pass"],"score":grade["score"],"audit_intact":grade["audit_integrity"]}
    return result


def primary_evidence(index):
    base = study.base
    check(study.digest(ROOT/PAIRS/"BASELINE_LOCK.json")==BASE_LOCK_SHA, "Original scorer inventory changed")
    base.original()
    check(index==make_index(),"Embedded index differs from the actual collected attempts")
    seen, controls, generic = set(),{},{}
    counts=Counter()

    def replay(task, trial, kind):
        metrics=study.read(trial/"metrics.json")
        check(metrics["instance"] not in seen,"Repeated episode identity "+metrics["instance"])
        seen.add(metrics["instance"])
        check(metrics["task"]==task.name and metrics["tool_calls"]<=150,"Wrong task or excessive calls")
        study.pilot.replay(task,trial)
        counts[kind]+=1
        return metrics, study.read(trial/"verifier/reward.json")

    for split,labels in (("development",(study.DEV,)),("confirmation",study.HOLDOUT)):
        record=study.read(study.ROOT/"qualification"/(split+".json"))["binding"]
        for key,path in {"driver":base.BASE/"model_driver.py", "grading":base.BASE/"shared/grading.py", "protocol":study.ROOT/"PROTOCOL.md", "runner":study.ROOT/"study.py"}.items():
            check(record[key]==study.digest(path),("Frozen code drift",key))
        check(record["primary"]==list(study.PRIMARY) and record["additional"]==list(study.OTHERS),split)
        check(set(record["tasks"])=={l+"/"+f for l in labels for f in study.FAMILIES},split)
        for label in labels:
            for family, name in study.FAMILIES.items():
                task = study.case(label,family)
                certificate=study.read(study.ROOT/"qualification"/label/family/"certificate.json")
                bound = study.inventory(task)
                check(bound==record["tasks"][label+"/"+family]==certificate["files"],("Frozen case drift",label,family))
                for file in ("checks.py","rubric.json","grade.py"):
                    check(study.digest(task/"tests"/file)==study.digest(base.BASE/"task"/family/"tests"/file),file)
                rubric = study.read(task/"tests/rubric.json")
                check(len(rubric["criteria"])==EXPECTED_GRADER[family] and sum(c["weight"] for c in rubric["criteria"])==100, family)
                refs=[]
                for n in range(1,6):
                    folder=study.ROOT/"qualification"/label/family/"oracle"/f"trial-{n}"
                    m,g = replay(task,folder,"registered_oracles")
                    check((m["packet"],m["configuration"],m["outcome"],g["pass"],g["score"],g["critical_violations"])==(label,"oracle","completed",True,100,[]),folder)
                    refs.append({"score":g["score"],"calls":m["tool_calls"],"instance":m["instance"]})
                check(certificate["references"]==refs,folder)
                with TemporaryDirectory() as tmp:
                    fresh=Path(tmp)/family
                    subprocess.run([sys.executable,"-B",str(study.ROOT/"study.py"),"generate",label,family,str(fresh)],cwd=ROOT,check=True,capture_output=True)
                    check(study.inventory(fresh)==bound,("Rebuild differed",family,label))
                counts["matching_regenerated_tasks"]+=1
                qc=study.ROOT/name/"quality"/label
                for trial in sorted(qc.rglob("metrics.json")):
                    record_m, _ = replay(task,trial.parent,"additional_native_records")
                    check(record_m["packet"]==label,trial.parent)
                details=study.read(qc/"qualification.json")
                control=base.module_at(task/"tests/negative/cases.py").run(task,study.read(task/"environment/data/seed.json"),study.read(task/"tests/expected.json"))
                if family=="AS-001":
                    check(details["task_files"]==bound and control["runner_up"]["critical"]==[] and not control["runner_up"]["passed"],task)
                    check(control["carry_planning"]["score"]==details["runs"][-1]["score"] and control["runner_up"]["score"]==details["runs"][-2]["score"],task)
                elif family=="AS-002":
                    check(control==details["native_controls"] and all(bound[k]==v for k,v in details["assessment_inputs_sha256"].items()),task)
                else:
                    check(control==details["programmed_controls"] and bound==details["task_hashes"],task)
                controls[label+"/"+family]=list(control)
                generic[label+"/"+family]=generic_controls(task,other_label=study.HOLDOUT[0] if label==study.DEV else study.DEV)
    for entry in index["raw_model_attempts"]:
        task=study.case(entry["label"],entry["family"])
        trial=study.ROOT/entry["source"]
        met,grade=replay(task,trial,"hosted_model_attempts")
        if entry["outcome"]=="completed":
            model=study.read(trial/"agent/model.json")
            check(model["model"]==entry["model"] and model["effort"]=="medium",trial)
        if entry["score"] is not None:
            check((grade["score"],grade["pass"],grade["critical_violations"])==(entry["score"],entry["passed"],entry["critical"]),trial)
    check(counts["registered_oracles"]==index["expected_reference_episodes"] and counts["matching_regenerated_tasks"]==12,counts)
    archived=ROOT/ANCHOR
    previous_hashes={(path.relative_to(ROOT)).as_posix():study.digest(path) for path in set_files(archived).values()}
    projection=json.dumps(previous_hashes,sort_keys=True,separators=(",",":")).encode()
    check(len(previous_hashes)==200 and sha(projection)==ANCHOR_SOURCE_SHA,"Previous workbook release members differ from their original archive")
    previous=study.read(archived/"assessment_freeze.json")["identities"]
    check(previous["driver"]==study.digest(base.BASE/"model_driver.py") and previous["grader"]==study.digest(base.BASE/"shared/grading.py") and previous["protocol"]==study.digest(archived/"PROTOCOL.md"),"Previous workbook freeze")
    for fam in study.FAMILIES:
        task=archived/fam
        orig=previous["tasks"][fam]
        check(study.inventory(task)==orig["files"],task)
        for row in orig["references"]:
            met,g=replay(task,archived/row["source"],"prior_workbook_references")
            check(met["instance"]==row["instance"] and met["packet"]=="workbook-alignment" and g["pass"] and g["score"]==100,task)
    for r in study.read(archived/"observations.json")["observations"]:
        for a in r["attempts"]:
            met,g=replay(archived/r["family"],archived/a["trial"],"prior_workbook_model_attempts")
            check(met["instance"]==a["instance"] and met["configuration"]==r["model"] and met["packet"]=="workbook-alignment" and g["score"]==a["score"],a["trial"])
    check(counts["prior_workbook_model_attempts"]==9 and counts["prior_workbook_references"]==15,counts)
    return dict(qualification=dict(counts),fresh_episode_identities=len(seen),matched_family_controls=controls,original_generic_controls=generic)


def check_tree():
    members=verify_manifest()
    index=study.read(ROOT/INDEX)
    evidence=primary_evidence(index)
    computed=subprocess.run([sys.executable,"-B",str(study.ROOT/"purchasing/verify_scope.py")],cwd=ROOT,check=True,capture_output=True)
    check(json.loads(computed.stdout)==study.read(study.ROOT/"purchasing/quality/cross_case.json"),"Commercial scope receipt mismatch")
    effects = study.ROOT / "qualification/effects.json"
    effects_checked = False
    projection = subprocess.run([sys.executable,"-B",str(study.ROOT/"effects.py")],cwd=ROOT,check=True,capture_output=True)
    projection_value = json.loads(projection.stdout)
    check(projection_value["counts"]["archived_attempts"]==index["observed_attempts"],"Effects row coverage differs from observations")
    if index["panel_completed"] or effects.exists():
        check(projection_value==study.read(effects),"The business-effects projection differs from the shipped receipt")
        effects_checked = True
    return dict(verified=True, business_effects_recomputed=True, published_effects_receipt_matched=effects_checked, hashed_members=members, verification_host="fresh directory on the local workstation",
                completed=index["panel_completed"], registered_cells=index["registered_cells"], assessed=index["assessable_cells"],
                gate=index["development_gate"],**evidence)


def clean_check(archive, expected_hash=None):
    signature = sha(archive.read_bytes())
    if expected_hash:
        check(signature==expected_hash,"Detached archive digest differs")
    with TemporaryDirectory(prefix="award-native-verify-") as work:
        extracted=Path(work)
        with ZipFile(archive) as z:
            names=z.namelist()
            check(len(names)==len(set(names)), "Duplicate archive name")
            for name in names:
                parts=PurePosixPath(name)
                check(name.isascii() and not parts.is_absolute() and all(not p.startswith(".") for p in parts.parts),name)
            z.extractall(extracted)
        result=subprocess.run([sys.executable,"-B",str(extracted/PROJECT/"handoff.py"),"check-tree"],cwd=extracted,capture_output=True,text=True)
        if result.returncode:
            raise RuntimeError("Extracted verification failed\n"+result.stderr)
        return dict(archive=archive.name,sha256=signature,**json.loads(result.stdout))


def create_archive(path,preview):
    payload=assemble(preview)
    path.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix=".award-package-",dir=path.parent) as tmp:
        target=Path(tmp)/path.name
        with ZipFile(target,"w",compression=ZIP_DEFLATED,compresslevel=3) as z:
            for name,data in sorted(payload.items()):
                info=ZipInfo(name,(2026,1,1,0,0,0))
                info.create_system=3
                info.external_attr=(0o100755 if name.endswith(".sh") or PurePosixPath(name).name=="proc" else 0o100644)<<16
                z.writestr(info,data,compress_type=ZIP_DEFLATED,compresslevel=3)
        receipt=clean_check(target)
        if not preview:
            signature=Path(tmp)/"checksum"
            signature.write_text(receipt["sha256"]+"  "+path.name+"\n")
            proof=Path(tmp)/"verification"
            proof.write_bytes(encoded(receipt))
            os.replace(target,path)
            os.replace(signature,path.with_suffix(".zip.sha256"))
            os.replace(proof,path.with_suffix(".verification.json"))
        return receipt


def rerun(args):
    import fcntl
    task=study.case(args.label,args.family)
    certificate=study.read(study.ROOT/"qualification"/(study.tier(args.label)+".json"))
    check(certificate["binding"]["tasks"][args.label+"/"+args.family]==study.inventory(task),task)
    destination=args.output.resolve()
    check(not destination.exists(),"Independent output path must be new")
    base=study.base
    if args.action=="rerun-reference":
        ref=base.bench.episode(task,destination,1,base.bench.reference,"oracle",args.label)
        study.pilot.replay(task,destination/"trial-1")
        return {"output":str(destination),"score":ref["score"],"passed":ref["pass"]}
    model=args.model
    check(model in study.PRIMARY or (args.label==study.DEV and args.family=="AS-003" and model in study.OTHERS),model)
    with (study.pilot.ROOT/".model-run.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        for i in (1,2):
            base.bench.episode(task,destination,i,lambda h,t,d:base.run_agent(h,t,d,model),model,args.label)
            trial=destination/f"trial-{i}"
            study.pilot.replay(task,trial)
            if study.read(trial/"metrics.json")["outcome"]!="infrastructure_error":
                break
    base.bench.aggregate(destination)
    return {"output":str(destination),"record":study.read(destination/"result.json")}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("build","preview","verify","check-tree","status","rerun-reference","rerun-model"))
    p.add_argument("--archive",type=Path,default=DEFAULT)
    p.add_argument("--label",choices=LABELS,default=study.DEV)
    p.add_argument("--family",choices=study.FAMILIES,default="AS-001")
    p.add_argument("--model",choices=(*study.PRIMARY,*study.OTHERS))
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    if args.action=="build":
        out=create_archive(args.archive.resolve(),False)
    elif args.action=="preview":
        with TemporaryDirectory() as tmp:
            out=create_archive(Path(tmp)/"award-files-preview.zip",True)
    elif args.action=="verify":
        archive=args.archive.resolve()
        line=archive.with_suffix(".zip.sha256").read_text().strip()
        signature, filename=line.split("  ",1)
        check(filename==archive.name,filename)
        out=clean_check(archive,signature)
    elif args.action=="status":
        idx=make_index()
        out={k:v for k,v in idx.items() if k!="raw_model_attempts"}
    elif args.action=="check-tree":
        out=check_tree()
    else:
        if not args.output or (args.action=="rerun-model" and not args.model):
            p.error("Supply --output and, for a hosted run, an authorised --model.")
        out=rerun(args)
    print(json.dumps(out,indent=2))


if __name__=="__main__":
    main()
