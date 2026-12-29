"""Post a complete synthetic history through the same ledgers as the acceptance cases."""
from collections import Counter
from decimal import Decimal

from .birds import event, register
from .feed import Stock
from .load import stamp
from .units import paise, rounded, split, whole


class FeedPlan:
    """Buffer priced movements so the original flock pool is known before registration."""
    def __init__(self):
        self.entries = []

    def post(self, table, keys, **fields):
        self.entries.append((table, keys, fields))


def price_feed(p, rows):
    plan = FeedPlan()
    stock = Stock(plan)
    costs = Counter()
    for row in rows:
        day = row["day"]
        required = Counter()
        for items in row["issues"].values():
            required.update(items)
        for item, kg in sorted(required.items()):
            if stock.balance[item][0] >= kg:
                continue
            purchase = "ready" if item == "ready" else "mill-input"
            # About a week's cover. The synthetic mill input is one aggregate item.
            size = kg * 7
            stock.receive(dict(id=f"buy:{day}:{purchase}", day=day, item=purchase, quantity=size,
                               unit="kg", landed_inr_per_kg=Decimal(row["prices_paise_per_kg"][purchase])/100))
            if item == "milled":
                loss = rounded(Decimal(size) * p["mill_loss_bps"] / 10000)
                stock.mill(dict(id=f"mill:{day}", day=day, formula_version="SIM-AGGREGATE",
                                inputs_kg={purchase:size}, output_item=item, output_kg=size-loss,
                                recorded_loss_kg=loss,
                                conversion_inr=Decimal(size*p["conversion_paise_per_input_kg"])/100))
        for shed, items in sorted(row["issues"].items()):
            for item, kg in sorted(items.items()):
                costs[day] -= stock.move(f"issue:{day}:{shed}", item, "issue", -whole(kg),
                                         day=day, shed=shed, flock=p["flock"])
        if "feed_shortage_kg" in row:
            item = max(("ready","milled"), key=lambda name: stock.balance[name][0])
            stock.count(dict(id=f"feed-count:{day}", item=item,
                             kg=stock.balance[item][0]-whole(row["feed_shortage_kg"]),
                             correction_reason="Synthetic physical shortage"), day)
    return plan, costs


def receipt(ledger, day, method, allocations):
    if not allocations:
        return
    source = f"{method}:{day}"
    ledger.post("receipt", ["source_id"], source_id=source, value_day=day, method=method,
                amount_paise=sum(allocations.values()))
    for invoice, amount in allocations.items():
        ledger.post("allocation", ["source_id","invoice_id"], source_id=source, invoice_id=invoice,
                    applied_paise=amount)


def eggs(ledger, p, row, live, held):
    day = row["day"]
    ledger.quote(p, day, row["quote_inr_per_100"])
    totals = Counter()
    slots = set()
    for c in row["collections"]:
        shed, time = c["shed"], c["time"]
        source = f"collect:{day}:{shed}:{time}"
        if set(c["counts"]) != set(p["grade_treatment"]) or (shed,time) in slots:
            raise ValueError("Missing grade or duplicate collection")
        slots.add((shed,time))
        ledger.post("collection", ["source_id"], source_id=source, day=day, shed=shed, flock=p["flock"],
                    slot=time, collected_at=stamp(day,time))
        for grade, n in c["counts"].items():
            ledger.post("collection_line", ["source_id","grade"], source_id=source,
                        grade=grade, eggs=whole(n,0))
        totals.update(c["counts"])
    if slots != {(s,t) for s in live for t in ("11:00","17:00")}:
        raise ValueError("Incomplete cycle collections")
    for grade in ("broken","small","double_yolk"):
        if totals[grade]:
            ledger.post("disposition", ["source_id"], source_id=f"out:{day}:{grade}", day=day,
                        grade=grade, eggs=totals[grade], reason="reject" if grade=="broken" else "worker_gift")
    held += totals["regular"]
    for sale in row["sales"]:
        ledger.sale(p, sale)
        if sale["grade"] == "regular":
            held -= sale["eggs"]
        elif sale["customer"] == "walk_in":
            receipt(ledger, day, "cash", {sale["invoice_id"]: sale["eggs"] * row["quote_inr_per_100"]})
    if "observed_regular" in row:
        observed = whole(row["observed_regular"],0)
        correction = f"loss:{day}"
        ledger.post("disposition", ["source_id"], source_id=correction, day=day,
                    grade="regular", eggs=whole(held-observed), reason="stock_loss")
        ledger.post("egg_count", ["source_id"], source_id=f"count:{day}", day=day, grade="regular",
                    book=held, observed=observed, reason="Synthetic storage shortage", correction_id=correction)
        held = observed
    return held


