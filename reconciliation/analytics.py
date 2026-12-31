"""Verify reporting grains from Phase 4 source-side calculations, without reading a second mart."""
from calendar import monthrange
from collections import Counter, defaultdict
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from .checks import money
from .operations import group, SHED

DAY = timedelta(days=1)
PERIOD = "period_type period_start"


def spans(day):
    monday = day - day.weekday()*DAY
    yield "day", day, day
    yield "week", monday, monday+6*DAY
    yield "month", day.replace(day=1), day.replace(day=monthrange(day.year, day.month)[1])


def rate(amount, units):
    if not units or amount is None:
        return None
    return (Decimal(amount)/units).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


def calendar_check(a):
    dates = {row["day"] for row in a.daily}
    start, end = min(dates), max(dates)
    all_days = dates | {r["due_day"] for r in a.sales} | {r["day"] for r in a.data["quote"]}
    actual = a.index("dim_farm_date", "day")
    day = min(all_days)
    keys = set()
    while day <= max(all_days):
        keys.add(day)
        _, (_, monday, sunday), (_, first, last) = spans(day)
        iso = day.isocalendar()
        expected = dict(week_start=monday, week_end=sunday, month_start=first, month_end=last,
                        iso_year=iso.year, iso_week=iso.week, cycle_start=start, cycle_end=end,
                        is_cycle_day=day in dates, covered=day in dates,
                        first_observed_day=start, last_observed_day=end,
                        partial_week=monday<start or sunday>end, partial_month=first<start or last>end)
        a.match("CALENDAR", actual.get(day), expected, dict(day=day), "ops.cycle_day + invoice due dates")
        day += DAY
    a.keys("dim_farm_date", "day", keys)


def buyers(a):
    receipts = a.index("receipt", "source_id")
    balances = a.index("fct_receipt_balance", "receipt_id")
    allocations = a.index("fct_receipt_allocation", "receipt_id invoice_id")
    terms = a.index("dim_buyer_terms", "agreement_id")
    dispatch = a.index("dispatch", "source_id")
    a.keys("fct_receipt_balance", "receipt_id", receipts)
    a.keys("dim_buyer_terms", "agreement_id", [t["source_id"] for t in a.data["agreement"]])
    for t in a.data["agreement"]:
        key = t["source_id"]
        a.match("BUYER_DAY", terms.get(key), dict(buyer=t["buyer"], grade=t["grade"],
                valid_from=t["effective_from"], valid_to=t["effective_until"], credit_days=t["credit_days"],
                discount_paise=t["discount_paise"], has_overlap=False), t, "ops.agreement "+key)
    bills = {s["invoice_id"]:s for s in a.sales}
    lines = group(a.data["allocation"], "source_id")
    applied = defaultdict(Counter)
    keys = set()
    for src, r in receipts.items():
        amount = sum(l["applied_paise"] for l in lines[src])
        a.match("BUYER_DAY", balances.get(src), dict(receipt_inr=money(r["amount_paise"]),
                allocations=len(lines[src]), applied_inr=money(amount), method=r["method"], value_day=r["value_day"],
                unapplied_inr=money(r["amount_paise"]-amount)), dict(day=r["value_day"]), "ops.receipt "+src)
        for line in lines[src]:
            key = line["invoice_id"]
            keys.add((src,key))
            sale = bills[key]
            value = money(line["applied_paise"])
            applied[r["value_day"],sale["buyer"]][key,r["method"]] += value
            a.match("BUYER_DAY", allocations.get((src,key)), dict(applied_paise=line["applied_paise"],
                    applied_inr=value, value_day=r["value_day"], method=r["method"], pickup_day=sale["day"],
                    due_day=sale["due_day"], agreement_id=dispatch[key]["agreement_id"],
                    grade=sale["grade"], buyer=sale["buyer"]), sale, "ops.allocation "+src)
    a.keys("fct_receipt_allocation", "receipt_id invoice_id", keys)
    rows = a.index("mart_buyer_daily", "day buyer")
    keys = set()
    for buyer, sales in group(a.sales, "buyer").items():
        issued = group(sales)
        outstanding = Counter()
        day = min(issued)
        while day <= a.daily[-1]["day"]:
            keys.add((day,buyer))
            opening = sum(outstanding.values())
            for bill in issued[day]:
                outstanding[bill["invoice_id"]] += bill["invoice_inr"]
            collected = Counter()
            for (key,method), value in applied[day,buyer].items():
                outstanding[key] -= value
                collected[method] += value
                if outstanding[key] == 0:
                    del outstanding[key]
            overdue = sum(v for k,v in outstanding.items() if bills[k]["due_day"] < day)
            closing = sum(outstanding.values())
            expected = dict(opening_ar_inr=opening, closing_ar_inr=closing, current_inr=closing-overdue,
                overdue_inr=overdue, sales_inr=sum(b["invoice_inr"] for b in issued[day]),
                invoice_count=len(issued[day]), sold_eggs=sum(b["eggs"] for b in issued[day]),
                cash_applied_inr=collected["cash"], bank_applied_inr=collected["bank"],
                week_start=day-day.weekday()*DAY, month_start=day.replace(day=1))
            a.match("BUYER_DAY", rows.get((day,buyer)), expected, dict(day=day,buyer=buyer),
                    f"ops.invoice and allocations through {day}, open IDs {sorted(outstanding)}")
            day += DAY
    a.keys("mart_buyer_daily", "day buyer", keys)


