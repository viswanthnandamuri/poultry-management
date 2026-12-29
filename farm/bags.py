"""Append-only adapter for physical observations. The sole stock journal is ops.feed_move."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from itertools import groupby
import json

from psycopg.types.json import Jsonb

from .feed import quantity
from .load import stamp
from .units import paise, rounded, whole


def plain(value):
    # JSON decimal strings round-trip without binary floating point.
    return json.loads(json.dumps(value, default=str, allow_nan=False))


def groups(line):
    """Positive keys are kg per full bag. Key zero holds loose kg."""
    result = Counter()
    for pack in line.get("packs", []):
        if pack.get("basis") not in ("declared", "weighed") or pack.get("size") is None:
            raise ValueError("Unknown pack weight or basis. Submit an exception for review")
        result[quantity(pack["size"])] += whole(pack["bags"])
    if line.get("loose") is not None:
        result[0] = quantity(line["loose"], allow_zero=True)
    return +result


def mass(packs):
    return sum(((size or 1)*n for size, n in packs.items()), Decimal(0))


def delta_json(packs):
    return {format(Decimal(k).normalize(), "f"): str(v) for k,v in packs.items() if v}


def difference(before, after):
    delta = after.copy()
    delta.subtract(before)
    return delta


def take(packs, line):
    """Open only an identified bag size when loose demand exceeds loose stock."""
    wanted = groups(line)
    if not mass(wanted):
        raise ValueError("A movement needs a positive quantity")
    result = packs.copy()
    result.subtract(wanted)
    if result[0] < 0:
        sizes = [s for s,n in result.items() if s and n>0]
        size = line.get("open_size", sizes[0] if len(sizes)==1 else None)
        if size is None:
            raise ValueError("Specify which bag to open or check available stock")
        size = quantity(size)
        count = (-result[0]/size).to_integral_value(rounding="ROUND_CEILING")
        result[size] -= int(count)
        result[0] += count*size
    if any(n<0 for n in result.values()):
        raise ValueError("Insufficient bags or loose feed")
    return +result, wanted


class Book:
    def __init__(self, ledger, warehouse):
        self.ledger = ledger
        self.wh = warehouse
        self.packs = defaultdict(Counter)    # location, physical identity
        self.values = defaultdict(lambda: (Decimal(0), 0))  # location, item, cost group
        self.lots, self.policies = {}, {}
        self.origins = defaultdict(set)
        self.steps = {r["source_id"]:r["step"] for r in ledger.db.execute(
            "select source_id,step from ops.feed_move where org_id=%s and farm_id=%s", ledger.scope)}
        self.step = max(self.steps.values(), default=0)
        self.fl = {}
        self.seen = set()
        self.observations = {}

    def start(self, event):
        self.e, self.leg = event, 0

    def move(self, loc, code, kind, kg, value=None, packs=None, *, possible=(), **links):
        """Price the next signed leg, carrying the exact posted paise to its counterpart."""
        item, cost_key = self.lots[code]
        key = loc,item,cost_key
        qty, amount = self.values[key]
        if kg == 0 or qty+kg < 0:
            raise ValueError("Insufficient feed or zero movement")
        if value is None:
            if kg > 0:
                raise ValueError("Unpriced receipt")
            value = rounded(amount*kg/qty)
        if amount+value < 0 or (qty+kg == 0 and amount+value):
            raise ValueError("Unbalanced stock value")
        self.values[key] = qty+kg, amount+value
        self.leg += 1
        source = links.get("purchase_id", f"bag:{self.e['id']}:{self.leg}")
        self.seen.add((source,item))
        if source not in self.steps:
            self.step += 1
            self.steps[source] = self.step
        if loc in self.fl:
            links.update(shed=loc,flock=self.fl[loc])
        self.ledger.post("feed_move", ["source_id","item"], source_id=source, item=item,
                         step=self.steps[source], day=self.e["day"], store_id=loc, kind=kind, kg=kg,
                         value_paise=value, event_id=self.e["id"], leg=self.leg, cost_key=cost_key,
                         lot_code=None if code.startswith("@") else code,
                         pack_delta=Jsonb(delta_json(packs or {})), **links)
        for origin in sorted(possible):
            self.ledger.post("feed_origin", ["source_id","item","lot_code"],
                             source_id=source, item=item, lot_code=origin)
        return value

    def incoming(self, e):
        code, item = e["lot"], e["item"]
        policy, mixed = e["policy"], e.get("mixed", False)
        if code.startswith("@") or code in self.lots or not item.strip():
            raise ValueError("Invalid or reused lot")
        if self.policies.setdefault(item,(policy,mixed)) != (policy,mixed):
            raise ValueError("Changing valuation or physical policy requires a new item group")
        packs = groups(e)
        kg = quantity(mass(packs))
        purchase = batch = formula = None
        if e["kind"] == "receive":
            purchase = e["receipt_line"]
            if e.get("landed_inr") is None:
                raise ValueError("Missing price. Submit an exception for review")
            value = paise(quantity(e["landed_inr"],allow_zero=True))
            if quantity(e["net_kg"]) != kg:
                raise ValueError("Receipt and pack quantities differ")
            self.ledger.post("feed_purchase", ["source_id"], source_id=purchase, item=item,
                             quantity=kg, unit="kg", supplier=e.get("supplier"), lot=e.get("supplier_lot"),
                             landed_inr_per_kg=Decimal(value)/100/kg)
            links = dict(purchase_id=purchase)
            kind, loc = "receipt", e["destination"]
        else:
            formula, batch = e["formula"], e["id"]
            targets = {k:str(quantity(v)) for k,v in e["targets"].items()}
            if not targets or kg != quantity(e["output_kg"]):
                raise ValueError("Batch needs a recipe and reconciled usable output")
            self.ledger.post("feed_recipe", ["formula_version"], formula_version=formula,
                             targets_kg=Jsonb(targets))
            loss = quantity(e["loss_kg"],allow_zero=True)
            value = paise(quantity(e["conversion_inr"],allow_zero=True))
            self.ledger.post("mill_batch", ["source_id"], source_id=batch, day=e["day"],
                             formula_version=formula, output_item=item, output_kg=kg,
                             loss_kg=loss, conversion_paise=value)
            drawn = Decimal(0)
            for line in e["draws"]:
                raw = line["lot"]
                if self.lots[raw][0] == item:
                    raise ValueError("Cannot consume a run's own output item")
                if raw.startswith("@mix:"):
                    q = quantity(line["kg"])
                    possible = self.origins[raw]
                    cost = -self.move(self.wh,raw,"mill_input",-q,possible=possible,batch_id=batch)
                    if not self.values[self.wh,*self.lots[raw]][0]:
                        possible.clear()
                else:
                    q,cost,_ = self.withdraw(self.wh,line,"mill_input",batch_id=batch)
                drawn += q
                value += cost
            if drawn != kg + loss:
                raise ValueError("Mill mass does not balance")
            links = dict(batch_id=batch)
            kind, loc = "mill_output", self.wh
        if mixed and (loc != self.wh or policy != "pooled" or batch):
            raise ValueError("Physical mixing applies only to declared pooled raw receipts")
        self.ledger.post("feed_lot", ["lot_code"], lot_code=code, item=item, event_id=e["id"],
                         purchase_id=purchase, batch_id=batch, formula_version=formula,
                         invoice_ref=e.get("invoice"), policy=policy, mixed=mixed,
                         packs=Jsonb(e.get("packs",[])), loose_kg=packs[0])
        self.lots[code] = item, ("@average" if policy=="pooled" else code)
        if mixed:
            key = "@mix:"+item
            self.lots[key] = self.lots[code]
            self.origins[key].add(code)
        else:
            self.packs[loc,code].update(packs)
        self.move(loc,code,kind,kg,value,packs,**links)
        if loc != self.wh:
            self.note(loc,code,"delivered",kg,value)

    def withdraw(self, loc, line, kind, **links):
        code = line["lot"]
        if code.startswith("@") or code not in self.lots:
            raise ValueError("Unknown physical lot")
        old = self.packs[loc,code]
        after, wanted = take(old,line)
        self.packs[loc,code] = after
        q = mass(wanted)
        cost = -self.move(loc,code,kind,-q,packs=difference(old,after),**links)
        return q,cost,wanted

    def note(self, shed, code, action, kg, value):
        line = self.observations[shed].setdefault(code,Counter())
        line[action+"_kg"] += kg
        line[action+"_paise"] += value

    def hopper(self, shed, code, kg, cost, action):
        self.note(shed,code,action,kg,cost)
        self.origins[shed].add(code)
        self.lots["@equipment"] = "equipment-mix","@average"
        self.move("@equipment:"+shed,"@equipment","hopper_in",kg,cost,
                  possible=[code],shed=shed,flock=self.fl[shed])

    def physical(self,e):
        src, dst = e["origin"],e.get("destination")
        if not e["lines"] or src==dst:
            raise ValueError("Empty or self transfer")
        kind = e["kind"]
        for line in e["lines"]:
            lot = line["lot"]
            if kind=="transfer":
                q,cost,p = self.withdraw(src,line,"transfer_out")
                self.packs[dst,lot].update(p)
                self.move(dst,lot,"transfer_in",q,cost,p)
                if src!=self.wh:
                    self.note(src,lot,"returned" if dst==self.wh else "outgoing",q,cost)
                if dst!=self.wh:
                    self.note(dst,lot,"delivered" if src==self.wh else "incoming",q,cost)
            elif kind=="spill":
                q,cost,_ = self.withdraw(src,line,"spill")
                if src!=self.wh:
                    self.note(src,lot,"spill",q,cost)
            else:
                q,cost,_ = self.withdraw(src,line,"load")
                self.hopper(src,lot,q,cost,"logged")

    def inventory(self,shed):
        return {c:p.copy() for (loc,c),p in self.packs.items() if loc==shed and p}

    def close(self,e):
        shed = e["origin"]
        counted = {}
        if bool(e.get("all_used")) + bool(e.get("lines")) != 1:
            raise ValueError("Enter all remaining lots or confirm all used")
        for line in e.get("lines",[]):
            code = line["lot"]
            if code in counted or code not in self.lots:
                raise ValueError("Duplicate or missing closing lot")
            counted[code] = groups(line)
        before = self.inventory(shed)
        # An unopened bag cannot reappear after being opened.
        for code, packs in counted.items():
            if any(n>before.get(code,Counter())[s] for s,n in packs.items() if s):
                return counted
            if mass(packs)>mass(before.get(code,{})):
                return counted
        for code,packs in sorted(before.items()):
            remaining = counted.get(code,Counter())
            q = mass(packs)-mass(remaining)
            if not q and packs!=remaining:
                raise ValueError("Record a bag opening with its actual withdrawal")
            if q:
                cost = -self.move(shed,code,"load",-q,packs=difference(packs,remaining))
                self.packs[shed,code] = remaining
                self.hopper(shed,code,q,cost,"inferred")
        return None

    def equipment(self,shed,e,known):
        """One combined hopper/line boundary. A measured balance requires a known opening."""
        loc, code = "@equipment:"+shed,"@equipment"
        self.lots[code] = "equipment-mix","@average"
        key = loc,*self.lots[code]
        kg,value = self.values[key]
        visual = e.get("visual","unknown")
        if visual not in ("empty","residual","unknown"):
            raise ValueError("Unknown visual status")
        close = e.get("closing_kg",0 if visual=="empty" else None)
        if close is not None:
            close = quantity(close,allow_zero=True)
            if (visual=="empty" and close) or (visual=="residual" and not close):
                raise ValueError("Conflicting hopper observations")
        dispensed = e.get("dispensed_kg")
        if dispensed is not None:
            dispensed = quantity(dispensed,allow_zero=True)
        losses = {}
        for kind in ("equipment_loss","removal"):
            q = quantity(e.get(kind+"_kg",0),allow_zero=True)
            losses[kind+"_kg"] = q
            losses[kind+"_paise"] = -self.move(loc,code,kind,-q,possible=self.origins[shed],
                    shed=shed,flock=self.fl[shed]) if q else 0
            kg -= q
        balance = kg-close if close is not None and known else None
        used = dispensed if dispensed is not None else balance
        if used is not None and (used<0 or (known and used>kg)):
            raise ValueError("Equipment balance exceeds available stock")
        cost = None
        if used is not None and known:
            cost = -self.move(loc,code,"dispense",-used,possible=self.origins[shed],
                              shed=shed,flock=self.fl[shed]) if used else 0
        variance = dispensed-balance if dispensed is not None and balance is not None else None
        if not self.values[key][0]:
            self.origins[shed].clear()
        return dict(visual=visual,equipment_close_kg=close,
                    equipment_close_paise=self.values[key][1] if known and close is not None and not variance else None,
                    dispensed_kg=dispensed,disappearance_kg=balance,used_kg=used,used_paise=cost,
                    equipment_variance_kg=variance,**losses)

FLOWS = ("delivered","incoming","returned","outgoing","spill","logged","inferred")


def summarize(book, shed, opening, close, readings, pending, problems, equipment_open, disputed):
    end = book.inventory(shed)
    details = book.observations[shed]
    lost = close and "unidentified_kg" in close
    confirmed = bool(close and not lost and not disputed)
    rows, totals = [], Counter()
    for code in sorted(set(opening)|set(end)|set(details)):
        amounts = details.get(code,Counter())
        totals.update(amounts)
        rows.append(dict(lot_code=code, item=book.lots[code][0],
                         opening_kg=mass(opening.get(code,{})) if not pending else None,
                         closing_kg=mass(end.get(code,{})) if confirmed else None,
                         closing_packs=delta_json(end.get(code,{})) if confirmed else None,
                         **{k+u:amounts[k+u] for k in FLOWS for u in ("_kg","_paise")}))
    d = {k+u:totals[k+u] for k in FLOWS for u in ("_kg","_paise")}
    d.update(opening_kg=sum(map(mass,opening.values())) if not pending else None,
             closing_kg=sum(map(mass,end.values())) if confirmed else None,
             logged_kg=d["logged_kg"] or None, interval_start=None,
             count_loaded_kg=None, load_variance_kg=None, loaded_kg=None, loaded_paise=None,
             equipment_open_kg=equipment_open[0],equipment_open_paise=equipment_open[1],**readings)
    logged, inferred = totals["logged_kg"],totals["inferred_kg"]
    if confirmed or logged:
        d.update(loaded_kg=logged+inferred,loaded_paise=totals["logged_paise"]+totals["inferred_paise"])
    if confirmed:
        d.update(count_loaded_kg=logged+inferred,load_variance_kg=inferred if logged else None)
    if disputed:
        counted = sum(map(mass,disputed.values()))
        computed = sum(map(mass,end.values())) + logged - counted
        if computed < 0 or not logged or pending:
            raise ValueError("Closing count exceeds available stock or contradicts pack sizes")
        d.update(closing_kg=counted,count_loaded_kg=computed,load_variance_kg=computed-logged)
        problems.append("disputed bag count")
    if lost:
        remaining = quantity(close["unidentified_kg"],allow_zero=True)
        available = sum(map(mass,end.values()))
        if remaining>available:
            raise ValueError("Unidentified balance exceeds stock")
        d.update(closing_kg=remaining, count_loaded_kg=available-remaining+logged,
                 loaded_kg=available-remaining+logged,loaded_paise=None)
        keys = {book.lots[c] for c in end}
        if len(keys)==1 and next(iter(keys))[1]=="@average":
            kg,value = book.values[shed,*next(iter(keys))]
            d["loaded_paise"] = totals["logged_paise"] + rounded(value*(available-remaining)/kg)
        problems.append("unidentified closing lot")
    proxy_kg = d["delivered_kg"]+d["incoming_kg"]-d["returned_kg"]-d["outgoing_kg"]-d["spill_kg"]
    proxy_value = d["delivered_paise"]+d["incoming_paise"]-d["returned_paise"]-d["outgoing_paise"]-d["spill_paise"]
    if d["used_kg"] is not None:
        basis = "dispensed" if d["dispensed_kg"] is not None else "equipment_balance"
        qty,cost = d["used_kg"],d["used_paise"]
    elif d["loaded_kg"] is not None:
        basis = "logged_load" if logged else "count_load"
        qty,cost = d["loaded_kg"],d["loaded_paise"]
        if lost:
            basis = "unknown_lot"
    elif proxy_kg>0 and proxy_value>=0:
        basis,qty,cost = "delivery_proxy",proxy_kg,proxy_value
    else:
        basis,qty,cost = "missing",None,None
    if logged and inferred and not pending:
        problems.append("load variance")
        if basis=="logged_load":
            qty,cost = logged,totals["logged_paise"]
    if d["equipment_variance_kg"]:
        problems.append("equipment variance")
    if pending and (confirmed or logged or lost or d["returned_kg"] or d["outgoing_kg"] or d["spill_kg"]):
        # Never leave an earlier transfer proxy alongside a later issue of the same stock.
        for prior in pending:
            if prior["basis"] in ("delivery_proxy","unknown_lot"):
                prior.update(basis="withdrawn_proxy",cost_kg=None,cost_paise=None,incomplete=True,
                             problem="superseded by interval evidence")
        if (confirmed or lost) and (inferred or lost):
            earlier = sum((p["logged_kg"] or 0) for p in pending)
            prior_value = sum(p["logged_paise"] for p in pending)
            d.update(interval_start=pending[0]["day"],interval_kg=earlier+d["count_loaded_kg"],
                     interval_paise=None if d["loaded_paise"] is None else prior_value+d["loaded_paise"],
                     loaded_kg=logged or None,loaded_paise=d["logged_paise"] if logged else None,
                     count_loaded_kg=None,load_variance_kg=None)
            for row in rows:
                row["interval_inferred_kg"] = row.pop("inferred_kg")
                row["interval_inferred_paise"] = row.pop("inferred_paise")
            d["inferred_kg"] = d["inferred_paise"] = None
            problems.append("multi-day count needs allocation")
            if d["used_kg"] is None:
                basis,qty,cost = "interval_only",None,None
    if any(s.startswith("exception:") for s in problems):
        basis,qty,cost = "exception",None,None
    d.update(basis=basis,cost_kg=qty,cost_paise=cost,incomplete=cost is None,
             provisional=basis not in ("dispensed","equipment_balance") or bool(problems) or cost is None,
             problem=", ".join(problems) or None,confirmed=confirmed)
    return d,rows


def read_days(book, events, through):
    """Recompute observations in effective order, independent of phone arrival order."""
    ledger = book.ledger
    placements = list(ledger.db.execute("""
        select day,step,shed,flock,live_birds from ops.bird_position
        where org_id=%s and farm_id=%s and day is not null order by day,step
    """,ledger.scope))
    sheds = {r["shed"] for r in ledger.db.execute(
        "select shed from ops.shed where org_id=%s and farm_id=%s",ledger.scope)}
    if book.wh in sheds:
        raise ValueError("Warehouse and shed locations must be distinct")
    timeline = {k:list(g) for k,g in groupby(events,key=lambda r:r["day"])}
    active, pending, equipment, results = set(), defaultdict(list), {}, []
    day = date.fromisoformat(min(timeline))
    stop = date.fromisoformat(max(max(timeline),through or ""))
    cursor = 0
    while day<=stop:
        today = day.isoformat()
        previous = book.fl.copy()
        while cursor<len(placements) and placements[cursor]["day"]<=day:
            r = placements[cursor]
            if r["live_birds"]:
                book.fl[r["shed"]] = r["flock"]
            else:
                book.fl.pop(r["shed"],None)
            cursor += 1
        openings = {s:book.inventory(s) for s in sheds}
        book.observations = defaultdict(dict)
        checks, readings, problems, disputed = {}, {}, defaultdict(list), {}
        for e in timeline.get(today,[]):
            book.start(e)
            kind = e["kind"]
            src, dst = e.get("origin"),e.get("destination")
            for loc in (src,dst):
                if loc is None or loc==book.wh:
                    continue
                if loc not in sheds or loc in readings or loc in checks and kind!="equipment":
                    raise ValueError("Invalid location or movement after daily close")
                active.add(loc)
                if loc in previous and previous[loc]!=book.fl.get(loc) and kind in ("load","close","equipment"):
                    raise ValueError("Resolve placement on a changeover day before charging a flock")
            if kind in ("mill","receive"):
                if kind=="receive" and dst is None:
                    raise ValueError("Receipt needs a location")
                book.incoming(e)
            elif kind in ("transfer","load","spill"):
                if kind=="load" and src not in book.fl:
                    raise ValueError("Cannot feed an unoccupied shed")
                if kind=="transfer" and (src is None or dst is None):
                    raise ValueError("Missing transfer location")
                book.physical(e)
            elif kind=="exception":
                if src not in sheds or not e["reason"].strip():
                    raise ValueError("Exceptions need a shed and reason")
                problems[src].append("exception: "+e["reason"])
            else:
                if src not in book.fl:
                    raise ValueError("Close or reading requires an occupied shed")
                if kind=="close":
                    checks[src] = e
                    if "unidentified_kg" not in e:
                        disputed[src] = book.close(e)
                elif kind=="equipment":
                    readings[src] = e
                else:
                    raise ValueError("Unknown observation")
        for shed in sorted(active & book.fl.keys()):
            reading = readings.get(shed,{})
            if reading:
                book.start(reading)
            opening = equipment.get(shed,(None,None))
            if "opening_kg" in reading:
                observed = quantity(reading["opening_kg"],allow_zero=True)
                if opening[0] is None and (observed or shed in equipment):
                    raise ValueError("Opening equipment stock needs verified carrying value")
                if opening[0] is not None and observed!=opening[0]:
                    raise ValueError("Opening equipment differs from preceding close")
                opening = (observed,opening[1] or 0)
            observed_load = any(v["logged_kg"] for v in book.observations[shed].values())
            counted = shed in checks and "unidentified_kg" not in checks[shed] and not disputed.get(shed)
            interval_load = pending[shed] and any(v["inferred_kg"] for v in book.observations[shed].values())
            known = opening[0] is not None and (observed_load or counted) and not interval_load
            used = book.equipment(shed,reading,known)
            equipment[shed] = (book.values["@equipment:"+shed,"equipment-mix","@average"]
                               if known and used["used_kg"] is not None and not used["equipment_variance_kg"]
                               else (None,None))
            d,lines = summarize(book,shed,openings[shed],checks.get(shed),used,
                                pending[shed],problems[shed],opening,disputed.get(shed))
            d.update(day=today,shed=shed,flock=book.fl[shed])
            results.append((d,lines))
            if d["confirmed"]:
                pending[shed].clear()
            else:
                pending[shed].append(d)
        day += timedelta(days=1)
    return results


def submit(ledger, events, *, reviewer, reason, through=None, warehouse="WH"):
    """Supervisor posting transaction. Input is a list of immutable physical submissions."""
    with ledger.batch():
        for e in events:
            header = dict(event_id=e["id"],day=e["day"],event_at=stamp(e["day"],e["time"]),
                          kind=e["kind"],responsible=e["by"],origin=e.get("origin"),
                          destination=e.get("destination"),payload=Jsonb(plain(e)))
            ledger.post("feed_event",["event_id"],**header)
        history = [r["payload"] for r in ledger.db.execute("""
            select payload from ops.feed_event where org_id=%s and farm_id=%s
            order by event_at,event_id collate "C"
        """,ledger.scope)]
        if not history:
            return []
        existing = {(str(r["day"]),r["shed"],r["flock"]):r for r in ledger.db.execute("""
            select distinct on(day,shed,flock) * from ops.feed_revision where org_id=%s and farm_id=%s
            order by day,shed,flock,revision desc
        """,ledger.scope)}
        occupied = {(str(r["day"]),r["shed"]) for r in ledger.db.execute("""
            select day,shed from ops.feed_move where org_id=%s and farm_id=%s and kind='issue'
        """,ledger.scope)}
        book = Book(ledger,warehouse)
        results = read_days(book,history,max([through or "",*(k[0] for k in existing)]))
        if any((r["source_id"],r["item"]) not in book.seen for r in ledger.db.execute("""
            select source_id,item from ops.feed_move where org_id=%s and farm_id=%s and event_id is not null
        """,ledger.scope)):
            raise ValueError("Late observation would orphan a posted leg. Review the interval")
        for d,lines in results:
            key = d["day"],d["shed"],d["flock"]
            if key[:2] in occupied:
                raise ValueError("Direct and bag evidence overlap")
            prior = existing.get(key)
            facts,lots = plain(d),plain(lines)
            if prior and (prior["facts"],prior["lots"])==(facts,lots):
                continue
            ledger.post("feed_revision",["day","shed","flock","revision"],
                        day=key[0],shed=key[1],flock=key[2],revision=prior["revision"]+1 if prior else 1,
                        reviewer=reviewer,reason=reason,facts=Jsonb(facts),lots=Jsonb(lots))
        return [d for d,_ in results]
