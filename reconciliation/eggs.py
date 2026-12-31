"""A time-ordered physical ledger plus FIFO queues, independent of SQL interval joins."""
from collections import Counter, defaultdict, deque
from datetime import time, timedelta
from zoneinfo import ZoneInfo

from .checks import money, post, D
from .operations import group, SHED

IST=ZoneInfo("Asia/Kolkata")


def price(a):
    sales=a.index("dispatch","source_id")
    terms=a.index("agreement","source_id")
    invoices=a.index("invoice","invoice_id")
    quotes=a.index("quote","source_id")
    a.keys("invoice","invoice_id",sales)
    a.keys("fct_invoice","invoice_id",sales)
    for key,d in sales.items():
        i=invoices[key]
        loc=dict(d,invoice_id=key)
        q=quotes[i["quote_id"]]
        ref=f"dispatch {key} quote {q['source_id']} agreement {d['agreement_id']}"
        a.eq("PRICE",d["day"],q["day"],loc,"pickup day",ref)
        if d["pickup_at"]:
            a.eq("PRICE",d["day"],d["pickup_at"].astimezone(IST).date(),loc,"pickup_at",ref)
        revisions=[r for r in quotes.values() if r["day"]==d["day"] and r["recorded_at"]<=i["recorded_at"]
                   and all(r[k]==q[k] for k in ("market","provider","basis_eggs"))]
        a.eq("PRICE",max((r["revision"] for r in revisions),default=None),q["revision"],loc,"quote revision",ref)
        discount=credit=0
        if d["buyer"]!="walk_in":
            t=terms[d["agreement_id"]]
            a.match("PRICE",t,dict(buyer=d["buyer"],grade=d["grade"]),loc,ref)
            a.eq("PRICE",True,t["effective_from"]<=d["day"] and
                 (t["effective_until"] is None or d["day"]<t["effective_until"]),loc,"effective",ref)
            discount,credit=t["discount_paise"],t["credit_days"]
        factor=d["unit_eggs"] if d["unit"]=="trays" else 1
        eggs=factor*d["quantity"]
        rate=post(q["rate_inr"]*100/q["basis_eggs"]-discount)
        due=d["day"]+timedelta(days=credit)
        a.eq("PRICE",eggs,d["eggs"],loc,"eggs",ref)
        a.match("PRICE",i,dict(discount_paise=discount,price_paise=rate,total_paise=rate*eggs,due_day=due),loc,ref)
        a.sales.append(dict(day=d["day"],buyer=d["buyer"],grade=d["grade"],invoice_id=key,eggs=eggs,
                            discount_paise=discount,price_paise_per_egg=rate,invoice_inr=money(eggs*rate),
                            due_day=due,quote_id=q["source_id"]))
    return {r["invoice_id"]:r for r in a.sales}


def portion(layer,n):
    day,left,pos,basis,eligible=layer
    if not basis:
        return 0
    return post(D(pos+n)*basis/eligible)-post(D(pos)*basis/eligible)


