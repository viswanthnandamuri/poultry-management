"""Event-ordered rearing history and the independent production opening."""
from .units import paise, split, whole


def register(ledger, flock, sheds, original, released=0, days=None, age=None):
    if not sheds or len(sheds) != len(set(sheds)):
        raise ValueError("Sheds must be distinct")
    if not 0 <= released <= original:
        raise ValueError("Invalid opening flock cost")
    ledger.post("flock", ["flock"], flock=flock, arrival_age_days=age,
                original_paise=original, already_released_paise=released, release_days=days)
    for shed in sheds:
        ledger.post("shed", ["shed"], shed=shed)


def event(ledger, source, flock, step, kind, lines, day=None, reason=None):
    ledger.post("bird_event", ["source_id"], source_id=source, flock=flock, step=step,
                kind=kind, day=day, reason=reason)
    for shed, (birds, amount) in lines.items():
        ledger.post("bird_line", ["source_id", "shed"], source_id=source, shed=shed,
                    birds=birds, pool_paise=amount)


def transfer(ledger, case):
    if case["opening_birds"] != 0:
        raise ValueError("Transfer case starts empty")
    flock, sheds = case["flock"], case["shed_ids"]
    arrival, deaths, move = case["arrival"], case["pre_transfer_deaths"], case["movement"]
    pool = paise(case["pre_lay_cost_pool_inr"])
    register(ledger, flock, sheds, pool, age=whole(arrival["age_days_estimate"], 0))
    origin = arrival["shed"]
    if origin not in sheds or move["from"] != origin or deaths["shed"] != origin:
        raise ValueError("Invalid rearing source")
    intake, loss = whole(arrival["birds"]), whole(deaths["birds"], 0)
    if loss >= intake:
        raise ValueError("No surviving flock to transfer")
    event(ledger, arrival["id"], flock, 1, "arrival", {origin: (intake, 0)})
    event(ledger, deaths["id"], flock, 2, "mortality", {origin: (-loss, 0)}, reason=deaths["basis"])
    event(ledger, "pre_lay_cost_pool", flock, 3, "rearing_cost", {origin: (0, pool)})
    destinations = {}
    for row in move["to"]:
        shed = row["shed"]
        if shed not in sheds or shed == origin or shed in destinations:
            raise ValueError("Invalid transfer destination")
        destinations[shed] = whole(row["birds"])
    if sum(destinations.values()) != intake - loss:
        raise ValueError("Transfer must account for all surviving birds")
    values = split(pool, destinations)
    lines = {origin: (loss - intake, -pool)}
    lines.update({s: (n, values[s]) for s, n in destinations.items()})
    event(ledger, move["id"], flock, 4, "transfer", lines)
    for count in case.get("closing_bird_counts", []):
        count_birds(ledger, flock, count)


def count_birds(ledger, flock, count):
    """Keep the count even when the discrepancy is only being investigated."""
    shed, source = count["shed"], count["id"]
    observed = whole(count["birds"], 0)
    reason = count.get("correction_reason")
    if reason is not None and not reason.strip():
        raise ValueError("Correction requires a reason")
    prior = ledger.db.execute("""
        select after_event, book from ops.bird_count
        where org_id=%s and farm_id=%s and source_id=%s
    """, (*ledger.scope, source)).fetchone()
    after = prior["after_event"] if prior else None
    row = ledger.db.execute("""
        select e.step, e.source_id, coalesce(p.live_birds,0) as birds
        from ops.bird_event e left join ops.bird_position p
          on (e.org_id,e.farm_id,e.flock)=(p.org_id,p.farm_id,p.flock) and p.shed=%s
          and int4range(p.step,p.until_step) @> e.step
        where e.org_id=%s and e.farm_id=%s and e.flock=%s
          and (%s::text is null or e.source_id=%s)
        order by e.step desc limit 1
    """, (shed, *ledger.scope, flock, after, after)).fetchone()
    delta = observed - row["birds"]
    correction = None
    if delta and reason:
        if not row["birds"] or not observed:
            raise ValueError("Opening or closing a placement requires a movement and cost review")
        correction = f"correct:{source}"
        event(ledger, correction, flock, row["step"] + 1, "correction", {shed: (delta, 0)}, reason=reason)
    ledger.post("bird_count", ["source_id"], source_id=source, shed=shed, flock=flock,
                observed=observed, book=row["birds"], after_event=row["source_id"],
                correction_id=correction, reason=reason)


def opening_position(ledger, opening, days, start):
    original = paise(opening["flock_cost_original_inr"])
    released = paise(opening["flock_cost_already_released_inr"])
    flock = opening["flock"]
    birds = {s: whole(n) for s, n in opening["birds_by_shed"].items()}
    register(ledger, flock, birds, original, released, days)
    costs = split(original - released, birds)
    event(ledger, "opening", flock, 1, "opening",
          {s: (n, costs[s]) for s, n in birds.items()}, day=start)
    return birds, original, released
