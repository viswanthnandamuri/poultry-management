"""Reconcile receipts by allocation, daily components and the final period."""
from collections import Counter, defaultdict

from .checks import money
from .eggs import eggs, price
from .operations import group, operations


def settlement(a,calendar,days,sales):
    paid=Counter()
    changes=defaultdict(Counter)
    buyer=a.index("fct_buyer_close","day buyer")
    refs=defaultdict(list)
    alloc=group(a.data["allocation"],"source_id")
    for key,s in sales.items():
        changes[s["day"]][s["buyer"]]+=s["eggs"]*s["price_paise_per_egg"]
    for r in sorted(a.data["receipt"],key=lambda r:(r["value_day"],r["source_id"])):
        day,src=r["value_day"],r["source_id"]
        refs[day].append(src)
        lines=alloc[src]
        a.eq("PAYMENT",1,len({sales[l["invoice_id"]]["buyer"] for l in lines}),dict(day=day),"buyers",src)
        a.eq("PAYMENT",r["amount_paise"],sum(l["applied_paise"] for l in lines),dict(day=day),"applied_paise",src)
        days[day][r["method"]]+=r["amount_paise"]
        for line in lines:
            key=line["invoice_id"]
            s=sales[key]
            amount=line["applied_paise"]
            paid[key]+=amount
            loc=dict(s,day=day)
            a.eq("PAYMENT",True,s["day"]<=day and paid[key]<=s["eggs"]*s["price_paise_per_egg"],loc,
                 "valid allocation",src)
            changes[day][s["buyer"]]-=amount
            s["last_value_day"]=day
            s["applied_inr"]=money(paid[key])
    for key,s in sales.items():
        a.eq("PAYMENT",s["eggs"]*s["price_paise_per_egg"],paid[key],s,"settled_paise",key)
    balances=Counter()
    keys=set()
    for day,c in calendar.items():
        x=days[day]
        opening=sum(balances.values())
        balances.update(changes[day])
        for name in changes[day]:
            keys.add((day,name))
            a.match("BALANCE",buyer.get((day,name)),dict(outstanding_inr=money(balances[name])),dict(c,buyer=name),
                    f"invoice/allocations {day} {name}")
        x["ar"]=sum(balances.values())
        src="ops.receipt "+(", ".join(refs[day]) or str(day))
        a.eq("BALANCE",opening+x["sales"]-x["cash"]-x["bank"],x["ar"],c,"receivable_paise",src)
        a.match("CASH",a.index("mart_cycle_daily","day").get(day),dict(cash_inr=money(x["cash"]),
                bank_inr=money(x["bank"]),receivable_inr=money(x["ar"])),c,src)
    a.keys("fct_buyer_close","day buyer",keys)
    a.eq("BALANCE",0,sum(balances.values()),calendar[max(calendar)],"receivable_paise","ops.allocation")


