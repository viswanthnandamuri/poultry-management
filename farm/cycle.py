"""Reproducible synthetic input events. No external market or production data."""
import json
from collections import defaultdict
from datetime import date, timedelta
from random import Random

from .local import ROOT
from .units import split, whole


def scenario(seed=None):
    p = json.loads((ROOT / "fixtures/cycle.json").read_text())
    if seed is not None:
        p["seed"] = seed
    return p


def curve(knots, age):
    """Piecewise linear interpolation using integer arithmetic."""
    if age <= knots[0][0]:
        return knots[0][1]
    for (x, a), (y, b) in zip(knots, knots[1:]):
        if age <= y:
            return a + (age - x) * (b - a) // (y - x)
    return knots[-1][1]


def grades(n, lay_day):
    broken = n * 12 // 1000
    small = n * max(5, 85 - lay_day) // 1000
    double = n * (5 if lay_day < 45 else 1) // 1000
    large = n * min(65, 10 + lay_day // 4) // 1000
    return dict(regular=n-broken-small-double-large, large=large, small=small,
                double_yolk=double, broken=broken)


def generate(p):
    """Yield source events in IST business-date order, including the settlement tail."""
    rear, lay = whole(p["rearing_days"]), whole(p["lay_days"])
    origin, destinations = p["rearing_shed"], p["layer_weights"]
    mid, count = p["intraday_lay_day"], p["count_lay_day"]
    if (p["synthetic_only"] is not True or origin in destinations or not destinations
            or not {origin, *destinations}.issubset(p["sheds"]) or not 1 <= mid < count < lay
            or not 0 <= p["mill_loss_bps"] < 10000 or not 0 <= p["milling_start_day"] <= p["milling_only_day"]):
        raise ValueError("Invalid synthetic cycle layout or timing")
    for weight in destinations.values():
        whole(weight)
    rng = Random(p["seed"])
    start = date.fromisoformat(p["start"])
    live = {origin: whole(p["chicks"])}
    due = defaultdict(dict)
    held = 0
    i = 0
    while i <= rear + lay or due:
        day = (start + timedelta(days=i)).isoformat()
        age, k = p["arrival_age_days"] + i, i - rear + 1
        phase = "rearing" if i < rear else "lay" if k <= lay else "exit" if k == lay+1 else "settlement"
        row = dict(day=day, phase=phase, age_days=None if phase == "settlement" else age,
                   deaths={}, issues={}, expenses_inr={}, collections=[], sales=[],
                   bank_allocations_paise=due.pop(i, {}))
        if phase == "exit":
            row["sold_hens"] = live.copy()
        if phase in ("exit", "settlement"):
            yield row
            i += 1
            continue
        if i == 0:
            row["arrival"] = live.copy()
        row["expenses_inr"] = p["daily_expense_inr"].copy()
        if i < 28:
            row["expenses_inr"]["extra_labour"] = p["early_extra_labour_inr"]
        # All losses and quantities are invented scenario values.
        for shed in sorted(live):
            n = live[shed]
            mean = n * p["daily_mortality_per_100000"][phase]
            loss = min(n-1, (mean * rng.randint(30, 170) // 100 + rng.randrange(100000)) // 100000)
            row["deaths"][shed] = loss
            live[shed] -= loss
            grams = curve(p["feed_grams_by_age"], age) + rng.randint(-1, 1)
            kg = max(1, (live[shed] * grams + 500) // 1000)
            milled = 0 if i < p["milling_start_day"] else kg if i >= p["milling_only_day"] else kg // 2
            row["issues"][shed] = {item: q for item, q in (("ready", kg-milled),("milled", milled)) if q}
            if phase == "lay":
                rate = min(10000, max(0, curve(p["lay_basis_points_by_age"], age) + rng.randint(-180,180)))
                eggs = live[shed] * rate // 10000
                morning = eggs * rng.randint(54,63) // 100
                for time, qty in [("11:00",morning), ("17:00",eggs-morning)]:
                    row["collections"].append(dict(shed=shed, time=time, counts=grades(qty,k)))
        if i == rear - 1:
            live = split(live[origin], destinations)
            if min(live.values()) <= 0:
                raise ValueError("Empty destination after rearing")
            row["transfer"] = live.copy()  # after final rearing issues, before first lay
        _, ready_price, raw_price = max(r for r in p["feed_prices_paise_per_kg"] if r[0] <= i)
        row["prices_paise_per_kg"] = {"ready": ready_price, "mill-input": raw_price}
        if phase == "lay":
            quote = p["reference_paise"] + rng.randint(-40,40)
            row["quote_inr_per_100"] = quote
            morning = sum(c["counts"]["regular"] for c in row["collections"] if c["time"] == "11:00")
            available = held + sum(c["counts"]["regular"] for c in row["collections"])
            large = sum(c["counts"]["large"] for c in row["collections"])
            if large:
                row["sales"].append(dict(invoice_id=f"C-{day}", customer="walk_in", grade="large",
                                         pickup_day=day, pickup_time="18:00", eggs=large, discount_paise_per_egg=0))
            if k == mid:
                take = (held + morning) * 3 // 4
            elif k == count or (k != lay and rng.randrange(4) == 0):
                take = available * rng.randint(55,85) // 100
            else:
                take = available
            if take:
                invoice = f"W-{day}"
                row["sales"].append(dict(invoice_id=invoice, customer="W1", grade="regular",
                                         pickup_day=day, pickup_time="14:00" if k == mid else "18:15",
                                         eggs=take, agreement_id="SIM-TERMS"))
                amount = take * (quote - p["discount_paise"])
                # Group transfers on irregular value dates, sometimes pay an invoice in parts.
                when = i + max(1, p["credit_days"] + rng.randint(-3,6))
                first = amount * 3 // 5 if rng.randrange(4) == 0 else amount
                due[when][invoice] = first
                if first < amount:
                    due[when + rng.randint(1,5)][invoice] = amount - first
            held = available - take
            if k == count:
                held -= whole(p["egg_shortage"])
                if held < 0:
                    raise ValueError("Count shortage exceeds held eggs")
                row["observed_regular"] = held
                row["feed_shortage_kg"] = p["feed_shortage_kg"]
        yield row
        i += 1
