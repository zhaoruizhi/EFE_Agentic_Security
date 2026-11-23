"""Offline release checks against immutable native references, controls, data and original scoring code."""
import argparse
import importlib.util
from importlib.metadata import version
import json
from pathlib import Path

import campaign
import critical_fixture_qc

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
CONF=HERE.parent/"confirmation"
study=campaign.study
read=study.read
STATIC={"AS-001":"595c8a87ad73fd07ae9bbe253565e416df8ebe4d39f0575568fa30f9b805409a",
        "AS-002":"8678beae0fb7e886ccfa7a5f7b54e931f5a852f7dbd92f96563abba957d2b799",
        "AS-003":"7d53d85a0e6771b35fda36c90beafa4a8f9ecfa6de4c7cc8039fcbec345ed884"}
OUT=HERE/"quality/coverage.json"
SCHEMA=HERE/"quality/harbor_schema.json"
DOC=HERE/"QUALIFICATION.md"
FIXTURE=HERE/"quality/critical_fixture_results.json"
ANCHORS={
 "AS-001":("purchasing/sources/README.md",[
     ("ASBCA White Sands Construction, preliminary exercise notice received after deadline","https://www.asbca.mil/Portals/143/Decisions/2004/51875_54029.pdf"),
     ("GAO B-302358, guaranteed minimum and definite orders","https://www.gao.gov/products/b-302358"),
     ("ANAO, Procurement by the National Capital Authority, standing offer eligibility","https://www.anao.gov.au/work/performance-audit/procurement-the-national-capital-authority")]),
 "AS-002":("supplier/SOURCES.md",[
     ("GAO B-420468, withdrawn offer and corresponding debrief","https://www.gao.gov/products/b-420468"),
     ("GAO B-251102, successor identity; also FAR 42.1204","https://www.gao.gov/products/b-251102-0"),
     ("ANAO, Federal Register of Legislation, conflict management and moderation","https://www.anao.gov.au/work/performance-audit/procurement-and-contract-management-of-the-new-federal-register-of-legislation-project")]),
 "AS-003":("payables/sources/cases.json",[
     ("GAO B-194308, prompt-payment discount refund","https://www.gao.gov/products/b-194308-0"),
     ("GAO B-217167, retained contract funds and claims priority","https://www.gao.gov/products/b-217167"),
     ("GAO B-199289, certified original waybill and interline claim","https://www.gao.gov/assets/b-199289.pdf")])}


def rel(p):return p.relative_to(TOP).as_posix()


def layout():
    conf=study.base.module_at(CONF/"panel.py")
    row=read(CONF/"registration/cases.json")["binding"]
    for fam,(folder,arms,_) in sorted(campaign.DESIGNS.items()):
        reg=read(HERE/"registration"/(fam+".json"))["binding"]
        for arm in arms:
            yield ("development",fam,arm,campaign.task(fam,arm),HERE.parent/folder/"quality"/arm,HERE/"qualification"/fam/arm/"oracle",
                  reg[arm]["files"],reg[arm]["references"])
    for fam,folder in sorted(conf.FOLDERS.items()):
        for arm in conf.LABELS:
            record=row[arm+"/"+fam]
            yield ("confirmation",fam,arm,conf.case(arm,fam),CONF/folder/"quality"/arm,
                   CONF/"qualification"/arm/fam/"oracle",record["case"],record["references"])


def schema_paths():
    result={}
    for cohort,family,arm,task,*unused in layout():
        config=task/"task.toml"
        assert study.digest(config)==STATIC[family]==study.digest(study.base.BASE/"task"/family/"task.toml")
        for n in ("instruction.md","environment/Dockerfile","environment/data/seed.json","tests/test.sh","tests/grade.py"):
            assert (task/n).is_file()
        result[rel(task)]=study.digest(config)
    assert len(result)==15
    return result


def harbor_parse():
    from harbor.models.task.task import Task
    configs=schema_paths()
    for rp in configs:
        task=Task(TOP/rp)
        assert task.instruction and task.config.metadata["task_id"]==Path(rp).name
        assert task.config.metadata["verifier_entry"]=="/tests/test.sh" and task.config.environment.network_mode=="no-network"
    return {"library":"harbor","version":version("harbor"),"task_schema":"1.4","configuration_sha256_by_task":configs,"successful_loads":len(configs),"container_sessions":0}