def load_cycle(ledger, config, rows, *, bag_events=None):
    p = dict(config, quote_source="SYNTHETIC_NECC_FORMAT", market="Vijayawada", quote_basis_eggs=100,
             grade_treatment={"regular":"commercial", "large":"commercial", "broken":"reject immediately",
                              "small":"giveaway only", "double_yolk":"giveaway only"})
    if p["synthetic_only"] is not True:
        raise ValueError("Synthetic cycles only")
    # Keep the same simulated birds and eggs, replacing direct feeding for whole lay dates.
    bag_days = {e["day"] for e in bag_events or []}
    if not bag_days <= {r["day"] for r in rows if r["phase"]=="lay"}:
        raise ValueError("Bag experiment must fall within lay")
    plan, feed = price_feed(p, (r for r in rows if r["day"] not in bag_days))
    pending = {}
    expenses = {r["day"]:sum(paise(x) for x in r["expenses_inr"].values()) for r in rows}
    chick_cost = p["chicks"] * p["chick_paise"]
    pool = chick_cost + sum(feed[r["day"]]+expenses[r["day"]] for r in rows if r["phase"]=="rearing")
    flock, origin = p["flock"], p["rearing_shed"]
    with ledger.batch():
        register(ledger, flock, p["sheds"], pool, days=p["lay_days"], age=p["arrival_age_days"])
        for table, keys, fields in plan.entries:
            ledger.post(table, keys, **fields)
        for grade, treatment in p["grade_treatment"].items():
            ledger.post("grade", ["grade"], grade=grade, treatment=treatment, commercial=treatment=="commercial")
        ledger.post("agreement", ["source_id"], source_id="SIM-TERMS", buyer="W1", grade="regular",
                    effective_from=p["start"], discount_paise=p["discount_paise"], credit_days=p["credit_days"])
        live = {}
        released = held = lay_number = 0
        for i, row in enumerate(rows):
            day, phase = row["day"], row["phase"]
            step = i*5 + 1
            sold = row.get("sold_hens", {})
            ledger.post("cycle_day", ["day"], day=day, phase=phase, flock=flock, age_days=row["age_days"],
                        chick_paise=chick_cost if i==0 else 0,
                        spent_hen_paise=sum(sold.values())*p["spent_hen_paise"])
            receipt(ledger, day, "bank", row["bank_allocations_paise"])
            if phase == "settlement":
                continue
            if phase == "exit":
                if live != sold or released != pool or held:
                    raise ValueError("Unresolved flock, cost pool or egg stock at exit")
                event(ledger, f"exit:{day}", flock, step, "exit",
                      {s:(-n,-placement[s]) for s,n in sold.items()}, day)
                live = {}
                continue
            if i == 0:
                live = row["arrival"].copy()
                event(ledger, f"in:{day}", flock, step, "arrival", {origin:(live[origin],chick_cost)}, day)
            losses = {s:(-whole(n,0),0) for s,n in row["deaths"].items() if n}
            if losses:
                event(ledger, f"loss:{day}", flock, step+1, "mortality", losses, day)
                for shed, (delta, _) in losses.items():
                    live[shed] += delta
            if day not in bag_days and set(row["issues"]) != live.keys():
                raise ValueError("Feed issued outside placement")
            for category, rupees in row["expenses_inr"].items():
                source = f"expense:{day}:{category}"
                ledger.post("expense", ["source_id"], source_id=source, category=category,
                            service_from=day, service_to=day, kind="actual", amount_paise=paise(rupees))
                for shed, amount in split(paise(rupees), live).items():
                    ledger.post("expense_split", ["source_id","day","shed","flock","rule_version"],
                                source_id=source, day=day, shed=shed, flock=flock,
                                rule_version="live-bird-days-v1", amount_paise=amount)
            operating = feed[day] + expenses[day]
            if phase == "rearing":
                event(ledger, f"rear:{day}", flock, step+2, "rearing_cost", {origin:(0,operating)}, day)
                if "transfer" in row:
                    moved = row["transfer"].copy()
                    if set(moved) != p["layer_weights"].keys() or sum(moved.values()) != live[origin]:
                        raise ValueError("Unbalanced cycle transfer")
                    placement = split(pool, moved)
                    lines = {origin:(-live[origin], -pool)}
                    lines.update({s:(n,placement[s]) for s,n in moved.items()})
                    event(ledger, f"transfer:{day}", flock, step+3, "transfer", lines, day)
                    live = moved
                continue
            lay_number += 1
            release = rounded(Decimal(pool)*lay_number/p["lay_days"]) - released
            released += release
            for shed, share in split(release, live).items():
                ledger.post("flock_release", ["flock","day","shed"], day=day, flock=flock,
                            shed=shed, live_birds=live[shed], released_paise=share)
            if day in bag_days:
                pending[day] = (set(live),expenses[day]+release)
            else:
                ledger.post("cost_pool", ["day"], day=day, source_id=f"close:{day}", cost_paise=operating+release)
            held = eggs(ledger, p, row, live, held)
        if live or lay_number != p["lay_days"]:
            raise ValueError("Cycle is incomplete")
        if bag_days:
            from .bags import submit
            daily = submit(ledger,bag_events,reviewer="synthetic-owner",reason="Initial observations")
            for day,(sheds,other_cost) in pending.items():
                amounts = {r["shed"]:r["cost_paise"] for r in daily if r["day"]==day}
                if amounts.keys()!=sheds or None in amounts.values():
                    raise ValueError("Incomplete bag experiment")
                ledger.post("cost_pool", ["day"],day=day,source_id=f"close:{day}",
                            cost_paise=other_cost+sum(amounts.values()))
        ledger.validate()
