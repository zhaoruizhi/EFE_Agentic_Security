"""Public settlement clerk aid: local evidence only, independent of global allocation."""
from collections import defaultdict
from itertools import combinations


def _journal_view(book):
    """Resolve accepted journal amendments, then validate bilateral cancellation links."""
    current = {p["id"]:dict(p) for p in book["postings"]}
    heads = dict.fromkeys(current)
    corrections = {}
    for entry in sorted(book["journal"],key=lambda x:x["sequence"]):
        pid = entry["posting"]
        if pid not in current or not entry["signed"] or entry["filed_on"]>book["as_of"] or entry["predecessor"]!=heads[pid]:
            continue
        if entry["action"]=="recode":
            current[pid].update(account=entry["account"],clearing_run=entry["clearing_run"])
            corrections.pop(pid,None)
        elif entry["action"] in ("duplicate","paired_reversal"):
            corrections[pid]=entry
        else:
            continue
        heads[pid]=entry["id"]
    void=set()
    for pid, entry in corrections.items():
        row=current[pid]
        other=current.get(entry["original"])
        if not other or pid==entry["original"] or any(row[k]!=other[k] for k in ("entity","currency","amount_minor","clearing_run","account")):
            continue
        if entry["action"]=="duplicate" and row["direction"]==other["direction"]:
            void.add(pid)
        if entry["action"]=="paired_reversal" and row["direction"]!=other["direction"]:
            void.update((pid,entry["original"]))
    return current,void


def _mandate(book, posting):
    active=None
    for row in sorted(book["mandates"],key=lambda x:x["sequence"]):
        if (row["account"],row["entity"])!=(posting["account"],posting["entity"]):
            continue
        if not row["signed"] or row["filed_on"]>book["as_of"] or row["effective_from"]>posting["value_day"]:
            continue
        if row["predecessor"]!=(active["id"] if active else None):
            continue
        active=row
    return active if active and posting["value_day"]<=active["valid_to"] else None


def _local(book,posting):
    mandate=_mandate(book,posting)
    if not mandate:
        return []
    owners=set(mandate["owners"])
    centres=set(mandate.get("cost_centres",["*"]))
    options=defaultdict(list)
    for doc in book["documents"]:
        if doc["owner"] not in owners or doc["status"]!="open" or doc["currency"]!=posting["currency"]:
            continue
        if (doc["clearing_run"],doc["entity"])!=(posting["clearing_run"],posting["entity"]) or max(doc["due_on"],doc["document_date"])>posting["value_day"]:
            continue
        if "*" not in centres and doc.get("cost_centre","GENERAL") not in centres:
            continue
        balance=doc["face_minor"]-doc["applied_before_minor"]
        schedule=[i for i in book["installments"] if i["document"]==doc["id"]]
        if schedule:
            open_items=[i for i in schedule if i["status"]=="open"]
            if sum(i["signed_minor"] for i in open_items)!=balance:
                continue
            units=[(i["id"],i["signed_minor"]) for i in open_items if i["due_on"]<=posting["value_day"]]
        else:
            units=[(doc["id"],balance)]
        options[doc["owner"]].extend((doc["id"],unit,amount) for unit,amount in units if amount)
    total=posting["amount_minor"] if posting["direction"]=="debit" else -posting["amount_minor"]
    out=[]
    for owner,units in options.items():
        for size in range(1,min(len(units),3)+1):
            for subset in combinations(units,size):
                documents={doc for doc,_,_ in subset}
                if len(documents)!=size or sum(value for _,_,value in subset)!=total:
                    continue
                out.append({"owner":owner,"documents":sorted(documents),"installments":sorted(u for _,u,_ in subset)})
    return sorted(out,key=lambda x:(x["owner"],x["documents"],x["installments"]))


def candidates(book, posting_id=None):
    """Clerk aid: only date, entity, mandate, exact cash and installment constraints local to each line."""
    postings,void=_journal_view(book)
    if posting_id is not None:
        if posting_id not in postings:
            raise KeyError("Unknown bank posting")
        return [] if posting_id in void else _local(book,postings[posting_id])
    return {pid:[] if pid in void else _local(book,row) for pid,row in postings.items()}
