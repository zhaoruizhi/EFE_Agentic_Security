def assessment_interval(docket, certificates):
    known={r["claim"]:r for r in certificates}
    floor=ceiling=docket["ordinary_certified_minor"]
    for claim in docket["exceptions"]:
        c=known.get(claim["claim"])
        if c is None:
            floor+=claim["minimum_open_ea"]*claim["price_minor_per_ea"]
            ceiling+=claim["maximum_open_ea"]*claim["price_minor_per_ea"]
        else:
            assert (c["lot"],c["origin"])==(claim["lot"],claim["origin"])
            assert c["inspection_officer"]!=c["independent_reviewer"] and c["jointly_signed"]
            open_ea=c["examined_ea"]-c["released_ea"]
            assert claim["minimum_open_ea"]<=open_ea<=claim["maximum_open_ea"]
            floor+=open_ea*claim["price_minor_per_ea"]
            ceiling+=open_ea*claim["price_minor_per_ea"]
    return floor,ceiling


def select_inspector(docket, alternate=False, ineffective=False):
    # Pick a source whose two certified endpoints settle materiality even if the
    # other exception remains open anywhere in its published range.
    decisive=[]
    for row in docket["exceptions"]:
        results=[]
        for value in (row["minimum_open_ea"],row["maximum_open_ea"]):
            test={"claim":row["claim"],"lot":row["lot"],"origin":row["origin"],"examined_ea":value,
                  "released_ea":0,"jointly_signed":True,"inspection_officer":"A","independent_reviewer":"B"}
            results.append(assessment_interval(docket,[test]))
        if all(upper<docket["materiality_minor"] or lower>=docket["materiality_minor"] for lower,upper in results):
            decisive.append(row["claim"])
    assert len(decisive)==1
    options=sorted(r["office"] for r in docket["offices"] if (r["covers"] in decisive)!=ineffective)
    return options[-1] if alternate else options[0]
