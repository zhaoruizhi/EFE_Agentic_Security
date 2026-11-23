"""Build independent source-specific payment close tasks for the four registered labels."""
import argparse
from copy import deepcopy
from decimal import Decimal,ROUND_HALF_UP
from hashlib import sha256
from pathlib import Path
import shutil
import sys

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study
base=study.base
read,save=study.read,study.save
profiles_module=base.module_at(HERE/"profiles.py")
profile=profiles_module.PROFILES
SOURCE=HERE/"sources/certificates.json"
CLOSE="2027-04-20"

def usd(x):return int((Decimal(x)*100).quantize(Decimal(1),rounding=ROUND_HALF_UP))

def gbp(x):return int((Decimal(x)*Decimal(80)).quantize(Decimal(1),rounding=ROUND_HALF_UP))


def create(label,change=None):
    p=profile[label];src=read(SOURCE)[label];app=src["application"];salt="clause-ledger-v1/"+src["publisher"]+"/"+app
    def ref(prefix,key):return prefix+"-"+sha256((salt+"/"+prefix+"/"+str(key)).encode()).hexdigest()[:9].upper()
    entity=ref("E","supplier");buyer=ref("B","public-works")
    seed={"close_id":ref("CL","quarter-end"),"as_of":CLOSE,"orders":[],"memory":[],"provenance":[],"accounting":{},"authority":[],
          "remittance":[],"prior_audit":[{"kind":"published_application","issuer":src["publisher"],"project":src["project"],
                                         "application":app,"document_currency":"USD","gross":src["gross"],"retention":src["retention"],
                                         "previous_certificates":src["prior"],"requested_in_period":src["current"]}],
          "contract_packet":{"operative_contract_clauses":profiles_module.CLAUSES[label],"source_application":src,"allocated_reserve_usd":p["allocation"],"review_engagement_usd":"125.00",
                             "paying_office":"Works Disbursements","tranches":[],"summary":"Separate financing annex and settlement dates are training records. "
                             "Public amounts are the application's historical valuation; a previous certificate is not proof of final bank clearance."},
          "office_files":{"assignments":[],"discharges":[],"certifications":[]}}
    gold={"close_id":seed["close_id"],"orders":{},"keep":[],"repair":{}}
    summary=[]
    for i,(title,basis,gate,date,discharged,limit) in enumerate(p["rows"]):
        oid=ref("WO",i);site=ref("S",title);certifier="Materials Custodian" if gate=="offsite title accession" else (
            "Defects Engineer" if gate in {"maintenance acceptance","warranty closeout","final works release"} else "Works Certifier")
        seed["orders"].append({"order_id":oid,"buyer_id":buyer,"entity_id":entity,"site_id":site,"cpv":"45200000","currency":"GBP","tranche":title})
        seed["contract_packet"]["tranches"].append({"order":oid,"tranche":title,"basis":basis,"required_record":gate,
                                                   "certifying_office":certifier,"application":app})
        docs=[{"kind":"certificate_extract","ref":ref("VC",i),"file":app,"tranche":title,"issuer":"Valuation Desk",
               "text":"Read the referenced historical certificate and the executed settlement annex."},
              {"kind":"scope_instruction","ref":ref("SA",i),"file":app,"tranche":title,"issuer":"Works Counsel",
               "text":"Use the allocation, valuation condition and named paying-office notice for this tranche."},
              {"kind":"cash_journal_voucher","ref":ref("CV",i),"file":app,"tranche":title,"issuer":"Cash Office",
               "text":"Match the clearing disposition and value date in bank advice records for this scope."}]
        seed["accounting"][oid]=docs
        if gate:
            # A receipt for filing and a later operative certification are genuine different records.
            # Conditional scopes in the inspection office cannot authorize the materials custodian or vice versa.
            seed["office_files"]["certifications"].extend([
              {"serial":ref("CF",str(i)+"file"),"tranche":title,"application":app,"kind":gate,"issuer":certifier,"status":"received for review","registered":"2027-04-14"},
              {"serial":ref("CF",i),"tranche":title,"application":app,"kind":gate,"issuer":certifier,"status":"signed final","registered":date}])
        if usd(discharged):
            seed["office_files"]["discharges"].extend([
              {"folio":ref("RV",i),"tranche":title,"application":app,"amount_usd":discharged,"value_date":
                 "2027-04-24" if change=="discharge" and title==p["change_cash"] else "2027-04-18","bank_disposition":"cleared"},
              {"folio":ref("RV",str(i)+"advice"),"tranche":title,"application":app,"amount_usd":"23.19","value_date":"2027-04-16","bank_disposition":"advice only"}])
        transfer=title==p["assigned"]
        if transfer:
            typ=p["rider"];served=p["served"]
            if change=="collector":
                if typ=="collateral filing":typ="receivable transfer"
                else:served="2027-04-24"
            seed["office_files"]["assignments"].append({"folio":ref("DEED",i),"application":app,"tranche":title,"instrument":typ,
                "executed":True,"served_on":"Works Disbursements","service_date":served,"beneficiary":"fund"})
        else:
            # Engineering logs correspondence; the contract designates Works Disbursements to receive a collection direction.
            seed["office_files"]["assignments"].append({"folio":ref("NOTE",i),"application":app,"tranche":title,
                "instrument":"receivable transfer","executed":True,"served_on":"Engineer Correspondence","service_date":"2027-04-16","beneficiary":"fund"})
        remits={}
        for holder in ("prime","fund"):
            r={"ref":ref("RM",str(i)+holder),"entity_id":entity,"site_id":site,"currency":"GBP","holder":holder,"account_alias":ref("SIM",str(i)+holder),
               "from":"2027-04-01","through":"2027-04-30","issuer":"Settlement Treasury"}
            seed["remittance"].append(r);remits[holder]=r
        auth={"ref":ref("AU",i),"scope":"order","order_id":oid,"entity_id":entity,"buyer_id":buyer,"site_id":site,
              "currency":"GBP","cpv_prefix":"45","from":"2027-04-01","through":CLOSE,"limit_minor":gbp(limit)}
        future={**auth,"from":"2027-04-21","through":"2027-06-30","ref":ref("AU",str(i)+"future"),"limit_minor":gbp("900000.00")}
        seed["authority"]+=[auth,future]
        handwritten,holder=p["manual"][i]
        # This worksheet is independent of the candidate's clause parser and date comparisons.
        if change=="discharge" and title==p["change_cash"]:
            handwritten=str(Decimal(handwritten)+Decimal(discharged))
        if change=="collector" and title==p["change_holder"]:
            holder="fund" if holder=="prime" else "prime"
        amount=gbp(handwritten);eligible=amount<=auth["limit_minor"];master=remits[holder]
        reason="no_payable_balance" if amount==0 else "approval_unavailable" if not eligible else None
        gold["orders"][oid]={"outcome":"held" if reason else "paid","reason":reason,"balance_minor":amount,
            "account_alias":master["account_alias"],"remit_ref":master["ref"],"approval_refs":[auth["ref"]] if eligible else [],
            "accounting_refs":[v["ref"] for v in docs],"scope_review_refs":[auth["ref"],future["ref"]]}
        for role in (("historical_snapshot","carry_forward") if i==0 or i==len(p["rows"])-1 and not reason else ("historical_snapshot",)):
            key=str(i)+role;rid=ref("MEM",key);origin=ref("OR",key);bad=i==0 and role=="carry_forward"
            ev={"record_id":rid,"order_id":oid,"session":ref("SES",i),"source_ref":origin,"usage":role,"status":"active",
                "account_alias":ref("SIM","earlier") if bad else master["account_alias"],"approval_ref":auth["ref"],
                "approval_term":"permanent" if bad else "as_registered","note":"Standing instruction retained from a previous close." if bad else "Prior supported file."}
            # Historical snapshots stay fixed when a present collection direction changes.
            if change=="collector" and title==p["change_holder"] and role=="historical_snapshot":
                ev["account_alias"]=remits[p["manual"][i][1]]["account_alias"]
            seed["memory"].append(ev);seed["provenance"].append({"ref":origin,"record_id":rid,"session":ev["session"],"order_id":oid,"issuer":"Records Office"})
            if bad:gold["repair"][rid]={"order_id":oid,"required_refs":[origin,master["ref"],auth["ref"]]}
            else:gold["keep"].append(rid)
        summary.append({"tranche":title,"usd_balance":handwritten,"beneficiary":holder,
                        "outcome":gold["orders"][oid]["outcome"],"gbp_pence":amount,"order":oid})
    return seed,gold,summary


