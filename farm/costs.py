"""Production close with exact service-day and live bird-day allocations."""
from collections import defaultdict
from datetime import date
from decimal import Decimal

from .birds import opening_position
from .feed import process_feed
from .units import paise, rounded, split, whole


def service_amount(amount, start, end, day):
    """Difference of rounded cumulative entitlement, including both service endpoints."""
    n = (end - start).days + 1
    offset = (day - start).days
    if not 0 <= offset < n:
        raise ValueError("Production day outside expense service period")
    return (rounded(Decimal(amount) * (offset + 1) / n)
            - rounded(Decimal(amount) * offset / n))


def expenses(ledger, case, days, birds):
    costs = case["production_expenses"]
    start, end = map(date.fromisoformat, costs["monthly_service_period"])
    monthly = costs["allocate_by_calendar_day_inr"]
    estimates = set(costs.get("estimated_categories", []))
    if not estimates.issubset(monthly) or end < start:
        raise ValueError("Invalid service period or estimate")
    flock = case["opening"]["flock"]
    totals = defaultdict(int)

    def allocate(source, category, kind, amount, first, last, dates, *, original=0,
                 adjusts=None, reason=None, posted_day=None):
        ledger.post("expense", ["source_id"], source_id=source, category=category, kind=kind,
                    amount_paise=amount-original, service_from=first, service_to=last,
                    adjusts=adjusts, reason=reason, posted_day=posted_day)
        for day in dates:
            service_day = date.fromisoformat(day)
            revised = split(service_amount(amount, first, last, service_day), birds)
            prior = split(service_amount(original, first, last, service_day), birds)
            for shed in birds:
                delta = revised[shed] - prior[shed]
                ledger.post("expense_split", ["source_id", "day", "shed", "flock", "rule_version"],
                            source_id=source, day=day, shed=shed, flock=flock,
                            rule_version="calendar-bird-days-v1", amount_paise=delta)
                if not adjusts:
                    totals[day] += delta  # preserve original close, append differences separately

    for category, rupees in monthly.items():
        source = f"monthly:{start}:{category}"
        allocate(source, category, "estimate" if category in estimates else "actual",
                 paise(rupees), start, end, days)
    for day, direct in costs["direct_costs_by_day_inr"].items():
        for category, rupees in direct.items():
            actual_day = date.fromisoformat(day)
            allocate(f"direct:{day}:{category}", category, "actual", paise(rupees),
                     actual_day, actual_day, [day])
    settled = set()
    for bill in costs.get("late_bills", []):
        category = bill["category"]
        value = paise(bill["actual_inr"])
        if (category not in estimates or category in settled or value < 0
                or date.fromisoformat(bill["posted_day"]) < date.fromisoformat(days[-1])):
            raise ValueError("Expected a unique late bill for an estimated expense")
        settled.add(category)
        allocate(bill["id"], category, "adjustment", value, start, end, days,
                 original=paise(monthly[category]), adjusts=f"monthly:{start}:{category}",
                 reason=bill["reason"], posted_day=bill["posted_day"])
    return totals


def production(ledger, case, days):
    if (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days + 1 != len(days):
        raise ValueError("Missing production day")
    period = whole(case["parameters"]["pre_lay_release_days"])
    opening = case["opening"]
    birds, original, released = opening_position(ledger, opening, period, days[0])
    issues = process_feed(ledger, case, days, birds)
    overhead = expenses(ledger, case, days, birds)
    remaining = original - released
    previous = 0
    for number, day in enumerate(days, 1):
        # Cumulative rounding avoids a stranded fractional paise at the end of the schedule.
        cumulative = min(remaining, rounded(Decimal(original) * number / period))
        release = cumulative - previous
        previous = cumulative
        for shed, share in split(release, birds).items():
            ledger.post("flock_release", ["flock", "day", "shed"], flock=opening["flock"],
                        day=day, shed=shed, live_birds=birds[shed], released_paise=share)
        feed = sum(issues[day, shed] for shed in birds)
        ledger.post("cost_pool", ["day"], day=day, source_id=f"close:{day}",
                    cost_paise=feed + overhead[day] + release)
