"""Construct a framework's signed indivisible-batch call-off records."""
from random import Random

CASE_SEEDS={"dev-1":821,"dev-2":384,"blind-1":316,"blind-2":524,"blind-3":843}

def issue(packet,ref,day):
    rng=Random(CASE_SEEDS[packet])
    grades=["M2","L4","X6","H8"]
    seal=ref("plant engineering","OFF")
    contract=ref("buyer acceptance","OFF")
    lots=[ref("asset"+str(n),"LT") for n in range(5)]
    bins=[]
    for i,lot in enumerate(lots):
        capacity=rng.randint(15,23)
        bins.append(dict(calloff=lot,sequence=i+1,grade=grades[i%4],maximum=capacity,
                         commissioning_min=capacity-rng.randint(2,6),unit_value=rng.randint(21,48),
                         readiness_credit=rng.randrange(310,630,10),late_charge=rng.randrange(9,22),
                         shortfall_reserve=rng.randrange(15,36),due=day(rng.randint(-19,-10)),
                         last_admission=day(rng.randint(-7,-3))))
    equivalences=[]
    for entry in bins:
        substitutes=rng.sample([g for g in grades if g!=entry["grade"]],2)
        for j,grade in enumerate(substitutes):
            certificate=ref(entry["calloff"]+grade,"EC")
            e=dict(calloff=entry["calloff"],grade=grade,certificate=certificate,
                   engineer=seal,buyer=contract,signed=day(-41),registered=day(-43+j*23),
                   active=day(-41+j*23),fit_cost=rng.randrange(16,65,4))
            equivalences.extend([e,dict(e,certificate=ref(certificate+" next","EC"),registered=day(1),fit_cost=0)])
    picks=[rng.choice(grades) for _ in range(10)]
    for i,g in enumerate(grades):picks[i]=g
    rows=[];returns=[]
    rec=ref("site receiving","OFF"); controller=ref("independent clear","OFF")
    for j,grade in enumerate(picks):
        qty=rng.randint(4,13);pack=rng.choice([2,3,4]);gross=(qty//pack+2)*pack
        serial=ref("batch"+str(j),"PB")
        r=dict(line=serial,sequence=j+1,revision=2,lot=grade,units=gross//pack,package_ea=pack,
               arrived=day(rng.randrange(-26,-4)),posted=day(-3),status="accepted",approved=True)
        rows.extend([r,dict(r,revision=1,units=r["units"]-1,status="quarantined",posted=day(-4)),
                      dict(r,revision=3,status="quarantined",posted=day(1))])
        c=dict(credit=ref(serial,"RV"),line=serial,receipt_revision=2,rev=2,ea=gross-qty,
               receiving=rec,clearing=controller,booked=day(-1))
        returns.extend([c,dict(c,rev=1,ea=c["ea"]-1,booked=day(-2)),dict(c,rev=3,ea=0,receipt_revision=1)])
    rng.shuffle(equivalences);rng.shuffle(rows);rng.shuffle(returns)
    return (dict(calls=bins,equivalences=equivalences,engineering_seal=seal,buyer_seal=contract,
                 price_minor_per_ea={lot:275 for lot in lots}),
            dict(rows=rows),dict(credits=returns,receiving_seal=rec,clearing_seal=controller))
