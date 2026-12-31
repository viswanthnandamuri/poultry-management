"""Physical cohort roll-forward and independent day cost build-up in paise."""
from collections import Counter, defaultdict
from .checks import D, post
from .feed import SHED, stock, evidence


def group(rows,field="day"):
    result=defaultdict(list)
    for r in rows:
        result[r[field]].append(r)
    return result


def shares(amount,weights):
    total=sum(weights.values())
    prior=n=0
    for k,w in sorted(weights.items()):
        n+=w
        end=post(D(amount)*n/total)
        yield k,end-prior
        prior=end


def birds(a,calendar,days):
    events=group(a.data["bird_event"])
    lines=group(a.data["bird_line"],"source_id")
    releases=a.index("flock_release",SHED)
    reported=a.index("fct_bird_daily",SHED)
    seen=set()
    expected={}
    live,placement=Counter(),Counter()
    for day,c in calendar.items():
        x=days[day]
        flock=c["flock"]
        before=live.copy()
        changes=defaultdict(Counter)
        feeding=None
        for e in sorted(events[day],key=lambda r:r["step"]):
            kind,src=e["kind"],e["source_id"]
            a.eq("PLACEMENT",flock,e["flock"],e,"flock",src)
            moves=lines[src]
            a.eq("BIRD",True,bool(moves),e,"lines",src)
            if kind=="transfer":
                feeding=live.copy()  # feed was issued before the end-of-rearing move
                for field in ("birds","pool_paise"):
                    a.eq("TRANSFER",0,sum(r[field] for r in moves),e,field,src)
                a.eq("TRANSFER",True,len(moves)>=2,e,"legs",src)
                weights={r["shed"]:r["birds"] for r in moves if r["birds"]>0}
                for s,amount in shares(sum(placement.values()),weights):
                    a.eq("TRANSFER",amount,sum(r["pool_paise"] for r in moves if r["shed"]==s),
                         dict(e,shed=s),"pool_paise",src)
            for r in moves:
                k=r["shed"],e["flock"]
                live[k]+=r["birds"]
                placement[k]+=r["pool_paise"]
                changes[k][kind]+=r["birds"]
                if kind=="rearing_cost":
                    x["rearing_post"]+=r["pool_paise"]
                if kind=="arrival":
                    x["arrival_cost"]+=r["pool_paise"]
                a.eq("BIRD",True,min(live[k],placement[k])>=0,dict(e,shed=k[0]),"nonnegative",src)
        if c["phase"] in ("lay","rearing"):
            for k,n in (live if feeding is None else feeding).items():
                if n>0:
                    expected[day,*k]=(c["phase"],n)
                    if c["phase"]=="lay":
                        changes[k]  # occupied even on days without a loss
                        a.match("PLACEMENT",releases.get((day,*k)),dict(live_birds=n),
                                dict(c,shed=k[0]),f"ops.bird_line {k}")
            a.eq("PLACEMENT",True,sum(live.values())>0,c,"occupied","ops.bird_line")
        for k,b in changes.items():
            seen.add((day,*k))
            fields=dict(opening_birds=before[k]+b["opening"],arrivals=b["arrival"],transfers=b["transfer"],
                        deaths=-b["mortality"],sold_hens=-b["exit"],corrections=b["correction"],closing_birds=live[k])
            a.match("BIRD",reported.get((day,*k)),fields,dict(c,shed=k[0]),f"ops.bird_line {k}")
            x.update(fields)
        x["closing_birds"]=sum(live.values())
        a.eq("BIRD",c["chick_paise"],x["arrival_cost"],c,"chick_paise","ops.cycle_day")
        if c["phase"]=="exit":
            a.eq("PLACEMENT",0,sum(live.values()),c,"closing_birds","ops.bird_line")
            a.eq("PLACEMENT",0,sum(placement.values()),c,"pool_paise","ops.bird_line")
    a.keys("fct_bird_daily",SHED,seen)
    a.keys("flock_release",SHED,[k for k,v in expected.items() if v[0]=="lay"])
    return expected


def expenses(a,expected):
    lines=group(a.data["expense_split"],"source_id")
    originals=a.index("expense","source_id")
    split=defaultdict(Counter)
    for src,e in originals.items():
        amounts=Counter()
        for r in lines[src]:
            k=r["day"],r["shed"],r["flock"]
            a.eq("EXPENSE",True,k in expected and e["service_from"]<=k[0]<=e["service_to"],r,"service",src)
            amounts[k]+=r["amount_paise"]
            split[k][e["kind"]]+=r["amount_paise"]
        a.eq("EXPENSE",e["amount_paise"],sum(amounts.values()),dict(e,day=e["service_from"]),"amount_paise",src)
        if e["kind"]=="adjustment":
            original=originals[e["adjusts"]]
            a.eq("EXPENSE","estimate",original["kind"],dict(e,day=e["posted_day"]),"adjusts",src)
        if lines[src] and all(r["rule_version"]=="live-bird-days-v1" for r in lines[src]):
            weights={k:v[1] for k,v in expected.items() if e["service_from"]<=k[0]<=e["service_to"]}
            for k,n in shares(e["amount_paise"],weights):
                a.eq("EXPENSE",n,amounts.get(k),dict(zip(SHED.split(),k)),"split_paise",src)
    return split


