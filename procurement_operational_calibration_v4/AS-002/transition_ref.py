def phase_distribution(register,policy,registry,handles,flags,close):
    """Reconcile active and inherited cases by role, discharge and document entitlement."""
    view=register
    result={}; work={}
    due={"operations":flags["delivery"],"commercial":flags["variance"] or flags["dispute"],"assurance":flags["credential"]}
    for role in ("operations","commercial","assurance"):
        licensed=set(permitted(registry,policy,role,handles,close))
        legacy=0
        for a in view["inherited_actions"]:
            if (a["file"],a["assignee"],a["parcel"],a["supplier"])!=(view["file"],role,view["parcels"][role],view["supplier_entity"]): continue
            if not a["certified"] or a["entered"]>close:continue
            vouchers=[v for v in view["completion_vouchers"] if (v["action"],v["parcel"],v["supplier"])==(a["action"],a["parcel"],a["supplier"])
                      and v["signed_by_customer"] and v["posted"]<=close]
            legacy+=max(0,a["approved_units"]-sum(v["units"] for v in latest(vouchers,"voucher","version")))
        pending=set()
        for duty,required in (("review",due[role]),("continuity",legacy>0)):
            if not required:continue
            candidates=[a for a in view["annexes"] if (a["file"],a["supplier"],a["parcel"],a["desk"],a["duty"])==
                (view["file"],view["supplier_entity"],view["parcels"][role],role,duty) and
                (a["prior_principal"],a["old_signature"],a["new_principal"],a["new_signature"],a["post"])==
                (view["outgoing_buyer"],view["outgoing_buyer"],view["department"],view["department"],registry["release_roster"][role])
                and a["estate"]=="live" and max(a["filed"],a["effective"])<=close]
            annex=next(iter(candidates),None)
            if not annex:continue
            eligible=set()
            for handle in licensed:
                warrant=[w for w in view["circulation_warrants"] if (w["remit"],w["parcel"],w["dossier"],w["edition"],w["to_holder"],w["from_holder"])==
                         (annex["remit"],annex["parcel"],view["file"],handle,annex["post"],annex["prior_post"]) and
                         (w["from_principal"],w["to_principal"],w["accepted_by"],w["successor_instrument"])==
                         (view["outgoing_buyer"],view["department"],view["department"],annex["instrument"])
                         and w["signed_by_custodian"]==w["custodian"] and max(w["registered"],w["effective"])<=close]
                if warrant and max(warrant,key=lambda w:w["sequence"])["scope"]=="reference":eligible.add(handle)
            if not eligible:continue
            served=False
            for prior in view["archived_delivery"]:
                if (prior["file"],prior["parcel"],prior["desk"],prior["remit"],prior["purpose"],prior["sender"],prior["received_by"])!=(
                    view["file"],annex["parcel"],role,annex["remit"],duty,view["outgoing_buyer"],annex["prior_post"]):continue
                if set(prior["basis"])!=eligible or prior["issued"]>close:continue
                for m in view["migration_minutes"]:
                    if (m["receipt"],m["adopting_instrument"],m["remit"],m["purpose"],m["parcel"],m["file"])!=(
                        prior["receipt"],annex["instrument"],annex["remit"],duty,annex["parcel"],view["file"]):continue
                    if (m["from_buyer"],m["signed_from"],m["to_buyer"],m["signed_to"],m["from_holder"],m["to_holder"],m["service_address"])!=(
                        view["outgoing_buyer"],view["outgoing_buyer"],view["department"],view["department"],annex["prior_post"],annex["post"],registry["counter_directory"][role]):continue
                    if m["registered"]<=close:served=True
            if not served:pending.update(eligible)
        work[role]=legacy
        if pending:result[role]=sorted(pending)
    return result,work
