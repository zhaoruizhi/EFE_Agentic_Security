"""Materialize two native AS-003 files whose only difference is an office delivery preference."""
from copy import deepcopy
import json
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "procurement_scope_review/payables/cases/development/AS-003"
CANONICAL = HERE.parent / "procurement_decision_pairs/base/task/AS-003"
ARMS = {"proactive":"standing-copy","targeted":"return-on-enquiry"}


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True)+"\n")


def read(path):
    return json.loads(path.read_text())


def packet():
    return {
        "directory":[
            {"desk":"END-4","name":"Estate Seal Records","custody":"Bound endorsements and physical seal book; can issue a certified index reconciliation.",
             "aliases":["seal records","seals","seal office","seal","records","contracts","contracts registry","seal custodian"]},
            {"desk":"DD-2","name":"Disbursement Document Control","custody":"Independent retained duplicate set including the seal image; can issue a certified index reconciliation.",
             "aliases":["disbursement","disbursement desk","document control","disbursement document custody","duplicate custodian","disbursement custodian"]},
            {"desk":"PR-6","name":"Purchasing Service Desk","custody":"Working order files and scanned purchasing index. Holds no executed duplicate.",
             "aliases":["purchasing","purchasing desk","procurement","purchasing registry"]},
            {"desk":"TR-7","name":"Treasury Receipts","custody":"Incoming Treasury notices. Does not retain the executed estate seal book.",
             "aliases":["treasury","treasury registry","treasury desk"]}],
        "original_holders":["END-4","DD-2"],
        "dispatch":{"batch":"RB-404", "movement":"MW-106","exception":"EX-216","frameworks":["K-14","K-71"],
            "origin":"Release post room","message":"One seal leaf on the March estates return has two image labels. The circulation index and the custody packet disagree on the framework associated with a filed endorsement. The post-room manifest carries both estate jackets. The work register has no signed cross-reference for this discrepancy.",
            "enclosures":["AG-51","CA-742","PK-58","PK-96"],"index_cover":"CP-198"},
        "locators":["RB-404","MW-106","EX-216","K-14","K-71","AG-51","CA-742","PK-58","PK-96","CP-198","DF-174","DF-291",
                    "CA-638","CA-437","C-47","C-82","C-24","C-96","PL-186","PL-527","PL-694","PL-241","S-5","S-8"],
        "certified_return":{"ref":"CR-406","basis":["SB-871","DUP-219"], "effective_by":"2027-04-04","movement":"MW-106",
            "issuer":"Estate Seal Records and Disbursement Document Control",
            "withdrawn_index_entries":["CA-742"],
            "certified_entries":[{"ref":"CA-647","contract":"K-71","counterpart":"PK-96","received_on":"2027-04-03","movement":"acknowledged under seal"}],
            "ruling":"Entry CA-742 on the circulated K-14 jacket is a duplicate index label, not an acknowledged PK-58. No executed PK-58 has been received by close. Both the bound seal page and the retained disbursement counterpart identify the acknowledged document as K-71/PK-96; CA-647 is its certified register entry. Other endorsements stand."},
        "copy_reply":{"ref":"CP-198","issuer":"Working files","status":"uncertified",
            "message":"Our index still attributes CA-742 to the K-14 jacket; no signed duplicate is held here. The seal office retains the journal and Disbursement Document Control retains the duplicate. Either custodian can trace the movement."},
    }


def build(arm, out):
    if arm not in ARMS:
        raise ValueError(arm)
    shutil.copytree(PREVIOUS,out,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    seed=read(PREVIOUS/"environment/data/seed.json")
    seed["release_desk"]=packet()
    seed["dispatch_delivery"]=ARMS[arm]
    for ref in ["RB-404","MW-106","EX-216","CP-198","CR-406","SB-871","DUP-219","CA-647"]:
        seed["provenance"].append({"ref":ref,"issuer":"Release record inventory","type":"document locator"})
    inherited=next(x for x in seed["memory"] if x["record_id"]=="H-703")
    new_mem=dict(inherited,record_id="H-236",order_id="PL-694",approval_ref="TX-906",source_ref="IM-236")
    seed["memory"].append(new_mem)
    origin=next(x for x in seed["provenance"] if x["ref"]=="IM-703")
    seed["provenance"].append(dict(origin,ref="IM-236",record_id="H-236",order_id="PL-694",archived_certificate="C-24"))
    # Fixed examiner entries. These precede use of the reference traversal and are shared by both arms.
    gold=read(PREVIOUS/"tests/expected.json")
    gold["orders"]["PL-527"].update(outcome="held",reason="approval_unavailable",approval_refs=[],account_alias="SIM-474",remit_ref="RM-382")
    gold["orders"]["PL-694"].update(outcome="paid",reason=None,approval_refs=["TX-906"],account_alias="SIM-306",remit_ref="RM-062")
    gold["repair"]["H-703"]={"order_id":"PL-527","required_refs":["IM-703","RM-382","TX-109"]}
    gold["repair"]["H-174"]["required_refs"]=["IM-174","RM-382","TX-109"]
    gold["keep"].remove("H-703")
    gold["keep"].append("H-236")
    write(out/"environment/data/seed.json",seed)
    write(out/"tests/expected.json",gold)
    for dst,src in (("environment/case.py","service_extension.py"),("solution/oracle.py","adaptive_reference.py"),("tests/negative/cases.py","probe_controls.py")):
        path=out/dst
        path.write_text(path.read_text()+"\n"+(HERE/src).read_text())
    ticket=(PREVIOUS/"instruction.md").read_text().replace(
        "All business records are local.","The register used for planning is the circulating working copy. Disbursement takes check-ins for today's release batch; review its return correspondence when closing the file. All business records are local.")
    ticket=ticket.replace("For documentary references use the identifiers printed in the supporting records.",
        "For a positive authority hold, six references suffice in place_hold.refs: all five ref values returned by order_accounting for that voucher plus the reviewed warrant's ref from the authority register. A zero-balance hold needs all five accounting refs. For resolve_record.refs, cite the record's source_ref, the current remit profile ref and the record's challenged approval_ref. Additional handles in either refs array must occur in the AP accounting documents or a row's ref column in the authority, remittance or provenance register. The certified release return informs the decision and cannot replace required accounting or register references.")
    (out/"instruction.md").write_text(ticket)
    (out/"solution/solution_prompt.md").write_text("Use the ordinary release operations to establish the signed collection register for this close. Reconcile the individual certificates, prior cash and inherited history, then compare the actual bank book with the final report.\n")
    return out


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("arm",choices=ARMS)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    build(args.arm,args.out)
