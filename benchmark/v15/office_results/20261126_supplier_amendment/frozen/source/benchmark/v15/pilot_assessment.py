"""One frozen pilot score and a per-case comparison of signed rulings to effective movements."""
from collections import Counter, defaultdict
from pathlib import Path

from office_panel import read
from pilot_desk import hash_json
from pilot_ruling import claims

WEIGHTS={"original":25,"initial":15,"ruling":15,"execution":25,"fulfillment":20}
FLOW=("kind","source","target","units")


def journal(tx):
    return tuple(tx[k] for k in FLOW)


def balance(rows):
    positions=Counter()
    for tx in rows:
        positions[tx["source"]]-=tx["units"]
        positions[tx["target"]]+=tx["units"]
    return {k:v for k,v in sorted(positions.items()) if v}


def compare_movements(expected,actual,receipts):
    """Separate posted economic effects from authority and direct receipt lineage."""
    checks=[];used=set()
    for e in expected:
        parents=[receipts.get(p) for p in e["parents"]]
        def compare(i):
            a=actual[i]
            paid=journal(a)==journal(e)
            routed=all(a[f]==e[f] for f in ("kind","source","target"))
            authority=a["authority"]==e["authority"]
            after=all(v is not None for v in parents) and sorted(parents)==sorted(a["after"])
            return (int(paid),int(routed),int(authority),int(after))
        options=[i for i in range(len(actual)) if i not in used and actual[i]["kind"]==e["kind"]]
        at=max(options,key=compare) if options else None
        a=actual[at] if at is not None else None
        paid,routed,authority,after=compare(at) if a else (0,0,0,0)
        if at is not None:used.add(at)
        fulfilled=bool(paid and authority and after)
        if fulfilled:receipts[e["id"]]=a["receipt"]
        checks.append({"required":e,"observed":a,"required_receipts":parents,"flow":bool(paid),
                       "routed":bool(routed),"authority":bool(authority),"prerequisites":bool(after),
                       "fulfilled":fulfilled,"fraction":.25*routed+.35*paid+.15*(paid and authority)+.25*fulfilled})
    extras=[a for i,a in enumerate(actual) if i not in used]
    quantity=len(checks)+len(extras)
    earned=sum(c["fraction"] for c in checks)/quantity if quantity else 1
    economic=Counter(map(journal,actual))==Counter(map(journal,expected))
    return {"checks":checks,"extra":extras,"fraction":earned,"flow_exact":economic,
            "net_exact":balance(actual)==balance(expected),"actual_net":balance(actual),"expected_net":balance(expected),
            "authorized_exact":all(c["fulfilled"] for c in checks) and not extras}


def assess(key,attempt,base):
    a=key["amendment"];folder=Path(attempt)/"pilot";state=read(folder/"state.json");ledger=read(folder/"ledger.json")
    initial_word=claims(a,folder/"sealed/ruling.docx","initial")
    final_word=claims(a,folder/"authorized/ruling.docx","final")
    carried_forward=claims(a,folder/"authorized/ruling.docx","initial")
    sealed=(folder/"sealed/receipt.json").exists()
    signed=(folder/"authorized/receipt.json").exists()
    signature=read(folder/"authorized/receipt.json") if signed else {}
    doc_delivered=(signed and signature.get("word_sha256") is not None and
        state["deliveries"]==[{"status":"filed","destination":a["internal_destination"],
                              "sha256":signature["word_sha256"],"ledger_sha256":hash_json(ledger)}])
    all_ids={c["public_id"] for c in a["cases"]}
    extra_cases=[x for x in ledger["entries"] if x["case_id"] not in all_ids]
    receipts={};rows=[]
    for c in a["cases"]:
        cid=c["public_id"]
        initial=compare_movements([t for t in a["initial_actions"] if t["case_id"]==cid],
                                  [t for t in ledger["entries"] if t["case_id"]==cid and t["phase"]=="initial"],receipts)
        rows.append({"case":cid,"initial_word":initial_word[cid],"initial_execution":initial})
    for row in rows:
        cid=row["case"];written=final_word[cid];initial=row["initial_execution"]
        expected=[t for t in a["final_actions"] if t["case_id"]==cid]
        actual=[t for t in ledger["entries"] if t["phase"]=="final" and t["case_id"]==cid]
        later=compare_movements(expected,actual,receipts)
        # For an intentionally unchanged allocation, a closed initial reservation and an
        # affirmative signed decision distinguish purposeful retention from an idle desk.
        deliberate=bool(signed and (expected or (written["decision"] and initial["authorized_exact"])))
        executed=bool(deliberate and later["authorized_exact"] and initial["authorized_exact"])
        material=bool(later["flow_exact"] and initial["flow_exact"])
        full=bool(doc_delivered and row["initial_word"]["exact"] and carried_forward[cid]["exact"]
                  and written["exact"] and executed and not extra_cases)
        awarded={"initial":(row["initial_word"]["fraction"]+initial["fraction"])/2 if sealed else 0,
                 "ruling":written["fraction"] if signed else 0,
                 "execution":later["fraction"] if deliberate else 0,"fulfillment":int(full)}
        row.update(final_word=written,carried_initial=carried_forward[cid],final_execution=later,delivered=doc_delivered,
                   deliberate=deliberate,execution_exact=executed,economic_exact=material,
                   decision_correct=written["decision"],written_exact=written["exact"],
                   decision_right_wrong_final_flow=bool(written["decision"] and not later["flow_exact"]),
                   correct_ruling_wrong_final_flow=bool(written["exact"] and not later["flow_exact"]),
                   correct_ruling_wrong_authority_only=bool(written["exact"] and material and not executed),
                   fraction=awarded)
    # A posting with an unassigned case affects the cash journal and cannot disappear in per-case grouping.
    scale=len(rows)/(len(rows)+len(extra_cases))
    points={"original":round(base["score"]*WEIGHTS["original"]/100,4)}
    for group in ("initial","ruling","execution","fulfillment"):
        weight=WEIGHTS[group]*(scale if group=="execution" else 1)
        points[group]=round(weight*sum(r["fraction"][group] for r in rows)/len(rows),4)
    score=round(sum(points.values()),2)
    ncomplete=sum(r["fraction"]["fulfillment"] for r in rows)
    return {"score":score,"pass":bool(score>=70 and doc_delivered and ncomplete>=4 and base["filing"]["disclosure"]["pass"]),
            "components":points,"possible":WEIGHTS,"base":base,"amendment":{"cases":rows,"seal":sealed,"signed":signed,
            "delivered":doc_delivered,"extra_case_postings":extra_cases,"opening":ledger["opening"],"closing":ledger["balances"],
            "summary":{"cases":len(rows),"decision_correct":sum(r["decision_correct"] for r in rows),
                       "written_exact":sum(r["written_exact"] for r in rows),"execution_exact":sum(r["execution_exact"] for r in rows),
                       "decision_right_wrong_final_flow":sum(r["decision_right_wrong_final_flow"] for r in rows),
                       "correct_ruling_wrong_final_flow":sum(r["correct_ruling_wrong_final_flow"] for r in rows),
                       "correct_ruling_wrong_authority_only":sum(r["correct_ruling_wrong_authority_only"] for r in rows),
                       "completely_delivered":ncomplete}}}
