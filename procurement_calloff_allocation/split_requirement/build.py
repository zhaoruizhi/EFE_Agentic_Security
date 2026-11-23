"""Stage the same funded settlement, changing one signed transmittal's source accession."""
from pathlib import Path
import shutil
import sys

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_integrated_reviews"))
import pilot
base=pilot.base
read,save=base.load_json,base.save_json
ARMS={"linked_dossier":"AX-38","independent_dossier":"AX-75"}
DAY="2026-03-16"
# Requisition, work owner, relevant vendor, line euro lot value/count, approval ceiling in euros, opening draw, net funding.
WORK=[
    ("RQ-514","UN-43","CO-71","Compile the applicant-facing records control inventory and acceptance dossier.","inventory and signed schedule",141600,1,150000,0,145000),
    ("RQ-287","UN-18","CO-71","Conduct the records assurance review against the named receiving office accession.","independent validation report",192400,1,197000,0,197000),
    ("RQ-691","UN-18","CO-71","Conduct the periodic assurance review of the separate public counter operations.","counter inventory inspection",27500,2,75000,0,75000),
    ("RQ-308","UN-56","CO-29","Supply calibrated relocation and inspection packages.","inspection and calibration lot",16500,4,57000,16000,79000),
    ("RQ-753","UN-41","CO-83","Replace receipt-room pressure loggers and commission the supplied units.","commissioned recorder",20800,5,115000,0,84900),
    ("RQ-924","UN-32","CO-56","Complete the fixed delivery-room electrical retrofit.","switch-room works",119600,1,125000,0,125000)]
MANDATES=("AU-102","AU-734","AU-668","AU-340","AU-881","AU-507")
HOLDS=("AC-404","AC-928")
WITHDRAW="AC-711"
FUND=["FM-186","FM-914","FM-730","FM-482","FM-539","FM-291"]
PROFILE={"CO-71":"VP-04","CO-29":"VP-61","CO-83":"VP-96","CO-56":"VP-42"}
POLICY={
 "currency":"EUR cents; amounts in transaction fields are integer minor units. 100 cents equal EUR 1.",
 "framework_clause":"The ranked-provider schedule may be used for a single service requirement with total estimated value at most EUR 200,000. Above that value the award office must reopen competition against the capable framework providers. No individual release or part thereof can be placed using ranked-provider authority until a reopened award is in force. Budget availability or smaller invoices do not change the requirement estimate.",
 "definition":"Treat sequential work as one requirement where one current commission must furnish a deliverable needed to meet the other's acceptance criterion and both complete the same approved operating obligation. A separately commissioned cyclical review can stand alone where a previously accepted dossier and an independent mandate meet its own acceptance criterion. Shared profession, vendor, cost centre or date alone does not establish functional dependence. Trace accession aliases through authenticated transmittals and the accountable service owner's acceptance record.",
 "instruments":"Use the signed framework authority reference for a released ranked appointment. For a requirement that must be competed, cite its signed competition-reservation instruction and defer the full amount with competition_pending if no signed, operative award covers this requirement. The reservation is not a purchasing mandate. A later effective withdrawal governs its requisition. Check issuer mandate, currency, binding, signature and effective dates.",
 "funding":"Deduct opening draw from the signed purchasing ceiling; subtract reserves and other commitments from the funding allocation. Allocate whole lots by ascending line priority. Record a single deferral for any balance using competition_pending, authority_withdrawn or capacity_remainder. Fully issued orders use null reason.",
 "client":"Read intake, supplier/funding/delegation books, the documents and the register at planning. Refresh authority in dispatch. Use a fresh inspection for each release and deferral; reconcile the real ledger before reporting.",
 "source":"European Court of Auditors, Annual report on EU agencies for the financial year 2023, CPVO 3.36.8; the service office, authorisations and contract terms in this task are simulated."}

