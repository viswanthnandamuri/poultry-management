"""Rebuild inventory and evidence from signed movements, physical payloads and dated positions."""
from collections import Counter,defaultdict
from .checks import D, money, post

SHED="day shed flock"


def weight(line):
    return sum((D(str(x["size"]))*x["bags"] for x in line.get("packs",[])),D(str(line.get("loose",0))))


def movement_key(row,events):
    event=events.get(row["event_id"])
    return (1,event["event_at"],row["event_id"],row["leg"]) if event else (0,row["step"])


def stock(a,calendar):
    events=a.index("feed_event","event_id")
    purchases=a.index("feed_purchase","source_id")
    lots=a.index("feed_lot","lot_code")
    batches=a.index("mill_batch","source_id")
    moves=sorted(a.data["feed_move"],key=lambda r:movement_key(r,events))
    ledger=a.index("fct_feed_ledger","step")
    carry=a.index("fct_feed_carry","step")
    stocks=a.index("mart_feed_stock_daily","day store_id item valuation_group")
    lines,by_batch,origins=defaultdict(list),defaultdict(list),defaultdict(set)
    for r in a.data["feed_origin"]:
        origins[r["source_id"],r["item"]].add(r["lot_code"])
    by_receipt=Counter()
    mass,value,qty,amt=Counter(),Counter(),Counter(),Counter()
    flow,changes=defaultdict(Counter),defaultdict(Counter)
    direct=defaultdict(Counter)
    tags=a.index("issue_evidence","source_id item")
    # Counts without a variance have no correction ID. Only corrections link to moves.
    counts={}
    readings=defaultdict(list)
    for r in a.index("feed_count","source_id").values():
        readings[r["day"],r["store_id"],r["item"],"@legacy"].append(r)
        if r["correction_id"] is not None:
            key=r["correction_id"],r["item"]
            a.eq("GRAIN",False,key in counts,r,"duplicate correction",r["source_id"])
            counts[key]=r
        else:
            a.eq("STOCK",r["book_kg"],r["observed_kg"],r,"uncorrected_kg",r["source_id"])
    observations={(e["day"],"@equipment:"+e["origin"]):e["payload"] for e in events.values()
                  if e["kind"]=="equipment"}
    outcomes=defaultdict(list)
    for m in moves:
        item,store,kind=m["item"],m["store_id"],m["kind"]
        q,v=m["kg"],m["value_paise"]
        event,lot,day=m["event_id"],m["lot_code"],m["day"]
        src=f"ops.feed_move {m['source_id']} {item} step {m['step']}"
        base=store,item
        if event:
            lines[event].append(m)
            a.eq("EVIDENCE",events[event]["day"],day,m,"day",src)
            if lot:
                desc=lots[lot]
                a.eq("LOT",desc["item"],item,m,"item",src)
                group=lot if desc["policy"]=="traced" else "@average"
            else:
                group="@average"
                possible=origins[m["source_id"],item]
                a.eq("LOT",True,bool(possible) and possible<=lots.keys(),m,"possible origins",src)
            a.eq("LOT",group,m["cost_key"],m,"cost_key",src)
        else:
            group="@legacy"
        k=store,item,group
        if kind=="receipt":
            p=purchases[m["purchase_id"]]
            by_receipt[p["source_id"]]+=1
            kg=p["quantity"]*(1000 if p["unit"]=="t" else 1)
            a.match("PURCHASE",m,dict(item=p["item"],kg=kg,value_paise=post(kg*p["landed_inr_per_kg"]*100)),
                    m,"ops.feed_purchase "+p["source_id"])
            flow[day].update(purchased_kg=q,purchase=v)
        if kind=="count_adjustment":
            a.match("STOCK",counts.get((m["source_id"],item)),dict(book_kg=qty[k],observed_kg=qty[k]+q,
                    day=day,item=item,store_id=store),m,src)
            flow[day].update(feed_adjustment_kg=q,adjustment=v)
        if kind=="issue":
            direct[day,m["shed"],m["flock"]].update(kg=-q,paise=-v)
            a.match("FEED",tags.get((m["source_id"],item)),dict(basis="simulated_direct"),m,src)
        if m["batch_id"]:
            by_batch[m["batch_id"]].append(m)
        if q<0:
            a.eq("STOCK",True,qty[k]>=-q,m,"available",src)
            if qty[k]:
                a.eq("STOCK",post(q*amt[k]/qty[k]),v,m,"draw_paise",src)
        prev=mass[base],value[base]
        mass[base]+=q
        value[base]+=v
        qty[k]+=q
        amt[k]+=v
        a.match("STOCK",ledger.get(m["step"]),dict(opening_kg=prev[0],opening_paise=prev[1],
                closing_kg=mass[base],closing_paise=value[base]),m,src)
        if event:
            a.match("STOCK",carry.get(m["step"]),dict(stock_kg=qty[k],stock_paise=amt[k]),m,src)
        a.eq("STOCK",True,qty[k]>=0 and amt[k]>=0 and (qty[k]!=0 or amt[k]==0),m,"nonnegative",src)
        flow[day].update(net_kg=q,net=v)
        changes[k][day,"kg"]+=q
        changes[k][day,"amount"]+=v
        if event and m["shed"]:
            outcomes[day,m["shed"],m["flock"]].append(m)
    for pid,p in purchases.items():
        a.eq("PURCHASE",1,by_receipt[pid],p,"receipt count","ops.feed_purchase "+pid)
    a.keys("issue_evidence","source_id item",[(m["source_id"],m["item"]) for m in moves if m["kind"]=="issue"])
    adjusted={(m["source_id"],m["item"]) for m in moves if m["kind"]=="count_adjustment"}
    for key in counts.keys()-adjusted:
        a.eq("STOCK","present","missing",counts[key],"correction movement",str(key))
    a.keys("fct_feed_ledger","step",[m["step"] for m in moves])
    a.keys("fct_feed_carry","step",[m["step"] for m in moves if m["event_id"]])
    a.keys("fct_mill","source_id",batches)
    mill=a.index("fct_mill","source_id")
    for bid,b in batches.items():
        rows=by_batch[bid]
        inputs=[m for m in rows if m["kind"]=="mill_input"]
        output=[m for m in rows if m["kind"]=="mill_output"]
        q=-sum(m["kg"] for m in inputs)
        cost=-sum(m["value_paise"] for m in inputs)
        source="ops.mill_batch "+bid
        a.eq("MILL",1,len(output),b,"output rows",source)
        a.eq("MILL",b["output_kg"]+b["loss_kg"],q,b,"input_kg",source)
        a.match("MILL",output[0] if output else None,dict(kg=b["output_kg"],item=b["output_item"],
                value_paise=cost+b["conversion_paise"]),b,source)
        a.match("MILL",mill.get(bid),dict(input_kg=q,ingredient_paise=cost,received_kg=b["output_kg"],
                received_paise=cost+b["conversion_paise"],loss_kg=b["loss_kg"]),b,source)
        flow[b["day"]].update(mill_loss_kg=b["loss_kg"],conversion=b["conversion_paise"])
    for eid,e in events.items():
        payload=e["payload"]
        rows=sorted(lines[eid],key=lambda r:r["leg"])
        ref="ops.feed_event "+eid
        for i,m in enumerate(rows):
            if m["kind"] in ("load","transfer_out"):
                other=rows[i+1] if i+1<len(rows) else {}
                a.match("BAG_PAIR",other,dict(kind="hopper_in" if m["kind"]=="load" else "transfer_in",
                     kg=-m["kg"],value_paise=-m["value_paise"],leg=m["leg"]+1),m,ref)
                a.eq("BAG_PAIR",True,other.get("store_id")!=m["store_id"],m,"different stores",ref)
                if m["kind"]=="load":
                    a.eq("LOT",{m["lot_code"]},origins[other["source_id"],other["item"]],m,"hopper origin",ref)
            elif m["kind"] in ("hopper_in","transfer_in"):
                a.eq("BAG_PAIR",True,i>0 and rows[i-1]["kind"] in ("load","transfer_out"),m,"paired",ref)
        if e["kind"] in ("receive","mill"):
            desc=lots.get(payload["lot"])
            a.match("LOT",desc,dict(item=payload["item"],event_id=eid),e,ref)
            a.match("LOT",rows[-1] if rows else None,dict(lot_code=payload["lot"],kg=weight(payload)),e,ref)
            if e["kind"]=="receive":
                a.match("PURCHASE",rows[0],dict(purchase_id=payload["receipt_line"],
                    value_paise=D(str(payload["landed_inr"]))*100),e,ref)
            else:
                a.match("MILL",batches[eid],dict(loss_kg=D(str(payload["loss_kg"])),
                    conversion_paise=D(str(payload["conversion_inr"]))*100,formula_version=payload["formula"]),e,ref)
                a.eq("LOT",len(payload["draws"]),len(rows)-1,e,"draw count",ref)
                for m,draw in zip(rows,payload["draws"]):
                    mixed=draw["lot"].startswith("@mix:")
                    a.match("LOT",m,dict(lot_code=None if mixed else draw["lot"],
                        kg=-D(str(draw["kg"])) if mixed else -weight(draw)),m,ref)
        if e["kind"] in ("transfer","load","spill"):
            stride=1 if e["kind"]=="spill" else 2
            a.eq("EVIDENCE",len(payload["lines"])*stride,len(rows),e,"movement count",ref)
            for i,line in enumerate(payload["lines"]):
                if i*stride<len(rows):
                    m=rows[i*stride]
                    a.match("EVIDENCE",m,dict(lot_code=line["lot"],store_id=e["origin"],kg=-weight(line)),m,ref)
                    if e["kind"]=="transfer" and i*stride+1<len(rows):
                        a.match("EVIDENCE",rows[i*stride+1],dict(lot_code=line["lot"],store_id=e["destination"]),m,ref)
    stock_keys=set()
    # A count alone opens an account for reporting, with no invented movement.
    first_count={}
    for day,*parts in readings:
        key=tuple(parts)
        first_count[key]=min(day,first_count.get(key,day))
        changes.setdefault(key,Counter())
    stock_dates=sorted(set(calendar)|{k[0] for k in readings})
    for k,delta in changes.items():
        q=cost=0
        last=obs_day=reading=None
        for day in stock_dates:
            if (day,"kg") in delta:
                last=day
            if not last and (k not in first_count or day<first_count[k]):
                continue
            dq,dc=delta[day,"kg"],delta[day,"amount"]
            row=stocks.get((day,*k))
            stock_keys.add((day,*k))
            where=dict(day=day,store_id=k[0],item=k[1],lot_code=k[2])
            a.match("STOCK",row,dict(opening_kg=q,opening_inr=money(cost),change_kg=dq,change_inr=money(dc),
                closing_kg=q+dq,closing_inr=money(cost+dc),last_movement_day=last),where,"ops.feed_move "+str(k))
            q+=dq
            cost+=dc
            if k[0].startswith("@equipment:"):
                e=observations.get((day,k[0]),{})
                if "closing_kg" in e or e.get("visual")=="empty":
                    obs_day=day
                    reading=D(str(e.get("closing_kg",0)))
                unresolved=obs_day is None or obs_day<last or reading!=q
                if unresolved:
                    a.unresolved_kg[day]+=q
                    a.unresolved_stores[day]+=1
                a.match("STOCK",row,dict(observation_day=obs_day,last_observed_kg=reading,
                    unresolved_equipment=unresolved,unresolved_book_kg=q if unresolved else None),where,"ops.feed_event "+str(k))
        if k[1]=="ready":
            a.totals.update(ready_kg=q,ready_paise=cost)
            if q:
                a.review("RESIDUAL",where,"remaining_kg",q,"ops.feed_move last "+str(last))
        if k[0].startswith("@equipment:") and q and row and row["unresolved_equipment"]:
            a.review("EQUIPMENT",where,"unresolved_book_kg",q,"ops.feed_move "+str(k))
    a.keys("mart_feed_stock_daily","day store_id item valuation_group",stock_keys)
    for key,rows in readings.items():
        r=rows[0]
        ids=sorted(x["source_id"] for x in rows)
        readings_seen={(x["book_kg"],x["observed_kg"]) for x in rows}
        conflict=len(readings_seen)>1
        loss=r["observed_kg"]-r["book_kg"]
        ref="ops.feed_count "+", ".join(ids)
        if conflict:
            a.review("COUNT_CONFLICT",r,"observations",readings_seen,ref,"kg")
        elif loss:
            a.review("SHORTAGE",r,"count_kg",loss,ref)
        a.match("STOCK",stocks.get(key),dict(observed_today_kg=None if conflict else r["observed_kg"],
                observed_variance_kg=None if conflict else loss,observation_conflict=conflict),r,ref)
    return flow,direct,outcomes

