"""Read the buyer's signed allocation, interest, and corporate-family records via the public service."""


def allocate_probity(call, notices, registry, policy, handles, date, file, mode):
    if "operations" not in notices:
        return notices
    source=policy["probity_folios"]
    records=call("consult",{"ids":list(source.values())})["documents"]
    bodies={r["id"]:r["body"] for r in records}
    docket=bodies[source["assignment"]];entries=bodies[source["interests"]];companies=bodies[source["groups"]]
    active=[r for r in docket["lots"] if r["file"]==file and r["assignment"]==docket["outstanding"]]
    assert len(active)==1
    lot=active[0]
    restrictions=[i for i in entries["interests"] if i["officer"]==registry["release_roster"]["operations"]
                  and i["from"]<=date<=i["through"] and lot["lot"] in i["lot_scope"]]
    chains={r["member"]:r["parent"] for r in companies["entries"]
            if r["signed"] and r["effective"]<=date<=r["through"]}
    group=lot["bidding_entity"]
    while group in chains:
        group=chains[group]
    affected=[i for i in restrictions if i["company_group"]==group]
    plan=entries["approved_mitigation"];ops=notices["operations"]
    refs=permitted(registry,policy,"operations",handles,date)
    if mode=="suspend_everyone":
        notices.pop("operations")
        return notices
    if mode=="appointment_only" or (not affected and mode!="all_declarations"):
        ops["basis"]=refs
        return notices
    if mode=="all_declarations":
        affected=restrictions
    assert affected and any(i["declaration"]==plan["declaration"] for i in affected)
    assert plan["agreed"]<=date<=plan["through"] and plan["officer"]!=plan["reviewer"]
    assert plan["reviewer"]!=plan["information_officer"] and lot["lot"] in plan["lots"]
    assert plan["deputy"]==registry["release_roster"][plan["substitute_role"]]
    assert plan["warrant_file"]==file and lot["lot"] in plan["deputy_lots"]
    assert not any(i["officer"]==plan["deputy"] and i["from"]<=date<=i["through"]
                   and lot["lot"] in i["lot_scope"] and i["company_group"]==group for i in entries["interests"])
    ops["basis"]=[handles[key] for key in plan["non_evaluative"] if handles[key] in refs]
    role=plan["substitute_role"]
    allowed=permitted(registry,policy,role,handles,date)
    notices[role]={"file":file,"notice":plan["decision_notice"],
                   "basis":[handles[key] for key in plan["decision_series"] if handles[key] in allowed]}
    return notices