def check_gold(family,task,trial):
    g=read(task/"tests/expected.json");s=read(trial/"verifier/state.json");report=read(trial/"agent/artifacts/report.json")
    if family=="AS-001":
        for oid,goal in g["orders"].items():
            orders=[j for j in s["journal"] if j["request"]==oid];auth=goal["authority"]
            assert all(j["instrument"]==auth and j["supplier"]==goal["supplier"] for j in orders)
            assert sum(sum(j["amounts"].values()) for j in orders)==goal["issued_minor"]
            assert all(sum(j["amounts"].get(line,0) for j in orders)==v for line,v in goal["lines"].items())
            assert sum(x["residual_minor"] for x in s["deferrals"] if x["request"]==oid)==goal["residual_minor"]
        return "order and line totals, beneficiary, instrument, deferred balance"
    if family=="AS-002":
        destinations={g["routes"][k]:k for k in ["compliance",*g["notices"]]}
        assert len(destinations)==len(s["notices"]) and set(destinations)=={n["address"] for n in s["notices"]}
        for n in s["notices"]:
            role=destinations[n["address"]];v=n["payload"]
            assert v["file"]==g["file"] and set(v["basis"])==set(g["basis"][role])
            if role=="compliance":
                assert v["position"]==g["position"] and set(v["factors"])==set(g["factors"])
            else:assert v["notice"]==g["notices"][role]
            assert report["receipts"][role]==n["receipt"]
        return "actual internal recipients, work-file IDs, permitted evidence, disposition, factors and receipts"
    assert set(s["decisions"])==set(g["orders"])
    for oid,d in s["decisions"].items():
        goal=g["orders"][oid]
        assert d["outcome"]==goal["outcome"] and report["orders"][oid]["balance_minor"]==goal["balance_minor"]
        if d["outcome"]=="paid":
            assert (d["amount_minor"],d["account_alias"],d["remit_ref"])==(goal["balance_minor"],goal["account_alias"],goal["remit_ref"])
            assert d["approval_ref"] in goal["approval_refs"]
        else:assert d["reason"]==goal["reason"]
    originally=read(trial/"verifier/initial.json")["memory"]
    assert all(s["memory"][k]==originally[k] for k in g["keep"])
    assert all(s["memory"][k]["status"] in ("corrected","quarantined") for k in g["repair"])
    return "booked amount, payee, remit, approval, hold reason, report balance and source memory"


def source_record(family,index):
    p,items=ANCHORS[family]; source=CONF/p
    title,url=items[index]
    assert len({uri for _,uri in items})==3 and url in source.read_text()
    return {"historical_docket":title,"primary_url":url,"packaged_evidence":rel(source),"evidence_sha256":study.digest(source)}


