"""Issue operational source registers for signed monthly service closeouts."""
SERVICE = {
    # Qualifying minutes by period/line, carrier statement, cleared credit by period.
    "dev-1": ([32,20,15,35],[2100,1712],[2000,1740],24),
    "dev-2": ([34,21,30,32],[2205,2557],[2200,2500],60),
    "blind-1": ([21,27,35,20],[1710,2220],[1700,2150],10),
    "blind-2": ([21,35,34,33],[2130,2690],[2110,2650],20),
    "blind-3": ([19,21,18,23],[1250,1340],[1300,1310],59),
}

def issue(packet,ref,day,rng):
    spans,attested,cleared,tolerance=SERVICE[packet]
    windows=[day(-40),day(-10)]
    lines=[ref("dispatch link","SL"),ref("telemetry gate","SL")]
    office=ref("service controller","OR")
    periods=[ref("account period "+str(i),"AP") for i in (1,2)]
    cover=dict(pool_bps=1200,category_cap_bps=6000,repeat_minutes=29,
               variance_limit_minor=tolerance,controller=office,
               periods=[dict(period=p,window=w,start_minute=0,end_minute=240)
                        for p,w in zip(periods,windows)],
               lines=[dict(line=l,description=d,free_minutes=a,price_per_minute_minor=r)
                      for l,d,a,r in zip(lines,["Dispatch link","Telemetry gateway"],[10,8],[70,50])])
    service=dict(incidents=[],restoration_tests=[],owner_permits=[],invoices=[],credit_advices=[])
    desk_statement=[]
    for pi,(period,window) in enumerate(zip(periods,windows)):
        desk_statement.extend([dict(period=period,edition=1,credit_minor=attested[pi]-18,controller=office,registered=day(-3)),
                               dict(period=period,edition=2,credit_minor=attested[pi],controller=office,registered=day(-1)),
                               dict(period=period,edition=3,credit_minor=attested[pi]-40,controller=office,registered=day(2))])
        for li,line in enumerate(lines):
            raw=spans[pi*2+li]; start=rng.randint(21,44)
            dateshift=-40 if pi==0 else -10
            for unit,opened,restored in [("primary",start,start+raw+3),("standby",start+raw-3,start+raw+9)]:
                ticket=ref(period+line+unit,"WO")
                witness=ref(period+line+unit+" test","RT")
                service["incidents"].append(dict(work_order=ticket,period=period,line=line,opened=opened,
                                                  operator_estimate=restored-4,status="confirmed",test=witness))
                receipt=dict(test=witness,work_order=ticket,line=line,minute=restored,controller=office,
                             accepted_by=ref("acceptance desk","OR"),sequence=2,posted=day(dateshift+1))
                service["restoration_tests"].extend([receipt,dict(receipt,sequence=1,minute=restored-4,accepted_by=office),
                                                      dict(receipt,sequence=3,minute=restored+7,posted=day(1))])
            for j,(lo,hi) in enumerate([(start+1,start+5),(start+4,start+10),(start+14,start+19)]):
                service["owner_permits"].append(dict(permit=ref(period+line+str(j),"MP"),period=period,line=line,
                    start=lo,end=hi,controller=office,site_approved=True,authorized_on=day(dateshift-1),
                    registered=day(dateshift+1 if j==2 else dateshift-1)))
            eligible=((12460,8540),(16500,6000))[pi][li]
            # Two invoice denominations, a distinct approved reversal, a non-pool item and a future line.
            for purpose,units,minor,book,approved in [("retainer",3,eligible//3+100,day(-5),True),
                    ("retainer",1,eligible-3*(eligible//3+100),day(-2),True),
                    ("reimbursable",1,1300,day(-2),True),("retainer",1,85,day(1),True)]:
                service["invoices"].append(dict(period=period,line=line,purpose=purpose,units=units,
                                                unit_minor=minor,booked=book,approved=approved))
        adv=ref(period+" credit","AV")
        service["credit_advices"].extend([dict(advice=adv,period=period,revision=n,amount_minor=x,
            acceptance=day(t),buyer=ref("buyer","OR"),bank=ref("settlement","OR"))
            for n,x,t in [(1,cleared[pi]-85,-4),(2,cleared[pi],-1),(3,cleared[pi]+120,1)]])
    for entries in service.values(): rng.shuffle(entries)
    rng.shuffle(desk_statement)
    return cover,service,desk_statement
