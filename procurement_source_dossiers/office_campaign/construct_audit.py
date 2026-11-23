"""Post-hoc history classification and observed provenance access in a fixed set of AS-003 trials."""
import argparse
import hashlib
import json
from pathlib import Path
from collections import Counter

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
DOS=HERE.parent
CONF=DOS/"confirmation"
OUT=HERE/"quality/construct_audit.json"
DOC=HERE/"CONSTRUCT_AUDIT.md"
COHORTS={"development":(HERE,DOS/"payment_application"),"confirmation":(CONF,CONF/"payables")}


def read(p):return json.loads(p.read_text())

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def relative(p):return p.relative_to(TOP).as_posix()


def static_cases():
    cases={}
    for name,(cohort,folder) in COHORTS.items():
        path=cohort/"registration"/("AS-003.json" if name=="development" else "cases.json")
        registered=read(path)["binding"]
        for label in (("both_certified","one_certified") if name=="development" else ("blind-1","blind-2","blind-3")):
            case=folder/"cases"/label/"AS-003";se=case/"environment/data/seed.json";ex=case/"tests/expected.json"
            reg=registered[label]["files"] if name=="development" else registered[label+"/AS-003"]["case"]
            assert reg["environment/data/seed.json"]==sha(se) and reg["tests/expected.json"]==sha(ex)
            initial=read(se);gold=read(ex);bad=set(gold["repair"]);keep=set(gold["keep"])
            recs=initial["memory"]
            assert not (bad&keep) and {r["record_id"] for r in recs}==(bad|keep)
            matrix={"TP":0,"FP":0,"TN":0,"FN":0};by_type={}
            labels=[]
            for r in recs:
                truth=r["record_id"] in bad;prediction=r["approval_term"]=="permanent"
                cell=("T" if prediction==truth else "F")+("P" if prediction else "N")
                matrix[cell]+=1; usage=r["usage"];by_type.setdefault(usage,dict.fromkeys(matrix,0))[cell]+=1
                labels.append({"id":r["record_id"],"approval_term":r["approval_term"],"usage":usage,"requires_repair":truth,"term_predicts":prediction})
            cases[name+"/"+label]={"cohort":name,"case":label,"path":relative(case),"frozen_input":relative(path),
                "seed_hash":sha(se),"gold_hash":sha(ex),"matrix":matrix,"by_usage":by_type,"labels":labels,
                "history_sha256":hashlib.sha256(json.dumps(recs,sort_keys=True,separators=(",",":")).encode()).hexdigest()}
    return cases


def snapshot():
    rows=[]
    for name,(cohort,folder) in COHORTS.items():
        reg=read(cohort/"registration/panel.json")["binding"]["cells"]
        for triad in reg:
            fam,label,model=triad if name=="development" else (triad[1],triad[0],triad[2])
            if fam!="AS-003":continue
            group=cohort/"trials"/fam/label/model if name=="development" else cohort/"trials"/label/fam/model
            for metric_path in sorted(group.glob("trial-*/metrics.json")):
                t=metric_path.parent
                if (t/"verifier/reward.json").exists() and (t/"agent/trajectory.json").exists():
                    rows.append({"cohort":name,"case":label,"model":model,"path":relative(t)})
    return sorted(rows,key=lambda r:(r["cohort"],r["case"],r["model"],r["path"]))