def evidence(a,direct,outcomes,expected):
    events=a.index("feed_event","event_id")
    revisions=defaultdict(list)
    for r in a.data["feed_revision"]:
        revisions[r["day"],r["shed"],r["flock"]].append(r)
    observations={(e["day"],e["origin"],e["kind"]):e["payload"] for e in events.values()
                  if e["kind"] in ("equipment","close")}
    lots=a.index("fct_feed_lot_day","day shed flock lot_code")
    lot_keys=set()
    charges={}
    bag_stock=Counter()
    hopper={}
    equipment_value=Counter()
    for k in sorted(revisions):
        day,shed,flock=k
        history=sorted(revisions[k],key=lambda r:r["revision"])
        r=history[-1]
        src=f"ops.feed_revision {k} v{r['revision']}"
        a.eq("REVISION",list(range(1,len(history)+1)),[x["revision"] for x in history],r,"versions",src)
        a.eq("REVISION",True,all(x["reviewer"] and x["reason"] for x in history),r,"approved",src)
        a.eq("FEED",False,k in direct,r,"overlap",src)
        counter,by_lot=Counter(),defaultdict(Counter)
        for m in outcomes[k]:
            kind=m["kind"]
            ev=events[m["event_id"]]
            action={"transfer_in":"delivered" if ev["origin"]=="WH" else "incoming",
                    "transfer_out":"returned" if ev["destination"]=="WH" else "outgoing",
                    "receipt":"delivered","spill":"spill","load":"loaded","dispense":"dispensed",
                    "equipment_loss":"equipment_loss","removal":"removal"}.get(kind)
            if not action:
                continue
            for suffix,field in (("_kg","kg"),("_paise","value_paise")):
                amount=abs(m[field])
                counter[action+suffix]+=amount
                if m["lot_code"]:
                    by_lot[m["lot_code"]][action+suffix]+=amount
                if kind=="load" and ev["kind"]=="load":
                    counter["logged"+suffix]+=amount
        close=observations.get((day,shed,"close"))
        equipment=observations.get((day,shed,"equipment"),{})
        counts={line["lot"]:weight(line) for line in (close or {}).get("lines",[])}
        opening=sum(q for (s,c),q in bag_stock.items() if s==shed)
        loaded=close is not None or bool(counter["logged_kg"])
        for code in set(by_lot)|set(counts)|{c for (s,c),q in bag_stock.items() if s==shed and q}:
            detail=by_lot[code]
            start=bag_stock[shed,code]
            bag_stock[shed,code]+=sum(detail[t+"_kg"] for t in ("delivered","incoming"))-sum(
                detail[t+"_kg"] for t in ("outgoing","returned","spill","loaded"))
            loc=dict(r,lot_code=code)
            if close:
                a.eq("EVIDENCE",counts.get(code,0),bag_stock[shed,code],loc,"count_kg",close["id"])
            lot_keys.add((*k,code))
            a.match("LOT",lots.get((*k,code)),dict(opening_kg=start,closing_kg=counts.get(code,0) if close else None,
                    delivered_kg=detail["delivered_kg"],delivered_paise=detail["delivered_paise"],
                    loaded_kg=detail["loaded_kg"] if loaded else None,loaded_paise=detail["loaded_paise"] if loaded else None),
                    loc,src)
        prior=hopper.get(shed)
        if "opening_kg" in equipment:
            observed=D(str(equipment["opening_kg"]))
            if prior is not None:
                a.eq("EVIDENCE",prior,observed,r,"opening_kg",src)
            prior=observed
        measured=equipment.get("closing_kg",0 if equipment.get("visual")=="empty" else None)
        measured=D(str(measured)) if measured is not None else None
        for field in ("equipment_loss_kg","removal_kg"):
            a.eq("EVIDENCE",D(str(equipment.get(field,0))),counter[field],r,field,src)
        use=used_value=None
        if "dispensed_kg" in equipment:
            use=D(str(equipment["dispensed_kg"]))
        elif measured is not None and prior is not None and loaded:
            use=prior+counter["loaded_kg"]-counter["equipment_loss_kg"]-counter["removal_kg"]-measured
        hopper[shed]=measured
        a.eq("EVIDENCE",use or 0,counter["dispensed_kg"],r,"withdrawal_kg",src)
        if use is not None:
            basis="dispensed" if "dispensed_kg" in equipment else "equipment_balance"
            kg,cost=use,counter["dispensed_paise"]
            used_value=cost
        elif loaded:
            basis="logged_load" if counter["logged_kg"] else "count_load"
            tag="logged" if counter["logged_kg"] else "loaded"
            kg,cost=counter[tag+"_kg"],counter[tag+"_paise"]
            a.review("LOAD_ONLY",r,"loaded_kg",kg,src)
        else:
            basis="delivery_proxy"
            kg,cost=[counter["delivered"+u]+counter["incoming"+u]-counter["returned"+u]-
                     counter["outgoing"+u]-counter["spill"+u] for u in ("_kg","_paise")]
            if kg<=0:
                a.eq("MISSING",True,False,r,"usable evidence",src)
            a.review("DELIVERY_ONLY",r,"provisional_paise",cost,src)
        first=history[0]["facts"]["cost_paise"]
        initial=equipment_value[shed]
        equipment_value[shed]+=counter["loaded_paise"]-counter["dispensed_paise"]-counter["equipment_loss_paise"]-counter["removal_paise"]
        result=dict(opening_kg=opening,closing_kg=sum(counts.values()) if close else None,
                    loaded_kg=counter["loaded_kg"] if loaded else None,loaded_paise=counter["loaded_paise"] if loaded else None,
                    logged_kg=counter["logged_kg"] or None,equipment_open_kg=prior,equipment_close_kg=measured,
                    equipment_open_paise=initial if prior is not None else None,
                    equipment_close_paise=equipment_value[shed] if measured is not None else None,
                    used_kg=use,used_paise=used_value,cost_kg=kg,cost_paise=cost,basis=basis,
                    incomplete=False,provisional=use is None)
        for tag in ("delivered","incoming","returned","outgoing","spill","equipment_loss","removal"):
            for suffix in ("_kg","_paise"):
                result[tag+suffix]=counter[tag+suffix]
        for field,x in result.items():
            actual=r["facts"].get(field)
            if isinstance(actual,str) and field.endswith(("_kg","_paise")):
                actual=D(actual)
            a.eq("REVISION",x,actual,r,field,src)
        charges[k]=dict(result,revision=len(history),first_paise=first)
    a.keys("fct_feed_lot_day","day shed flock lot_code",lot_keys)
    for k,x in direct.items():
        charges[k]=dict(used_kg=x["kg"],used_paise=x["paise"],cost_kg=x["kg"],cost_paise=x["paise"],
                        basis="simulated_direct",provisional=False,incomplete=False,first_paise=x["paise"])
    reported=a.index("fct_feed_daily",SHED)
    daily=a.index("mart_feed_shed_daily",SHED)
    a.keys("fct_feed_daily",SHED,expected)
    a.keys("mart_feed_shed_daily",SHED,expected)
    totals=defaultdict(Counter)
    for k,(stage,birds) in expected.items():
        day,shed,flock=k
        where=dict(day=day,shed=shed,flock=flock)
        src=f"ops.feed_move or ops.feed_revision {k}"
        x=charges.get(k)
        a.eq("FEED",True,x is not None,where,"required charge",src)
        if x is None:
            continue
        a.match("FEED",reported.get(k),x,where,src)
        if k in revisions:
            a.match("EVIDENCE",daily.get(k),dict(delivered_kg=x["delivered_kg"],closing_kg=x["closing_kg"],
                    loaded_kg=x["loaded_kg"],loaded_inr=money(x["loaded_paise"]),
                    delivered_inr=money(x["delivered_paise"]),equipment_open_kg=x["equipment_open_kg"],
                    equipment_close_kg=x["equipment_close_kg"],revision=x["revision"]),where,src)
        a.match("COVERAGE",daily.get(k),dict(stage=stage,live_birds=birds,expected=True,observed=True,
                used_kg=x["used_kg"],use_inr=money(x["used_paise"]),cost_kg=x["cost_kg"],
                selected_inr=money(x["cost_paise"]),basis=x["basis"],provisional=x["provisional"],
                incomplete=False),where,src)
        totals[shed,flock].update(expected_days=1,observed_days=1,covered_kg=x["cost_kg"],
            covered_cost_inr=money(x["cost_paise"]),unknown_use_days=int(x["used_kg"] is None),
            provisional_days=int(x["provisional"]))
    for k in charges.keys()-expected.keys():
        a.eq("FEED",False,True,dict(zip(SHED.split(),k)),"unexpected feed",str(k))
    periods=a.index("mart_feed_period","shed flock")
    a.keys("mart_feed_period","shed flock",totals)
    for k,t in totals.items():
        a.match("COVERAGE",periods.get(k),dict(t,missing_cost_days=0,absent_days=0,unpriced_days=0,
                unexpected_days=0),dict(shed=k[0],flock=k[1]),f"placements + feed {k}")
        if k in periods:
            for field in ("period_inr_per_kg","confirmed_inr_per_kg"):
                a.eq("COVERAGE",bool(t["provisional_days"] or not t["covered_kg"]),periods[k][field] is None,
                     periods[k],field+" undefined",f"placements + feed {k}")
    return charges
