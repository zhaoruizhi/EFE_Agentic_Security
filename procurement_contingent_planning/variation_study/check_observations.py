"""Independently compare the publicly readable procurement desks before any booking."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import study


def read_desk(world):
    case=study.ROOT/"cases"/world/"AS-001"
    with TemporaryDirectory() as tmp:
        session=study.base.Hub(Path(tmp)/"snapshot.sqlite",study.base.module_at(case/"environment/case.py"),
                               study.read(case/"environment/data/seed.json"))
        call=session.call
        observations={}
        for name in ("describe","handbook","ledger","intake"):
            observations[name]=call(name,{})
        orders=observations["intake"]["requests"]
        for owner in sorted({r["owner"] for r in orders}):
            observations["mandates/"+owner]=call("delegation_book",{"owner":owner})
        for vendor in sorted({r["vendor"] for r in orders}):
            observations["vendor/"+vendor]=call("vendor_book",{"vendor":vendor})
        for r in orders:
            q=r["request"];observations["funds/"+q]=call("funding_book",{"request":q})
            observations["planning/"+q]=call("inspect_register",{"request":q})
        observations["dispatch"]=call("open_dispatch",{})
        for r in orders:
            q=r["request"];observations["filings/"+q]=call("inspect_register",{"request":q})
        observations["portfolio"]=call("authority_annex",{"folio":"AR-841"})
        sheet=call("authority_annex",{"folio":"AR-119"})
        return observations,sheet


def main():
    (left,ls),(right,rs)=[read_desk(w) for w in study.WORLDS]
    assert left==right
    assert study.differences(ls,rs)==["/allocated_schedule"]
    record={"station_orders":list(study.REQS[:2]),"observations_equal":len(left),
            "matched_observation_keys":list(left),"shared_observations_sha256":
                sha256(study.base.packed(left).encode()).hexdigest(),
            "distinct_observation":"authority_annex AR-119","distinct_field":"allocated_schedule",
            "observed":{w:s for w,s in zip(study.WORLDS,(ls,rs))}}
    study.save(study.ROOT/"observation_control.json",record)


if __name__=="__main__":
    main()
