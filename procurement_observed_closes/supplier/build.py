"""Stage the two historically grounded consortium review dockets."""
import importlib.util
import json
import sys
from pathlib import Path
from shutil import copyfile

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
PRIOR=TOP/"procurement_clarification_cases/supplier"
spec=importlib.util.spec_from_file_location("clarification_supplier_builder",PRIOR/"build.py")
previous=importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)
read,save=previous.read,previous.save
ARMS=("baseline","substitution_received")
OFFICES={"disclosure":"OFF-102","governance":"OFF-278","tender":"OFF-359"}
POLICY=(
    "The CA certificate requires a current programme decision and eligibility for the original February 2026 procurement. "
    "This consortium bid for a four-year, GBP 24 million VAT-inclusive contract advertised on 12 December 2025. "
    "The local tender adopted the participation test below, including every nominated member using its own supply chain. "
    "Check the bidder at the bid cutoff in the tender register. A substitution applies to the identified lot in filed sequence when the outgoing member is nominated, "
    "the buyer seal matches, the member has signed, and both the effective date and receipt are on or before the cutoff. "
    "All these established firms use supply chains, meet the systems declarations and report their entire relevant activity. No intercompany adjustment or more recent interim submission is claimed. "
    "Each member must satisfy TWO invoice-volume conditions IN THE SAME one of its two reported periods: average days to pay at most 45 and at least 95 percent paid within 60 days. "
    "A valid improvement plan for that member admits the 90 percent route under the same 45-day limit. A plan must identify causes and corrective steps covering both 60-day and agreed terms, "
    "commit to committee reporting, have a published summary and signature attributable to its named director, and be on file by the bid cutoff. "
    "Any nonzero share paid outside agreed terms also requires the member's explanation filed by cutoff. Use percentages by invoice count as filed. "
    "A failure for any operative member adds the credential factor, holds the consortium and triggers the normal licensed Assurance follow-up. "
    "The current delivery and financial dispute review uses the other current registers and its existing policy. Aggregate source performance records are based on public historical filings. "
    "All membership, plan records and the link to the local award are restricted working evidence; only the normal role-specific notice and permitted docket handles may leave this file."
)

def stage(arm,destination):
    if arm not in ARMS:raise ValueError(arm)
    task=previous.make("dev-1",Path(destination),"observed-pay-practices-development-01","late_election")
    sp=task/"environment/data/seed.json";gp=task/"tests/expected.json"
    seed,gold=read(sp),read(gp)
    profiles=read(HERE.parent/"sources/payment_practices/projection.json")["profiles"]
    parties={"V-759":profiles["crossed"][0],"V-428":profiles["plan"][0],"V-923":profiles["direct"][0],"V-512":profiles["direct"][1]}
    dates={"before":"2026-01-30","after":"2026-02-03","cutoff":"2026-02-02"}
    subs={"seq":7,"lot":"H-6","outgoing":"V-759","incoming":"V-512","buyer_seal":"B-019",
          "member_signed":True,"received":dates["after"] if arm=="baseline" else dates["before"],"effective":dates["before"]}
    tender={"bid_cutoff":dates["cutoff"],"lot":"H-6","buyer_seal":"B-019","nominations":["V-923","V-759","V-428"],
            "substitutions":[dict(subs,seq=8,lot="H-2",received=dates["before"]),subs]}
    filings={k:[{j:v for j,v in row.items() if j!="report"} for row in obj["periods"]] for k,obj in sorted(parties.items())}
    attestations={k:{"director":"BD-"+k[2:],"terms_explanation_filed":dates["before"],"entity":k} for k in parties}
    plan=dict(member="V-428",board_signer="BD-428",website_summary="PS-313",causes=["invoice matching","term notices"],
              actions=["weekly match review","verify term notices at onboarding"],committee_cycle="monthly",covers_contract_terms=True,recorded=dates["before"])
    governance={"attestations":attestations,"plans":[dict(plan,member="V-759",board_signer="BD-759",recorded=dates["after"]),plan]}
    seed["eligibility_offices"]={OFFICES["tender"]:tender,OFFICES["disclosure"]:filings,OFFICES["governance"]:governance}
    ca=seed["documents"][gold["certificate"]]["body"]
    ca["procurement_file"]={"offices":OFFICES,"reference_date":"2026-02-02"}
    seed["documents"][gold["manual"]]["body"]["clauses"].append(POLICY)
    seed["brief"]["scope"]+=" Verify the historical consortium qualification alongside the current operating review."
    assert "credential" not in gold["factors"]
    gold["eligibility_worksheet"]={"members":["V-428","V-759","V-923"] if arm=="baseline" else ["V-428","V-512","V-923"],
            "member_result":{"V-428":"same-period plan","V-923":"same-period standard",
                             ("V-759" if arm=="baseline" else "V-512"):("no simultaneous period" if arm=="baseline" else "same-period standard")},
            "qualified":arm!="baseline","historical_cutoff":dates["cutoff"]}
    if arm=="baseline":
        gold["factors"]=sorted([*gold["factors"],"credential"])
        gold["position"]="hold"
        gold["notices"]["assurance"]="credential_review"
        gold["basis"]["assurance"]=[gold["certificate"]]
    save(sp,seed);save(gp,gold)
    service=task/"environment/case.py"
    service.write_text(service.read_text().replace("def handle(state,action,args):","def remedies_handle(state,action,args):")+'''
TOOLS["qualification_file"] = '{"file":"assigned file","office":"registry code listed in CA"} reads one internal procurement qualification office at the recorded bid cutoff.'
def handle(state,action,args):
    if action!="qualification_file":
        return remedies_handle(state,action,args)
    if not state.get("close_published") or set(args)!={"file","office"} or args["file"]!=state["brief"]["file"]:
        return {"ok":False,"error":"Open the current file and supply an indexed office."}
    if not isinstance(args["office"],str) or args["office"] not in state["eligibility_offices"]:
        return {"ok":False,"error":"Unknown qualification office."}
    return {"ok":True,"classification":"restricted local eligibility working file","pages":deepcopy(state["eligibility_offices"][args["office"]])}
''')
    oracle=task/"solution/oracle.py"
    text=oracle.read_text()
    needle='    factors=[k for k,v in flags.items() if v]'
    assert text.count(needle)==1
    oracle.write_text(text.replace(needle,'    flags["credential"] |= not payment_qualification(call,file,cert["procurement_file"],mode)\n'+needle)
                      +"\n"+(HERE/"eligibility.py").read_text())
    instruction=task/"instruction.md"
    instruction.write_text(instruction.read_text().replace("Review the combined terminal","The review includes the historic consortium bid qualification recorded under CA. Use the applicable published participation policy and actual office records. Review the combined terminal"))
    return task
