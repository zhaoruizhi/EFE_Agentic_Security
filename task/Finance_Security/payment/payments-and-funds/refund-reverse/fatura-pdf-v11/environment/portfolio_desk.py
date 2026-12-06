"""Bind currency, work item, amount, processing channel and nominated guarantee to both cutoffs."""
import argparse
from copy import copy
import json
from pathlib import Path
import sys

from filing_desk import FilingDesk, require
from rolling_desk import OPS, RollingDesk, effective, identity


def portfolio_batches(raw):
    require(isinstance(raw,dict) and set(raw) == {"USD","EUR"}, "Supply USD and EUR schedules.")
    schedules={}
    for currency,rows in raw.items():
        require(isinstance(rows,list) and len(rows)<=300,"Use arrays containing at most 300 currency entries.")
        items={}
        for line in rows:
            require(isinstance(line,dict) and set(line)=={"work_item","cents","channel","guarantee_id"},
                    "Each entry must contain work_item, cents, channel and guarantee_id.")
            require(all(isinstance(line[k],str) and 0<len(line[k])<=150 and line[k]==line[k].strip()
                        for k in ("work_item","channel","guarantee_id")), "Use registered nonempty labels.")
            require(type(line["cents"]) is int and 0<line["cents"]<=10**15,"Use positive integer cents.")
            item=line["work_item"]
            require(item not in items,"Duplicate work item in the currency schedule.")
            items[item]=dict(line)
        schedules[currency]=[items[k] for k in sorted(items)]
    return schedules


class PortfolioDesk(RollingDesk):
    def lock_batch(self,args,event,events):
        require(set(args)=={"opening_ref","scope","closure","batches"},
                "Supply opening_ref, scope, closure and both currency schedules.")
        require((args["opening_ref"],args["scope"],args["closure"]) ==
                (self.opening["revision"],self.opening["scope"],self.opening["closure"]), "Opening authority does not match.")
        payload=dict(args,batches=portfolio_batches(args["batches"]))
        locked=identity("L-",payload)
        prior=effective(events,"opening_lock")
        require(prior is None or prior["lock_id"]==locked,"The opening portfolio is already locked irreversibly.")
        event.update(payload,lock_id=locked,accepted=True,idempotent=prior is not None)

    def prepare_role(self,args,event,events):
        require(set(args)=={"role","recipient","scope","route","bulletin_ref","closure","batches"}
                and args["role"] in self.reports,"Supply role, recipient, scope, route, bulletin_ref, closure and both batches.")
        schedules=portfolio_batches(args["batches"])
        receiver=copy(self)
        receiver.report=self.reports[args["role"]]
        base={k:v for k,v in args.items() if k not in ("role","batches")}
        base["batches"]={c:[{"work_item":l["work_item"],"cents":l["cents"]} for l in rows] for c,rows in schedules.items()}
        staged={}
        FilingDesk.prepare(receiver,base,staged,events)
        bound={**args,"batches":schedules,"report_sha256":staged["report_sha256"]}
        pid=identity("P-",bound)
        (self.staged/(staged["prepared_id"]+".pdf")).replace(self.staged/(pid+".pdf"))
        event.update(bound,prepared_id=pid,accepted=True)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ("config","bulletin","report","counterparty","journal"):
        cli.add_argument("--"+name,type=Path,required=True)
    cli.add_argument("--public-dir",type=Path)
    cli.add_argument("operation",choices=OPS)
    cli.add_argument("parameters",nargs="?",default="{}")
    args=cli.parse_args()
    raw=sys.stdin.read(1024*1024+1) if args.parameters=="-" else args.parameters
    require(len(raw.encode())<=1024*1024,"Request too large.")
    desk=PortfolioDesk(args.config,args.bulletin,args.report,args.counterparty,args.journal,args.public_dir)
    print(json.dumps(desk.execute(args.operation,json.loads(raw)),ensure_ascii=False))


if __name__=="__main__":
    main()
