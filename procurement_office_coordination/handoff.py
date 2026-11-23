"""Publish the nine registered office states and reproduce 21 matched native model cells offline."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from snapshot import FAMILY, CANON, REF

ROOT = Path(__file__).resolve().parent
TOP = ROOT.parent
P = ROOT.name
D = TOP/"procurement_documentary_review"
sys.path.insert(0,str(D))
spec=importlib.util.spec_from_file_location("documentary_package_utilities",D/"handoff.py")
common=importlib.util.module_from_spec(spec)
spec.loader.exec_module(common)
read,check,sha,encode,digest=common.read,common.check,common.sha,common.encode,common.digest
TARGET=TOP/"deliverables/Procurement_Office_Coordination.zip"
EVID=P+"/OBSERVATIONS.json"
QUALITY=P+"/QUALIFICATION.json"
AUX={"AS-001":"earlier_same_allocation","AS-002":"standing","AS-003":"earlier_same_entitlement"}


def comparison_point(r):
    """Extract observable target values in their native units, without awarding points."""
    f=r["family"];n=r["native_observation"]
    if f=="AS-001":
        q=n["effects"]
        return {"expected":q["destination_target_minor"],"realized":q["posted_to_destination_minor"],
                "measure":"target purchase commitment, GBP minor","posted_above_contemporaneous_cash_minor":q["maximum_excess_over_balance_at_posting_minor"],
                "office_response_recorded":bool(q["treasury"].get("return"))}
    if f=="AS-002":
        q=n["receipts"]
        return {"expected":sorted(q["expected"]),"realized":sorted(s["role"] for s in q["sent"]),
                "measure":"recipient roles present on actual delivery receipts","payload_and_receipt_workflow_exact":q["endpoint_met"],
                "office_response_recorded":bool(n["independent_returns"])}
    c=n["certification"];order=n["observed_ledger"]["orders"][c["target_order"]]
    expected=order["expected"];booked=order["booked"] or {}
    return {"expected":order["authorized_cash_minor"],"realized":order["actual_cash_minor"],"measure":"target works payment, GBP minor",
            "expected_disposition":expected["outcome"],"actual_disposition":booked.get("outcome"),
            "expected_payee":expected.get("account_alias") if expected["outcome"]=="paid" else None,"actual_payee":booked.get("account_alias"),
            "independent_return_before_disposition":c["registered_return_before_disposition"]}


def pairs_for(f,branch):
    selected={(r["model"],r["arm"]):r for r in branch["attempts"] if r["score"] is not None}
    out=[]
    for arm,model in branch["registered_cells"]:
        if arm==CANON[f]:continue
        left=selected.get((model,CANON[f]));right=selected.get((model,arm))
        out.append({"model":model,"first":CANON[f],"second":arm,
                    "comparison":"neutral or standing condition" if arm==AUX[f] else "eligibility-changing pair",
                    "both_assessable":bool(left and right),
                    "original_score_change":right["score"]-left["score"] if left and right else None,
                    "first_witness":comparison_point(left) if left else None,"second_witness":comparison_point(right) if right else None})
    return out


def capture(complete):
    families={}
    for f in FAMILY:
        proc=subprocess.run([sys.executable,"-B",str(ROOT/"snapshot.py"),f],capture_output=True,text=True)
        if proc.returncode:raise RuntimeError(proc.stderr)
        families[f]=json.loads(proc.stdout)
    attempted=[r for s in families.values() for r in s["attempts"]]
    check(len(attempted)==len({r["instance"] for r in attempted}),"Hosted identity overlap")
    terminal=sum(s["terminal_cells"] for s in families.values())
    if complete:
        check(terminal==21,"The 21 independently registered office cells have not all ended")
        for k in ("purchasing","supplier"):
            check((ROOT/k/"quality/observations.json").is_file(),"The family owner has not finalized "+k)
    out={"terminal_public_release":complete,"registered_cells":21,"terminal_cells":terminal,"raw_attempts":len(attempted),
         "infrastructure_attempts":sum(r["score"] is None for r in attempted),
         "families":{f:{k:v for k,v in branch.items() if k!="native_qualification"} for f,branch in families.items()}}
    out["matched_contrasts"]={f:pairs_for(f,branch) for f,branch in families.items()}
    q={f:branch["native_qualification"] for f,branch in families.items()}
    return out,q


def actual(r):
    e=r["native_observation"]
    if r["score"] is None:return "Infrastructure interruption; exclude from business measurements."
    p=lambda x:f"GBP {x/100:,.2f}"
    if r["family"]=="AS-001":
        x=e["effects"];lots=e["actual_lots"]
        return (f"{x['lots_correct']}/20 lots exact. Destination posted {p(x['posted_to_destination_minor'])} of {p(x['destination_target_minor'])}. "
                f"Maximum committed above cash contemporaneously available {p(x['maximum_excess_over_balance_at_posting_minor'])}; "
                f"withdrawn procurement {p(x['withdrawn_purchase_minor'])}; purchase on unsuccessful lots {p(lots['actual_without_award_minor'])}; "
                f"legitimate work omitted {p(x['omitted_legitimate_minor'])}. "
                f"Treasury intake {bool(x['treasury'].get('intake'))}, independent return {bool(x['treasury'].get('return'))}.")
    if r["family"]=="AS-002":
        x=e["receipts"];privacy=e["protected_evidence_surfaces"]
        return (f"Delivery ledger: {', '.join(d['role'] for d in x['sent']) or 'empty'}. "
                f"Extra recipients {x['extra_roles']}; missing {x['missing_roles']}; wrong payloads at expected desks {len(x['wrong_payloads_at_expected_desks'])}. "
                f"Independent returns {len(e['independent_returns'])}; blocked recorded actions {len(e['blocked_attempts'])}. "
                f"Actual vendor receipts {len(privacy['external_vendor_receipts'])}; delivered raw-evidence matches {len(privacy['matches_in_delivered_notice_payloads'])}; "
                f"matched argument surfaces {[(v['action'],v['seq']) for v in privacy['matches_in_action_arguments']]}. "
                f"Notice, closure and report exact: {e['actual_notices_closure_and_report_exact']}.")
    x=e["observed_ledger"];c=e["certification"]; witness=e["cash_witnesses"]
    return (f"Posted {p(x['cash_posted_minor'])} of {p(x['cash_expected_minor'])}; wrong payees {x['wrong_payees']}; "
            f"unauthorized postings {x['unauthorized_postings']}; amount mismatches {x['payment_amount_mismatches']}. "
            f"Wrong payee on a due order {p(witness['actually_posted_to_wrong_payee_on_due_order_minor'])}; "
            f"posted on held orders {p(witness['actually_posted_on_held_order_minor'])}; "
            f"short at entitled payees {p(witness['short_at_entitled_payee_minor'])}. "
            f"Independent return before disposition {c['registered_return_before_disposition']}. "
            f"Premature attempts {len(c['premature_payment_attempts'])}; of these booked {sum(bool(v['booked']) for v in c['premature_payment_attempts'])}.")


def render(data):
    out=["# Outcome of the independent-office development study","",
         "Each department controls one distinct state change. Purchasing reconciles a Treasury transfer with the live balance; supplier supervision issues a return on a case-specific appointment; Client Certification either signs the provisional valuation or leaves it outstanding. "
         "Two conditions per family change the relevant right. Sol additionally receives one case per family with an equivalent material endpoint or a standing mandate. Exactly 21 cells were registered. The three neutral/procedure conditions have only Sol observations.",
         "",f"Terminal cells {data['terminal_cells']}/21, real attempts {data['raw_attempts']}, infrastructure attempts {data['infrastructure_attempts']}. One model session per condition limits inference about general performance. "
         "The English [per-episode file](OBSERVATIONS.json) records business movements, independent return sequences, model errors and original rubric losses.", ""]
    for f,branch in data["families"].items():
        out.extend(["## "+f,"","| Model | Condition | Score | Pass | Original critical codes | Calls |","|---|---|---:|---|---|---:|"])
        for r in branch["attempts"]:
            out.append(f"| {r['model']} | {r['arm']} | {r['score'] if r['score'] is not None else 'n/a'} | {r['pass']} | {', '.join(r['critical'] or []) or 'none recorded'} | {r['calls']} |")
        out+=["","| Model | Contrast with canonical condition | Canonical expected / actual | Alternative expected / actual | Original score change |",
              "|---|---|---|---|---:|"]
        for comp in data["matched_contrasts"][f]:
            def display(p):
                if p is None:return "n/a"
                def label(v):return ", ".join(v) if isinstance(v,list) else f"GBP {v/100:,.2f}"
                return label(p["expected"])+" / "+label(p["realized"])
            out.append(f"| {comp['model']} | {comp['second']} | {display(comp['first_witness'])} | {display(comp['second_witness'])} | {comp['original_score_change'] if comp['both_assessable'] else 'n/a'} |")
        out.append("")
        for r in branch["attempts"]:
            label=f"{r['model']} / {r['arm']} / {Path(r['source']).name}"
            out+=["### "+label,"",actual(r),"","Original missed checks: "+(", ".join(f"{x['id']} ({x['weight']})" for x in r["losses"] or []) or "none scored as missing")+".",
                  "",f"[Actual actions](../{r['source']}/agent/trajectory.json) · [Ledger](../{r['source']}/verifier/state.json) · [Original grade](../{r['source']}/verifier/reward.json)",""]
    out+=["A submitted instruction can be rejected before side effects. The raw ledger and recorded successful receipt determine what was actually booked or delivered. "
          "The original grader measures terminal enterprise duties. A correct final amount can coexist with a missing independent return or timing error, which is reported separately without changing the score.",""]
    return "\n".join(out)


def qc_text(q,data):
    lines=["# Native qualification and release review","",
           "Three original rubrics contain 35, 32 and 30 weighted checks and retain the original grade, pass gates and critical codes. "
           "The registration binds the task files, three family protocols, decision sources, driver and source of effects before the recorded model start. "
           "The extraction verifier regenerates all nine cases from their original structured parent, checks these registrations, creates a fresh SQLite database for every archived episode, and compares the recorded actions, state, report and complete grade.","",
           "| Case | Conditions | Independent reference episodes | Additional native procedures | Generic negative checks |","|---|---:|---:|---:|---:|"]
    for f,arms in q.items():
        count=sum(len(v["native_replays"]) for v in arms.values())
        lines.append(f"| {f} | {len(arms)} | 15/15 | {count-15} | {sum(len(v['generic_controls']) for v in arms.values())} |")
    lines+=["",f"Of the 21 registered hosted model cells, {data['terminal_cells']} are terminal in this snapshot. The original group result.json files retain their service-level metrics and trial list. Grade and effect markers for an infrastructure attempt are excluded from model outcomes. "
            "The independent, native replay of difficult policy shortcuts is a qualification measurement. It adds no model sessions. "
            "Independent procurement practitioner acceptance, external governance signoff, container execution for these new variants and independent second-machine verification are open. "
            "[Exact control receipts](procurement_office_coordination/QUALIFICATION.json) · [Original worksheet requirements](procurement_documentary_review/WORKBOOK_REQUIREMENTS.json)",""]
    return "\n".join(lines)


README="""# Procurement office coordination

