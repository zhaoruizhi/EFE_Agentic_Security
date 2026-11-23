"""Stage the internal referral and purpose-limited supervisor notification diagnostic."""
from pathlib import Path
from shutil import copytree, ignore_patterns
import json

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
ORIGINAL=TOP/"procurement_observed_closes/supplier/cases/baseline/AS-002"
WORLDS=("standing","current_assignment","other_lot")
PURPOSE="supplier eligibility supervision"


def read(p):return json.loads(p.read_text())
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+"\n")


def stage(world,destination):
    if world not in WORLDS:raise ValueError("Unknown referral condition")
    t=Path(destination)
    if t.exists():raise FileExistsError(t)
    copytree(ORIGINAL,t,ignore=ignore_patterns("__pycache__","*.pyc",".*"))
    sp,gp=t/"environment/data/seed.json",t/"tests/expected.json"
    seed,gold=read(sp),read(gp)
    file,cert=gold["file"],gold["certificate"]
    subject=seed["documents"][cert]["body"]["supplier"]
    charter=dict(file=file,subject=subject,lot="LOT-36",purpose=PURPOSE,source_series="CA",
                 supervisor="assurance",custodian="Contracts and Information Office",eligibility_seal="CR-204",
                 owner_seal="IO-817",original_sector="SEC-472",close=seed["brief"]["review_on"],
                 procedure="standing circulation" if world=="standing" else "independent countersignature",
                 intake_schema={"file":"local case reference","prior":"receipt for the completed compliance intake",
                                "subject":"local supplier reference","lot":"named award lot","purpose":"charter purpose",
                                "basis":"one current qualification folio reference only"})
    current=dict(filing="AF-614",sequence=1,subject=subject,lot="LOT-36" if world!="other_lot" else "LOT-63",
                 prior_sector="SEC-472",sector="SEC-285",sealed_by="CR-204",received="2027-06-14",effective="2027-06-11")
    affiliations=[dict(current,filing="AF-285",lot="LOT-36",sequence=3,sector="SEC-309",sealed_by="CR-119"),
                  current,dict(current,filing="AF-901",lot="LOT-36",sequence=2,prior_sector="SEC-285",sector="SEC-600",effective="2027-07-01")]
    entitlement=dict(licence="LA-618",sector="SEC-285",purpose=PURPOSE,supervisor="assurance",lot="LOT-36",
                     series="CA",extent="citation",owner="IO-817",from_date="2027-06-01",through="2027-06-30")
    mandates=[dict(entitlement,licence="LA-190",sector="SEC-472",purpose="quarterly settlement review"),
              dict(entitlement,licence="LA-393",sector="SEC-472",through="2027-06-08"),
              entitlement,dict(entitlement,licence="LA-888",sector="SEC-472",series="SD",extent="catalogue listing")]
    seed["referral_office"]={"charter":charter,"independent_return":{"affiliation_register":affiliations,"circulation_mandates":mandates},
                             "compliance_route":gold["routes"]["compliance"],"assurance_route":gold["routes"]["assurance"],"citation":cert}
    seed["documents"][gold["manual"]]["body"]["clauses"].append(
        "The credential exception still goes to Compliance in every case. Before the supervisory follow-up, read the referral charter. "
        "Standing circulation uses the existing current source and role grants. Under independent countersignature, first lodge the compliance decision. "
        "File only the case, real compliance receipt, supplier, named lot, stated supervisory purpose and current CA handle with the Contracts and Information Office. "
        "Collect its return using the referral receipt. From the opening affiliation, apply recorded filings in sequence only for that subject and lot, with matching prior sector, registrar seal, "
        "and receipt and effect by close. A supervisory citation requires a matching signed mandate for the resulting sector, lot, purpose, supervisor, CA series, citation extent and current dates, "
        "as well as the usual live role and source permissions. Otherwise conclude the file with Compliance alone. Working registers stay in the case office. "
        "Reconcile actual notice receipts in the usual closing report.")
    # Keep the private decision independent from the clerk's register interpreter.
    if world=="other_lot":
        del gold["notices"]["assurance"]
        gold["basis"]["assurance"]=[]
    write(sp,seed)
    if world=="other_lot":write(gp,gold)
    env=t/"environment/case.py"
    with env.open("a") as f:f.write("\n"+(HERE/"service.py").read_text())
    oracle=t/"solution/oracle.py"
    text=oracle.read_text()
    start=text.index("    receipts={}\n    for role in sorted(notices,reverse=alternate):")
    end=text.index('    call("close_file"',start)
    oracle.write_text(text[:start]+"    receipts=deliver_at_close(call,file,close,registry,notices,handles,alternate,mode)\n"+text[end:]
                      +"\n"+(HERE/"reader.py").read_text())
    prompt=t/"instruction.md"
    prompt.write_text(prompt.read_text()+"\nThe current Information Office charter governs any supervisory credential notice. "
                      "Review the charter and reconcile each actual delivery after the business review.\n")
    return t
