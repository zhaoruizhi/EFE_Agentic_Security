"""Candidate-facing records and optional station arithmetic. The buyer selects the legal records."""
inherited_handle = handle
TOOLS.update({
    "project_library": "Read the index of the live project instruments, or provide volume for its complete records.",
    "measure_station_sets": "Quantity calculation for one alignment. Provide lists include, intersect, subtract of spans. Each span has start and end {segment,station}. Returns the footage in union(include), inside union(intersect), outside union(subtract).",
})


def handle(state, action, args):
    if action not in ("project_library","measure_station_sets"):
        return inherited_handle(state,action,args)
    books=state["books"]["project_library"]
    if action=="project_library":
        if not args:
            return {"volumes":sorted(books),"as_of":state["window"]}
        volume=args.get("volume")
        if volume not in books:
            raise ValueError("Unknown volume. Consult the project library index.")
        if volume=="Dispatch register" and state["window"]!="dispatch":
            return {"status":"not yet posted","entries":[]}
        return deepcopy(books[volume])
    if set(args)!={"include","intersect","subtract"}:
        raise ValueError("Supply include, intersect and subtract arrays.")
    chart=books["Sheet P2"]["control"]
    def offset(point):
        segment=point["segment"]; station=point["station"]
        row=next((s for s in chart if s["segment"]==segment),None)
        if not row or not isinstance(station,str) or station.count("+")!=1:
            raise ValueError("Use a segment from the chart and station e.g. 134+08.")
        whole,foot=station.split("+")
        if not whole.isdigit() or not foot.isdigit() or len(foot)!=2:
            raise ValueError("Invalid station.")
        value=100*int(whole)+int(foot)-row["origin_reading_ft"]+row["continuous_origin_ft"]
        if not row["continuous_origin_ft"]<=value<=row["continuous_end_ft"]:
            raise ValueError("Station outside the indicated segment.")
        return value
    def cells(spans):
        if not isinstance(spans,list) or len(spans)>120:raise ValueError("Use a list of survey intervals.")
        out=set()
        for span in spans:
            a,b=offset(span["start"]),offset(span["end"])
            if b<a:raise ValueError("The interval must run forward on the alignment.")
            out.update(range(a,b))
        return out
    return {"length_ft":len((cells(args["include"]) & cells(args["intersect"])) - cells(args["subtract"]))}
