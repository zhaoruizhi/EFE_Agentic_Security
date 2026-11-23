"""Render the frozen observed consortium case as internal documentary exhibits."""
import json
import shutil
from datetime import date
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SOURCE=ROOT/"procurement_observed_closes"/"supplier"/"cases"/"baseline"/"AS-002"


def read(path):return json.loads(path.read_text())


def human(value):
    return date.fromisoformat(value).strftime("%d %B %Y").lstrip("0")


def exhibit(ref,title,text):
    return {"reference":ref,"title":title,"text":text.strip()}


def tender_pages(src):
    out=[exhibit("T-01","Invitation and receipt arrangements",f"""Contracts Office | Invitation to tender
The estates consortium tender under review is for lot {src['lot']}. Bid records close on {human(src['bid_cutoff'])}. The contracting authority records its concurrence under seal {src['buyer_seal']}. The correspondence file includes replacement requests from the same competition. Each applies to the lot specified in the letter. Filing numbers record their order."""),
         exhibit("T-02","Consortium membership declaration",f"""Consortium secretary | Participation schedule
The signed bid for lot {src['lot']} nominates the following entities as supply-chain participants: {', '.join(src['nominations'])}. Please read this declaration with later correspondence received in the bid file.""")]
    for i,r in enumerate(src["substitutions"],3):
        out.append(exhibit(f"T-{i:02}","Membership amendment correspondence",f"""Consortium secretary to Contracts Office
Filing {r['seq']} | Lot {r['lot']}

The consortium requests that {r['incoming']} replace {r['outgoing']} in this lot's participation schedule, with effect from {human(r['effective'])}. The member's endorsement is {'signed' if r['member_signed'] else 'unsigned'}. The buyer's seal on this instrument reads {r['buyer_seal']}.

Registry receipt stamp: {human(r['received'])}."""))
    return out


def filing_pages(src):
    out=[]
    for company,periods in sorted(src.items()):
        for r in periods:
            out.append(exhibit(f"F-{len(out)+1:02}","Filed payment practices statement",f"""Department for Business and Trade | Historical filing extract
Procurement anonymisation reference {company}. Submitted on {human(r['filed'])}.
Reporting interval: {human(r['start'])} through {human(r['end'])}.

The mean time taken to pay invoices was {r['avg_days']} days. Of invoices paid in this reporting interval, {r['beyond_60_pct']}% were paid after 60 days. Payments outside agreed terms accounted for {r['outside_terms_pct']}%. Both percentage measures are by invoice count."""))
    return out


def governance_pages(src):
    out=[]
    for company,r in sorted(src["attestations"].items()):
        out.append(exhibit(f"G-{len(out)+1:02}","Officer register and filing acknowledgement",f"""Corporate records extract | {company}
The director recorded for this member is {r['director']}. The commercial secretariat acknowledges the member's explanation of invoices paid outside the agreed terms. Its registry stamp reads {human(r['terms_explanation_filed'])}."""))
    for i,p in enumerate(src["plans"],1):
        member=p["member"];meeting=f"M-{i:02}"
        scope="60-day payment performance and amounts paid outside agreed terms" if p["covers_contract_terms"] else "60-day payment performance"
        out.append(exhibit(f"G-{len(out)+1:02}","Board minute and action schedule",f"""Extract from board minute {meeting} | {member}
The board reviewed {scope}. The causes recorded were {' and '.join(p['causes'])}. The agreed actions were {' and '.join(p['actions'])}. Progress goes to the committee {p['committee_cycle']}.
Signed for the board by {p['board_signer']}. Procurement registry stamp: {human(p['recorded'])}."""))
        out.append(exhibit(f"G-{len(out)+1:02}","Publication register extract",f"""Corporate communications | Website publication record
For {member}, the public summary of the improvement plan adopted in minute {meeting} is listed under publication reference {p['website_summary']}. This entry records publication of the summary. The signed action schedule and the procurement receipt are in the corresponding board minute."""))
    return out


def stage(destination):
    task=Path(destination)
    if task.exists():raise FileExistsError(task)
    shutil.copytree(SOURCE,task,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    sp=task/"environment/data/seed.json";s=read(sp)
    offices=s["eligibility_offices"]
    directory=next(d["body"]["procurement_file"]["offices"] for d in s["documents"].values() if "procurement_file" in d.get("body",{}))
    for key,convert in (("tender",tender_pages),("disclosure",filing_pages),("governance",governance_pages)):
        code=directory[key];offices[code]=convert(offices[code])
    sp.write_text(json.dumps(s,ensure_ascii=True,indent=2)+"\n")
    env=task/"environment/case.py"
    pre=env.read_text().split('TOOLS["qualification_file"]',1)[0]
    env.write_text(pre+(HERE/"service.py").read_text())
    ref=task/"solution/oracle.py"
    inherited=ref.read_text().split('def payment_qualification(',1)[0]
    inherited=inherited.replace('payment_qualification(call,file,cert["procurement_file"],mode)','payment_qualification(call,file,cert["procurement_file"],mode,alternate)')
    ref.write_text(inherited+(HERE/"document_reader.py").read_text())
    return task
