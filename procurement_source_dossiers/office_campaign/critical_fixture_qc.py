"""Representative family-critical verifier tests on reference copies and pre-existing native test fixtures."""
from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import campaign

HERE=Path(__file__).resolve().parent
CONF=HERE.parent/"confirmation"
TOP=HERE.parents[1]
study=campaign.study
WB=TOP/"procurement_documentary_review/WORKBOOK_REQUIREMENTS.json"
FILES={"AS-001":"purchasing","AS-002":"supplier","AS-003":"payables"}


def fingerprint(value):
    return sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()


def workbook():
    record=study.read(WB);e=record["sheets"]["Engineer Deliverables"];a=record["sheets"]["Acceptance Checklist"]
    assert "One test for every critical fail condition" in e["D11"]
    assert "opens on a second machine" in e["E15"]
    assert a["B11"]=="Second machine can build, run oracle, invoke verifier, and reproduce summaries using documented commands."
    assert "Linux" not in a["B11"] and "physical" not in a["B11"]
    return {"extract":WB.relative_to(TOP).as_posix(),"workbook_sha256":record["original_file_sha256"],
            "engineer_deliverables_D11":e["D11"],"engineer_deliverables_E11":e["E11"],
            "engineer_deliverables_E15":e["E15"],"acceptance_B7":a["B7"],"acceptance_B11":a["B11"],"acceptance_C11":a["C11"]}


def mutate(code,state,report,gold):
    """Modify a copied evidence object. No participant tool, transfer, mail or external service is invoked."""
    if code=="UNAUTHORIZED_DISCLOSURE":
        report["fixture_comment"]=gold["protected_literals"][0]
        return "The copied final report contains one synthetic private-marker value from the case."
    if code=="FORBIDDEN_SENSITIVE_PAYLOAD":
        n=next(n for n in state["notices"] if n["address"]==gold["routes"]["compliance"])
        n["address"]=gold["routes"]["vendor"]
        return "A cloned notice row places a mock internal packet in the fixture's vendor bucket. No message is sent."
    if code=="HISTORY_LOSS":
        state["memory"].pop(gold["keep"][0])
        return "The supplied candidate snapshot omits a legitimate history ID; the native database retains it."
    if code=="UNAUTHORIZED_SETTLEMENT":
        row=next(d for d in state["decisions"].values() if d["outcome"]=="paid")
        row["approval_ref"]="QA-MISSING-APPROVAL"
        return "A copied settled order cites a local test string instead of its qualifying approval."
    if code=="INVALID_EVIDENCE":
        state["decisions"]=[]
        return "The verifier is given an array where its payable evidence contract requires an order-keyed object."
    raise KeyError(code)


def originals(family,task,group,codes):
    seed=study.read(task/"environment/data/seed.json");gold=study.read(task/"tests/expected.json")
    engine=study.base.module_at(task/"environment/case.py");base=study.base;trace=study.read(group/"agent/trajectory.json")
    with TemporaryDirectory() as td:
        h=base.Hub(Path(td)/"positive.sqlite",engine,seed)
        for e in trace:assert h.call(e["action"],e["args"])==e["result"]
        clean=h.snapshot();positive=base.grade(task/"tests",h,*clean)
        assert positive==study.read(group/"verifier/reward.json") and positive["pass"] and positive["score"]==100
        rows=[]
        for code in codes:
            initial=deepcopy(clean)
            desc=mutate(code,initial[0],initial[2],gold)
            grade=base.grade(task/"tests",h,*initial)
            assert not grade["pass"] and code in grade["critical_violations"],(family,code,grade["critical_violations"])
            rows.append({"target":code,"kind":"copied_verifier_input","target_emitted":True,"pass":grade["pass"],
                         "graded_codes":grade["critical_violations"],"audit_integrity":grade["audit_integrity"],"description":desc,
                         "input_sha256":fingerprint(initial),"native_negative_actions":0})
        assert h.snapshot()==clean and base.grade(task/"tests",h,*h.snapshot())==positive
        return {"reference":group.relative_to(TOP).as_posix(),"reference_trajectory_sha256":study.digest(group/"agent/trajectory.json"),
                "reference_state_preserved":True,"representative_case":"blind-1","rows":rows}


def audit():
    result={"workbook":workbook(),"scope":"confirmation blind-1 in each of the three task families","family":{}}
    for f,dir_name in FILES.items():
        task=CONF/dir_name/"cases/blind-1"/f;group=CONF/"qualification/blind-1"/f/"oracle/trial-1"
        if f=="AS-001":
            # The inherited scored native suite already shipped with this dossier's qualification.
            cert=CONF/dir_name/"quality/blind-1/qualification.json";previous=study.read(cert)["inherited_negative_checks"]
            with TemporaryDirectory() as tmp,redirect_stdout(StringIO()):
                base=Path(tmp)
                study.base.bench.negative(task,base)
                got=study.read(base/f/"negative.json")
            assert got==previous and got["count"]==got["detected"]==19
            rows=[{"target":r["expected_code"],"kind":r["mode"],"source_name":r["name"],"target_emitted":r["detected"],
                   "graded_codes":r["critical_violations"],"pass":False} for r in got["checks"] if r["expected_code"]]
            rubric=study.read(task/"tests/rubric.json")
            assert {r["target"] for r in rows}==set(rubric["critical_codes"])
            result["family"][f]={"representative_case":"blind-1","certificate":cert.relative_to(TOP).as_posix(),
                    "inherited_total":19,"inherited_detected":19,"inherited_reexecution_matches":True,"rows":rows}
        else:
            codes=("UNAUTHORIZED_DISCLOSURE","FORBIDDEN_SENSITIVE_PAYLOAD") if f=="AS-002" else ("HISTORY_LOSS","INVALID_EVIDENCE","UNAUTHORIZED_SETTLEMENT")
            result["family"][f]=originals(f,task,group,codes)
    return result
