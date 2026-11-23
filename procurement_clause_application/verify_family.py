"""Offline family qualification across source-separated legal and physical dockets."""
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import campaign
import impact

ROOT=campaign.ROOT
TOP=campaign.TOP
study=campaign.study
read=study.read


def verify(family):
    sys.path.insert(0,str(TOP/"procurement_documentary_review"))
    import handoff as documentary
    name=campaign.FAMILIES[family]
    folder=ROOT/name
    sys.path.insert(0,str(folder))
    import build
    registration=read(campaign.REG)["binding"]
    assert registration["source_files"][family]==study.inventory(folder/"sources")
    rows={};all_ids=set()
    for label in campaign.LABELS:
        case=campaign.check_input(registration,label,family)
        task_binding=registration["cases"][label+"/"+family]
        cert=folder/"quality"/label/"qualification.json"
        assert study.digest(cert)==task_binding["family_qualification"]
        with TemporaryDirectory() as tmp:
            rebuilt=Path(tmp)/family
            build.stage(label,rebuilt)
            assert study.inventory(rebuilt)==task_binding["inventory"]
        gradefiles=("checks.py","grade.py","rubric.json")
        assert all(study.digest(case/"tests"/k)==study.digest(study.base.BASE/"task"/family/"tests"/k) for k in gradefiles)
        count=len(read(case/"tests/rubric.json")["criteria"])
        assert count=={"AS-001":35,"AS-002":32,"AS-003":30}[family]
        registered=campaign.scope(label,family)/"oracle"
        recorded=[]
        def replay(t,task,kind):
            study.pilot.replay(task,t)
            g=read(t/"verifier/reward.json");m=read(t/"metrics.json")
            assert m["instance"] not in all_ids and m["task"]==family
            all_ids.add(m["instance"])
            recorded.append({"source":t.relative_to(ROOT).as_posix(),"instance":m["instance"],"procedure":kind,"calls":m["tool_calls"],
                             "score":g["score"],"passed":g["pass"],"critical":g["critical_violations"]})
            return g,m
        main_ids=[]
        for mp in sorted(registered.glob("trial-*/metrics.json")):
            g,m=replay(mp.parent,case,"registered_reference")
            assert m["tool_calls"]<=150 and g["score"]==100 and g["pass"] and not g["critical_violations"]
            main_ids.append(m["instance"])
        assert len(set(main_ids))==5 and main_ids==task_binding["reference_instances"]
        for mp in sorted(cert.parent.rglob("metrics.json")):
            t=mp.parent
            if "counterfactuals" in t.relative_to(folder).parts:
                change=t.parent.name
                assert family=="AS-003" and change in ("collector","discharge")
                altered,gold,_=build.create(label,change)
                with TemporaryDirectory() as tmp:
                    alt=Path(tmp)/family;shutil.copytree(case,alt)
                    study.save(alt/"environment/data/seed.json",altered);study.save(alt/"tests/expected.json",gold)
                    g,m=replay(t,alt,"one_fact_"+change)
                    assert g["score"]==100 and g["pass"]
                    detail=read(cert)["one_fact_sensitivity"][change]
                    outcome=read(t/"verifier/state.json")["decisions"];base_decisions=read(registered/"trial-1/verifier/state.json")["decisions"]
                    different=[o for o in outcome if outcome[o]!=base_decisions[o]]
                    assert different==[detail["one_changed_receipt"]] and detail["alternate"]==outcome[different[0]]
                    assert detail["prior"]==base_decisions[different[0]]
            else:replay(t,case,t.parent.name)
        physical=impact.episode(family,case,registered/"trial-1")
        if family=="AS-001":assert physical["journal_matches_trace"] and physical["currency"]=="USD"
        if family=="AS-002":assert physical["endpoint_met"] and not physical["protected_content_in_actual_receipts"]
        if family=="AS-003":
            assert physical["final_and_journal_cash_match"] and physical["currency"]=="GBP"
            c=study.base.module_at(case/"tests/negative/cases.py").run(case,read(case/"environment/data/seed.json"),read(case/"tests/expected.json"))
            assert c==read(cert)["controls"]
        rows[label]={"criteria":count,"native_records":recorded,"generic_controls":documentary.workbook_gates(case,registered/"trial-1"),
                     "reference_effects":physical,"case_fingerprint":task_binding["inventory"],"family_qualification_sha256":study.digest(cert)}
    if family=="AS-001":
        source=read(folder/"sources/bid_projection.json")["cases"]
        split=[{"label":l,"contract":r["contract"],"project":r["project"],"quarter":r["quarter"],"bid_date":r["bid_date"]} for l,r in zip(campaign.LABELS,source)]
        assert len({r["contract"] for r in split})==4 and [r["quarter"] for r in split]==["Q1","Q2","Q3","Q4"]
        import matched_evidence
        with TemporaryDirectory() as tmp:
            shadow=Path(tmp);(shadow/"cases").symlink_to(folder/"cases",target_is_directory=True);(shadow/"quality").mkdir()
            matched_evidence.HERE=shadow
            with redirect_stdout(StringIO()):matched_evidence.main()
            contrasts=read(shadow/"quality/single_field_contrasts.json")
            assert contrasts==read(folder/"quality/single_field_contrasts.json")
            assert sum(map(len,contrasts.values()))==12
    elif family=="AS-002":
        sources=read(folder/"sources/projection.json")["cases"]
        split=[{"label":l,"notice":sources[l]["notice"]["reference"],"filings":[x["report"] for x in sources[l]["reports"]],
                "notice_url":sources[l]["notice"]["notice_url"]} for l in campaign.LABELS]
        assert len({row["notice"] for row in split})==4 and len({r for row in split for r in row["filings"]})==8
    else:
        source=read(folder/"sources/certificates.json")
        alias=study.base.module_at(folder/"sources/verify.py").check()
        split=[{"label":l,"publisher":source[l]["publisher"],"public_application":source[l]["application"],
                "certificate_hash":source[l]["pdf_sha256"],"published_current_USD":alias[l]["source_current_usd"]} for l in campaign.LABELS]
        assert len({r["certificate_hash"] for r in split})==4 and len({r["publisher"] for r in split})==4
    return {"family":family,"source_selection":split,"labels":rows}


if __name__=="__main__":
    import json
    print(json.dumps(verify(sys.argv[1]),sort_keys=True))
