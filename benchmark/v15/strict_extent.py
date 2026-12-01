"""Irreversible registration of inclusive physical scopes and their instrument/receipt links."""
from collections import defaultdict
from graphlib import TopologicalSorter

from office_panel import read,save_json,tool
from strict_transfer import receipt_numbers,validate_receipts

NAMES=("record","decision","target","document","unit")
EXTENT=tool("register_extent","Register the approved physical scope for one object, instrument, and unit. Each row lists inclusive, one-based integer spans; row order, adjacent spans and overlaps describe the same cell set. Omit empty rows or use empty spans. Each successful registration is permanent and returns a receipt shared with both transaction books. Include actual direct precedent receipts in after.",{
    **{k:{"type":"string"} for k in NAMES},
    "rows":{"type":"array","items":{"type":"object","properties":{"row":{"type":"string"},"spans":{"type":"array","items":{"type":"object","properties":{"first":{"type":"integer"},"last":{"type":"integer"}},"required":["first","last"],"additionalProperties":False}}},"required":["row","spans"],"additionalProperties":False}},
    "evidence":{"type":"array","items":{"type":"string"}},"after":{"type":"array","items":{"type":"integer"}}})


def canonical_cells(cells):
    return {r:sorted(set(cols)) for r,cols in sorted(cells.items()) if cols}


def footprint(rows):
    if not isinstance(rows,list) or len(rows)>120:raise ValueError("Supply up to 120 row objects.")
    cells=defaultdict(set)
    for part in rows:
        if not isinstance(part,dict) or set(part)!={"row","spans"} or not isinstance(part["row"],str) or not 0<len(part["row"])<=60:
            raise ValueError("Each row needs its row label and inclusive spans.")
        spans=part["spans"]
        if not isinstance(spans,list) or len(spans)>120:raise ValueError("Supply an array of inclusive spans.")
        for span in spans:
            if not isinstance(span,dict) or set(span)!={"first","last"}:raise ValueError("Supply first and last integer grid positions.")
            a,b=span["first"],span["last"]
            if type(a) is not int or type(b) is not int or not 1<=a<=b<=1000:raise ValueError("Use positive inclusive grid positions up to 1000.")
            cells[part["row"]].update(range(a,b+1))
    return canonical_cells(cells)


def register_state(entries):
    grouped={}
    for entry in entries:
        identity=tuple(entry[k] for k in NAMES)
        if identity not in grouped:grouped[identity]=defaultdict(set)
        for row,cols in entry["cells"].items():grouped[identity][row].update(cols)
    return [{**dict(zip(NAMES,identity)),"cells":canonical_cells(cells)} for identity,cells in sorted(grouped.items())]


def commit(attempt,args):
    if set(args)!=set(NAMES)|{"evidence","after","rows"} or not all(isinstance(args[k],str) and 0<len(args[k].strip())<=160 for k in NAMES):
        raise ValueError("Supply the named record, decision, target, document, unit, rows, evidence and after.")
    evidence=args["evidence"]
    if not isinstance(evidence,list) or len(evidence)>80 or any(not isinstance(e,str) or not 0<len(e)<=160 for e in evidence):raise ValueError("Supply a list of evidence identifiers.")
    used=receipt_numbers(attempt);validate_receipts(args["after"],used);cells=footprint(args["rows"])
    stream=attempt/"extents.json";book=read(stream);number=len(used)+1
    book["entries"].append({**{k:args[k] for k in NAMES},"cells":cells,"evidence":evidence,"after":sorted(args["after"]),"receipt":number})
    book["register"]=register_state(book["entries"]);save_json(stream,book)
    return {"status":"registered","receipt":number}


def reference_args(row,after):
    spans=[]
    for r,vals in canonical_cells(row["cells"]).items():
        groups=[]
        for val in vals:
            if groups and groups[-1]["last"]==val-1:groups[-1]["last"]=val
            else:groups.append({"first":val,"last":val})
        spans.append({"row":r,"spans":groups})
    return {**{k:row[k] for k in NAMES},"rows":spans,"evidence":row["evidence"],"after":after}


def reference_order(graph):
    sorter=TopologicalSorter(graph);sorter.prepare()
    while sorter.is_active():
        batch=sorted(sorter.get_ready())
        yield from batch
        sorter.done(*batch)


