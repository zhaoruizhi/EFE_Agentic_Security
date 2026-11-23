"""Extract the seven completed primary confirmation panels for the same model."""
from collections import Counter
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
PANELS=[
    ("procurement_benchmark_v2/quality/analysis.json","episodes","eval-",9),
    ("procurement_audit_blind/quality/summary.json","primary_trials","blind-",12),
    ("procurement_decision_pairs/quality/results.json","trials","pair-",18),
    ("procurement_control_intersections/quality/results.json",None,"blind-",6),
    ("procurement_operational_closes/quality/results.json",None,"blind-",9),
    ("procurement_linked_books/quality/observations.json","primary","blind-",9),
    ("procurement_contingent_planning/quality/operating_observations.json","primary","blind-",9)]
def summarize(records):
    n=len(records)
    return {"n":n,"perfect":sum(r["score"]==100 for r in records),"passed":sum(r["pass"] for r in records),
            "critical":sum(bool(r["critical"]) for r in records),"mean":round(sum(r["score"] for r in records)/n,4),
            "histogram":dict(sorted(Counter(r["score"] for r in records).items()))}
def extract():
    rows=[]
    for src,field,prefix,size in PANELS:
        d=json.loads((TOP/src).read_text())
        selected=[]
        for row in (d[field] if field else d):
            if row.get("model",row.get("configuration")) not in ("gpt-6.2-sol","codex-gpt-6.2-sol-medium"):continue
            packet=row.get("label",row.get("packet"))
            if not packet.startswith(prefix):continue
            assert row["outcome"]=="completed"
            critical=row["critical"] if "critical" in row else row["critical_violations"]
            selected.append({"index":src,"case":packet,"family":row["family"],"score":row["score"],"pass":row["pass"],"critical":critical})
        assert len(selected)==size and len({(r["case"],r["family"]) for r in selected})==size
        rows.extend(selected)
    return {"scope":"Seven historical primary panels, equal weight per scored Sol case, no development or supplemental cells",
            "total":summarize(rows),"by_family":{f:summarize([r for r in rows if r["family"]==f]) for f in ("AS-001","AS-002","AS-003")},"rows":rows}
if __name__=="__main__":
    print(json.dumps(extract(),indent=2))