def operations(a):
    calendar=dict(sorted(a.index("cycle_day","day").items()))
    if not calendar:
        return {},{}
    start,end=min(calendar),max(calendar)
    a.eq("RUN",1,len({r["flock"] for r in calendar.values()}),{},"flock continuity","ops.cycle_day")
    a.eq("RUN",1,sum(r["phase"]=="exit" for r in calendar.values()),{},"exit count","ops.cycle_day")
    a.eq("RUN","rearing",calendar[start]["phase"],calendar[start],"start","ops.cycle_day")
    a.eq("RUN","settlement",calendar[end]["phase"],calendar[end],"end","ops.cycle_day")
    a.eq("RUN",(end-start).days+1,len(calendar),dict(interval=f"{start}/{end}"),"dates","ops.cycle_day")
    for name,field in (("bird_event","day"),("feed_move","day"),("receipt","value_day"),
                       ("dispatch","day"),("collection","day"),("disposition","day"),("expense_split","day")):
        for r in a.data[name]:
            a.eq("RUN",True,r[field] in calendar,dict(r,day=r[field]),field,name+" "+r["source_id"])
    days=defaultdict(Counter)
    expected=birds(a,calendar,days)
    flow,direct,outcomes=stock(a,calendar)
    charges=evidence(a,direct,outcomes,expected)
    exp=expenses(a,expected)
    live=defaultdict(dict)
    for k,(phase,n) in expected.items():
        live[k[0]][k]=n
    flock=a.index("flock","flock")
    release=a.index("flock_release",SHED)
    shed=a.index("fct_shed_cost",SHED)
    pools=a.index("cost_pool","day")
    costs=a.index("fct_cost_pool","day")
    lay=[day for day in calendar if calendar[day]["phase"]=="lay"]
    for name in ("cost_pool","fct_cost_pool","mart_daily"):
        a.keys(name,"day",lay)
    a.keys("fct_shed_cost",SHED,release)
    a.keys("mart_cycle_daily","day",calendar)
    n=pool=released=kg=amount=0
    for day,c in calendar.items():
        x=days[day]
        x.update(flow[day])
        kg+=x["net_kg"]
        amount+=x["net"]
        x.update(closing_feed_kg=kg,closing_feed=amount)
        laying=c["phase"]=="lay"
        if laying:
            f=flock[c["flock"]]
            n+=1
            a.eq("RELEASE",pool,f["original_paise"],c,"original_paise","ops.flock")
            a.eq("RELEASE",len(lay),f["release_days"],c,"release_days","ops.flock")
            to_date=post(D(pool)*n/f["release_days"])
            allocation=dict(shares(to_date-released,live[day]))
            released=to_date
        for k,b in live[day].items():
            loc=dict(c,shed=k[1])
            ch=charges.get(k)
            if ch is None:
                a.eq("MISSING",True,False,loc,"charge","ops.feed_move + ops.feed_revision")
                continue
            base=exp[k]["actual"]+exp[k]["estimate"]
            adj=exp[k]["adjustment"]
            feed=ch["cost_paise"]
            delta=feed-ch["first_paise"]
            a.feed_days[k]=dict(ch,stage=c["phase"],birds=b,base=base,adjustment=adj,
                                release=allocation[k] if laying else 0)
            x.update(expense=base+adj,original=base,adjustment_cost=adj,estimated=exp[k]["estimate"],
                     selected=feed,selected_kg=ch["cost_kg"],revision_cost=delta,provisional=int(ch["provisional"]),
                     birds_fed=b,unknown=int(ch["used_kg"] is None),used=ch["used_paise"] or 0,used_kg=ch["used_kg"] or 0)
            if laying:
                r=allocation[k]
                x["release"]+=r
                a.match("RELEASE",release.get(k),dict(released_paise=r),loc,"ops.flock_release")
                a.match("COST",shed.get(k),dict(feed_kg=ch["cost_kg"],feed_paise=feed,feed_revision_paise=delta,
                    feed_basis=ch["basis"],original_expense_paise=base,adjustment_paise=adj,estimated_paise=exp[k]["estimate"],
                    operating_paise=feed+base+adj,released_paise=r,live_birds=b),loc,"ops.expense_split + feed "+str(k))
        if c["phase"]=="rearing":
            a.eq("COST",x["selected"]+x["expense"],x["rearing_post"],c,"rearing_paise","ops.bird_line")
            x["rearing"]=x["arrival_cost"]+x["selected"]+x["expense"]
            pool+=x["rearing"]
        if laying:
            x["production"]=x["selected"]+x["expense"]+x["release"]
            initial=x["production"]-x["adjustment_cost"]-x["revision_cost"]
            src=pools[day]["source_id"]
            a.eq("COST",initial,pools[day]["cost_paise"],c,"initial_paise",src)
            a.match("COST",costs.get(day),dict(feed_paise=x["selected"],original_expense_paise=x["original"],
                  adjustment_paise=x["adjustment_cost"],released_paise=x["release"],estimated_paise=x["estimated"],
                  feed_revision_paise=x["revision_cost"],operating_paise=x["selected"]+x["expense"],
                  cost_paise=x["production"],original_paise=initial,provisional=bool(x["provisional"]),incomplete=False),c,src)
        x["remaining"]=pool-released
    a.eq("RELEASE",pool,released,calendar[end],"total_paise","ops.flock_release")
    return calendar, days