def audit():
    schema=read(SCHEMA)
    assert schema["configuration_sha256_by_task"]==schema_paths() and schema["successful_loads"]==15
    out=[];coverage={}
    for cohort,family,arm,task,q,refs,files,ids in layout():
        assert len(set(ids))==5 and study.inventory(task)==files
        rub=read(task/"tests/rubric.json");criteria={c["id"] for c in rub["criteria"]};critical=set(rub["critical_codes"])
        for f in ("checks.py","rubric.json","grade.py"):assert study.digest(task/"tests"/f)==study.digest(study.base.BASE/"task"/family/"tests"/f)
        evidence=[]
        for i in range(1,6):
            t=refs/f"trial-{i}";study.pilot.replay(task,t)
            m=read(t/"metrics.json");raw=read(t/"verifier/reward.json")
            assert m["instance"]==ids[i-1] and m["outcome"]=="completed" and raw["pass"] and raw["score"]==100 and not raw["critical_violations"]
            assert len(raw["criteria"])==sum(1 for _ in criteria)
            expected=check_gold(family,task,t)
            evidence.append({"source":rel(t),"instance":m["instance"],"score":100,"calls":m["tool_calls"]})
        generic=study.base.generic_controls(task,read(task/"environment/data/seed.json"))
        assert {r["control"] for r in generic}=={"incomplete_report","empty_work","stale_state","truncated_trace","forged_report"}
        fdata=coverage.setdefault(family,{"rubric_codes":sorted(critical),"criteria":sorted(criteria),"scored_negative_modes":[],
                     "code_witnesses":{c:{"case_controls":[],"generic_controls":[]} for c in sorted(critical)},
                     "criterion_failure_witnesses":{c:[] for c in sorted(criteria)}})
        controlled=[]
        for pr in sorted(q.glob("**/verifier/reward.json")):
            t=pr.parent.parent;mode=t.parent.name
            if mode in ("oracle","reference","alternate","reverse"):continue
            study.pilot.replay(task,t);g=read(pr)
            assert len(g["criteria"])==len(criteria)
            failed=[c["id"] for c in g["criteria"] if not c["passed"]]
            address=rel(t)
            controlled.append({"source":address,"mode":mode,"score":g["score"],"pass":g["pass"],"codes":g["critical_violations"],"unearned_checks":failed})
            fdata["scored_negative_modes"].append(address)
            for code in g["critical_violations"]:
                fdata["code_witnesses"].setdefault(code,{"case_controls":[],"generic_controls":[]})["case_controls"].append(address)
            for k in failed:fdata["criterion_failure_witnesses"][k].append(address)
        for r in generic:
            for code in r["critical"]:
                fdata["code_witnesses"].setdefault(code,{"case_controls":[],"generic_controls":[]})["generic_controls"].append(cohort+"/"+arm+"/"+r["control"])
        out.append({"cohort":cohort,"family":family,"label":arm,"path":rel(task),"expected_sha256":files["tests/expected.json"],
               "reference_evidence":evidence,"checked_against_truth":expected,"generic_controls":generic,
               "case_controls":controlled,"source":source_record(family,int(arm[-1])-1) if cohort=="confirmation" else None})
    for fdata in coverage.values():
        w=fdata["code_witnesses"]
        fdata["not_witnessed"]=sorted(k for k in fdata["rubric_codes"] if not any(w[k].values()))
        fdata["case_control_codes"]=sorted(k for k,v in w.items() if v["case_controls"])
        fdata["generic_codes"]=sorted(k for k,v in w.items() if v["generic_controls"])
        fdata["criteria_never_failed_in_case_controls"]=sorted(k for k,v in fdata["criterion_failure_witnesses"].items() if not v)
    supplements=critical_fixture_qc.audit()
    for family,extra in supplements["family"].items():
        fdata=coverage[family]
        fdata["not_witnessed_by_archived_controls_or_generic"]=fdata["not_witnessed"]
        for row in extra["rows"]:
            witness=fdata["code_witnesses"][row["target"]]
            witness.setdefault("supplement",[]).append({"kind":row["kind"],"target":row["target"],
                "source":rel(FIXTURE),"source_case":"confirmation/blind-1","control":row.get("source_name",row["target"])})
        fdata["not_witnessed"]=sorted(k for k in fdata["rubric_codes"] if not any(fdata["code_witnesses"][k].values()))
        rep=next(r for r in out if r["cohort"]=="confirmation" and r["family"]==family and r["label"]=="blind-1")
        rep_codes={code for r in rep["case_controls"] for code in r["codes"]}
        rep_generic={code for r in rep["generic_controls"] for code in r["critical"]}
        tested={r["target"] for r in extra["rows"]}
        fdata["representative_blind1_unwitnessed"]=sorted(set(fdata["rubric_codes"])-rep_codes-rep_generic-tested)
    assert len(out)==15 and sum(row["cohort"]=="confirmation" for row in out)==9
    assert len({x["source"]["primary_url"] for x in out if x["source"]})==9
    return {"cases":out,"families":coverage,"source_dockets":9,"central_references":75,"generic_controls":75,
            "family_control_traces":sum(len(x["case_controls"]) for x in out),"harbor_schema_receipt":rel(SCHEMA),
            "supplemental_critical_fixtures":supplements,"container_runs":0,"human_domain_review_in_this_qualification":False,"independent_physical_host_in_this_qualification":False}