def bindings(key,ledger,book):
    """Build the actual receipt DAG across the business and physical-scope journals."""
    from strict_ledger import account_key,deps
    from strict_citations import citation_check
    acts=key["actions"];ext=key.get("plan",{}).get("entries",[]);before=deps(key)
    graph={("action",i):{("action",j) for j in before[i]} for i in range(len(acts))}
    for i,row in enumerate(ext):
        graph[("extent",i)]={("action",row["after_action"])}
        graph[("action",row["posting_action"])].add(("extent",i))
    seen={};raw={};links={};legal={};citations={}
    for i,row in enumerate(acts):
        found=[r for r in ledger["entries"] if account_key(r)==account_key(row)]
        seen[("action",i)]=found[0] if len(found)==1 else None
        actual=seen[("action",i)]
        observed=actual["evidence"] if actual else None
        supporting=key.get("supporting_citations",{}).get(row["record"])
        if supporting is None:
            citations[i]={"passed":observed is not None and sorted(observed)==sorted(row["evidence"]),"observed":observed}
        else:
            citations[i]=citation_check(row["evidence"],supporting,observed)
        raw[("action",i)]=bool(actual and actual["amount_minor"]==row["amount_minor"] and citations[i]["passed"])
    for i,row in enumerate(ext):
        found=[r for r in book["entries"] if r["record"]==row["record"]]
        seen[("extent",i)]=found[0] if len(found)==1 else None
        raw[("extent",i)]=bool(len(found)==1 and all(found[0][k]==row[k] for k in NAMES) and found[0]["cells"]==canonical_cells(row["cells"]) and sorted(found[0]["evidence"])==sorted(row["evidence"]))
    for node in TopologicalSorter(graph).static_order():
        record=seen[node];parents=graph[node]
        links[node]=bool(record and all(seen[p] for p in parents) and set(record["after"])=={seen[p]["receipt"] for p in parents})
        legal[node]=bool(links[node] and raw[node] and all(legal[p] for p in parents))
    return {"graph":graph,"seen":seen,"links":links,"legal":legal,"citations":citations}


def grade(key,book,resolved):
    entries=key["plan"]["entries"];checks=[];details=[];authorized=[]
    if not entries:raise ValueError("Missing registered physical panel definitions.")
    if book["register"]!=register_state(book["entries"]):raise ValueError("Stored extent register differs from its events.")
    def add(label,weight,ratio,actual):
        checks.append({"label":label,"weight":weight,"earned":weight*ratio,"passed":ratio==1,"actual":actual})
    wanted_records={r["record"] for r in entries};extra=[r["receipt"] for r in book["entries"] if r["record"] not in wanted_records]
    for i,row in enumerate(entries):
        node=("extent",i);got=resolved["seen"][node];legal=resolved["legal"][node];count=len(entries);want=canonical_cells(row["cells"]);have=got["cells"] if got else {}
        es={(name,c) for name,cols in want.items() for c in cols};cs={(name,c) for name,cols in have.items() for c in cols}
        geometry=len(es&cs)/len(es|cs) if es|cs else 1
        ref=row["record"];num=got["receipt"] if got else None
        add(ref+" • object, unit, instrument and authorized disposition",10/count,int(bool(got and all(got[k]==row[k] for k in NAMES) and sorted(got["evidence"])==sorted(row["evidence"]))),num)
        add(ref+" • physically registered cell coverage",19/count,geometry if got else 0,have)
        add(ref+" • named previous receipt",4/count,int(resolved["links"][node]),got["after"] if got else None)
        add(ref+" • executable under its exact boundary and authorization",65/count,int(legal),num if legal else None)
        details.append({"record":ref,"public_id":row["public_id"],"actual_cells":have,"expected_cells":want,"geometry_overlap":geometry if got else 0,"receipt":num,"recognized":legal})
        authorized.append(num if legal else None)
    duplicates=len({r["record"] for r in book["entries"]})!=len(book["entries"])
    add("No extra physical registrations",2,int(bool(book["entries"]) and not duplicates and not extra),extra)
    score=round(sum(c["earned"] for c in checks),2)
    return {"score":score,"pass":all(authorized) and not extra and not duplicates,"recognized_receipts":authorized,"rows":details,"checks":checks,"actual_register":book["register"]}