def feed_inputs(a):
    """Use source movements and bag cost boundary, never split mixed equipment use by lot."""
    inputs = a.feed_days
    collections = a.index("collection","source_id")
    grades = a.index("grade","grade")
    for key,r in inputs.items():
        r.update(day=key[0], all_eggs=0, commercial_eggs=0)
    for line in a.data["collection_line"]:
        c = collections[line["source_id"]]
        r = inputs[c["day"],c["shed"],c["flock"]]
        r["all_eggs"] += line["eggs"]
        if grades[line["grade"]]["commercial"]:
            r["commercial_eggs"] += line["eggs"]
    lots = a.index("feed_lot","lot_code")
    for m in a.data["feed_move"]:
        if m["kind"] not in ("issue","load"):
            continue
        r = inputs[m["day"],m["shed"],m["flock"]]
        if m["kind"]=="issue":
            item = m["item"]
        elif r["basis"] in ("count_load","logged_load"):
            item = "ready" if lots[m["lot_code"]]["purchase_id"] else "milled"
        else:
            continue
        r[item] = r.get(item,0)-m["kg"]
    return inputs


def total(rows, field):
    values = [r[field] for r in rows if r.get(field) is not None]
    return sum(values) if values else None


def feed_measures(rows):
    lay = [r for r in rows if r["stage"]=="lay"]
    known = [r for r in rows if r["used_kg"] is not None]
    with_eggs = [r for r in known if r["stage"]=="lay"]
    provisional = [r for r in rows if r["provisional"]]
    unknown = [r for r in rows if r["used_kg"] is None]
    identified = [r for r in rows if "ready" in r or "milled" in r]
    purchased = sum(r.get("ready",0) for r in identified) if identified else None
    milled = sum(r.get("milled",0) for r in identified) if identified else None
    kg, amount = total(rows,"cost_kg"),money(total(rows,"cost_paise"))
    use = total(known,"used_kg")
    lay_use = total(with_eggs,"used_kg")
    flags = dict(expected_shed_days=len(rows), observed_shed_days=len(rows),
                 affected_days=len({r["day"] for r in provisional+unknown}))
    for label, flagged in (("provisional",provisional),("unknown_use",unknown),("absent",[]),
                           ("unexpected",[]),("unpriced",[]),("missing_collection",[])):
        flags[label+"_shed_days"] = len(flagged)
        flags[label+"_days"] = len({r["day"] for r in flagged})
    return dict(**flags, bird_days=total(rows,"birds"), delivered_kg=total(rows,"delivered_kg"),
        loaded_kg=total(rows,"loaded_kg"), selected_kg=kg, selected_feed_inr=amount,
        covered_kg=kg, covered_feed_inr=amount, selected_inr_per_kg=rate(amount,kg), covered_inr_per_kg=rate(amount,kg),
        laying_feed_inr=money(total(lay,"cost_paise")), provisional_inr=money(total(provisional,"cost_paise") or 0),
        delivery_proxy_inr=money(sum(r["cost_paise"] for r in rows if r["basis"]=="delivery_proxy")),
        original_lay_expense_inr=money(total(lay,"base")), expense_adjustment_inr=money(total(lay,"adjustment")),
        feed_revision_inr=money(sum(r["cost_paise"]-r["first_paise"] for r in lay)) if lay else None,
        supported_kg=use, supported_bird_days=total(known,"birds"), matched_lay_kg=lay_use,
        supported_commercial_eggs=total(with_eggs,"commercial_eggs"),
        supported_g_per_bird=rate(1000*(use or 0),total(known,"birds")),
        supported_kg_per_dozen=rate(12*(lay_use or 0),total(with_eggs,"commercial_eggs")),
        purchased_feed_kg=purchased, milled_feed_kg=milled, identified_kg=total(identified,"cost_kg"),
        purchased_share=rate(purchased,total(identified,"cost_kg")), milled_share=rate(milled,total(identified,"cost_kg")))


def output_rates(x):
    x.update(feed_inr_per_commercial_egg=rate(x["laying_feed_inr"],x["commercial_eggs"]),
             cost_per_commercial_egg_inr=rate(x["production_cost_inr"],x["commercial_eggs"]),
             cost_per_collected_egg_inr=rate(x["production_cost_inr"],x["all_eggs"]),
             undefined_reason=None if x["commercial_eggs"] else "No commercial eggs")


