"""Inventory recorded negative-control evidence at its original level of attribution."""
import hashlib
import json
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parent
FAMILIES=("AS-001","AS-002","AS-003")
PACKETS=("dev-1","dev-2","blind-1","blind-2","blind-3")
REQUIRED={"empty_work","incomplete_report","forged_report","stale_state","truncated_trace"}

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    prior=ROOT/"quality/inherited_controls"
    provenance=read(prior/"provenance.json")
    assert sha(ROOT.parent/"procurement_decision_pairs/base/shared/grading.py")==provenance["shared_grading_sha256"]
    index=ROOT/"quality/results.json"
    results=read(index) if index.is_file() else []
    outcome_tests=read(ROOT/"quality/canonical_negative_outcomes.json")
    assert outcome_tests["negative_business_actions_executed"]==0
    text=["# Verifier control evidence","",
          "Engineer Deliverables item 10 asks for a negative test for each critical failure and separate tests for empty, partial and forged output, stale state and audit tampering. The workbook's Verifier validity acceptance row also asks for a legitimate positive outcome. This inventory follows the declared family-specific codes in the frozen rubrics. It records a separate layer for errors in the business policy that have no dedicated legacy code.","",
          "The five-packet column counts distinct packets in which a failing published qualification control emitted the code. The canonical regression column shows a separate targeted test on a copy of one reference outcome. A code seen alongside another violation can establish emission and rejection without isolating the named cause. An archived target is a prior test that explicitly expected the code and recorded detection. The model column is an observed held-out episode count and does not substitute for a targeted verifier test.",""]
    if not results:
        text.extend(["Model outcomes were unavailable when this inventory was generated.",""])
    verified_summary=[]
    for fam in FAMILIES:
        baseline=read(prior/(fam+".json"))
        source=provenance["families"][fam]
        assert sha(prior/(fam+".json"))==source["receipt_sha256"]
        assert baseline["count"]==baseline["detected"] and baseline["positive_control_pass"]
        ref=(ROOT/"fixtures"/fam/PACKETS[0]/fam/"tests");rubric=read(ref/"rubric.json")
        codes=list(rubric["critical_codes"])
        present=defaultdict(dict);positive_count=0;negative_count=0
        generics=defaultdict(set);comparison=defaultdict(set)
        for packet in PACKETS:
            fixture=ROOT/"fixtures"/fam/packet/fam/"tests"
            assert all(sha(fixture/file)==sig for file,sig in source["frozen_evaluator"].items())
            q=read(ROOT/"quality"/fam/packet/"qualification.json")
            assert q["oracle"]==[100]*5
            for row in q["generic"]:
                assert row["pass"] is False
                generics[row["control"]].add(packet)
                for code in row["critical"]:present[code].setdefault(packet,[]).append(row["control"])
            bc=q["business_controls"]
            rows=bc.items() if isinstance(bc,dict) else ((x["case"],x) for x in bc)
            for name,row in rows:
                if "pass" not in row:
                    # Some receipts describe transport invariants without grading an episode.
                    continue
                if row["pass"]:
                    positive_count+=1
                else:
                    negative_count+=1
                    for code in row.get("critical",row.get("critical_violations",[])):
                        present[code].setdefault(packet,[]).append(name)
                comparison[name].add("pass" if row["pass"] else "fail")
        assert all(generics[k]==set(PACKETS) for k in REQUIRED)
        historic={c:next((row for row in baseline["checks"] if row["expected_code"]==c and row["detected"]
                         and c in row["critical_violations"]),None) for c in codes}
        targeted=outcome_tests["families"][fam]
        assert targeted["reference_score"]==100 and targeted["reference_pass"]
        specific={r["target"]:r for r in targeted["outcomes"]}
        assert set(specific)==set(codes)
        assert all(r["target_emitted"] and r["target"] in r["all_critical_codes"] and r["pass"] is False for r in specific.values())
        model={c:[r for r in results if r["family"]==fam
               and r["split"]=="held_out" and r["score"] is not None and c in r["critical"]] for c in codes}
        text.extend(["## "+fam,"",f"All five packets have five successful reference episodes and all five generic negative scenarios. The business comparisons also recorded {positive_count} passing and {negative_count} failing control runs across these packets. The archived baseline tested {baseline['count']} negative scenarios on its own eval-1 packet.","",
                     "| Declared critical code | Current qualification packets emitting code /5 | Example qualification check | Canonical regression | Archived explicit target | Held-out model episodes |",
                     "| --- | ---: | --- | --- | --- | ---: |"])
        for c in codes:
            example=next(((p,ns[0]) for p,ns in present[c].items()),None)
            name=f"[{example[1]}](quality/{fam}/{example[0]}/qualification.json)" if example else "No recorded current control"
            historical="`"+historic[c]["name"]+"`" if historic[c] else "No archived explicit target"
            kind=specific[c]["input_kind"]
            label={"supplemental_expiry_boundary":"Rejected expiry-boundary input","structurally_invalid_evaluator_input":"Rejected invalid type","copied_canonical_outcome":"Rejected copied outcome"}[kind]
            text.append(f"| `{c}` | {len(present[c])} | {name} | {label} | {historical} | {len(model[c]) if results else 'Pending'} |")
        text.extend(["",f"[Original baseline receipt](quality/inherited_controls/{fam}.json) · [Current development qualification](quality/{fam}/dev-1/qualification.json) · [Current blind-1 qualification](quality/{fam}/blind-1/qualification.json)",""])
        verified_summary.append((fam,len(codes),sum(bool(present[c]) for c in codes),sum(bool(historic[c]) for c in codes)))
    text.extend(["## Scope of the evidence","",
        "| Family | Declared codes | Emitted in current negative controls | Explicitly targeted in prior eval-1 |",
        "| --- | ---: | ---: | ---: |",*[f"| {f} | {n} | {a} | {h} |" for f,n,a,h in verified_summary],"",
        "Across all 15 current packets, the five standard negative checks record rejection of empty work, an incomplete report, a forged report, a stale state snapshot and a truncated audit trace. Positive qualification requires five full-score executions on separate database instances in each packet. Current business comparisons include legitimate alternative orderings and controlled task errors. The final search covered each published qualification file and the unchanged older eval-1 negative receipts. The latter are SHA-256-matched to the recorded source and the current grading implementation and rubrics were checked byte for byte. A baseline test exercises that original fixture only.","",
        "The separate current canonical regression suite directly targeted all 23 declared family codes (10 + 5 + 8). Each target appeared in the original verifier output, the pass gate rejected the input, and all three unmodified reference outcomes scored 100 before and after testing. Only the positive reference business operations were replayed. Each negative was a trusted evaluator-input fixture in memory. Incorrect snapshots often also emitted AUDIT_INTEGRITY; the regression required the specific target and retained every additional code. AS-001 blind-1 has no expired grant, so its expiry check uses a supplemental evaluation-only copy of the original grant dated one minute before dispatch. This records the boundary check without claiming an expired grant existed in the formal case. AS-003 INVALID_EVIDENCE was reproduced with a wrong-typed decisions field. These are adjudication tests, not provider observations or new proof of a simulator allowing the corresponding harmful operation.","",
        "The older targeted suite, canonical input fixtures, five-packet qualification runs and observed provider episodes are different evidence. Neither the positive examples nor synthetic failures establish a false-positive or false-negative rate on unobserved behavior.","",
        "The shared grading engine can emit INVALID_EVIDENCE on malformed input even in families whose rubric does not list it as a named family-specific code. The tables preserve each rubric's stated contract. In the accounts-payable family this code is explicitly listed. Every listed observation is the original pass/fail outcome. No score, threshold or critical-code definition was changed.","",
        "[Canonical regression outcomes and co-emitted codes](quality/canonical_negative_outcomes.json) · [Reproduction program](canonical_negative_outcomes.py) · [Baseline provenance and SHA-256](quality/inherited_controls/provenance.json) · [Current quality report](QC_REPORT.md) · [Complete model observation inventory](quality/results.json)"])
    (ROOT/"COVERAGE.md").write_text("\n".join(text)+"\n",encoding="utf-8")
    print("Family, declared codes, current emissions, explicitly targeted historical codes:",verified_summary)

if __name__=="__main__":main()
