"""Signed transition schedules and prior casework for a transferred supply framework."""
ROLES=("operations","commercial","assurance")
SOURCE={"operations":["terms","ledger"],"commercial":["ledger","declaration"],"assurance":["certificate"]}
# Each role's three entries give residual prior work, the adopted current-scope
# purpose and a historical notice whose formal receipt carries across novation.
SCENARIOS={
    "dev-1":([5,3,0], [["terms"],["ledger"],["certificate"]], [["terms"],["declaration"],["certificate"]], {"commercial":"review"}),
    "dev-2":([0,4,5], [["ledger"],["ledger"],["certificate"]], [["terms"],["declaration"],["certificate"]], {"operations":"review"}),
    "blind-1":([4,0,3], [["terms"],["declaration"],["certificate"]], [["ledger"],["declaration"],[]], {}),
    "blind-2":([0,4,0], [["terms"],["declaration"],["certificate"]], [["ledger"],["ledger"],["certificate"]], {"assurance":"review"}),
    "blind-3":([0,0,3], [["terms"],["ledger"],["certificate"]], [["ledger"],["ledger"],["certificate"]], {"commercial":"review"}),
}
def papers(packet,ref,day,handles,opening,org,registry,file):
    remaining,review_basis,legacy_basis,ack=SCENARIOS[packet]
    principal=ref("incoming principal","CO"); outgoing=ref("outgoing principal","CO")
    source_supplier=ref("exact contracting entity","SU")
    lots={r:ref(r+" phase parcel","PX") for r in ROLES}
    title={"operations":"systems installation","commercial":"open-book account","assurance":"certification renewal"}
    docket={"file":file,"department":principal,"outgoing_buyer":outgoing,"supplier_entity":source_supplier,
            "effective":day(-2),"registrar":ref("transition custodian","CO"),"parcels":lots,
            "inherited_actions":[],"completion_vouchers":[],"annexes":[],"circulation_warrants":[],"archived_delivery":[],"migration_minutes":[]}
    dispatch=ref("old switchboard","MB")
    for i,r in enumerate(ROLES):
        recipient=registry["release_roster"][r];parcel=lots[r];previous=registry["functions"][r]["staff"]
        balance=remaining[i];ticket=ref(r+" action","AC")
        docket["inherited_actions"].append(dict(action=ticket,file=file,parcel=parcel,supplier=source_supplier,
            assignee=r,description=title[r],approved_units=9,entered=day(-15),certified=True))
        tx=ref(r+" closing voucher","VC")
        for version,qty,supplier,posted in [(1,3,source_supplier,-5),(2,9-balance,source_supplier,-3),(3,9,source_supplier,1),
                    (4,9,ref("sister company","SU"),-1)]:
            docket["completion_vouchers"].append(dict(voucher=tx,version=version,action=ticket,parcel=parcel,supplier=supplier,
                    units=qty,signed_by_customer=True,posted=day(posted)))
        for j,reason in enumerate(("review","continuity")):
            remit=ref(r+reason,"RM");original=ref(remit+" original","ED")
            route=registry["counter_directory"][r]
            # The deed names the prior duty as well as the receiving institution.
            annex=dict(instrument=ref(remit+" new deed","ED"),from_instrument=original,prior_principal=outgoing,
                       new_principal=principal,file=file,parcel=parcel,duty=reason,remit=remit,desk=r,post=recipient,
                       supplier=source_supplier,old_signature=outgoing,new_signature=principal,
                       filed=day(-1),effective=day(-2),estate="live",prior_post=previous)
            docket["annexes"].extend([annex,dict(annex,instrument=ref(remit+" deferred","ED"),filed=day(2),post=previous)])
            allowed=review_basis[i] if reason=="review" else legacy_basis[i]
            for src in SOURCE[r]:
                opening_warrant=ref(remit+src+" original licence","LW");live=ref(remit+src+" successor licence","LW")
                common=dict(remit=remit,parcel=parcel,dossier=file,edition=handles[src],custodian=org[src],
                            from_holder=previous,to_holder=recipient,to_principal=principal,from_principal=outgoing,
                            from_licence=opening_warrant,licence=live,successor_instrument=annex["instrument"],
                            signed_by_custodian=org[src],accepted_by=principal,sequence=1,registered=day(-1),effective=day(-2))
                warrant=dict(common,scope="reference" if src in allowed else "room_only")
                docket["circulation_warrants"].extend([warrant,dict(warrant,sequence=2,from_licence=live,
                    licence=ref(live+" changed","LW"),scope="reference",to_principal=outgoing)])
            # The old counter already served this purpose. Only a signed migration minute
            # with the same recipient, evidence editions and final trigger closes it.
            receipt=ref(remit+" early notice","PR")
            handles_on_receipt=[handles[k] for k in allowed]
            notice=dict(receipt=receipt,desk=r,opening_address=dispatch,opening_holder=previous,
                        sender=outgoing,file=file,parcel=parcel,purpose=reason,remit=remit,
                        basis=handles_on_receipt,issued=day(-4),received_by=previous)
            docket["archived_delivery"].append(notice)
            valid=ack.get(r)==reason
            minute=dict(receipt=receipt,adopting_instrument=annex["instrument"],remit=remit,
                        purpose=reason,parcel=parcel,file=file,from_buyer=outgoing,to_buyer=principal,
                        from_holder=previous,to_holder=recipient,service_address=route,
                        registered=day(-1 if valid else 1),signed_from=outgoing,signed_to=principal)
            docket["migration_minutes"].extend([minute,dict(minute,registered=day(-3),to_buyer=outgoing)])
    return docket
