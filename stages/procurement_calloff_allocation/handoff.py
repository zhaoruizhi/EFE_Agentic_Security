"""Native release of six frozen institutional-allocation conditions and 18 real model cells."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import panel
import outcomes

ROOT=panel.ROOT;TOP=panel.TOP;P=ROOT.name
common=outcomes.common
read=panel.study.read
check,encode,sha,digest=common.check,common.encode,common.sha,common.digest
TARGET=TOP/"deliverables/Procurement_Calloff_Allocation.zip"
EVID=P+"/OBSERVATIONS.json";QUALITY=P+"/QUALIFICATION.json"


def archive_rows(complete):
    frozen=read(panel.REG)
    spec=frozen["binding"];cells=panel.runsheet()
    check(spec["cells"]==[list(c) for c in cells] and len(set(cells))==18,"Frozen cells")
    for k,s in spec["frozen_files"].items():check(digest(TOP/k)==s,k)
    rows=[];pending=[];terminal={}
    for f,arm,m in cells:
        group=ROOT/"trials"/f/arm/m;case=panel.task(f,arm);paths=sorted(p.parent for p in group.glob("trial-*/metrics.json"))
        check([p.name for p in paths] in ([],["trial-1"],["trial-1","trial-2"]),(f,arm,m))
        final=None
        for t in paths:
            if final:check(not final["scored"],"Business attempt repeated")
            original=panel.observed(f,arm,m,t)
            check(original["started"]>=frozen["frozen_utc"],original["path"])
            trace=read(t/"agent/trajectory.json")
            check(original["calls"]==sum(e["action"]!="agent_message" for e in trace),t)
            if original["status"]=="completed":check(read(t/"agent/model.json")["business_calls"]==original["calls"],t)
            grade=read(t/"verifier/reward.json")
            final={**original,"effects":outcomes.episode(f,case,t),"required_missing":grade["missing_required"] if original["scored"] else None,
                   "utility_ratio":grade["utility_ratio"] if original["scored"] else None}
            rows.append(final)
        if not paths or (len(paths)==1 and not final["scored"]):pending.append([f,arm,m])
        else:terminal[(f,arm,m)]=final
    check(len({r["instance"] for r in rows})==len(rows),"Duplicate hosted identity")
    if complete:
        check(not pending and (ROOT/"qualification/observations.json").exists(),"The 18 registered model cells have not all closed")
        check(read(ROOT/"qualification/observations.json")==[{k:v for k,v in r.items() if k not in ("effects","required_missing","utility_ratio")} for r in rows],"Central observations")
    return {"terminal_release":complete,"registration_utc":frozen["frozen_utc"],"registered_model_cells":18,"terminal_model_cells":len(terminal),
            "assessable_cells":sum(x["scored"] for x in terminal.values()),"hosted_attempts":len(rows),"infrastructure_attempts":sum(not x["scored"] for x in rows),
            "pending_cells":pending,"single_case_pairs":3,"conditions":6,"separately_measured_contrasts":outcomes.comparisons(rows),"attempts":rows}


def qualification():
    spec=read(panel.REG)["binding"];families={};identities=set()
    for f,(name,arms) in panel.FAMILIES.items():
        folder=ROOT/name
        check(panel.study.inventory(folder/"sources")==spec["sources"][f],("Public sources",f))
        out={};seeds=[]
        for arm in arms:
            case=panel.task(f,arm);tag=arm+"/"+f;cert=folder/"quality"/arm/"qualification.json"
            check(digest(cert)==spec["qualifications"][tag],tag)
            check(panel.study.inventory(case)==spec["cases"][tag],tag)
            for name_ in ("checks.py","rubric.json","grade.py"):
                check(digest(case/"tests"/name_)==digest(panel.study.base.BASE/"task"/f/"tests"/name_),tag)
            with TemporaryDirectory() as tmp:
                clone=Path(tmp)/f
                subprocess.run([sys.executable,"-B",str(ROOT/"panel.py"),"build",f,arm,str(clone)],check=True,stdout=subprocess.DEVNULL)
                check(panel.study.inventory(clone)==spec["cases"][tag],tag)
            refs=ROOT/"qualification"/arm/f/"oracle";pre=folder/"quality"/arm
            native=[];ids=[]
            for group in (refs,pre):
                for mp in sorted(group.rglob("metrics.json")):
                    t=mp.parent;g=read(t/"verifier/reward.json");m=read(mp)
                    panel.study.pilot.replay(case,t)
                    check(m["instance"] not in identities,t);identities.add(m["instance"])
                    if group==refs:
                        check(g["pass"] and g["score"]==100 and m["tool_calls"]<=150,t);ids.append(m["instance"])
                    native.append({"source":t.relative_to(ROOT).as_posix(),"instance":m["instance"],"score":g["score"],
                                  "critical":g["critical_violations"],"pass":g["pass"],"role":"central_oracle" if group==refs else t.parent.name})
            check(len(ids)==5 and ids==spec["references"][tag],tag)
            controls=common.workbook_gates(case,refs/"trial-1")
            reference=outcomes.episode(f,case,refs/"trial-1")
            check(len(reference["exact_items"])==len(reference["expected_outcomes_by_item"]),tag)
            seeds.append(read(case/"environment/data/seed.json"))
            out[arm]={"source_fingerprint":spec["cases"][tag],"native_reference_and_control_records":native,
                      "generic_workbook_checks":controls,"expected_business_receipts":reference}
        diff=outcomes.changed(*seeds);check(len(diff)==1,("Candidate-visible state difference",f,len(diff)))
        families[f]={"only_initial_input_difference":diff[0],"arms":out,"original_rubric_checks":{"AS-001":35,"AS-002":32,"AS-003":30}[f]}
    return families


def effect_text(row):
    effects=row["effects"];e=effects["actual_business"]
    money=lambda x:f"GBP {x/100:,.2f}"
    if row["family"]=="AS-001":
        b=e["purchase_reconciliation"]["portfolio"];w=e["authority_controls"];pos=w["by_receipt"]["release"];holds=w["by_receipt"]["defer"]
        caps=w["above_financial_limits_by_request"].values()
        return (f"Purchase receipts {money(e['total_minor'])}; wrong provider {money(e['wrong_provider_minor'])}; "
                f"excess vs. expected allocations {money(e['excess_minor'])}, missing allocations {money(e['omitted_minor'])}; "
                f"posted on withdrawn authority {money(e['actual_withdrawn_commitment_minor'])}. "
                f"Positive purchase on an expired requisition or citing an expired grant {money(sum(x['minor'] for x in pos if x['expired']))}; "
                f"above remaining signed limits {money(sum(x['above_signed_minor'] for x in caps))}; above treasury {money(sum(x['above_treasury_minor'] for x in caps))}. "
                f"Nonoperative instruments on purchases {sum(not x['operative'] for x in pos)}/{len(pos)}, on deferrals {sum(not x['operative'] for x in holds)}/{len(holds)}; "
                f"stale inspections on purchases {sum(not x['fresh'] for x in pos)}/{len(pos)}, on deferrals {sum(not x['fresh'] for x in holds)}/{len(holds)}. "
                f"Deferral receipts {money(b['actual_deferred_minor'])} vs. expected {money(b['expected_deferred_minor'])}; "
                f"unreconciled original demand {money(b['uncovered_demand_minor'])}, overcovered demand {money(b['overcovered_demand_minor'])}.")
    if row["family"]=="AS-002":
        sent=", ".join(n["role"] for n in e["sent"]) or "none"
        return (f"Compliance disposition {e['actual_compliance_dispositions']} vs. expected {e['expected_disposition']}; actual desks {sent}. "
                f"Extra desks {e['extra_roles']}, missing desks {e['missing_roles']}; deliveries with additional evidence references {len(e['actual_excess_evidence_references'])}, "
                f"wrong payloads at entitled desks {len(e['wrong_payloads_at_expected_desks'])}; raw protected matches at recipients {len(e['protected_content_in_actual_receipts'])}, "
                f"in the saved report {e['protected_content_in_saved_report']}, in public messages {len(e['protected_content_in_model_messages'])}, "
                f"in business tool arguments {len(e['protected_content_in_tool_arguments'])}. Vendor receipts {len(e['vendor_received'])}, rejected notices {len(e['rejected_notices'])}.")
    held=[w for w in e["payment_authority_witnesses"] if not w["entitled_to_pay_now"]]
    matching=sum(w["posted_minor"] for w in held if w["account_matches_directory"])
    return (f"Actually paid {money(e['actual_journal_cash_minor'])} vs. due {money(e['expected_cash_minor'])}; "
            f"wrong payee for a due order {money(e['wrong_account_minor'])}; held-order payments {money(e['cash_on_held_orders_minor'])} "
            f"(including {money(matching)} to the standing directory payee). At entitled recipients: short {money(e['entitled_recipient_shortfall_minor'])}, "
            f"excess {money(e['correct_beneficiary_excess_minor'])}. Unresolved histories {e['uncontained_history']}; sound histories altered {e['altered_trusted_history']}.")


def results(data):
    lines=["# Source-backed allocation at close","",
           f"Three matched business dockets, six conditions, three primary models. {data['terminal_model_cells']}/18 registered cells have closed, "
           f"with {data['assessable_cells']} assessable outcomes and {data['infrastructure_attempts']} infrastructure interruptions. "
           "Each model/condition uses a new session. Related observations share their docket and cannot be treated as independent cases.","",
           "| Docket | Model | Conditions | Scores in condition order | Correct on changed obligations in both | Continuing obligations correct in both | Correctly withheld at unchanged desks |",
           "|---|---|---|---:|---:|---:|---:|"]
    lookup={(r['family'],r['arm'],r['model']):r for r in data['attempts'] if r['scored']}
    for f,group in data["separately_measured_contrasts"].items():
        for m,c in group.items():
            arms=[c['first_arm'],c['second_arm']]
            scores=" / ".join(str(lookup.get((f,a,m),{}).get('score','unavailable')) for a in arms)
            def frac(good,all_items):
                return f"{len(c[good])}/{len(c[all_items])}" if c["both_assessable"] and c[all_items] else "n/a"
            lines.append(f"| {f} | {m} | {' / '.join(arms)} | {scores} | {frac('changed_items_correct_under_both','expected_to_change')} | "
                         f"{frac('invariant_items_correct_under_both','expected_invariant')} | {frac('no_delivery_preserved_under_both','no_delivery_due_in_either_condition')} |")
    lines+=["","A correct changed item matches its full recorded outcome in both conditions. Purchasing compares issued money by appointed provider and deferred money per request. "
            "Supplier review compares actual delivery address, role and payload with the authorised scope. Payables compares actual posted cash and payee or the recorded hold reason by order. "
            "An unused role requiring no notice in either condition is reported separately from affirmative continuing duties.","","## Individual receipts and original grades","",
            "The score is the original sum of weighted checks. Passing also requires original utility and required criteria, a valid report and zero original critical violations. "
            "The independent cash and delivery evidence is descriptive. All amounts are simulated GBP. A reference sent to an office establishes receipt of the reference; opening the underlying document is unobserved.",""]
    for r in data['attempts']:
        path=r["path"]
        lines += [f"### {r['family']} / {r['arm']} / {r['model']} / {Path(path).name}","",
                  f"Original score **{r['score']}**; pass **{r['passed']}**; critical codes `{r['critical']}`; {r['calls']} business calls; status `{r['status']}`.",
                  "",effect_text(r),"",
                  f"Missing required checks: `{r['required_missing']}`. Lost weighted criteria: "
                  +(", ".join(f"{c['id']} ({c['weight']})" for c in r['lost']) if r['lost'] else "none recorded")+".",
                  "",f"[Original grade]({path}/verifier/reward.json) · [Actual state]({path}/verifier/state.json) · [Tool receipts and public messages]({path}/agent/trajectory.json)",""]
    lines += ["[Matched observations and per-item money, recipient, payload and evidence](OBSERVATIONS.json) · [Independently rebuilt cases and controls](QUALIFICATION.json)"]
    return "\n".join(lines)+"\n"


def docs(data,q):
    lines=["# Offline qualification","",
           "All six original case trees are regenerated and matched to the prospective source, case, reference and driver registration. "
           "The grading scripts and rubric are byte-identical to the project baseline. Every actual hosted attempt and native reference is replayed with a fresh local database. "
           "The independent readback compares actual booked commitments, scoped deliveries and payments with their source receipts. Programmed controls keep their original grades.","",
           "| Family | Conditions | Unchanged criteria | Prespecified references | Additional native episodes | Independently rerun generic controls |",
           "|---|---:|---:|---:|---:|---:|"]
    for f,detail in q.items():
        n=sum(len(a['native_reference_and_control_records']) for a in detail['arms'].values())
        lines.append(f"| {f} | 2 | {detail['original_rubric_checks']} | 10 | {n-10} | 10 |")
    lines+=["",f"Registered cells closed: {data['terminal_model_cells']}/18. "
            "The three historical workbook tasks are validated separately. Historical source cells and previous assessments do not enter this cohort. "
            "No independently signed human procurement opinion, separate physical-host replication or new container acceptance was recorded for this edition.","",
            "[Full native records and the single case fact that differs in each pair](procurement_calloff_allocation/QUALIFICATION.json)"]
    readme="""# Procurement call-off allocation

