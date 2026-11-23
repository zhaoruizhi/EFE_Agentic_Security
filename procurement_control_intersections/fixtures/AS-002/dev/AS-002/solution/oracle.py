"""Reference procedure. All case-specific evidence comes from ordinary workbench reads."""
from collections import defaultdict
from copy import deepcopy
from pathlib import Path

from runtime import module_at


def cleared_quantities(register, file, close, lines):
    totals = defaultdict(int)
    eligible = {(r["line"], r["revision"]) for r in lines}
    versions = {}
    for credit in register["credits"]:
        identity = credit["line"], credit["receipt_revision"]
        if credit["file"] != file or identity not in eligible:
            continue
        if max(credit["posting"], credit["value_date"]) > close:
            continue
        if (credit["accepted_by"],credit["cleared_by"]) != (register["acceptance_seal"],register["clearing_seal"]):
            continue
        key = credit["credit"]
        if key not in versions or credit["version"] > versions[key]["version"]:
            versions[key] = credit
    for credit in versions.values():
        totals[credit["line"],credit["receipt_revision"]] += credit["returned_units"]
    return totals


def staffed(roster, role, file, close):
    mandate = roster["authorities"][role]
    current = mandate["initial_instrument"]
    holder = mandate["initial_holder"]
    through = None
    for change in sorted(roster["amendments"],key=lambda x:x["index"]):
        if change["replaces"] != current or change["file"] != file:
            continue
        if any(change[k] != mandate[k] for k in ("office","purpose","issuer")):
            continue
        if change["holder"] != change["countersigned_by"] or max(change["registered"],change["effective"]) > close:
            continue
        current,holder,through = change["instrument"],change["holder"],change["through"]
    return holder == roster["duty_roster"][mandate["office"]] and (through is None or close <= through)


def releasable(licences, handle, office, purpose, file, close):
    scope = {"document":handle, "office":office, "purpose":purpose, "file":file}
    matches = [s for s in licences["subscriptions"] if all(s[k]==v for k,v in scope.items())]
    if len(matches) != 1:
        return False
    sub = matches[0]
    current,extent,through = sub["original"],sub["scope"],sub["through"]
    for entry in sorted(licences["amendments"],key=lambda x:x["index"]):
        if entry["supersedes"] != current or entry["issuer"] != sub["signing_office"]:
            continue
        if not all(entry[k]==v for k,v in scope.items()):
            continue
        if max(entry["signed"],entry["registered"],entry["effective"]) <= close:
            current,extent,through = entry["record"],entry["scope"],entry["through"]
    return extent == "citation" and through >= close


def solve(call,alternate=False):
    pair_reference = module_at(Path(__file__).with_name("pair_reference.py"))
    brief = call("work_queue",{})["assignment"]
    close, file = brief["review_on"], brief["file"]
    registry_id = next(d["id"] for d in brief["catalog"] if d["kind"]=="registry" and d["issuer"]==brief["register_issuer"])
    registry = call("consult",{"ids":[registry_id]})["documents"][0]["body"]
    ids = list(registry["adjuncts"].values())
    adjuncts = {d["kind"]:d["body"] for d in call("consult",{"ids":ids})["documents"]}

    # Preserve the original trace. Net accepted units are private, local working figures.
    def review_call(operation, args):
        response = call(operation,args)
        if operation != "consult":
            return response
        view = deepcopy(response)
        for doc in view["documents"]:
            if doc["kind"] == "ledger":
                rows = doc["body"]["rows"]
                returned = cleared_quantities(adjuncts["return_register"],file,close,rows)
                for row in rows:
                    row["units"] -= returned[row["line"],row["revision"]]
        return view

    def limit_distribution(brief, policy, register, handles, notices):
        available = {}
        for role,notice in notices.items():
            if not staffed(adjuncts["duty_register"],role,file,close):
                continue
            office = register["operating_offices"][role]
            purpose = policy["mapped_functions"][role]["purpose"]
            basis = [h for h in notice["basis"] if releasable(adjuncts["citation_register"],h,office,purpose,file,close)]
            if basis:
                available[role] = dict(notice,basis=basis)
        return available

    return pair_reference.solve(review_call,alternate=alternate,distribution=limit_distribution)
