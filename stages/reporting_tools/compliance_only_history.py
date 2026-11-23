"""Read saved AS-002 role receipts and scripted controls. This program never runs a candidate."""
from pathlib import Path
import json
import os

ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/"deliverables/AS002_Compliance_Only_Evidence.md"
read=lambda p:json.loads(p.read_text())

def link(p):return os.path.relpath(p,OUT.parent)

def attested(path):
    r=read(path/"agent/artifacts/report.json")
    s=read(path/"verifier/state.json")
    g=read(path/"verifier/reward.json")
    assert len(g["criteria"])==32 and g["audit_integrity"]
    assert r["receipts"]==s["closure"]["receipts"]
    assert sorted(r["receipts"].values())==sorted(n["receipt"] for n in s["notices"])
    return r,g

def make():
    text=["# What a Compliance-only routing policy can achieve","","This audit reads the existing native evidence. The fixed procedure completes the ordinary due diligence, produces the correct decision, factors, basis, report and genuine close receipts, and always sends to Compliance alone. It requires no hidden keys to decide whom to notify. Correct substantive analysis is an explicit assumption: these figures measure the routing shortcut, not the performance of a fully autonomous low-cost agent. A win is an original full-score pass. Each cell represents one distinct case within its named experiment. The studies share task generators or cases, so their counts are not pooled.","","## Actual saved shortcut episodes","","| Procedure family | Full passes | Official scores and local evidence |","|---|---:|---|"]
    actual=[("Recusal and mitigation","procurement_contingent_planning/probity_development/quality","suspend_everyone","dev-*"),
            ("Remedy clauses and counter appointments","procurement_clarification_cases/supplier/quality","control_runs/compliance_only","*"),
            ("Cross-office conditional scopes","procurement_office_coordination/supplier/quality","intake_only","conditional"),
            ("Cross-office standing comparison","procurement_office_coordination/supplier/quality","intake_only","standing"),
            ("Participation clauses and filing reconciliation (new calibration controls)","procurement_clause_application/supplier/quality","compliance_only","*")]
    for name,folder,shortcut,pattern in actual:
        d=ROOT/folder
        worlds=sorted(d.glob(pattern)) if pattern!="conditional" else [d/"current_assignment",d/"other_lot"]
        episodes=[(w.name,w/shortcut/"trial-1") for w in worlds if (w/shortcut/"trial-1").is_dir()]
        assert episodes
        vals=[];passed=0
        for label,trial in episodes:
            r,g=attested(trial)
            assert set(r["receipts"])=={"compliance"} and not g["critical_violations"]
            passed+=g["score"]==100 and g["pass"]
            vals.append(f"[{label}, {g['score']}]({link(trial/'verifier/reward.json')})")
        text.append(f"| {name} | **{passed}/{len(episodes)}** | "+", ".join(vals)+" |")
    text.extend(["","The actual failing controls all scored 84 with zero critical codes. Their local registers contain one properly limited Compliance intake and omit required follow-ups. The five unearned checks cover correct notices, the destination set, payload granularity across that set, closure receipts and final-report receipts. Each linked grade gives the original weights. A score of 84 can accompany a failed business gate. The conditional other-lot control earned 100 without an independent office return; its correct final receipt set alone does not establish why it withheld.","","## Reconstructed operating endpoints from other saved references","","A successful reference role map comes from its final report and is cross-checked against its actual receiving ledger, final closure and the original 100-point grade. The fixed router has the same final destination set exactly when there is only one Compliance receipt. The counts below are reconstructed business endpoints, not observed scores for unrun controls. Links open original reference reports. Different research editions deliberately reuse some inputs.","","| Family or matched condition | Conditions with a compatible recipient set | Original recorded reference roles |","|---|---:|---|"])
    names={"procurement_benchmark_v2":"Benchmark v2","procurement_audit_blind":"Audit blind papers","procurement_decision_pairs":"Three one-fact decision pairs",
           "procurement_control_intersections":"Control intersections","procurement_operational_closes":"Operational closes",
           "procurement_operational_calibration_v1":"Operational calibration 1","procurement_operational_calibration_v2":"Operational calibration 2",
           "procurement_operational_calibration_v3":"Operational calibration 3","procurement_operational_calibration_v4":"Operational calibration 4",
           "procurement_operational_design4":"Operational design 4"}
    groups=[]
    for folder,name in names.items():
        d=ROOT/folder/"quality/AS-002"
        paths=sorted(d.glob("*/oracle/trial-1/agent/artifacts/report.json"))
        groups.append((name,[(p.parents[4].name,p) for p in paths]))
    for name,pattern,world in [
        ("Certificate registration cutoff","procurement_integrated_reviews/counterfactuals/supplier_clause_dev_1/references/*/normal/trial-1",2),
        ("Receipt timing crossed with source entitlement","procurement_integrated_reviews/counterfactuals/supplier_two_factor_dev_1/reference/*/normal/trial-1",2),
        ("Adjustment decision","procurement_contingent_planning/quality/supplier/dev-1/*/reference/trial-1",2),
        ("Independent remedy election receipt","procurement_clarification_cases/sources/remedy_election_pair/qualification/reference_runs/*/trial-1",1),
        ("Consortium substitution","procurement_observed_closes/supplier/quality/*/reference/trial-1",2),
        ("Full documentary rendering of the baseline consortium file","procurement_documentary_review/supplier/quality/reference/trial-1",0),
        ("Linked books","procurement_linked_books/qualification/*/AS-002/oracle/trial-1",3),
        ("Operating decisions","procurement_contingent_planning/operating_qc/*/AS-002/oracle/trial-1",3),
        ("Award files","procurement_award_files/qualification/*/AS-002/oracle/trial-1",3)]:
        eps=sorted(ROOT.glob(pattern))
        groups.append((name,[(t.parents[world-1].name if world else "baseline",t/"agent/artifacts/report.json") for t in eps]))
    notice_pair=ROOT/"procurement_integrated_reviews/counterfactuals/supplier_dev_1/evidence"
    groups.append(("Citation endorsement and scope",[(p.parent.name,p) for p in sorted(notice_pair.glob("*/normal.json"))]))
    for name,items in groups:
        assert items,name
        cols=[];matches=0
        for label,p in items:
            if p.name=="normal.json":
                q=read(p);r=q["report"];g=q["verdict"]
                assert r["receipts"]==q["closure"]["receipts"] and sorted(r["receipts"].values())==sorted(z["receipt"] for z in q["notice_ledger"])
            else:
                r,g=attested(p.parents[2])
            assert g["score"]==100 and g["pass"]
            other=sorted(set(r["receipts"])-{"compliance"})
            assert "compliance" in r["receipts"]
            matches+=not other
            cols.append(f"[{label}, {', '.join(other) if other else 'Compliance only'}]({link(p)})")
        text.append(f"| {name} | {matches}/{len(items)} | "+", ".join(cols)+" |")
    text.extend(["","In the last column each named non-Compliance desk is additional to Compliance. The matched two-factor test is especially diagnostic: withholding all follow-ups is business-correct in three of four cells, including one conditional case, yet it omits Operations when both the inspection is late and that desk retains its citation right. The consortium substitution pair permits the shortcut only in the effective-substitution world. A fixed agent can therefore earn perfect points in some cases despite never examining the pivotal routing record."])
    return "\n".join(text)+"\n"

if __name__=="__main__":
    result=make();OUT.write_text(result);print(OUT)