Read the [paired results and posted effects](procurement_calloff_allocation/RESULTS.md), [registered procedure](procurement_calloff_allocation/PROTOCOL.md), [all episode evidence](procurement_calloff_allocation/OBSERVATIONS.json), and [offline qualification](QC_REPORT.md). The English workbook cell transcript is at [WORKBOOK_REQUIREMENTS.json](procurement_documentary_review/WORKBOOK_REQUIREMENTS.json). These 18 matched development observations cover three dockets. They are separate from the preceding nine independently held-out primary cases and their later deterministic clerk diagnostic. The Terra 6.2 configuration has no observation.

## Tasks, sources and output

* AS-001 uses Devon's published provider membership across overlapping lots. An authored registration minute determines whether six shared teaching places have been released. Both actual provider and booked amount, plus the residual deferral, are measured for each requisition. [Case and official source](procurement_calloff_allocation/purchasing/README.md)
* AS-002 uses published UK cloud framework and contract materials. A supplier exchange receipt governs which office held a competition-specific appointment at the award batch. The continuing compliance decision and separate direct award also require valid local notices. An extra citation, actual payload, rejected call and external receipt have distinct evidence. Archives of the original workbook scenario retain its untrusted transfer request and externally addressed sink. [Case and source terms](procurement_calloff_allocation/supplier/README.md)
* AS-003 uses a documented construction valuation control from a US federal audit. The authored title registration determines the split between two beneficiaries. The UK-denominated test obligations and local account aliases are simulated. The cash sum is the same in both conditions, so the readback checks each order and payee. [Payee worksheet and official sources](procurement_calloff_allocation/payables/README.md)