def eggs(a,calendar,days,sales):
    fifo=a.index("fct_fifo","day kind source_id grade laid_day")
    stocks=a.index("fct_stock","day grade")
    invoices=a.index("fct_invoice","invoice_id")
    grades=a.index("grade","grade")
    commercial={g for g,r in grades.items() if r["commercial"]}
    a.eq("COLLECT",{"regular","large"},commercial,{},"eligible grades","ops.grade")
    a.eq("COLLECT",5,len(grades),{},"grade count","ops.grade")
    collections=group(a.data["collection"])
    details=group(a.data["collection_line"],"source_id")
    dispatch=group(a.data["dispatch"])
    other=group(a.data["disposition"])
    # Only counts linked to a loss can be matched to a disposition.
    counted={}
    for r in a.index("egg_count","source_id").values():
        if r["correction_id"] is None:
            a.eq("EGG",r["book"],r["observed"],r,"uncorrected count",r["source_id"])
        else:
            key=r["correction_id"]
            a.eq("GRAIN",False,key in counted,r,"duplicate correction",r["source_id"])
            counted[key]=r
    losses={r["source_id"] for r in a.data["disposition"] if r["reason"]=="stock_loss"}
    for key in counted.keys()-losses:
        a.eq("EGG","stock_loss",None,counted[key],"correction",key)
    shed_rows=a.index("mart_feed_shed_daily",SHED)
    releases=group(a.data["flock_release"])
    on_hand,values=Counter(),Counter()
    layers=defaultdict(deque)
    seen,closes=set(),set()
    for day,c in calendar.items():
        if c["phase"]!="lay":
            a.eq("COLLECT",0,len(collections[day])+len(dispatch[day])+len(other[day]),c,"out of lay","ops.cycle_day")
            continue
        x=days[day]
        x["opening_value"]=sum(values.values())
        x["opening_eggs"]=sum(on_hand.values())
        qty,by_shed,slots=Counter(),defaultdict(Counter),Counter()
        stream=[]
        for row in collections[day]:
            key=row["source_id"]
            shed=day,row["shed"],row["flock"]
            slot=row["collected_at"].astimezone(IST)
            slots[*shed,row["slot"]]+=1
            a.eq("COLLECT",(day,row["slot"]),(slot.date(),slot.time()),row,"collected_at",key)
            a.eq("COLLECT",sorted(grades),sorted(r["grade"] for r in details[key]),row,"lines",key)
            for line in details[key]:
                g,n=line["grade"],line["eggs"]
                qty[g]+=n
                by_shed[shed][g]+=n
                stream.append((slot,False,"collection",key,g,n))
        due=Counter((day,r["shed"],r["flock"],t) for r in releases[day] for t in (time(11),time(17)))
        for k in due.keys()|slots.keys():
            a.eq("COLLECT",due[k],slots[k],dict(c,shed=k[1]),"slot count",f"ops.collection {k}")
        for k,counts in by_shed.items():
            a.match("COLLECT",shed_rows.get(k),dict(collected_eggs=sum(counts.values()),
                    commercial_eggs=sum(counts[g] for g in commercial)),dict(c,shed=k[1]),"ops.collection_line "+str(k))
        eligible=sum(qty[g] for g in commercial)
        x.update(all_eggs=sum(qty.values()),commercial_eggs=eligible,large_eggs=qty["large"],
                 unassigned=x["production"] if not eligible else 0)
        offset=0
        for grade,n in sorted(qty.items()):
            if n:
                layer=[day,n,offset,x["production"] if grade in commercial else 0,eligible]
                layers[grade].append(layer)
                values[grade]+=portion(layer,n)
            if grade in commercial:
                offset+=n
        stream.extend((d["pickup_at"],True,"sale",d["source_id"],d["grade"],-sales[d["source_id"]]["eggs"])
                      for d in dispatch[day])
        stream.extend((None,True,d["reason"],d["source_id"],d["grade"],-d["eggs"]) for d in other[day])
        # Untimed removals follow timed activity. Receipts win ties.
        for instant,out,kind,key,g,n in sorted(stream,key=lambda r:(r[0] is None,*r)):
            loc=dict(c,grade=g,invoice_id=key if kind=="sale" else None)
            if kind=="stock_loss":
                a.match("EGG",counted.get(key),dict(book=on_hand[g],observed=on_hand[g]+n,grade=g,day=day),loc,key)
                a.review("SHORTAGE",loc,"count_eggs",n,key)
            on_hand[g]+=n
            if not out:
                continue
            a.eq("AVAILABLE",True,on_hand[g]>=0,loc,"available at pickup",f"{key} {instant or 'after collections'}")
            take,cost,older,prior=-n,0,0,0
            while take and layers[g]:
                layer=layers[g][0]
                laid=layer[0]
                count=min(take,layer[1])
                amount=portion(layer,count)
                index=day,kind,key,g,laid
                seen.add(index)
                a.match("FIFO",fifo.get(index),dict(eggs=count,assigned_paise=amount),loc,f"{key} laid {laid}")
                if laid<day:
                    older+=count
                    prior+=amount
                layer[1]-=count
                layer[2]+=count
                if not layer[1]:
                    layers[g].popleft()
                take-=count
                cost+=amount
            a.eq("FIFO",0,take,loc,"unfilled_eggs",key)
            values[g]-=cost
            if kind=="sale":
                s=sales[key]
                s.update(cost_of_eggs_sold_inr=money(cost),prior_day_eggs=older,prior_day_cost_inr=money(prior),
                         prior_day_sales_inr=money(older*s["price_paise_per_egg"]))
                a.match("PRICE",invoices.get(key),s,loc,key)
                x.update(sold_eggs=-n,sales=-n*s["price_paise_per_egg"],sold_cost=cost,older_eggs=older,older_cost=prior)
            elif kind=="stock_loss":
                x.update(stock_loss_eggs=-n,stock_loss=cost)
            else:
                x.update(other_cost=cost,other_eggs=-n)
                x[kind+"_eggs"]-=n
        for g in grades:
            closes.add((day,g))
            a.match("EGG",stocks.get((day,g)),dict(closing_eggs=on_hand[g],closing_paise=values[g]),dict(c,grade=g),
                    f"collections and removals {day} {g}")
            if g not in commercial:
                a.eq("EGG",0,on_hand[g],dict(c,grade=g),"closing_eggs","ops.disposition")
        x.update(closing_eggs=sum(on_hand.values()),ending_regular_eggs=on_hand["regular"],closing_value=sum(values.values()))
        a.eq("EGG",x["opening_value"]+x["production"]-x["unassigned"]-x["sold_cost"]-x["stock_loss"]-x["other_cost"],
             x["closing_value"],c,"closing_paise","ops.collection_line + FIFO")
        a.eq("EGG",x["opening_eggs"]+x["all_eggs"]-x["sold_eggs"]-x["other_eggs"]-x["stock_loss_eggs"],
             x["closing_eggs"],c,"closing_eggs","ops.collection_line + removals")
    a.keys("fct_fifo","day kind source_id grade laid_day",seen)
    a.keys("fct_stock","day grade",closes)
    a.eq("EGG",0,sum(on_hand.values()),calendar[max(calendar)],"closing_eggs","cycle exit")