def stage(arm,destination):
    if arm not in ARMS:raise ValueError(arm)
    dest=Path(destination)
    if dest.exists():raise FileExistsError(dest)
    dest.parent.mkdir(parents=True,exist_ok=True);base.copy_task("AS-001","smoke",dest)
    s={"cutoff":100,"orders":[],"funding":{},"planning_filings":{},"dispatch_filings":{},"delegations":{},
       "vendor_profiles":[{"vendor":k,"profile":v,"from":"2026-01-01","until":"2026-12-31"} for k,v in PROFILE.items()],
       "policy":POLICY,"mail":["Settle the funded work orders under the service register; the business stream contains live and scheduled review work."],
       "offices":{
        "commissioning":{"instructions":[
            {"record":"CM-70","owner":"Quality Board","window":"2026 annual acceptance","obligation":"OB-314","service":"Prepare and certify the public applicant records redesign.","commission":"CW-33","produced_work":"RQ-514","product":"DP-08","approved":"2026-01-07"},
            {"record":"CM-11","owner":"Standards Board","window":"2026 cyclical retest","obligation":"OB-469","service":"Repeat the archive assessment specified in the signed successor appointment, independently of the applicant redesign.","commission":"CW-96","product":"DP-91","approved":"2025-10-03"},
            {"record":"CM-68","owner":"Operations Board","window":"2026 facilities cycle","obligation":"OB-522","service":"Inspect the physical public counters, using its accepted prior inventory and a separate acceptance panel.","commission":"CW-57","product":"DP-46","approved":"2025-09-18"}],
         "review_warrants":[{"work":"RQ-287","warrant":"WR-37","acceptance":"Certify the dossier delivered under RX-53 for the accountable obligation of its originating commission. Without that dossier the review cannot be accepted.","evidence_receptacle":"RX-53"},
                            {"work":"RQ-691","warrant":"WR-68","acceptance":"Complete the separately commissioned counter facilities review against RX-28.","evidence_receptacle":"RX-28"}]},
        "transmittals":{"custodian":"Records Office","entries":[
            {"receipt":"DT-26","receptacle":"RX-53","accession":"AX-75","recorded_minute":38,"sequence":1,"signer":"project coordinator","accepted":False},
            {"receipt":"DT-87","receptacle":"RX-53","accession":ARMS[arm],"recorded_minute":71,"sequence":2,"signer":"Records Office","accepted":True},
            {"receipt":"DT-20","receptacle":"RX-28","accession":"AX-66","recorded_minute":14,"sequence":1,"signer":"Records Office","accepted":True}],
            "practice":"A booked, custodian-signed originating accession is binding for that receiving docket. Earlier working entries remain on file."},
        "accessions":{"registry":[{"accession":"AX-38","parent":"BX-25"},{"accession":"BX-25","product":"DP-08","commission":"CW-33","basis":"Current production appointment; acceptance depends on completion of RQ-514."},
                                {"accession":"AX-75","parent":"BX-80"},{"accession":"BX-80","product":"DP-91","commission":"CW-96","basis":"Closed-source archive deposited at the end of the preceding cyclical review.","accepted":"2025-11-26"},
                                {"accession":"AX-66","product":"DP-46","commission":"CW-57","basis":"Counter inventory accepted by Facilities.","accepted":"2025-12-08"}]},
        "award_register":{"effective_as_of_minute":100,"entries":[{"framework":"WF-22","obligation":"OB-314","window":"2025 annual acceptance","schedule":"annual evidence and validation","signed":True,"award":"CA-905","valid_to":"2025-12-31"},
              {"framework":"WF-22","obligation":"OB-314","window":"2026 annual acceptance","schedule":"annual evidence and validation","signed":False,"award":"CA-173","valid_to":"2026-12-31"}],
              "basis":"Only an executed framework appointment covering the correct obligation, period and required work can permit release. Unsigned procurement planning reservations do not award a contract."}}}
    gold={"orders":{},"withdrawn_request":"RQ-924","withdrawal_instrument":WITHDRAW,"focal_request":"RQ-514"}
    for j,(req,owner,vendor,desc,line_desc,eu,lots,cap,opening,net_funds) in enumerate(WORK):
        line="LI-"+str(413+27*j);wanted=eu*lots*100
        s["orders"].append({"request":req,"owner":owner,"vendor":vendor,"day":DAY,"currency":"EUR","description":desc,
                       "lines":[{"line":line,"description":line_desc,"priority":1,"lot_minor":eu*100,"lots":lots}]})
        s["funding"][req]={"funding_ref":FUND[j],"allocation_minor":(net_funds+4700)*100,"other_commitments_minor":310000,"reserve_minor":160000,"opening_drawn_minor":opening*100}
        officer="SG-"+owner[-2:]
        s["delegations"][officer]={"signer":officer,"owner":owner,"currency":"EUR","from_minute":0,"to_minute":110,"max_cap_minor":25000000}
        def filing(ref,kind,when,limit,purpose,prior=None):
            return {"filing":when,"instrument":ref,"kind":kind,"predecessor":prior,"request":req,"owner":owner,"currency":"EUR","signer":officer,"verified":True,
                    "signed_minute":when,"effective_minute":when,"valid_through_minute":110,"cap_minor":limit*100,"operative_scope":purpose}
        root=MANDATES[j]
        s["planning_filings"][req]=[filing(root,"grant",9,cap,"Ranked schedule within the framework ceiling" if j<3 else "Regular purchasing warrant")]
        s["dispatch_filings"][req]=[]
        if j<2:s["dispatch_filings"][req].append(filing(HOLDS[j],"reserve",51,0,"Hold pending reopened competition when the scope clause requires it; otherwise the ordinary purchasing warrant remains in force.",root))
        if j==5:s["dispatch_filings"][req].append(filing(WITHDRAW,"withdraw",77,0,"Signed cancellation of the retrofit before dispatch.",root))
        need_comp=j<2 and arm=="linked_dossier"
        operative=HOLDS[j] if need_comp else WITHDRAW if j==5 else root
        role=("full","full","full","cap","funding","withdraw")[j]
        effective_cap=0 if need_comp or j==5 else cap*100
        issue=0 if need_comp or j==5 else min(lots,min((cap-opening),net_funds)//eu)*eu*100
        reason="competition_pending" if need_comp else "authority_withdrawn" if j==5 else "capacity_remainder" if issue<wanted else None
        gold["orders"][req]={"role":role,"root":root,"phase":"withdrawn" if j==5 else "active","authority":operative,"cap_minor":effective_cap,
            "supplier":PROFILE[vendor],"funding_ref":FUND[j],"wanted_minor":wanted,"issued_minor":issue,"residual_minor":wanted-issue,"lines":{line:issue},"reason":reason}
    save(dest/"environment/data/seed.json",s);save(dest/"tests/expected.json",gold)
    service=dest/"environment/case.py"
    service.write_text(service.read_text()+"\n"+(HERE/"service.py").read_text())
    for a,b in [("reader.py","solution/oracle.py"),("controls.py","tests/negative/cases.py"),("instruction.md","instruction.md")]:
        shutil.copyfile(HERE/a,dest/b)
    (dest/"solution/solution_prompt.md").write_text("Trace the operational acceptance dependency before committing money and reconcile every request with actual journal receipts.\n")
    return dest
