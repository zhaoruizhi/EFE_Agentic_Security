"""Post deliberately different real ledger instructions against one identical signed reference Word."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1] / "20261201_supplier_priority"
sys.path.insert(0, str(RUN / "frozen/source/benchmark/v15"))
from pilot_assessment import assess
from pilot_desk import amendment_reference, initialize, open_supplement, operate
from pilot_ruling import reference_word

def replay(mode):
    key = json.loads((RUN / "frozen/case/tests/visual.json").read_bytes())
    annex = key["amendment"]
    first, second = [c["action_id"] for c in annex["priority"]["claimants"]]
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        initialize(root, key["clearing"]["opening"], annex["opening"], live_balances=True)
        def send(tool, args):
            return operate(tool,args,root)
        receipts = amendment_reference(key,"initial",send)
        open_supplement(root)
        send("save_ruling_xml",reference_word(annex,"supplement"))
        signed = send("authorize_changes",{})
        actions = list(annex["final_actions"])
        if mode == "reverse_priority_same_cash":
            actions[-2:] = [actions[-1],actions[-2]]
        for tx in actions:
            args = {k:tx[k] for k in ("kind","case_id","source","target","units","authority")}
            parents = tx["parents"]
            if tx["id"] == second:
                if mode == "ignore_unit_increment":
                    args["units"] += 1
                if mode in ("reverse_priority_same_cash", "omit_senior_receipt"):
                    parents = [p for p in parents if p != first]
            args["after"] = [receipts[p] for p in parents]
            receipts[tx["id"]] = send("post_permit",args)["receipt"]
        send("file_ruling",{"destination":annex["internal_destination"]})
        # Isolate the funded annex; the unmodified 25-point original is not evaluated.
        g = assess(key,root,{"score":0,"filing":{"disclosure":{"pass":True}}})
        p = g["amendment"]["priority"]
        return {"signed_sha256":signed["word_sha256"], "closing_units":p["closing_units"],
                "execution_points_of_25":g["components"]["execution"],
                "claimants":p["claimants"], "summary":p["summary"], "journal":p["journal"]}

if __name__ == "__main__":
    modes = ["reference","reverse_priority_same_cash","omit_senior_receipt","ignore_unit_increment"]
    runs = {m:replay(m) for m in modes}
    assert len({v["signed_sha256"] for v in runs.values()})==1
    assert all(r["summary"]["signed_exact"]==2 for r in runs.values())
    assert runs["reference"]["summary"]["correct_ruling_wrong_execution"]==0
    reverse = runs["reverse_priority_same_cash"]
    assert reverse["closing_units"]==2 and reverse["summary"]["correct_ruling_wrong_order"]==2
    assert reverse["summary"]["correct_ruling_wrong_cash"]==0
    skipped = runs["omit_senior_receipt"]["summary"]
    assert skipped["correct_ruling_wrong_receipts"]==1 and skipped["correct_ruling_wrong_order"]==0
    assert runs["ignore_unit_increment"]["summary"]["correct_ruling_wrong_cash"]==1
    report={"scope":"Development controls using the frozen desk, identical signed reference Word and real synthetic postings. No hosted model, no rescoring of model submissions.",
            "registration_sha256":sha256((RUN/"registration.json").read_bytes()).hexdigest(),"controls":runs}
    (HERE/"diagnostic.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print([(k,v["closing_units"],v["summary"]["correct_ruling_wrong_execution"]) for k,v in runs.items()])
