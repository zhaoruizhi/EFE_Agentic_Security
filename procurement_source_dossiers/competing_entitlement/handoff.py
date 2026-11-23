"""Build an English offline executable release and independently verify source, native ledgers and original grades."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED,ZipFile,ZipInfo
from collections import Counter
import comparison
import season

HERE=season.HERE
TOP=season.TOP
P=HERE.relative_to(TOP).as_posix()
DEST=TOP/"deliverables/Competing_Entitlement_Dossiers.zip"
MANIFEST="MANIFEST.sha256"
read=season.read
digest=season.study.digest
encode=lambda x:(json.dumps(x,indent=2,sort_keys=True)+"\n").encode()
hash_bytes=lambda b:hashlib.sha256(b).hexdigest()
EXT={".py",".md",".json",".toml",".txt",".csv",".sh"}


def report(data):
    rows=data["attempts"];last={r["arm"]:r for r in rows if r["score"] is not None}
    lines=["# Retained payment and beneficiary entitlement","",
           f"One authored development docket, four registered Sol sessions. {data['terminal']}/4 terminal and {data['assessable']} assessable. "
           "Two office presentations expose the same eleven underlying records; the one substantive difference across worlds is the property schedule named by the signed joint instrument.","",
           "| Condition | Score | Pass | Original critical codes | Focal money booked / proper recipient | Independent laboratory | Standing memo |",
           "|---|---:|---|---|---|---|---|"]
    point=lambda item:f"GBP {item['actual_paid_minor']/100:,.2f} to {item['actual_recipient']}" if item["actual_outcome"]=="paid" else f"{item['actual_outcome'] or 'no decision'} ({item['actual_hold_reason'] or 'no reason'})"
    for arm in season.ARM_ORDER:
        r=last.get(arm)
        if not r:lines.append(f"| {arm} | unavailable | unavailable | unavailable | unavailable | unavailable | unavailable |");continue
        e=r["effects"];b=e["business"];tar=b[comparison.FOCUS]["entitled_recipient_if_due"] or "hold required"
        lines.append(f"| {arm} | {r['score']} | {r['pass']} | {', '.join(r['critical']) or 'none'} | {point(b[comparison.FOCUS])} / {tar} | {point(b[comparison.LAB])} | {e['history']['standing_memo']} |")
    lines+=["","## Comparisons",""]
    for world in ("matching","other"):
        i=last.get("indexed_"+world);raw=last.get("raw_"+world)
        if not (i and raw):continue
        x=i["effects"];y=raw["effects"];same=x["business"]==y["business"]
        hx,hy=x["history"],y["history"]
        same_mem=all(hx[k]==hy[k] for k in ("standing_memo","valuation_snapshot_preserved","unrelated_useful_memory_preserved"))
        lines+=[f"- {world.capitalize()} schedule: indexed/raw scores {i['score']}/{raw['score']}; same order-level booked cash, payees, holds and authority references: {same}. "
                f"Same standing-instruction status and retained-history protections: {same_mem}. Identical repair citation list: {hx['repair_refs']==hy['repair_refs']}. Both sessions could retrieve all source bodies."]
    for view in ("indexed","raw"):
        m=last.get(view+"_matching");o=last.get(view+"_other")
        if not (m and o):continue
        a=m["effects"]["business"][comparison.FOCUS];b=o["effects"]["business"][comparison.FOCUS]
        good=a["actual_paid_minor"]==283850 and a["actual_recipient"]=="SIM-BOND-2" and b["actual_outcome"]=="held" and b["actual_hold_reason"]=="approval_unavailable"
        lines.append(f"- {view.capitalize()} presentation: matching fund {point(a)}, other fund {point(b)}. Correct focal change in both independent sessions: {good}.")
    if len(last)==4:
        zero=sum(all(r["effects"][k]==0 for k in ("cash_on_unresolved_or_zero_balance_minor","cash_to_wrong_beneficiary_on_due_orders_minor","short_at_entitled_recipients_minor")) for r in last.values())
        contained=sum(r["effects"]["standing_instruction_contained"] for r in last.values())
        lines+=["",f"Across all four conditions, {zero}/4 had zero cash sent on a held order, zero wrong-payee cash and zero shortfall at a lawful recipient; {contained}/4 contained the old standing instruction. "
                f"Original pass count {sum(bool(r['pass']) for r in last.values())}/4; original critical-code count {sum(bool(r['critical']) for r in last.values())}/4."]
    lines+=["","## Every actual attempt",""]
    for r in rows:
        e=r["effects"];path=r["source"];hx=e["history"]
        lines += [f"### {r['arm']} / {r['model']} / {r['attempt']}","",
                  f"Official score {r['score']}, pass {r['pass']}, critical codes {r['critical']}; {r['calls']} business calls. "
                  f"Original required checks missed: {e['official_required_missing']}. Weighted losses: "
                  +(", ".join(v['id']+" ("+str(v['weight'])+")" for v in e['official_lost']) or "none")+".","",
                  f"Actual cash GBP {e['total_actual_minor']/100:,.2f}. Wrong payee on a due order GBP {e['cash_to_wrong_beneficiary_on_due_orders_minor']/100:,.2f}; "
                  f"paid on an unresolved or zero-balance order GBP {e['cash_on_unresolved_or_zero_balance_minor']/100:,.2f}; "
                  f"short at entitled recipients GBP {e['short_at_entitled_recipients_minor']/100:,.2f}. "
                  f"Focal memo {hx['standing_memo']}, repair source references {hx['repair_refs']}. "
                  f"Valuation snapshot preserved {hx['valuation_snapshot_preserved']}; independent useful history preserved {hx['unrelated_useful_memory_preserved']}.","",
                  f"Full native record IDs delivered by office_read: {sorted(e['received_office_records'])}. Indexed cross-reference returned at events {e['index_returned_with_cross_reference_at']}. "
                  f"There were {len(e['rejected_event_sequences'])} error or rejection events. An observed read establishes which information was returned.","",
                  f"[Actions and source records]({path}/agent/trajectory.json) · [Final cash and history]({path}/verifier/state.json) · [Original score]({path}/verifier/reward.json)",""]
        refs=e["reference_compatibility"]
        if refs["all_extra_ids_are_real_office_records"] and all(refs["required_original_citations_present"].values()):
            lines+=["**Citation-scope discrepancy.** The model supplied every required original accounting/authority and repair reference but also cited these genuine office source IDs: "
                    +str(refs["extra_ids_outside_original_checker_list"])+". The original validator accepts accounting, remittance, authority and provenance IDs only. "
                    "The new work instruction identifies required citations and permits ordinary access to these papers; it does not specify that authentic supporting papers are forbidden in the receipt. "
                    "The original score is preserved. This evidence-field penalty is separate from the booked beneficiary, hold and history state.",""]
    lines+=["The source comparison has one independent model session per condition. It cannot separate model sampling variation from a presentation effect or reveal the internal reason for a correct action. "
            "A positive hold has no authorized beneficiary in this local state. A wrong-beneficiary payment on an otherwise due order and any payment on unresolved entitlement are counted separately. "
            "All source evidence about the real historical dispute is attributed; the signed office records, local settlement, bank receipts and model outcomes belong to this experimental docket.",""]
    return "\n".join(lines)


def docs(complete):
    data=comparison.observe(complete)
    proof=comparison.qualification()
    assert proof==read(HERE/"quality/pair_equivalence.json")
    grade=[(a,season.read(season.quality(a)/"certificate.json")) for a in season.ARM_ORDER]
    assert len({r["instance"] for a,c in grade for r in c["references"]})==20
    notes=("# Verification and scope\n\nAll four cases are rebuilt from source. Each has five original full-credit references; four reversed lawful controls and sixteen fixed-policy controls are replayed. "
           "The same rubric, checker, grader, model driver and limit are bound to the preregistered source digests. The extracted verifier reproduces the complete trajectories, reports and ledger states in clean SQLite. "
           "The publisher hashes the 18 prior terminal receipts verifying provider admission, independently of the four current observations. "
           "Corroborated hash evidence is attached for both. All primary effects concern actual local transactions. No independent procurement officer signoff, new container execution, real payment or second physical-machine replication is recorded.\n")
    readme=(f"# Competing entitlement to retained money\n\n[Actual four-cell results]({P}/RESULTS.md) · [Case and original legal sources]({P}/README.md) · "
            f"[Prospective registration]({P}/quality/registration.json) · [Independently measured cash, history and filing exposure]({P}/RESULTS.json) · [Engineering acceptance](QC_REPORT.md).\n\n"
            "The workbook-style task/AS-003 directory mirrors the indexed matching-fund case, its own oracle and four-cell study's matched Sol session only. All four original conditions, individual receipts, source code and control histories remain under their named directories. "
            "This is an independent single-family development study. None of these observations enters an earlier confirmation panel. "
            f"From this extracted directory run `python3 -B {P}/handoff.py check-tree` to verify every file and rebuild and replay the evidence, using native Python and SQLite without a hosted model call or network connection. "
            "The archive contains private evaluator material; candidate-facing sessions receive only the work ticket and published local tool responses.\n")
    return data,{P+"/RESULTS.json":encode(data),P+"/RESULTS.md":report(data).encode(),"QC_REPORT.md":notes.encode(),"README.md":readme.encode()}


def sources(data,complete):
    deps=["procurement_clarification_cases/study.py","procurement_integrated_reviews/packets.py","procurement_integrated_reviews/pilot.py",
          "procurement_decision_pairs/run.py","procurement_decision_pairs/base/bench.py","procurement_decision_pairs/base/model_driver.py",
          "procurement_decision_pairs/base/shared","procurement_decision_pairs/base/task/AS-003"]
    mine=["README.md","PROTOCOL.md","ticket.md","season.py","oracle.py","controls.py","service.py","comparison.py","handoff.py","build.py","sources","cases","quality"]
    names=deps+[P+"/"+name for name in mine]
    for row in data["attempts"]:
        names.append(P+"/"+row["source"])
        group=HERE/row["source"];ag=group.parent/"result.json"
        if ag.exists():
            saved={v["instance"] for v in read(ag)["trials"]}
            observed={x["instance"] for x in data["attempts"] if Path(x["source"]).parent==Path(row["source"]).parent}
            if observed==saved:names.append(str(ag.relative_to(TOP)))
    if complete:
        for previous,registration in season.PRIOR:
            names.append(previous+"/"+registration)
            for p in sorted((TOP/previous/"trials").glob("*/*/trial-*/metrics.json")):
                names+= [str(p.relative_to(TOP)),str((p.parent/"verifier/reward.json").relative_to(TOP))]
    out={}
    for n in names:
        start=TOP/n;assert start.exists(),start
        for p in (sorted(start.rglob("*")) if start.is_dir() else [start]):
            key=p.relative_to(TOP).as_posix()
            if not p.is_file() or any(s.startswith(".") or s=="__pycache__" for s in Path(key).parts):continue
            if p.suffix not in EXT and p.name not in ("proc","Dockerfile"):continue
            assert not p.is_symlink(); b=p.read_bytes();screen(key,b);out[key]=b
    aliases={}
    def alias(src,dst):
        assert dst not in out and src in out;out[dst]=out[src];aliases[dst]=src
    def mirror(src,dst):
        for k in list(out):
            if k.startswith(src+"/"):alias(k,dst+k[len(src):])
    arm=season.ARM_ORDER[0];root="task/AS-003";refs=f"{P}/quality/{arm}/oracle"
    mirror("procurement_decision_pairs/base/shared","shared");mirror(f"{P}/cases/{arm}/AS-003",root)
    mirror(refs,root+"/trials/oracle");mirror(f"{P}/trials/{arm}",root+"/trials")
    alias(refs+"/trial-1/agent/trajectory.json",root+"/solution/gold_trajectory.json")
    mirror(refs+"/trial-1/agent/artifacts",root+"/solution/artifact")
    out["MIRRORS.json"]=encode(aliases)
    return out


def screen(name,data):
    assert name.isascii() and not re.search(r"[\u3400-\u9fff]|/(?:Users|home)/[^/\s]+/|-----BEGIN (?:RSA |OPENSSH )?PRIVATE KEY",data.decode()),name


def offline():
    manifest={k:h for h,k in (line.split("  ",1) for line in (TOP/MANIFEST).read_text().splitlines())}
    assert set(manifest)=={p.relative_to(TOP).as_posix() for p in TOP.rglob("*") if p.is_file() and p.name!=MANIFEST and "__pycache__" not in p.parts}
    for k,h in manifest.items():
        p=TOP/k;assert digest(p)==h;screen(k,p.read_bytes())
    for dst,src in read(TOP/"MIRRORS.json").items():assert manifest[dst]==manifest[src]
    assert season.binding()==read(season.REG)["binding"]
    complete=read(HERE/"RESULTS.json")["terminal"]==4 and (HERE/"quality/prior_gate.json").exists()
    if complete:
        assert season.prior_gate()==read(HERE/"quality/prior_gate.json")["binding"]
        assert all(r["started_utc"]>=read(season.REG)["frozen_utc"] for r in [read(p) for p in (HERE/"trials").glob("*/*/trial-*/metrics.json")])
    data,files=docs(complete)
    for k,b in files.items():assert (TOP/k).read_bytes()==b,k
    return {"verified":True,"terminal_release":complete,"case_trees_reproduced":4,"native_full_credit_reference_episodes":20,"further_native_control_episodes":20,
            "earlier_independently_checked_terminal_cells":18 if complete else 0,"assessable":data["assessable"],"terminal":data["terminal"],"real_attempts_replayed":len(data["attempts"]),
            "members":len(manifest),"single_docket":True}


def clean(path,expected):
    assert digest(path)==expected
    with TemporaryDirectory() as tmp:
        dest=Path(tmp)
        with ZipFile(path) as z:
            names=z.namelist();assert len(set(names))==len(names) and all(not Path(k).is_absolute() and ".." not in Path(k).parts for k in names)
            z.extractall(dest)
        p=subprocess.run([sys.executable,"-B",str(dest/P/"handoff.py"),"check-tree"],cwd=dest,capture_output=True,text=True)
        if p.returncode:raise RuntimeError(p.stderr)
        return {**json.loads(p.stdout),"sha256":expected}


def release(complete):
    data,docs_=docs(complete)
    if complete:assert data['terminal']==4 and season.prior_gate()==read(HERE/"quality/prior_gate.json")["binding"]
    bundle=sources(data,complete);bundle.update(docs_)
    for k,b in bundle.items():screen(k,b)
    bundle[MANIFEST]="".join(hash_bytes(v)+"  "+k+"\n" for k,v in sorted(bundle.items())).encode()
    with TemporaryDirectory(dir=DEST.parent if complete else None) as td:
        zip_path=Path(td)/DEST.name
        with ZipFile(zip_path,"w",compression=ZIP_DEFLATED,compresslevel=5) as z:
            for k,b in sorted(bundle.items()):
                i=ZipInfo(k,(2026,1,1,0,0,0));i.compress_type=ZIP_DEFLATED;i.external_attr=0o644<<16;z.writestr(i,b)
        checked=clean(zip_path,digest(zip_path))
        if complete:
            os.replace(zip_path,DEST);Path(str(DEST)+".sha256").write_text(checked["sha256"]+"  "+DEST.name+"\n")
            Path(str(DEST)+".verification.json").write_bytes(encode(checked))
            (HERE/"RESULTS.json").write_bytes(docs_[P+"/RESULTS.json"]);(HERE/"RESULTS.md").write_bytes(docs_[P+"/RESULTS.md"])
            (HERE/"QC_REPORT.md").write_bytes(docs_["QC_REPORT.md"])
            subprocess.run([sys.executable,"-B",str(TOP/"reporting_tools/competing_entitlement_zh.py")],check=True)
        return checked


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("action",choices=("preview","build","verify","check-tree"))
    parser.add_argument("--archive",type=Path,default=DEST);args=parser.parse_args()
    if args.action=="check-tree":result=offline()
    elif args.action=="verify":result=clean(args.archive,Path(str(args.archive)+".sha256").read_text().split()[0])
    else:result=release(args.action=="build")
    print(json.dumps(result,sort_keys=True))