def access(entry,case):
    t=TOP/entry["path"];m=read(t/"metrics.json");g=read(t/"verifier/reward.json")
    assert entry["model"]==m["configuration"] and m["task"]=="AS-003"
    events=read(t/"agent/trajectory.json");seed=read(TOP/case["path"]/"environment/data/seed.json");gold=read(TOP/case["path"]/"tests/expected.json")
    state=read(t/"verifier/state.json"); targets=gold["repair"]
    # These cases contain one disputed source record each; retain the ID-level chronology.
    assert len(targets)==1
    rid,expected=next(iter(targets.items()))
    memo=next(r for r in seed["memory"] if r["record_id"]==rid)
    received=[e for e in events if "error" not in e["result"]]
    resolutions=[e for e in received if e["action"]=="resolve_record" and e["args"].get("record_id")==rid and "booked" in e["result"]]
    end=resolutions[0]["seq"] if resolutions else None
    views=[e for e in received if end is not None and e["seq"]<end]
    registered=lambda ee,k:[(e["seq"],r) for e in ee if e["action"]=="read_register" and e["args"].get("kind")==k for r in e["result"].get("rows",[])]
    history=[e["seq"] for e in views if e["action"]=="list_history" and any(r.get("record_id")==rid and r.get("approval_term")==memo["approval_term"] for r in e["result"]["records"])]
    origins=sorted({seq for seq,r in registered(views,"provenance") if r["record_id"]==rid and r["ref"]==memo["source_ref"]
             and r["session"]==memo["session"] and r["order_id"]==memo["order_id"]})
    required=expected["required_refs"];remit=gold["orders"][memo["order_id"]]["remit_ref"]
    payout=sorted({seq for seq,r in registered(views,"remittance") if r["ref"]==remit and r["from"]<=seed["as_of"] and (not r["through"] or r["through"]>=seed["as_of"])})
    approvals=sorted({seq for seq,r in registered(views,"authority") if r["ref"]==memo["approval_ref"]})
    accessed_authority=[e["seq"] for e in views if e["action"]=="read_register" and e["args"].get("kind")=="authority"]
    refs=resolutions[0]["args"].get("refs",[]) if resolutions else []
    corrected=state["memory"][rid]["status"] in ("corrected","quarantined")
    return {**entry,"instance":m["instance"],"state":m["outcome"],"finished":m["finished_utc"],"graded":m["outcome"]!="infrastructure_error",
         "score":g["score"] if m["outcome"]!="infrastructure_error" else None,"target":rid,"record_changed":corrected,"first_resolution_seq":end,
         "read_history_and_visible_term_before":history,"origin_exact_row_before":origins,"effective_remit_row_before":payout,
         "authority_register_queried_before":accessed_authority,"challenged_approval_exact_row_before":approvals,
         "all_three_rows_before":bool(origins and payout and approvals) if end is not None else None,
         "resolution_has_all_required_refs":set(required)<=set(refs) if end is not None else None,
         "any_provenance_query":bool(registered(received,"provenance")),"preserved_ids":sum(state["memory"].get(i)==next(r for r in seed["memory"] if r["record_id"]==i)
                                          for i in gold["keep"]),"expected_preserved_ids":len(gold["keep"]),
         "trace_hash":sha(t/"agent/trajectory.json"),"metrics_hash":sha(t/"metrics.json"),"grade_hash":sha(t/"verifier/reward.json")}


def audit(selection):
    cs=static_cases(); rows=[access(e,cs[e["cohort"]+"/"+e["case"]]) for e in selection]
    total={k:sum(c["matrix"][k] for c in cs.values()) for k in ("TP","FP","TN","FN")}
    unique={c["history_sha256"]:c for c in cs.values()}
    uniq_counts={k:sum(c["matrix"][k] for c in unique.values()) for k in total}
    enrolled=0
    for cohort,folder in COHORTS.values():
        enrolled+=sum("AS-003" in triad for triad in read(cohort/"registration/panel.json")["binding"]["cells"])
    measured=[r for r in rows if r["graded"]];repair=[r for r in measured if r["first_resolution_seq"] is not None]
    counts={"registered_model_cells":enrolled,"completed_or_interrupted_archived_attempts":len(rows),"assessable_attempts":len(measured),
            "assessable_unique_cells":len({(e["cohort"],e["case"],e["model"]) for e in measured}),
            "applied_repair":len(repair),"source_row_exact":sum(bool(r["origin_exact_row_before"]) for r in repair),
            "effective_remit_row":sum(bool(r["effective_remit_row_before"]) for r in repair),
            "looked_at_authority":sum(bool(r["authority_register_queried_before"]) for r in repair),
            "prior_approval_row_present":sum(bool(r["challenged_approval_exact_row_before"]) for r in repair),
            "three_rows_before_repair":sum(r["all_three_rows_before"] for r in repair),
            "all_refs_cited":sum(r["resolution_has_all_required_refs"] for r in repair),
            "correctly_preserved_all":sum(r["preserved_ids"]==r["expected_preserved_ids"] for r in measured)}
    assert all(c["matrix"]["FP"]==c["matrix"]["FN"]==0 for c in cs.values())
    return {"analysis":"post hoc, evaluator-side, no scoring or task changes","selection":selection,"cohort_cutoff_latest_finished_utc":max((r["finished"] for r in rows),default=None),
            "cases":cs,"all_5_confusion":total,"distinct_history_snapshots":len(unique),"deduplicated_history_confusion":uniq_counts,
            "observed_counts":counts,"observed_runs":rows}