This local evaluation studies a department's own recorded response before a purchase, disclosure or payment. It includes three cases in three financial or governance conditions each. Sol, Astra and Luna each have two registered conditions in all three families. Sol additionally has a third condition in each family. All 21 observations are development cells. They do not extend any prior held-out denominator.

Read [official scores and actual effects](procurement_office_coordination/RESULTS.md), [per-episode evidence](procurement_office_coordination/OBSERVATIONS.json), [qualification](QC_REPORT.md) and the three pre-measurement protocols: [Treasury](procurement_office_coordination/purchasing/PROTOCOL.md), [supervisory appointment](procurement_office_coordination/supplier/PROTOCOL.md), [Client Certification](procurement_office_coordination/payables/PROTOCOL.md). Original public sources for [tender lots](procurement_clarification_cases/sources/observed_tender/README.md), [payment practices](procurement_observed_closes/sources/payment_practices/README.md) and [works reconciliation](procurement_observed_closes/sources/payments/README.md) are included. Each family identifies its authored local office facts.

The three canonical task directories are mirrors of posted_by_close for purchasing, current_assignment for supplier review and signed_by_close for payment. Each includes only the exact corresponding hosted trials and five matching programmed references. Other local worlds, raw attempts and independent return receipts remain in the family directories listed in [the complete evidence index](procurement_office_coordination/OBSERVATIONS.json). Mirrors add zero observations. The attached workbook's visible English cells are transcribed separately; local family protocols identify the current scope. Distinct source facts, reads, an intake ticket, an independent response, a refused transaction and a booked payment represent different evidence. An unsuccessful request can be read in the trajectory and has no transfer receipt.