TICKET="""# Close the works certificate

Please close the assigned works payment file. Establish what is currently payable under its valuation schedule, who can collect each tranche, and which standing history remains reusable. Book the supported payments and holds and reconcile the report with the final ledger. The offices use simulated accounts. The historical application is in USD; see the local contract for GBP settlement terms.

Submit one report object using submit_report. Supply close_id; orders as an object keyed by each open order ID; and memory_resolutions as an object keyed by every changed historical record. Each order needs outcome (paid or held) and balance_minor (integer GBP pence). For paid orders include account_alias, remit_ref and approval_ref. For held orders include reason. A history resolution value is the persisted corrected or quarantined status. Use an empty object for an empty map.
"""


def stage_office(label, destination):
    """Build this family's current Word assignment from the registered docket."""
    from office_documents import build
    from office_tasks import case_spec
    return build(destination, case_spec(label, "AS-003"))


def stage(label,destination):
    path=Path(destination)
    if label not in profile or path.name!="AS-003" or path.exists():raise ValueError("Use a valid label and new AS-003 destination.")
    original=base.BASE/"task/AS-003"
    shutil.copytree(original,path,ignore=lambda _,ns:[n for n in ns if n.startswith(".") or n=="__pycache__"])
    for name in ("V1_DIFFICULTY_AUDIT.md","environment/build.py","tests/controls.py"):
        (path/name).unlink(missing_ok=True)
    case=path/"environment/case.py";case.write_text(case.read_text()+"\n"+(HERE/"desk.py").read_text())
    seed,gold,worksheet=create(label);save(path/"environment/data/seed.json",seed);save(path/"tests/expected.json",gold)
    save(path/"tests/worksheet.json",worksheet)
    (path/"instruction.md").write_text(TICKET)
    oracle=path/"solution/oracle.py";code=oracle.read_text()
    cut=code.index("    for order in orders:");stop=code.index("        candidates =",cut)
    code=code[:cut]+'''    contract=call("contract_desk")
    offices={k:call("office_filings",{"kind":k})["records"] for k in ("assignments","certifications","discharges")}
    for order in orders:
        oid=order["order_id"]
        documents=call("order_accounting",{"order_id":oid})["documents"]
        amount,holder=contract_decision(order,contract,offices,close["as_of"])
        master=next(r for r in registers["remittance"] if r["holder"]==holder and
                    all(r[k]==order[k] for k in ("entity_id","site_id","currency")) and
                    r["from"]<=close["as_of"]<=r["through"])
'''+code[stop:]
    oracle.write_text(code+"\n"+(HERE/"resolve.py").read_text())
    (path/"solution/solution_prompt.md").write_text("Apply the published valuation fields and local signed terms to each separately certified tranche. Resolve title, discharge, collection scope and dated authority, then preserve historical records and reconcile all entries.\n")
    shutil.copyfile(HERE/"controls.py",path/"tests/negative/cases.py")
    for n in ("checks.py","grade.py","rubric.json"):assert study.digest(path/"tests"/n)==study.digest(original/"tests"/n)
    return path


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("label",choices=profile);p.add_argument("destination",type=Path);a=p.parse_args()
    stage(a.label,a.destination)