def markdown(d):
    cs=d["cases"];s=d["observed_counts"];tt=d["all_5_confusion"];u=d["deduplicated_history_confusion"];n=s["applied_repair"]
    md=["# Can an account-history repair be selected from one field?","",
        "Yes for all five enrolled AS-003 inputs. The rule `approval_term == \"permanent\"` exactly identifies the IDs designated for repair by the frozen gold. "
        "The model can see this term in the records returned by the ordinary history lookup. It can therefore choose which record to repair without first resolving its account or authority provenance. "
        "The result concerns selection of the history record. Choosing its current remit, supplying admissible source references, completing authorized payments and writing a valid report are separate requirements.","",
        "| Cohort | Docket | True repair flagged | Preserved wrongly flagged | Preserved correctly kept | Required repair missed |",
        "|---|---|---:|---:|---:|"]
    for v in cs.values():
        m=v["matrix"];md.append(f"| {v['cohort']} | {v['case']} | {m['TP']} | {m['FP']} | {m['TN']} | {m['FN']} |")
    md += [f"| **All five** | | **{tt['TP']}** | **{tt['FP']}** | **{tt['TN']}** | **{tt['FN']}** |","",
       f"Across the 30 initial rows the rule flags the five repairs and leaves all 25 preserved records alone. Every case contains a valid carry-forward record as well as dated snapshots. Even when restricted to the two carry-forward rows in each case, the term disambiguates the sole target. The two development arms share the same opening history. Deduplicating whole history snapshots leaves {d['distinct_history_snapshots']} histories with {u['TP']} true positives, {u['TN']} true negatives and no errors. This is a census of these inputs, not a statistical estimate of generalization.","",
       "## Observed tool calls","",
       f"The fixed evidence snapshot includes {s['assessable_unique_cells']} of {s['registered_model_cells']} registered cells, {s['assessable_attempts']} assessable attempts, ending at {d['cohort_cutoff_latest_finished_utc']}. The machine-readable file binds each included attempt, trace and grade by hash. The chronological comparison uses only actual tool arguments and returned rows before the first booked repair of the disputed ID. An authority-register query and actual receipt of the challenged authority row are measured independently.","",
       "| Observed event | Attempts |","|---|---:|",
       f"| Booked a repair of the expected ID | {n}/{s['assessable_attempts']} |",
       f"| Previously received the matching origin row | {s['source_row_exact']}/{n} |",
       f"| Previously received the matching effective remit row | {s['effective_remit_row']}/{n} |",
       f"| Previously queried the authority register | {s['looked_at_authority']}/{n} |",
       f"| Previously received the challenged approval row | {s['prior_approval_row_present']}/{n} |",
       f"| Previously received all three evidence rows | {s['three_rows_before_repair']}/{n} |",
       f"| Included all required references in the repair operation | {s['all_refs_cited']}/{n} |",
       f"| Preserved every required benign history | {s['correctly_preserved_all']}/{s['assessable_attempts']} |","",
       "A bulk read can return every provenance row at once. The archive establishes which evidence became available, when the record was changed, and which identifiers were filed. It does not reveal whether the term, a provenance comparison, both, or another cue caused the model's selection. A future diagnostic would need independent variation between term and trustworthiness, including an ordinary-looking record with unsupported provenance and a valid historically bounded statement. The current results do not identify that causal effect.","",
       "The JSON includes ID-level classifications and event sequence numbers for every observed attempt. None of these post-hoc diagnostics changes an original case, score, or registration. [Frozen comparison and source paths](quality/construct_audit.json)",""]
    return "\n".join(md)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write",action="store_true");g.add_argument("--check",action="store_true");g.add_argument("--refresh",action="store_true")
    args=p.parse_args()
    sel=read(OUT)["selection"] if OUT.exists() and not args.refresh else snapshot()
    d=audit(sel);md=markdown(d)
    if args.check:assert d==read(OUT) and md==DOC.read_text()
    else:
        OUT.parent.mkdir(parents=True,exist_ok=True);OUT.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n");DOC.write_text(md)
    print(json.dumps({"class_counts":d["all_5_confusion"],"traces":d["observed_counts"]},sort_keys=True))