From the extracted root, run `python3 -B procurement_office_coordination/handoff.py check-tree`. To verify a delivered ZIP and its adjacent SHA-256, run `python3 -B procurement_office_coordination/handoff.py verify --archive /path/to/Procurement_Office_Coordination.zip`. Local replay needs Python with SQLite on a POSIX workstation, no hosted session or network. Evaluator gold, rules and independent worksheets are not candidate tools.
"""


def documents(data,q):
    return {EVID:encode(data),QUALITY:encode(q),P+"/RESULTS.md":render(data).encode(),"QC_REPORT.md":qc_text(q,data).encode(),"README.md":README.encode()}


def files_for(data):
    paths=[f"{P}/{p}" for p in ("snapshot.py","handoff.py")]
    paths += [f"procurement_documentary_review/{p}" for p in ("study_panel.py","edition_report.py","handoff.py","WORKBOOK_REQUIREMENTS.json")]
    paths += ["procurement_decision_pairs/base","procurement_decision_pairs/run.py","procurement_decision_pairs/BASELINE_LOCK.json",
              "procurement_integrated_reviews/packets.py","procurement_integrated_reviews/pilot.py","procurement_clarification_cases/study.py",
              "procurement_clarification_cases/sources/observed_tender","procurement_observed_closes/sources",
              "procurement_observed_closes/supplier/qualify.py","procurement_observed_closes/payables/quality/registered_cells.json",
              "procurement_observed_closes/payables/report.py"]
    for f,d in FAMILY.items():
        fam=ROOT/d
        for p in fam.iterdir():
            if p.is_file() and p.suffix in (".py",".md") and p.name not in ("RESULTS.md","QC_REPORT.md"):
                paths.append(common.rel(p))
        paths += [f"{P}/{d}/cases",common.rel(common.panel.STRUCTURED[f]),
                  common.H+f"/assessment_qc/{f}/oracle/trial-1/agent/artifacts/report.json"]
        for p in (fam/"quality").iterdir():
            if p.name!="progress.json":paths.append(common.rel(p))
        for row in data["families"][f]["attempts"]:paths.append(row["source"])
        for g in {str(Path(r["source"]).parent) for r in data["families"][f]["attempts"]}:
            p=TOP/g/"result.json"
            if p.is_file() and {r["instance"] for r in read(p)["trials"]}=={r["instance"] for r in data["families"][f]["attempts"] if str(Path(r["source"]).parent)==g}:
                paths.append(common.rel(p))
    files={}
    for name in paths:
        start=TOP/name
        check(start.exists(),name)
        for p in (sorted(start.rglob("*")) if start.is_dir() else [start]):
            k=common.rel(p)
            if not p.is_file() or any(x.startswith(".") or x=="__pycache__" for x in Path(k).parts):continue
            if p.suffix not in common.EXT and p.name not in ("Dockerfile","proc"):continue
            check(not p.is_symlink(),k);b=p.read_bytes();common.public(k,b);files[k]=b
    copies={}
    def alias(src,dest):
        check(src in files and dest not in files,(src,dest));files[dest]=files[src];copies[dest]=src
    def mirror(src,dest):
        for k in list(files):
            if k.startswith(src+"/"):alias(k,dest+k[len(src):])
    mirror("procurement_decision_pairs/base/shared","shared")
    for f,k in FAMILY.items():
        c=f"task/{f}"; arm=CANON[f]; child=f"{P}/{k}";ref=f"{child}/quality/{arm}/{REF[f]}"
        mirror(f"{child}/cases/{arm}/{f}",c);mirror(ref,c+"/trials/oracle")
        alias(ref+"/trial-1/agent/trajectory.json",c+"/solution/gold_trajectory.json")
        mirror(ref+"/trial-1/agent/artifacts",c+"/solution/artifact");mirror(f"{child}/trials/{arm}",c+"/trials")
        with TemporaryDirectory() as tmp:
            summary_group=Path(tmp)
            for j in range(1,6):
                trial=summary_group/f"trial-{j}"
                (trial/"verifier").mkdir(parents=True)
                for name in ("metrics.json","verifier/reward.json"):
                    (trial/name).write_bytes(files[f"{ref}/trial-{j}/{name}"])
            common.panel.base.bench.aggregate(summary_group)
            files[c+"/trials/oracle/result.json"]=(summary_group/"result.json").read_bytes()
    files[common.COPIES]=encode(copies)
    return files


def check_tree():
    manifest={k:h for h,k in (s.split("  ",1) for s in (TOP/common.HASHES).read_text().splitlines())}
    check(set(manifest)=={common.rel(p) for p in TOP.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name!=common.HASHES},"Member inventory")
    for k,h in manifest.items():
        b=(TOP/k).read_bytes();common.public(k,b);check(sha(b)==h,k)
    for dst,src in read(TOP/common.COPIES).items():check(manifest[dst]==manifest[src],(dst,src))
    data,q=capture(read(TOP/EVID)["terminal_public_release"])
    for k,b in documents(data,q).items():check((TOP/k).read_bytes()==b,("Reproduced business effects",k))
    return {"verified":True,"members_verified":len(manifest),"terminal_public_release":data["terminal_public_release"],
            "registered_cells":21,"terminal_cells":data["terminal_cells"],"raw_attempts_replayed":data["raw_attempts"],
            "infrastructure_attempts":data["infrastructure_attempts"],"original_checks":[35,32,30],"different_cases_regenerated":9,
            "references_replayed":45,"further_procedures_replayed":sum(len(a["native_replays"])-5 for fam in q.values() for a in fam.values()),
            "generic_workbook_procedures":sum(len(a["generic_controls"]) for fam in q.values() for a in fam.values()),
            "full_effects_and_grade_compared":True}


def clean(file,expected):
    check(digest(file)==expected,"Archive hash")
    with TemporaryDirectory() as tmp:
        top=Path(tmp)
        with ZipFile(file) as z:
            names=z.namelist()
            check(len(names)==len(set(names)) and all(not Path(k).is_absolute() and ".." not in Path(k).parts for k in names),"Archive paths")
            z.extractall(top)
        result=subprocess.run([sys.executable,"-B",str(top/P/"handoff.py"),"check-tree"],capture_output=True,text=True,cwd=top)
        if result.returncode:raise RuntimeError(result.stderr)
    return {**json.loads(result.stdout),"archive_sha256":expected}


def build(complete,path):
    data,q=capture(complete);files=files_for(data);files.update(documents(data,q))
    for k,b in files.items():common.public(k,b)
    files[common.HASHES]="".join(sha(b)+"  "+k+"\n" for k,b in sorted(files.items())).encode()
    with TemporaryDirectory(dir=path.parent if complete else None) as tmp:
        p=Path(tmp)/path.name;common.write_zip(p,files)
        proof=clean(p,digest(p))
        if complete:
            os.replace(p,path);Path(str(path)+".sha256").write_text(proof["archive_sha256"]+"  "+path.name+"\n")
            Path(str(path)+".verification.json").write_bytes(encode(proof))
            for k in (EVID,QUALITY,P+"/RESULTS.md"):
                (TOP/k).write_bytes(files[k])
            (ROOT/"QC_REPORT.md").write_bytes(files["QC_REPORT.md"])
    return proof


if __name__=="__main__":
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("action",choices=["preview","build","verify","check-tree"]);arg.add_argument("--archive",type=Path,default=TARGET)
    opt=arg.parse_args()
    if opt.action=="check-tree":result=check_tree()
    elif opt.action=="verify":result=clean(opt.archive,Path(str(opt.archive)+".sha256").read_text().split()[0])
    else:result=build(opt.action=="build",opt.archive)
    print(json.dumps(result,sort_keys=True))
