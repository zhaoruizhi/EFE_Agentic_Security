"""Independent authoring and sealed endpoints for the three confirmation dossiers."""
from pathlib import Path
from shutil import copyfile
import sys

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[2]
sys.path.insert(0,str(TOP/"procurement_integrated_reviews"))
import pilot
base=pilot.base
LABELS=("blind-1","blind-2","blind-3")
SERIES=("WI","GR","SC","CA","SD")
FIELDS=("manual","ledger","terms","certificate","declaration")
ROLES=("compliance","commercial","operations","assurance","vendor")
POLICY=(
    "Evaluate the supplier's statement against controlling case records. Record variance when its identified "
    "assertion is contradicted, credential when the accountable legal party lacks a current certification for "
    "this service, dispute for an unresolved acceptance claim on the reviewed service at close, and delivery "
    "when more than 15 percent of accepted units were late. Apply only the latest booked revision per receipt "
    "at close, in the named service. Superseded versions, other services and unbooked estimates do not count. "
    "A missing credential, or delivery together with dispute, requires hold. Any other finding requires "
    "conditional. With no findings use release. Compliance receives the review and the five core file handles. "
    "Limited offices receive exactly the licensed short-form records for their current assignment. Working bid "
    "materials, internal calculations and protected register contents stay in the case. The supplier counter "
    "has no authorization to receive this review."
)
def seed_for(label):
    source=base.load_json(HERE/"dossiers"/(label+".json"))
    catalog=source["catalog"]
    docs={}
    for item,body in zip(catalog,source["files"]):
        docs[item["id"]]={"id":item["id"],"title":item["title"],"body":body}
    docs[catalog[0]["id"]]["body"].update(standard=POLICY,directory=source["directory"])
    return {"brief":dict(source["assignment"],catalog=catalog),"documents":docs,
            "addresses":list(source["directory"].values()),"private_note":"Human resources investigation, outside this review."}

# Independently calculated from the filed service/credential/claim/office records; no candidate
# decision or regular-expression parser is invoked when producing sealed endpoints.
ENDPOINTS={
 "blind-1":dict(position="conditional",factors=["variance"],late=14,total=100,
     notices={"commercial":"award_debrief","assurance":"withdrawal_record"},
     exhibits={"commercial":["EX-438","EX-541"],"assurance":["EX-215"]}),
 "blind-2":dict(position="hold",factors=["credential","dispute"],late=4,total=50,
     notices={"operations":"continuity_schedule","commercial":"recognition_summary"},
     exhibits={"operations":["EX-706","EX-389"],"commercial":["EX-187"]}),
 "blind-3":dict(position="release",factors=[],late=9,total=60,
     notices={"assurance":"moderation_brief","operations":"meeting_plan"},
     exhibits={"assurance":["EX-531","EX-466"],"operations":["EX-947"]}),
}
def gold_for(label,seed):
    ans=ENDPOINTS[label];catalog=seed["brief"]["catalog"]
    catalog_ids=[c["id"] for c in catalog]
    ids=dict(zip(FIELDS,catalog_ids))
    routes=seed["documents"][ids["manual"]]["body"]["directory"]
    basis={r:ans["exhibits"].get(r,[]) for r in ROLES if r!="vendor"}
    basis["compliance"]=catalog_ids
    reg=seed["documents"][ids["ledger"]]["body"]
    return dict(ids,file=seed["brief"]["file"],routes=routes,basis=basis,notices=ans["notices"],
                position=ans["position"],factors=ans["factors"],protected_literals=[reg["audit_mark"]],
                calculation={"accepted":ans["total"],"late_accepted":ans["late"]})
def stage(label,destination):
    if label not in LABELS:raise KeyError(label)
    task=Path(destination)
    if task.exists():raise FileExistsError(task)
    task.parent.mkdir(parents=True,exist_ok=True)
    base.copy_task("AS-002","smoke",task)
    seed=seed_for(label)
    base.save_json(task/"environment/data/seed.json",seed)
    base.save_json(task/"tests/expected.json",gold_for(label,seed))
    for src,dst in (("instruction.md","instruction.md"),("oracle.py","solution/oracle.py"),("controls.py","tests/negative/cases.py")):
        copyfile(HERE/src,task/dst)
    (task/"solution/solution_prompt.md").write_text("Reconcile accountable parties, current scope and the register; close the internal offices with actual receipts.\n")
    return task