def compare(a,calendar,days):
    daily=a.index("mart_daily","day")
    cycle=a.index("mart_cycle_daily","day")
    totals=Counter()
    for day,c in calendar.items():
        x=days[day]
        laying=c["phase"]=="lay"
        x["gp"]=x["sales"]-x["sold_cost"]
        x["spent"]=c["spent_hen_paise"]
        a.eq("PROFIT",x["sold_hens"]>0,x["spent"]>0,c,"spent hens","ops.cycle_day + ops.bird_line")
        quantity={k:x[k] for k in ("arrivals","deaths","sold_hens","corrections","closing_birds","purchased_kg",
            "mill_loss_kg","feed_adjustment_kg","closing_feed_kg","all_eggs","commercial_eggs","ending_regular_eggs")}
        fields=dict(quantity,phase=c["phase"],age_days=c["age_days"],flock=c["flock"],net_transfer=x["transfers"],
          consumed_kg=None if x["unknown"] else x["used_kg"],feed_used_inr=None if x["unknown"] else money(x["used"]),
          purchased_inr=money(x["purchase"]),feed_adjustment_inr=money(x["adjustment"]),conversion_inr=money(x["conversion"]),
          closing_feed_inr=money(x["closing_feed"]),expense_inr=money(x["expense"]),rearing_inr=money(x["rearing"]),
          release_inr=money(x["release"]),remaining_pool_inr=money(x["remaining"]),spent_hen_income_inr=money(x["spent"]),
          production_cost_inr=money(x["production"]),ending_egg_value_inr=money(x["closing_value"]),
          unassigned_cost_inr=money(x["unassigned"]),stock_loss_inr=money(x["stock_loss"]),sales_inr=money(x["sales"]),
          cost_of_eggs_sold_inr=money(x["sold_cost"]),gross_profit_inr=money(x["gp"]),
          selected_lay_feed_inr=money(x["selected"]) if laying else None,
          feed_provisional=bool(x["provisional"]) if laying else None,
          feed_incomplete=False if c["phase"] in ("lay","rearing") else None)
        src=f"source ledgers {day} vs mart_cycle_daily"
        a.match("PROFIT",cycle.get(day),fields,c,src)
        if laying:
            common={k:fields[k] for k in ("all_eggs","commercial_eggs","production_cost_inr","sales_inr",
                "cost_of_eggs_sold_inr","gross_profit_inr","stock_loss_inr","ending_egg_value_inr","unassigned_cost_inr",
                "ending_regular_eggs","feed_provisional","feed_incomplete","release_inr")}
            a.match("COST",daily.get(day),dict(common,feed_cost_inr=money(x["selected"]),
                adjustment_inr=money(x["adjustment_cost"]),original_expense_inr=money(x["original"]),
                operating_cost_inr=money(x["selected"]+x["expense"]),feed_revision_inr=money(x["revision_cost"]),
                stock_loss_eggs=x["stock_loss_eggs"]),c,f"source ledgers {day} vs mart_daily")
            totals.update(lay_feed=x["selected"],operating=x["selected"]+x["expense"])
        if c["phase"]=="exit":
            a.totals.update(exit_day=day,unpaid_exit_inr=money(x["ar"]))
        totals.update(x)
        a.daily.append(dict(day=day,**fields,birds_fed=x["birds_fed"],selected_kg=x["selected_kg"],
            provisional_sheds=x["provisional"],opening_eggs=x["opening_eggs"],large_eggs=x["large_eggs"],
            sold_eggs=x["sold_eggs"],prior_day_eggs=x["older_eggs"],prior_day_cost_inr=money(x["older_cost"]),
            gift_eggs=x["worker_gift_eggs"]+x["family_gift_eggs"],reject_eggs=x["reject_eggs"],
            stock_loss_eggs=x["stock_loss_eggs"],closing_eggs=x["closing_eggs"],opening_egg_value_inr=money(x["opening_value"]),
            other_removals_inr=money(x["other_cost"]),cash_inr=money(x["cash"]),bank_inr=money(x["bank"]),
            receivable_inr=money(x["ar"])))
    t=totals
    aggregate=dict(all_eggs=t["all_eggs"],commercial_eggs=t["commercial_eggs"],feed_cost_inr=money(t["lay_feed"]),
        operating_cost_inr=money(t["operating"]),release_inr=money(t["release"]),stock_loss_inr=money(t["stock_loss"]),
        unassigned_cost_inr=money(t["unassigned"]),production_cost_inr=money(t["production"]),
        feed_incomplete=False,feed_provisional=bool(t["provisional"]),sales_inr=money(t["sales"]),
        cost_of_eggs_sold_inr=money(t["sold_cost"]),gross_profit_inr=money(t["gp"]),
        cash_sales_collected_inr=money(t["cash"]),bank_collections_inr=money(t["bank"]),
        flock_pool_remaining_inr=money(days[max(days)]["remaining"]))
    loc=dict(interval=f"{min(calendar)}/{max(calendar)}")
    a.eq("PERIOD",1,len(a.data["mart_period"]),loc,"rows","mart_period")
    a.match("PERIOD",next(iter(a.data["mart_period"]),None),aggregate,loc,"daily source sums vs mart_period")
    a.eq("PERIOD",True,"exit_day" in a.totals,loc,"exit","ops.cycle_day")
    last=max(r["value_day"] for r in a.data["receipt"])
    a.totals.update(aggregate,dates=len(calendar),first_day=min(calendar),last_day=max(calendar),
                    spent_hen_income_inr=money(t["spent"]),last_payment=last,
                    closing_ar_inr=money(days[max(calendar)]["ar"]),provisional_shed_days=t["provisional"],
                    settlement_days=(last-a.totals["exit_day"]).days)


def reconcile(a):
    calendar,days=operations(a)
    if calendar:
        sales=price(a)
        eggs(a,calendar,days,sales)
        settlement(a,calendar,days,sales)
        compare(a,calendar,days)
        if not a.errors:
            from .analytics import verify
            verify(a)
    return a.finish()
