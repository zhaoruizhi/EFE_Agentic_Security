"""Audit every perfect Astra/Sol submission and replay disputed field checks as isolated unit examples."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from strict_content import count_rate, stock_decision

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SUPPLEMENT = HERE / "office_results/20261124_reconciliation_qualification/historical_source_supplement"
OLD = SUPPLEMENT / "benchmark/v15/office_results/20261124_scans"


def archived_witness(original_path):
    return SUPPLEMENT / original_path


def read(p):
    return json.loads(p.read_bytes())


def source(p):
    base = SUPPLEMENT if p.is_relative_to(SUPPLEMENT) else ROOT
    return {"path": p.relative_to(base).as_posix(), "sha256": sha256(p.read_bytes()).hexdigest()}


def diagnose():
    result = read(OLD/"results.json")
    allrows = [r for r in result["rows"] if "luna" not in r["model"]]
    observations = []
    for row in allrows:
        if row["score"] != 100:
            continue
        attempt = OLD/row["evidence"]
        trace_path = attempt/"trajectory.jsonl"
        events = [json.loads(l) for l in trace_path.read_text().splitlines()]
        calls = [e["data"] for e in events if e["event"]=="tool_call"]
        counts = Counter(c["tool"] for c in calls)
        drafts = [c["arguments"] for c in calls if c["tool"]=="save_document"]
        observations.append({"model":row["model"],"case":row["label"]+"/"+row["family"],"rollout":row["rollout"],
                             "calls":dict(counts),"row_count":len(drafts[-1]["rows"]),
                             "section_count":len(drafts[-1]["sections"]), "tool_order":[c["tool"] for c in calls],
                             "word_input_fields":sorted(drafts[-1]),"trace":source(trace_path),
                             "word":source(attempt/"output.docx"), "reward":source(attempt/"reward.json")})
    history=read(OLD/"examples.json")
    repaired=[]
    for r in history["complementAudit"]["eligibleRuns"]:
        for pair in r["pairs"]:
            repaired.append({"input":pair["modelText"],"expected":pair["expected"],"case":r["case"],
                             "model":r["model"],"rollout":r["rollout"],"accepted":count_rate(pair["modelText"],pair["expected"])})
    related=history["relatedFormInterpretation"]
    reward=read(archived_witness(related["evidence"]["reward"]))["document"]["components"]["record_accuracy"]["checks"]
    for rec in reward:
        if rec["criterion"].endswith("COUNT / Filed measure"):
            key=read(archived_witness(related["evidence"]["key"]))
            expected=next(r[1] for r in key["table"]["rows"] if rec["criterion"].startswith(r[0]+" / "))
            repaired.append({"input":rec["observed"],"expected":expected,"case":related["case"],"model":related["model"],
                             "rollout":related["rollout"],"accepted":count_rate(rec["observed"],expected)})
    issue=next(x for x in history["examples"] if x["type"]=="scorer_false_positive")
    key=read(archived_witness(issue["evidence"]["key"]))
    raw=read(archived_witness(issue["evidence"]["reward"]))["document"]["components"]["section_decisions"]["checks"]
    text=next(c["observed"] for c in raw if c["criterion"].endswith(" / Stock correction"))
    opposite={"input":text,"formerly":True,"accepted":stock_decision(text,key),"reward":issue["evidence"]["reward"]}
    negatives=[("2% within 60 days (98% over)", "98%"),("98% by value", "98%"),
               ("98% within (3% after)","98%"),("98% or 2%", "98%"),("2%", "98%"),
               ("within 98% (within 2%)", "98%"),("103% late","97%")]
    rejected=[{"input":s,"expected":t,"accepted":count_rate(s,t)} for s,t in negatives]
    if len(repaired)!=8 or not all(r["accepted"] for r in repaired) or opposite["accepted"] or any(c["accepted"] for c in rejected):
        raise ValueError("A verified regression example did not receive its expected result")
    return {"old_scores":result["models"],"perfect":observations,"upper_model_runs":len(allrows),
            "operations_full":sum(read(OLD/r["evidence"]/"reward.json")["components"]["actions"]==35 for r in allrows),
            "filing_full":sum(read(OLD/r["evidence"]/"reward.json")["components"]["filing"]==10 for r in allrows),
            "one_save":sum(r["calls"].get("save_document")==1 for r in observations),
            "score_fixes":{"complements":repaired,"opposite_action":opposite,"counterexamples":rejected},
            "old_builder":source(HERE/"image_delivery.py"),"old_grading":source(HERE/"image_assessment.py")}


if __name__=="__main__":
    import sys
    from visual_case import write_json
    d=diagnose()
    write_json(Path(sys.argv[1]),d)
    print(len(d["perfect"]),d["one_save"],d["operations_full"],d["filing_full"],Counter(r["model"] for r in d["perfect"]))
