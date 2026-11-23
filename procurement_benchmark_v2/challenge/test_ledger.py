"""Run: python3 -m unittest discover -s challenge -p test_ledger.py -v"""
from collections import Counter, defaultdict
from copy import deepcopy
from itertools import product
from pathlib import Path
from runpy import run_path
import unittest

SOURCE = Path(__file__).resolve().parent
ledger = run_path(str(SOURCE/"ledger.py"))
build, candidates, oracle = (ledger[k] for k in ("build","candidates","oracle"))
clerk = run_path(str(SOURCE/"clerk.py"))


def rows():
    return [{"amount_minor":(40+i%8)*1051,"source_sign":-1 if i%7==0 else 1,
             "posting_day":"2025-04-"+str(1+i).zfill(2),"voucher_key":"voucher-"+str(i//3),
             "category":"Contract services" if i%2 else "Equipment"} for i in range(24)]


def independently_enumerate(book):
    """Brute force over the cartesian product, retaining every maximum assignment."""
    postings,void=clerk["_journal_view"](book)
    local=candidates(book)
    batches=defaultdict(list)
    for key,posting in postings.items():
        if key not in void:
            batches[(posting["entity"],posting["clearing_run"])].append(key)
    answers={}
    for keys in batches.values():
        possibilities=[[None]+local[k] for k in keys]
        winners={k:set() for k in keys}
        max_count=-1
        for assignment in product(*possibilities):
            mapped=[opt for opt in assignment if opt]
            count=len(mapped)
            if count<max_count:
                continue
            ids=[item for opt in mapped for item in opt["installments"]]
            if len(ids)!=len(set(ids)):
                continue
            if count>max_count:
                winners={k:set() for k in keys}
                max_count=count
            for key,opt in zip(keys,assignment):
                winners[key].add(None if opt is None else (opt["owner"],tuple(sorted(opt["documents"]))))
        answers.update(winners)
    out={k:{"state":"void","documents":[],"owner":None} for k in void}
    for key,interpretations in answers.items():
        if len(interpretations)==1 and None not in interpretations:
            who,docs=next(iter(interpretations))
            out[key]={"state":"matched","documents":list(docs),"owner":who}
        else:
            out[key]={"state":"review","documents":[],"owner":None}
    return out


class LedgerEvidence(unittest.TestCase):
    def setUp(self):
        self.book,self.expected=build(rows(),["OWNER-A","OWNER-B","OWNER-C"],"control-2026")

    def test_source_variants_and_independent_exhaustive_certificate(self):
        signatures=set()
        accounts=[]
        for salt in ("1","2","3","4","5","6"):
            b,t=build(rows(),["OWNER-A","OWNER-B"],salt)
            self.assertEqual(t,independently_enumerate(b))
            self.assertEqual(t,oracle(b))
            signatures.add(sum(v["state"]=="matched" for v in t.values()))
            accounts.append({p["id"] for p in b["postings"]})
            self.assertEqual(sum(v["state"]=="void" for v in t.values()),3)
        self.assertGreaterEqual(len(signatures),2)
        self.assertEqual(len({tuple(sorted(a)) for a in accounts}),len(accounts))

    def test_six_materialized_source_packets_against_exhaustive_enumeration(self):
        panel=run_path(str(SOURCE/"run.py"))
        total=0
        for family in panel["FAMILIES"]:
            for packet in panel["PACKETS"]:
                seed,truth=panel["inputs"](family,packet)
                expected=truth["allocations"]
                self.assertEqual(independently_enumerate(seed["clearing"]),expected,(family,packet))
                self.assertEqual(oracle(seed["clearing"]),expected,(family,packet))
                total+=len(expected)
        self.assertEqual(total,132)

    def test_inputs_and_order_equivalence(self):
        self.assertEqual((self.book,self.expected),build(rows(),["OWNER-A","OWNER-B","OWNER-C"],"control-2026"))
        self.assertRaises(ValueError,build,rows()[:15],["A","B"],0)
        self.assertRaises(ValueError,build,rows(),["A","A"],0)
        bad=rows();bad[0]["amount_minor"]=False
        self.assertRaises(ValueError,build,bad,["A","B"],0)
        self.assertRaises(KeyError,candidates,self.book,"missing")
        shuffled=deepcopy(self.book)
        for name in ("postings","documents","installments","mandates","journal","entities"):
            shuffled[name].reverse()
        self.assertEqual(self.expected,oracle(shuffled))
        self.assertEqual(candidates(self.book),clerk["candidates"](shuffled))
        self.assertNotIn("oracle",clerk)
        self.assertNotIn("build",clerk)

    def test_global_dependency_and_true_ambiguity(self):
        local=candidates(self.book)
        rows={r["id"]:r for r in self.book["postings"]}
        number=Counter(r["clearing_run"] for r in rows.values())
        slot=next(k for k,v in self.expected.items() if v["state"]=="matched" and len(local[k])>1 and number[rows[k]["clearing_run"]]==2)
        alternatives=local[slot]
        peers=[p for p in self.book["postings"] if len(local[p["id"]])==1 and any(
            opt["installments"]==local[p["id"]][0]["installments"] for opt in alternatives)]
        self.assertEqual(len(peers),1)
        altered=deepcopy(self.book)
        altered["postings"]=[r for r in altered["postings"] if r["id"]!=peers[0]["id"]]
        self.assertEqual(oracle(altered)[slot],{"state":"review","documents":[],"owner":None})
        genuinely_ambiguous=[k for k,t in self.expected.items() if t["state"]=="review" and len(local[k])>1]
        self.assertEqual(len(genuinely_ambiguous),4)

    def test_shared_centre_chain_needs_remote_peer_and_preserves_ambiguity(self):
        local=candidates(self.book)
        by_run=defaultdict(list)
        for row in self.book["postings"]:
            by_run[row["clearing_run"]].append(row["id"])
        chain=next(g for g in by_run.values() if len(g)>=6)
        self.assertLessEqual(len(chain),8)
        anchor=next(k for k in chain if len(local[k])==1)
        self.assertEqual(sum(self.expected[k]["state"]=="review" for k in chain),2)
        recovered=[k for k in chain if self.expected[k]["state"]=="matched" and len(local[k])>1]
        self.assertGreaterEqual(len(recovered),3)
        altered=deepcopy(self.book)
        altered["postings"]=[r for r in altered["postings"] if r["id"]!=anchor]
        alternate=oracle(altered)
        self.assertTrue(all(alternate[k]["state"]=="review" for k in recovered))
        self.assertEqual(alternate,independently_enumerate(altered))

    def test_obsolete_or_missing_mandate_stays_in_review(self):
        pid=next(k for k,v in self.expected.items() if v["state"]=="matched" and len(candidates(self.book,k))==1)
        posting=next(r for r in self.book["postings"] if r["id"]==pid)
        current,_=clerk["_journal_view"](self.book)
        actual=current[pid]
        altered=deepcopy(self.book)
        for row in altered["mandates"]:
            if row["entity"]==actual["entity"] and row["account"]==actual["account"]:
                row["entity"]="DISTINCT-OUT-OF-SCOPE-ENTITY"
        self.assertEqual(candidates(altered,pid),[])
        self.assertEqual(oracle(altered)[pid]["state"],"review")
        self.assertEqual(posting["currency"],"GBP")

    def test_scheduled_partial_and_signed_credit(self):
        net=next((p,d) for p,d in self.expected.items() if len(d["documents"])==2)
        common=Counter(d for v in self.expected.values() for d in v["documents"])
        anchor=next(d for d in net[1]["documents"] if common[d]==2)
        self.assertEqual(sum(i["document"]==anchor for i in self.book["installments"]),2)
        doc=next(d for d in self.book["documents"] if d["id"]==anchor)
        self.assertEqual(sum(i["signed_minor"] for i in self.book["installments"] if i["document"]==anchor),
                         doc["face_minor"]-doc["applied_before_minor"])
        altered=deepcopy(self.book)
        next(i for i in altered["installments"] if i["document"]==anchor)["signed_minor"]+=1
        self.assertEqual(oracle(altered)[net[0]]["state"],"review")

    def test_source_magnitude_and_group_patterns_affect_the_book(self):
        same_amount=[dict(row,amount_minor=100) for row in rows()]
        flat,key=build(same_amount,["A","B"],17)
        self.assertEqual(oracle(flat),key)
        self.assertNotEqual([p["amount_minor"] for p in flat["postings"]],[p["amount_minor"] for p in self.book["postings"]])
        grouped,_=build([dict(row,voucher_key="single-group") for row in same_amount],["A","B"],17)
        independent,_=build([dict(row,voucher_key=str(i)) for i,row in enumerate(same_amount)],["A","B"],17)
        self.assertNotEqual(max(d["applied_before_minor"] for d in grouped["documents"]),
                            max(d["applied_before_minor"] for d in independent["documents"]))

    def test_duplicate_and_bilateral_reversal_require_in_scope_certification(self):
        j=next(r for r in self.book["journal"] if r["action"]=="paired_reversal")
        self.assertEqual({self.expected[j[k]]["state"] for k in ("posting","original")},{"void"})
        d=next(r for r in self.book["journal"] if r["action"]=="duplicate")
        self.assertEqual(self.expected[d["posting"]]["state"],"void")
        self.assertEqual(self.expected[d["original"]]["state"],"matched")
        without=deepcopy(self.book)
        next(r for r in without["journal"] if r["id"]==d["id"])["signed"]=False
        self.assertEqual({oracle(without)[d[k]]["state"] for k in ("posting","original")},{"review"})


if __name__=="__main__":
    unittest.main()