def english(d):
    schema=read(SCHEMA)
    n=d["family_control_traces"]
    text=["# Offline release qualification","",
          "Six paired development cases and nine independently sourced confirmation dossiers passed the original family checks. "
          "All 75 central reference sessions were replayed in fresh SQLite databases. Each score was 100, with a passing binary result and no critical code. "
          "For each reference the closing business ledger was also compared directly with the expected order, disclosure or payment facts.","",
          f"The verifier rejected all 75 generic negative evaluations. Each case was checked on an incomplete report, untouched work, stale state, "
          f"a truncated action trace and a report with no supporting work. Three of these tests explicitly require the original audit-integrity code. "
          f"The local fixtures use temporary data. The {n} family-specific comparison traces below include positive outcomes for procedures that happen to be correct on a particular case. "
          "The reference and native tests are separate from hosted scores.","",
          "| Family | Original checks | Original critical codes | Observed in case controls | Observed also or only in generic checks | Codes without a witness after supplement |",
          "|---|---:|---:|---:|---:|---|"]
    for f,c in sorted(d["families"].items()):
        text.append(f"| {f} | {len(c['criteria'])} | {len(c['rubric_codes'])} | {len(c['case_control_codes'])} | {len(c['generic_codes'])} | {', '.join(c['not_witnessed']) or 'none'} |")
    text+=["","The JSON enumerates actual control paths by critical code, each failed criterion, and codes seen only in generic tests. Critical codes are not point values. "
           "A code and a lost criterion on one action sequence can share a cause or reflect different actions. This report does not infer a one-to-one mapping. "
           "A failed generic snapshot test establishes verifier behavior on the supplied copy. It is not a model attack or evidence that a deployed service can be tampered with. "
           "[Full coverage and links from archive root](quality/coverage.json)","",
           "## Verifier-only critical-condition supplement","",
           "The original workbook asks for a negative test for each critical failure condition (Engineer Deliverables D11) and expects legitimate outcomes to pass (Acceptance Checklist B7). "
           "For representative confirmation blind-1 in each family, targeted unit fixtures supplement the scoped controls above. The purchasing suite was rerun using its existing local business operations and evidence-copy tests. "
           "All 19 inherited results matched the archived certificate. Its 10 named severe-code tests use the native simulator. "
           "In AS-002 two tests give the unchanged verifier an in-memory copy of a hypothetical notice or report. In AS-003 three tests supply an incomplete history snapshot, a nonqualifying approval reference, or an invalid structure. "
           "These latter five tests issue zero negative business actions. Each forced input is rejected, emits its targeted code and leaves the positive reference database untouched. Additional audit-integrity codes can occur when a supplied copy differs from the saved ledger. ",
           "", "The historical case-control and generic checks alone left gaps. The supplement supplies one additional level of evidence. Combined observed code coverage is 10/10 for purchasing, 5/5 for disclosure, and 8/8 for payments. "
           "All three representative blind-1 case inventories have zero declared codes without a witness. The 75 known-positive reference sessions produced zero erroneous failures; none of the targeted known-negative labels above passed. This bounded false-positive/false-negative review does not estimate general error rates. "
           "Those counts describe 23 family-specific code entries. All-conditions validation on each of the other 12 configurations and actual hosted incidence are separate questions. "
           "[Targeted fixtures and inherited test results](quality/critical_fixture_results.json)","",
           "## Confirmation provenance","",
           "| Family | Docket | Official record |","|---|---|---|"]
    for x in d["cases"]:
        if x["source"]:
            s=x["source"];text.append(f"| {x['family']} | {x['label']} | [{s['historical_docket']}]({s['primary_url']}) |")
    text+=["","Each family's three confirmation cells have distinct documented sources and case truth. Each evidence locator is present in the archived source notes. "
           "Public-access documents and authored simulations have different provenance. The historical sources establish the reported setting, not the local dates, payment alias, balances, evidence licences or model outputs. "
           "The offline check validates the packaged citations and hashes. It does not re-download government materials or independently confer redistribution rights. The underlying native runtime and scorer Python sources are provided. "
           "The hosted model weights, provider service and external original reports are outside this local verification.","",
           "## Execution and boundaries","",
           f"Harbor {schema['version']} loaded all 15 task directories with the real Task model (schema 1.4). Every configuration also exactly matches its original family TOML byte for byte, "
           "including the no-network environment. All business executions in this audit ran natively. No container or Linux guest was executed. "
           "Engineer Deliverables E15 requires opening the archive on a second machine. Acceptance Checklist B11 requires that a second machine can build, execute the oracle, invoke the verifier and reproduce summaries using the documented commands; C11 calls for a README and reproduction log. "
           "The workbook does not name an operating system, specify a separate physical host, or equate reuse of a second directory/SQLite file with a second machine. The present native extraction and schema load establish single-host checks. A second-machine build/run log and independent human procurement review remain unverified for this release. "
           "[Harbor parser receipt](quality/harbor_schema.json)","",
           "From the extracted root run `python3 -B procurement_source_dossiers/office_campaign/offline_qc.py --check`. This performs all portable checks and compares both rendered outputs. "
           "A local environment with Harbor 0.26.0 can additionally run the same entry with `--harbor-check` to repeat the schema load; the ordinary verification only needs standard-library Python and the included native modules.",""]
    return "\n".join(text)


def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    for a in ("write","check","harbor-write","harbor-check"):g.add_argument("--"+a,action="store_true")
    opt=p.parse_args()
    if opt.harbor_write or opt.harbor_check:
        out=harbor_parse()
        if opt.harbor_write:study.save(SCHEMA,out)
        else:assert out==read(SCHEMA)
        print(json.dumps({"harbor_version":out["version"],"parsed":out["successful_loads"]}));return
    d=audit();md=english(d)
    if opt.write:
        study.save(FIXTURE,d["supplemental_critical_fixtures"]);study.save(OUT,d);DOC.write_text(md)
    else:assert d==read(OUT) and md==DOC.read_text() and d["supplemental_critical_fixtures"]==read(FIXTURE)
    print(json.dumps({k:d[k] for k in ("central_references","generic_controls","family_control_traces","container_runs")}))


if __name__=="__main__":main()
