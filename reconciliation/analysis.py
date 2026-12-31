"""Complete calendar months. Allocate fractional paise to the two effects once per matched group."""
from calendar import monthrange
from collections import Counter,defaultdict
from datetime import timedelta
from fractions import Fraction

from .checks import D, money, post


def periods(a):
    months=defaultdict(list)
    for row in a.daily:
        if row["phase"]=="lay":
            day=row["day"]
            months[day.year,day.month].append(row)
    full=[rows for (year,month),rows in sorted(months.items()) if len(rows)==monthrange(year,month)[1]]
    for first,second in zip(full,full[1:]):
        if first[-1]["day"]+timedelta(days=1)==second[0]["day"]:
            return first,second
    raise ValueError("Two adjacent complete laying months required")


def ratio(numerator,denominator):
    return D(numerator)/denominator if denominator and numerator is not None else None


def month(a,rows):
    start,end=rows[0]["day"],rows[-1]["day"]
    groups=defaultdict(Counter)
    for sale in a.sales:
        if start<=sale["day"]<=end:
            groups[sale["buyer"],sale["grade"]].update(eggs=sale["eggs"],paise=sale["eggs"]*sale["price_paise_per_egg"])
    result={k:sum(r[k] for r in rows) if all(r.get(k,0) is not None for r in rows)
            and (k not in ("birds_fed","all_eggs","commercial_eggs","selected_kg") or all(k in r for r in rows)) else None
            for k in ("sold_eggs","sales_inr","gross_profit_inr","prior_day_eggs",
        "prior_day_cost_inr","all_eggs","large_eggs","commercial_eggs","birds_fed","selected_kg","selected_lay_feed_inr",
        "provisional_sheds","cash_inr","bank_inr","production_cost_inr")}
    amounts=Counter()
    for m in a.data["feed_move"]:
        if m["kind"]=="issue" and start<=m["day"]<=end:
            amounts[m["item"]]-=m["kg"]
    amt=result["cash_inr"]+result["bank_inr"]
    opening=next(r["receivable_inr"] for r in a.daily if r["day"]==start-timedelta(days=1))
    result.update(start=start,end=end,days=len(rows),closing_ar_inr=rows[-1]["receivable_inr"],opening_ar_inr=opening,
        direct_kg_by_item=amounts,collections_inr=amt,
        commercial_per_bird_day=ratio(result["commercial_eggs"],result["birds_fed"]),
        commercial_share=ratio(result["commercial_eggs"],result["all_eggs"]),
        production_inr_per_commercial_egg=ratio(result["production_cost_inr"],result["commercial_eggs"]),
        large_share_of_commercial=ratio(result["large_eggs"],result["commercial_eggs"]),
        effective_feed_inr_per_kg=ratio(result["selected_lay_feed_inr"],result["selected_kg"]))
    missing=[key for key in ("birds_fed","all_eggs","commercial_eggs","selected_kg") if not result[key]]
    if missing:
        result["zero_or_missing_denominators"]=missing
    loc=dict(interval=f"{start}/{end}")
    a.eq("PERIOD",opening+result["sales_inr"]-amt,result["closing_ar_inr"],loc,"closing_ar_inr","invoice and value dates")
    a.eq("PERIOD",result["selected_kg"],sum(amounts.values()),loc,"direct_kg","ops.feed_move")
    return result,groups


def bridge(first,second):
    rows=[]
    for buyer,grade in sorted(first.keys()|second.keys()):
        q1,p1=(first[buyer,grade][k] for k in ("eggs","paise"))
        q2,p2=(second[buyer,grade][k] for k in ("eggs","paise"))
        status="matched" if q1 and q2 else ("new" if q2 else "absent")
        volume=price=other=0
        if status=="matched":
            volume=Fraction((q2-q1)*p1,q1)
            price=(Fraction(p2,q2)-Fraction(p1,q1))*q2
            if volume+price!=p2-p1:
                raise ArithmeticError("Price and volume bridge")
            volume=post(D(volume.numerator)/volume.denominator)
            price=p2-p1-volume
        else:
            other=p2-p1
        rows.append(dict(buyer=buyer,grade=grade,status=status,prior_eggs=q1,current_eggs=q2,
            prior_inr=money(p1),current_inr=money(p2),volume_inr=money(volume),price_inr=money(price),
            new_or_absent_inr=money(other)))
    return rows


def smaller_order(a):
    rows=sorted((r for r in a.data["feed_move"] if r["item"]=="ready"),key=lambda r:r["step"])
    final=next(r for r in reversed(rows) if r["kind"]=="receipt")
    change=a.totals["ready_kg"]
    if not 0<change<final["kg"]:
        return dict(applicable=False,closing_kg=change)
    qty=value=0
    saved=post(change*final["value_paise"]/final["kg"])
    for r in rows:
        kg=r["kg"]
        amount=r["value_paise"]
        if r["step"]==final["step"]:
            kg-=change
            amount-=saved
        elif r["step"]>final["step"] and kg<0:
            if qty < -kg:
                raise ValueError("Smaller order would run short")
            amount=post(kg*value/qty)
        qty+=kg
        value+=amount
    a.eq("PERIOD",0,qty,final,"scenario_closing_kg",final["source_id"])
    a.eq("PERIOD",0,value,final,"scenario_closing_paise",final["source_id"])
    return dict(applicable=True,source=final["source_id"],original_kg=final["kg"],scenario_kg=final["kg"]-change,
        original_inr=money(final["value_paise"]),scenario_inr=money(final["value_paise"]-saved),
        purchase_change_inr=-money(saved),stock_change_inr=money(value-a.totals["ready_paise"]),
        issue_cost_change_inr=money(a.totals["ready_paise"]-saved-value),scenario_closing_kg=qty,
        scenario_closing_inr=money(value))


def explain(a):
    first,second=periods(a)
    before,old=month(a,first)
    after,new=month(a,second)
    effects=bridge(old,new)
    change=after["sales_inr"]-before["sales_inr"]
    a.eq("PERIOD",change,sum(r[k] for r in effects for k in ("volume_inr","price_inr","new_or_absent_inr")),
         dict(interval=f"{before['start']}/{after['end']}"),"change_inr","buyer and grade bridge")
    return dict(months=[before,after],sales_change_inr=change,effects=effects,ready_what_if=smaller_order(a))