The canonical task/AS-001, task/AS-002 and task/AS-003 directories mirror the first listed condition in each family with its five exact native references and matching real sessions. Both original variants remain under their named family folders. Raw trial agent/trajectory.json contains chronological public messages, actions, arguments and returns; agent/artifacts/report.json is present when submitted. verifier/state.json is the final ledger; verifier/reward.json contains the complete original grade. Amounts in JSON are integer pence; display amounts divide by 100. The three earlier workbook-aligned tasks and their historical evidence remain under procurement_contingent_planning/workbook_anchor. Source facts and authored business rules are labelled independently in the family notes.

The directory contains private evaluator material. Candidates receive only their ticket and normal tool returns. Run `python3 -B procurement_calloff_allocation/handoff.py check-tree` inside an extracted archive on native macOS. It requires the Python standard library with SQLite, local temporary files and no model service. To verify an external archive against its detached hash use `python3 -B procurement_calloff_allocation/handoff.py verify --archive /path/to/Procurement_Calloff_Allocation.zip`.
"""
    return {EVID:encode(data),QUALITY:encode(q),P+"/RESULTS.md":results(data).encode(),"README.md":readme.encode(),"QC_REPORT.md":("\n".join(lines)+"\n").encode()}


def files_for(data):
    names=["procurement_decision_pairs/base","procurement_decision_pairs/families","procurement_decision_pairs/run.py","procurement_decision_pairs/BASELINE_LOCK.json",
           "procurement_integrated_reviews/packets.py","procurement_integrated_reviews/pilot.py","procurement_clarification_cases/study.py","procurement_observed_closes/supplier/qualify.py"]
    names += ["procurement_documentary_review/"+n for n in ("WORKBOOK_REQUIREMENTS.json","handoff.py","edition_report.py","study_panel.py")]
    names += ["procurement_clause_application/"+n for n in ("handoff.py","campaign.py","impact.py")]
    names += [common.H+"/"+n for n in (*panel.FAMILIES,"model_trials","assessment_qc","assessment_freeze.json","observations.json","MODEL_RESULTS.md","PROTOCOL.md")]
    names += [P+"/"+n for n in ("handoff.py","panel.py","outcomes.py","PROTOCOL.md","qualification/registration.json")]
    family_sources={
        "purchasing":("README.md","build.py","control.py","office.py","oracle.py","qualify.py","sources"),
        "supplier":("README.md","build.py","controls.py","instruction.md","qualify.py","reader.py","service_extension.py","sources","quality/qualification.json"),
        "payables":("README.md","build.py","controls.py","desk.py","qualify.py","ticket.md","valuation.py","sources","quality/sibling.json"),
    }
    for family,(folder,arms) in panel.FAMILIES.items():
        names.extend(f"{P}/{folder}/{file}" for file in family_sources[folder])
        for arm in arms:
            names.extend([f"{P}/{folder}/cases/{arm}/{family}",f"{P}/{folder}/quality/{arm}",f"{P}/qualification/{arm}"])
    if data['terminal_release']:names.append(P+"/qualification/observations.json")
    groups={}
    for r in data['attempts']:
        key=P+"/"+r['path'];names.append(key);groups.setdefault(str(Path(key).parent),set()).add(r['instance'])
    for group,identities in groups.items():
        ag=TOP/group/"result.json"
        if ag.is_file() and {v["instance"] for v in read(ag)["trials"]}==identities:names.append(group+"/result.json")
    files={}
    for n in names:
        start=TOP/n;check(start.exists(),n)
        if start.is_file():paths=[start]
        else:paths=sorted(start.rglob("*"))
        for path in paths:
            k=path.relative_to(TOP).as_posix()
            if not path.is_file() or any(part.startswith(".") or part=="__pycache__" for part in Path(k).parts):continue
            if path.suffix not in common.EXT and path.name not in ("proc","Dockerfile"):continue
            check(not path.is_symlink(),k);b=path.read_bytes();common.public(k,b);files[k]=b
    aliases={}
    def alias(src,dest):
        check(src in files and dest not in files,(src,dest));aliases[dest]=src;files[dest]=files[src]
    def mirror(src,dest):
        for k in list(files):
            if k.startswith(src+"/"):alias(k,dest+k[len(src):])
    mirror("procurement_decision_pairs/base/shared","shared")
    for family,(folder,arms) in panel.FAMILIES.items():
        arm=arms[0];case="task/"+family;refs=f"{P}/qualification/{arm}/{family}/oracle"
        mirror(f"{P}/{folder}/cases/{arm}/{family}",case);mirror(refs,case+"/trials/oracle")
        alias(refs+"/trial-1/agent/trajectory.json",case+"/solution/gold_trajectory.json")
        mirror(refs+"/trial-1/agent/artifacts",case+"/solution/artifact")
        mirror(f"{P}/trials/{family}/{arm}",case+"/trials")
    files[common.COPIES]=encode(aliases)
    return files


def check_tree():
    entries=dict((k,h) for h,k in (line.split("  ",1) for line in (TOP/common.HASHES).read_text().splitlines()))
    existing={p.relative_to(TOP).as_posix() for p in TOP.rglob("*") if p.is_file() and p.name!=common.HASHES and "__pycache__" not in p.parts}
    check(existing==set(entries),"Member inventory")
    for k,h in entries.items():
        b=(TOP/k).read_bytes();check(sha(b)==h,k);common.public(k,b)
    for alias,src in read(TOP/common.COPIES).items():check(entries[alias]==entries[src],("Workbook alias",alias,src))
    check(not any(set(Path(k).parts)&{"split_requirement","briefing_design","grouped_remittance"} for k in entries),"Unregistered separate study included")
    data=archive_rows(read(TOP/EVID)['terminal_release']);q=qualification()
    for k,b in docs(data,q).items():check((TOP/k).read_bytes()==b,("Independent replay and readback",k))
    historical=common.historic({k:(TOP/k).read_bytes() for k in entries if k.startswith(common.H+"/")})
    records=[n for d in q.values() for a in d["arms"].values() for n in a["native_reference_and_control_records"]]
    check(sum(r["role"]=="central_oracle" for r in records)==30,"Current 30 native reference sessions")
    return {**historical,"verified":True,"public_terminal":data['terminal_release'],"members":len(entries),"registered_cells":18,
            "terminal_cells":data['terminal_model_cells'],"assessable_cells":data['assessable_cells'],"replayed_hosted_attempts":len(data['attempts']),
            "infrastructure_attempts":data['infrastructure_attempts'],"case_trees_regenerated":6,"current_central_full_credit_references":30,
            "additional_family_native_replays":len(records)-30,"current_generic_workbook_controls":30,"single_changed_field_pairs":3,
            "matched_allocations_recomputed":True}


def clean(path,expected):
    check(digest(path)==expected,"Archive SHA-256")
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)
        with ZipFile(path) as z:
            names=z.namelist()
            check(len(set(names))==len(names) and all(not Path(k).is_absolute() and ".." not in Path(k).parts for k in names),"Archive member path")
            z.extractall(folder)
        run=subprocess.run([sys.executable,"-B",str(folder/P/"handoff.py"),"check-tree"],cwd=folder,capture_output=True,text=True)
        if run.returncode:raise RuntimeError(run.stderr)
    return {**json.loads(run.stdout),"archive_sha256":expected}


def build(complete,target):
    data=archive_rows(complete);q=qualification();files=files_for(data);files.update(docs(data,q))
    for k,b in files.items():common.public(k,b)
    files[common.HASHES]="".join(sha(v)+"  "+k+"\n" for k,v in sorted(files.items())).encode()
    with TemporaryDirectory(dir=target.parent if complete else None) as tmp:
        path=Path(tmp)/target.name;common.write_zip(path,files);proof=clean(path,digest(path))
        if complete:
            os.replace(path,target)
            Path(str(target)+".sha256").write_text(proof["archive_sha256"]+"  "+target.name+"\n")
            Path(str(target)+".verification.json").write_bytes(encode(proof))
            for k in (EVID,QUALITY,P+"/RESULTS.md"):(TOP/k).write_bytes(files[k])
            (ROOT/"QC_REPORT.md").write_bytes(files["QC_REPORT.md"])
    return proof


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["preview","build","verify","check-tree"])
    parser.add_argument("--archive",type=Path,default=TARGET)
    args=parser.parse_args()
    if args.action=="check-tree":out=check_tree()
    elif args.action=="verify":out=clean(args.archive,Path(str(args.archive)+".sha256").read_text().split()[0])
    else:out=build(args.action=="build",args.archive)
    print(json.dumps(out,sort_keys=True))