FLOWS = """arrivals deaths sold_hens corrections all_eggs commercial_eggs sold_eggs gift_eggs reject_eggs
stock_loss_eggs production_cost_inr sales_inr cost_of_eggs_sold_inr gross_profit_inr unassigned_cost_inr
stock_loss_inr spent_hen_income_inr cash_inr bank_inr purchased_kg purchased_inr conversion_inr mill_loss_kg
feed_adjustment_kg feed_adjustment_inr expense_inr rearing_inr release_inr""".split()


def periods(a):
    feed, sheds, days = defaultdict(list),defaultdict(list),defaultdict(list)
    for (day,shed,flock), r in sorted(feed_inputs(a).items()):
        for span in spans(day):
            feed[span].append(r)
            sheds[span,shed,flock,r["stage"]].append(r)
    daily = {r["day"]:r for r in a.daily}
    for day,r in daily.items():
        for span in spans(day):
            days[span].append(r)
    actual = a.index("mart_farm_period", PERIOD)
    a.keys("mart_farm_period", PERIOD, [(k,start) for k,start,end in days])
    for (kind,start,end), rows in days.items():
        prev = daily.get(rows[0]["day"]-DAY,Counter())
        close = rows[-1]
        cutoff = close["day"]
        x = feed_measures(feed[kind,start,end])
        x.update({field:sum(r[field] for r in rows) for field in FLOWS})
        for key in ("closing_birds","closing_feed_kg","closing_feed_inr","closing_eggs","ending_egg_value_inr",
                    "remaining_pool_inr","receivable_inr"):
            x[key] = close[key]
        partial = (end-start).days+1 != len(rows)
        x.update(first_day=rows[0]["day"], cutoff_day=cutoff, covered_days=len(rows), period_end=end,
                 missing_calendar_days=0, conflict_days=0, feed_gap_days=0, is_partial=partial,
                 is_complete=not (partial or x["affected_days"] or a.unresolved_stores[cutoff]),
                 laying_days=sum(r["phase"]=="lay" for r in rows), settlement_days=sum(r["phase"]=="settlement" for r in rows),
                 opening_birds=prev["closing_birds"], opening_feed_kg=prev["closing_feed_kg"],
                 opening_feed_inr=prev["closing_feed_inr"], opening_egg_value_inr=prev["ending_egg_value_inr"],
                 opening_ar_inr=prev["receivable_inr"], bird_change=x["closing_birds"]-prev["closing_birds"],
                 feed_change_kg=x["closing_feed_kg"]-prev["closing_feed_kg"],
                 feed_change_inr=x["closing_feed_inr"]-prev["closing_feed_inr"],
                 egg_change=x["closing_eggs"]-prev["closing_eggs"],
                 egg_value_change_inr=x["ending_egg_value_inr"]-prev["ending_egg_value_inr"],
                 ar_change_inr=x["receivable_inr"]-prev["receivable_inr"], receipts_inr=x["cash_inr"]+x["bank_inr"],
                 unresolved_equipment_kg=a.unresolved_kg[cutoff], unresolved_stores=a.unresolved_stores[cutoff])
        output_rates(x)
        a.match("FARM_PERIOD",actual.get((kind,start)),x,dict(interval=f"{start}/{end}"),
                f"Phase 4 daily {kind} close through {cutoff}")
    grain = PERIOD+" shed flock stage"
    actual = a.index("mart_shed_period",grain)
    a.keys("mart_shed_period",grain,[(k,start,s,f,t) for (k,start,end),s,f,t in sheds])
    for ((kind,start,end),shed,flock,stage), rows in sheds.items():
        x = feed_measures(rows)
        partial = (end-start).days+1 != len(rows)
        x.update(first_day=rows[0]["day"], cutoff_day=rows[-1]["day"], period_end=end,
                 covered_days=len(rows), is_partial=partial, is_complete=not (partial or x["affected_days"]),
                 closing_feeding_birds=rows[-1]["birds"], all_eggs=None, commercial_eggs=None,
                 production_cost_inr=None, rearing_release_inr=None)
        if stage=="lay":
            x.update(all_eggs=total(rows,"all_eggs"), commercial_eggs=total(rows,"commercial_eggs"),
                     rearing_release_inr=money(total(rows,"release")),
                     production_cost_inr=money(sum(r["cost_paise"]+r["base"]+r["adjustment"]+r["release"] for r in rows)))
        output_rates(x)
        a.match("SHED_PERIOD",actual.get((kind,start,shed,flock,stage)),x,
                dict(interval=f"{start}/{end}",shed=shed,flock=flock),f"ops.feed_move, collection, release {kind} {stage}")


def verify(a):
    calendar_check(a)
    buyers(a)
    periods(a)
