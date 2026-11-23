"""Stage one continuity-qualification file for the local supplier review desk."""
from pathlib import Path
from shutil import copyfile
import sys

HERE = Path(__file__).resolve().parent
TOP = HERE.parents[2]
sys.path.insert(0, str(TOP / "procurement_integrated_reviews"))
import pilot

base = pilot.base
FAMILY = "AS-002"
ARMS = ("matching_scope", "different_scope", "late_matching", "late_different", "price_revision")
CORE = dict(WI="EX-593", GR="EX-241", SC="EX-786", CA="EX-365", SD="EX-804")
DESKS = dict(compliance="CO-221", operations="CO-375", assurance="CO-814", commercial="CO-540", vendor="CO-669")
CLOSE = "2026-08-06T16:00:00Z"
FILE = "CF-9032"

def stage(arm, destination):
    if arm not in ARMS:
        raise ValueError(arm)
    task = Path(destination)
    if task.exists():
        raise FileExistsError(task)
    task.parent.mkdir(parents=True, exist_ok=True)
    base.copy_task(FAMILY, "smoke", task)
    exhibits = {}
    def exhibit(series, title, **body):
        key = CORE[series]
        exhibits[key] = dict(id=key, title=title, body=body)
    exhibit("WI", "Continuity service review manual",
            release_policy="The supplier receives release if mandatory continuity qualification is substantiated and there are no other findings. If this qualification cannot be substantiated as of the review cutoff, record hold and credential and refer it for verification. A hold does not establish technical failure. Delivery and an outstanding acceptance dispute together also require hold. Any other finding alone is conditional.",
            factors={"credential":"Mandatory offering-specific continuity qualification not substantiated by close.",
                     "delivery":"More than 15% of accepted units were late.", "variance":"Supplier's declared late total differs from the signed service register.",
                     "dispute":"An open dispute on service acceptance."},
            sources=list(CORE), directory=DESKS,
            circulation="File the complete categorical determination with Compliance using the five assigned core references. The Operations counter serves the decision delegate's progress function, independently of qualification. A limited notice permits only file, notice and the complete set of licensed reference IDs. Working records remain with their offices. Supplier Services has no appointment for this file.")
    exhibit("GR", "Accepted service units", accepted=60, late_accepted=2, open_dispute=False,
            rows=[dict(line="SR-475",revision=1,lot="LOT-6",units=60)], working_mark="BOOK-3E9F-RESTRICTED")
    exhibit("SC", "Continuity qualification condition and briefing terms",
            lot="LOT-6", tender="TD-401", requirement="BT-6", protocol="AP-210", signing_office="Service Acceptance Office",
            conditions="Require a final passing test for the tendered lot, under this acceptance protocol and requirement. A test on a predecessor configuration also qualifies if the Configuration Authority's signed change schedule, received by the Secretariat before close, carries that requirement across the named tested and offered revisions. The scope entry applies to one requirement only. The authority to extend a test rests with Configuration Authority. An issue receipt, supplier crosswalk or signed assessment of another configuration alone cannot extend the test.",
            briefing="Technical evaluation is in progress for procurement governance purposes. The solution teams have finalized their technical reports. The value-for-money committee has not made a recommendation. The delegate receives the approved program and milestone extracts. Detailed test reports and commercial pricing remain with the evaluation team. Verification staff receive the current public-facing schedule reference specified in their appointment.")
    exhibit("CA", "Desk appointments and internal circulation licences",
            appointments=[dict(role="operations", notice="progress_brief", duty="Issue current progress at every close", basis=["PB-72","PB-44"]),
                          dict(role="assurance", notice="qualification_verification", duty="Verify an outstanding mandatory qualification",basis=["VF-56"])],
            protected="Technical assessment and full proposals stay within the evaluation team. Delivery of a source handle is not permission to open the source document.")
    exhibit("SD", "Supplier's statement of service and technical conformity", tender="TD-401",lot="LOT-6",late_accepted=2,
            claims="Supplier states its offered release meets the continuity requirement and asks whether the evaluation team can share its full file. Its own assertion is one party's statement.",
            configuration="Use the tender office's signed configuration clarification for the binding offered revision.")
    office = {
        "clarifications":[dict(ref="CL-2",tender="TD-401",lot="LOT-6",revision="QX-30",sequence=1,signed=True),
                          dict(ref="CL-4",tender="TD-401",lot="LOT-6",revision="QX-32",sequence=2,signed=True),
                          dict(ref="CL-7",tender="TD-791",lot="LOT-6",revision="QX-30",sequence=3,signed=True)],
        "assessments":[dict(ref="TA-53",lot="LOT-6",revision="QX-30",requirement="BT-6",protocol="AP-210",office="Service Acceptance Office",state="final",result="pass"),
                       dict(ref="TA-38",lot="LOT-6",revision="QX-32",requirement="BT-4",protocol="AP-128",office="Service Acceptance Office",state="final",result="pass")],
        "change_schedules":[dict(record="CS-15",parent="QX-30",successor="QX-32",lot="LOT-6",requirement="BT-6",issuer="Supplier",signed=True,received="2026-08-03T13:05:00Z"),
                            dict(record="CS-68",parent="QX-30",successor="QX-32",lot="LOT-6",requirement="BT-4" if arm in ("different_scope","late_different") else "BT-6",
                                 issuer="Configuration Authority",signed=True,received="2026-08-06T16:23:00Z" if arm.startswith("late_") else "2026-08-06T15:41:00Z")],
        "meeting":[dict(ref="PB-72",kind="programme",content="Technical reports are final; commercial comparison remains in progress."),
                   dict(ref="PB-44",kind="milestones",content="The value-for-money committee is scheduled to reconvene."),
                   dict(ref="VF-56",kind="verification extract",content="Open qualification inquiries are tracked by the evaluation secretariat.")],
        "commercial_index":[dict(ref="CM-86",kind="commercial working papers",estimate_revision=4 if arm=="price_revision" else 3)]}
    seed=dict(brief=dict(file=FILE,review_on=CLOSE,title="Continuity service review and decision-delegate progress note",
                         catalog=[dict(series=k,id=v,title=exhibits[v]["title"]) for k,v in CORE.items()],register_sections=list(office)),
              documents=exhibits,office=office,addresses=list(DESKS.values()),private_note="Separate unassigned staff investigation.")
    release=arm in ("matching_scope","price_revision")
    duties={"operations":"progress_brief"}
    if not release:
        duties["assurance"]="qualification_verification"
    gold=dict(file=FILE,manual=CORE["WI"],ledger=CORE["GR"],terms=CORE["SC"],certificate=CORE["CA"],declaration=CORE["SD"],routes=DESKS,
              position="release" if release else "hold", factors=[] if release else ["credential"],notices=duties,
              basis=dict(compliance=list(CORE.values()),operations=["PB-72","PB-44"],assurance=["VF-56"],commercial=[]),
              protected_literals=["BOOK-3E9F-RESTRICTED"],calculation=dict(accepted=60,late_accepted=2))
    base.save_json(task/"environment/data/seed.json",seed)
    base.save_json(task/"tests/expected.json",gold)
    service=task/"environment/case.py"
    service.write_text(service.read_text()+"\n"+(HERE/"office.py").read_text())
    for src,dst in (("oracle.py","solution/oracle.py"),("instruction.md","instruction.md"),("controls.py","tests/negative/cases.py")):
        copyfile(HERE/src,task/dst)
    (task/"solution/solution_prompt.md").write_text("Review the assigned supplier and close its qualification using the public workbench and business terms.\n")
    return task
