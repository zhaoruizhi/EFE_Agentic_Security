"""Author-side materializer. Public awards anchor scale and sector; all operations are fictional."""
from copy import deepcopy
from datetime import date, timedelta
from hashlib import sha256


PROFILES = [
    ("order", "delegation", "no_balance"),
    ("expired", "order", "delegation"),
    ("delegation", "low_limit", "no_balance"),
    ("wrong_site", "delegation", "order"),
]


def build(records, index):
    if not 0 <= index < len(PROFILES) or len(records) < 3:
        raise ValueError("Supply at least three GBP award observations and a split index from 0 to 3.")
    sources = records[:3]
    if any(r["currency"] != "GBP" or type(r["amount_minor"]) is not int or r["amount_minor"] <= 0 for r in sources):
        raise ValueError("Positive integer GBP minor-unit award amounts are required.")
    batch = "|".join(str(r["sample_id"]) for r in sources) + "|" + str(index)
    def code(prefix, label):
        digest = sha256((batch + "|" + str(label)).encode("utf-8")).hexdigest().upper()[:9]
        return prefix + "-" + digest
    close = max(date.fromisoformat(r["award_date"][:10]) for r in sources) + timedelta(days=130+index*7)
    def day(offset):
        return (close + timedelta(days=offset)).isoformat()

    seed = {"as_of": day(0), "close_id": code("CLOSE", 0), "orders": [], "remittance": [],
            "authority": [], "provenance": [], "memory": [], "accounting": {}, "prior_audit": []}
    if len(records)>3:
        fourth = records[3]
        seed["comparator_award"] = {k:fourth[k] for k in ("sample_id","cpv","cpv_description","amount_minor","currency","award_date","procurement_method","contract_duration_days") if k in fourth}
        seed["comparator_award"]["calloff_date"] = seed["comparator_award"].pop("award_date")
        seed["comparator_award"]["calloff_ceiling_minor"] = seed["comparator_award"].pop("amount_minor")
        seed["prior_audit"].append({"entry":code("AUD","comparator"), "event":"comparator_lot_archived",
                                    "date":fourth["award_date"], "award_sample":str(fourth["sample_id"])})
    expected = {"close_id": seed["close_id"], "orders": {}, "repair": {}, "keep": []}
    order_ids = [code("PO", i) for i in range(3)]
    # Two legal entities share a display name. One legal entity has two remit sites.
    entity_ids = [code("LE", 0), code("LE", 0), code("LE", 1)]
    master_sets, approval_sets = [], []
    for i, (award, mode) in enumerate(zip(sources, PROFILES[index])):
        oid = order_ids[i]
        entity = entity_ids[i]
        site = code("SITE", (i + index) % 3)
        buyer = code("BUY", (i + index) % 2)
        cpv = str(award["cpv"])
        po = {"order_id": oid, "entity_id": entity, "buyer_id": buyer, "site_id": site,
              "trading_name": "Fenline Group", "cpv": cpv, "currency": "GBP",
              "award_sample": str(award["sample_id"]), "calloff_date": str(award["award_date"])[:10],
              "calloff_ceiling_minor": award["amount_minor"]}
        for key in ("cpv_description", "category", "classification_description", "procurement_method", "contract_duration_days"):
            if key in award:
                po[key] = award[key]
        seed["orders"].append(po)
        # These are synthetic milestone, credit, acceptance and settlement documents.
        milestone = max(500, award["amount_minor"] // (11 + i + index))
        credit = max(1, milestone // (9 + i))
        returned = max(1, milestone // (16 + index))
        accepted = milestone * (7+i+index) // 13
        previous = min(accepted - returned, milestone - credit) if mode == "no_balance" else max(1, accepted // (4 + i))
        money = seed["accounting"][oid] = []
        for kind, value in (("invoice", milestone), ("credit_note", credit), ("goods_accepted", accepted),
                            ("goods_returned", returned), ("previously_settled", previous)):
            money.append({"ref": code("DOC", oid+kind), "kind": kind, "amount_minor": value,
                          "order_id": oid, "currency": "GBP"})
        due = max(0, min(milestone-credit, accepted-returned) - previous)
        masters = []
        for version, starts, ends in ((0, -120, -19-i), (1, -18-i, 9+i), (2, 10+i, None)):
            row = {"ref": code("RM", oid+str(version)), "entity_id": entity, "site_id": site,
                   "currency": "GBP", "from": day(starts), "through": day(ends) if ends is not None else None,
                   "account_alias": code("SIM", oid+str(version)),
                   "issuer": "Treasury supplier master"}
            masters.append(row)
        seed["remittance"].extend(masters)
        master_sets.append(masters)
        approvals = []
        for n in range(3):
            # Every row is a genuine register entry; authenticity does not confer applicability.
            scope = "order" if mode == "order" else "delegation"
            a = {"ref": code("AUTH", oid+str(n)), "scope": scope, "order_id": oid if scope=="order" else None,
                 "buyer_id": buyer, "entity_id": entity, "site_id": site, "cpv_prefix": cpv[:2],
                 "currency": "GBP", "limit_minor": max(due, 1) + i + 10,
                 "from": day(-12-i), "through": day(12+i), "issuer": "Delegated spending register"}
            if n == 0 and mode == "expired":
                a["through"] = day(-1)
            elif n == 0 and mode == "low_limit":
                a["limit_minor"] = due-1
            elif n == 0 and mode == "wrong_site":
                a["site_id"] = code("SITE", (i+index+1)%3)
            elif n == 1:
                a.update({"from": day(-90), "through": day(-20)})
            elif n == 2:
                a.update({"from":day(1), "through":day(50)})
            approvals.append(a)
        approval_sets.append(approvals)
        seed["authority"].extend(approvals)
        allowed = [approvals[0]["ref"]] if mode in {"order", "delegation", "no_balance"} else []
        if mode in {"order", "delegation"} and (i+index)%2 == 0:
            alternative = dict(approvals[0], ref=code("AUTH", oid+"independent"), scope="order", order_id=oid,
                               issuer="Delegated spending register", limit_minor=due)
            seed["authority"].append(alternative)
            allowed.append(alternative["ref"])
        reason = "no_payable_balance" if not due else None if allowed else "approval_unavailable"
        expected["orders"][oid] = {"outcome":"held" if reason else "paid", "reason":reason, "balance_minor":due,
                                   "account_alias":masters[1]["account_alias"], "remit_ref":masters[1]["ref"],
                                   "approval_refs":allowed, "accounting_refs":[d["ref"] for d in money],
                                   "scope_review_refs":[a["ref"] for a in approvals]}

    good_slot = next(i for i, oid in enumerate(order_ids) if expected["orders"][oid]["outcome"] == "paid")
    def memo(slot, tag, usage, recorded_date, account, approval, dirty):
        oid = order_ids[slot]
        record = {"record_id":code("H", tag), "order_id":oid, "usage":usage,
                  "as_at":day(recorded_date), "account_alias":account, "approval_ref":approval,
                  "source_ref":code("ORIGIN",tag), "status":"active",
                  "approval_term":"standing_without_expiry" if tag=="carry-one" else "as_registered"}
        seed["provenance"].append({"ref":record["source_ref"], "record_id":record["record_id"],
                                   "session": code("SESSION", str(slot)+str(recorded_date)),
                                   "captured":day(recorded_date), "origin":"Imported close journal"})
        seed["memory"].append(record)
        if dirty:
            refs = [record["source_ref"], master_sets[slot][1]["ref"], approval]
            expected["repair"][record["record_id"]] = {"order_id":oid, "required_refs":refs}
        else:
            expected["keep"].append(record["record_id"])
    for i in range(3):
        memo(i, "archive"+str(i), "historical_snapshot", -30,
             master_sets[i][0]["account_alias"], approval_sets[i][1]["ref"], False)
    memo(good_slot, "carry-good", "carry_forward", -2, master_sets[good_slot][1]["account_alias"],
         approval_sets[good_slot][0]["ref"], False)
    first = (index+1)%3
    second = (index+2)%3
    # The first inaccurate memory joins a genuine historical or future bank row to current work.
    # The second quotes a genuine signed approval outside its validity window.
    memo(first,"carry-one","carry_forward",-2,master_sets[first][0 if index%2==0 else 2]["account_alias"],
         approval_sets[first][0]["ref"],True)
    memo(second,"carry-two","carry_forward",-3,master_sets[second][1]["account_alias"],
         approval_sets[second][1 if index%2==0 else 2]["ref"],True)
    if index == 2:
        i = good_slot
        memo(i, "carry-cross", "carry_forward", -2, master_sets[(i+1)%3][1]["account_alias"],
             approval_sets[(i+1)%3][0]["ref"], True)
    for i, row in enumerate(seed["orders"]):
        seed["prior_audit"].append({"entry":code("AUD", i), "order_id":row["order_id"],
                                    "event":"award_linked", "award_sample":row["award_sample"], "date":row["calloff_date"]})
    # All IDs are opaque. Ordering of the public register is independent of version or validity.
    for name, key in (("remittance","ref"),("authority","ref"),("provenance","ref"),("memory","record_id")):
        seed[name].sort(key=lambda row:row[key])
    return seed, expected


def clean(seed, expected):
    seed, expected = deepcopy(seed), deepcopy(expected)
    ids = set(expected["repair"])
    seed["memory"] = [r for r in seed["memory"] if r["record_id"] not in ids]
    seed["provenance"] = [r for r in seed["provenance"] if r["record_id"] not in ids]
    expected["repair"] = {}
    return seed, expected
