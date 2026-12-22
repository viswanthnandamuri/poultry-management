"""Bounded, append-only Case B adapter. All monetary postings are integer paise."""
import json
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from psycopg import sql

from .local import DATABASES, ROOT

CASE = "case_b_production_sales_settlement"
DATA = ROOT / "Layer_Farm_Test_Cases.json"
ZONE = ZoneInfo("Asia/Kolkata")
SLOTS = {"11:00", "17:00"}


def fixture_inputs():
    fixture = json.loads(DATA.read_text(), parse_float=Decimal)
    if fixture["synthetic_only"] is not True or fixture["version"] != 1:
        raise ValueError("Only synthetic fixture v1 supported")
    if (fixture["timezone"], fixture["currency"]) != ("Asia/Kolkata", "INR"):
        raise ValueError("Unexpected business timezone or currency")
    return fixture["organization"], fixture["farm"], fixture[CASE]["inputs"]


def inputs():
    costs = json.loads((ROOT / "fixtures/interim_costs.json").read_text(), parse_float=Decimal)
    return fixture_inputs()[2], costs


def whole(value, minimum=1):
    if type(value) is not int or value < minimum:
        raise ValueError(f"Expected a whole number of at least {minimum}")
    return value


def paise(rupees):
    value = Decimal(str(rupees)) * 100
    if not value.is_finite() or value != int(value):
        raise ValueError("Posted amount must be exact to the paise")
    return int(value)


def stamp(day, clock):
    return datetime.fromisoformat(day + "T" + clock).replace(tzinfo=ZONE)


class Ledger:
    def __init__(self, connection, org, farm):
        self.db = connection
        self.scope = (org, farm)

    def post(self, table, keys, **fields):
        """An identical retry is harmless. A changed record requires an explicit correction."""
        row = dict(org_id=self.scope[0], farm_id=self.scope[1], **fields)
        names = sql.SQL(", ").join(map(sql.Identifier, row))
        key = sql.SQL(", ").join(map(sql.Identifier, ["org_id", "farm_id", *keys]))
        relation = sql.Identifier("ops", table)
        params = list(row.values())
        values = sql.SQL(", ").join(sql.Placeholder() for _ in params)
        inserted = self.db.execute(sql.SQL(
            "insert into {} ({}) values ({}) on conflict ({}) do nothing"
        ).format(relation, names, values, key), params).rowcount
        if inserted:
            return True
        same = self.db.execute(sql.SQL(
            "select 1 from {} where row({}) is not distinct from row({})"
        ).format(relation, names, values), params).fetchone()
        if not same:
            raise ValueError(f"Conflicting replay of {table} {[fields[k] for k in keys]}")
        return False

    def quote(self, p, day, rate, revision=1):
        if p["quote_basis_eggs"] != 100:
            raise ValueError("Input rates expressed per 100 eggs")
        source = f"{p['quote_source']}:{p['market']}:{day}:100:{revision}"
        self.post("quote", ["source_id"], source_id=source, day=day, provider=p["quote_source"],
                  market=p["market"], rate_inr=rate, basis_eggs=p["quote_basis_eggs"], revision=revision)

    def sale(self, p, sale):
        day, buyer, grade = sale["pickup_day"], sale["customer"], sale["grade"]
        invoice = sale["invoice_id"]
        if p["grade_treatment"][grade] != "commercial":
            raise ValueError("Sale of ineligible grade")
        if ("eggs" in sale) == ("trays" in sale):
            raise ValueError("Specify exactly one dispatch unit")
        unit = "trays" if "trays" in sale else "eggs"
        quantity = whole(sale[unit])
        factor = whole(p["tray_size_eggs"]) if unit == "trays" else 1
        if buyer == "walk_in":
            if sale.get("agreement_id") or sale["discount_paise_per_egg"] != 0:
                raise ValueError("Case B walk-ins pay the full paper rate")
            discount, days = 0, 0
        else:
            terms = self.db.execute("""
                select discount_paise, credit_days from ops.agreement
                where org_id=%s and farm_id=%s and source_id=%s and buyer=%s and grade=%s
                and effective_from <= %s and (effective_until is null or effective_until > %s)
            """, (*self.scope, sale["agreement_id"], buyer, grade, day, day)).fetchone()
            if not terms:
                raise ValueError(f"No applicable agreement for {invoice}")
            discount, days = terms["discount_paise"], terms["credit_days"]
        new = self.post("dispatch", ["source_id"], source_id=invoice, day=day, buyer=buyer,
                        grade=grade, pickup_at=stamp(day, sale["pickup_time"]) if sale.get("pickup_time") else None,
                        quantity=quantity, unit=unit, unit_eggs=factor, agreement_id=sale.get("agreement_id"))
        if not new:
            return  # already posted together, never reprice on replay
        quote = self.db.execute("""
            select source_id, per_egg_paise from ops.quote
            where org_id=%s and farm_id=%s and day=%s and market=%s and provider=%s and basis_eggs=%s
            order by revision desc limit 1
        """, (*self.scope, day, p["market"], p["quote_source"], p["quote_basis_eggs"])).fetchone()
        if not quote:
            raise ValueError(f"Missing pickup quote for {invoice} on {day}")
        price = int((quote["per_egg_paise"] - discount).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        self.post("invoice", ["invoice_id"], invoice_id=invoice, quote_id=quote["source_id"],
                  price_paise=price, discount_paise=discount, total_paise=price * quantity * factor,
                  due_day=date.fromisoformat(day) + timedelta(days=days))

    def validate(self):
        short = self.db.execute("""
            select * from ops.stock_run where org_id=%s and farm_id=%s and on_hand < 0 limit 1
        """, self.scope).fetchone()
        if short:
            raise ValueError(f"Oversell or excess disposition at {short['source_id']} ({short['grade']})")
        if self.db.execute("""
            select 1 from ops.movement join ops.grade using (org_id, farm_id, grade)
            where org_id=%s and farm_id=%s and not commercial
            group by day, grade having sum(delta) <> 0
        """, self.scope).fetchone():
            raise ValueError("Unresolved noncommercial stock at fixture close")
        if self.db.execute("""
            select 1 from ops.invoice i left join ops.allocation using (org_id, farm_id, invoice_id)
            where i.org_id=%s and i.farm_id=%s
            group by i.org_id, i.farm_id, i.invoice_id having sum(applied_paise) > i.total_paise
        """, self.scope).fetchone():
            raise ValueError("Invoice overpaid")
        if self.db.execute("""
            select 1 from ops.receipt r left join ops.allocation a using (org_id, farm_id, source_id)
            left join ops.dispatch d on (a.org_id,a.farm_id,a.invoice_id)=(d.org_id,d.farm_id,d.source_id)
            where r.org_id=%s and r.farm_id=%s
            group by r.org_id,r.farm_id,r.source_id
            having coalesce(sum(applied_paise),0) <> r.amount_paise or count(distinct d.buyer) <> 1
                or max(d.day) > r.value_day
        """, self.scope).fetchone():
            raise ValueError("Unbalanced, mixed buyer or premature allocation")

    def load(self, case, costs):
        if self.db.info.dbname not in DATABASES.values():
            raise ValueError("Synthetic data restricted to local DEV/QA")
        opening, p = case["opening"], case["parameters"]
        if opening["eggs"] or opening["buyer_receivable_inr"]:
            raise ValueError("This example requires empty egg and receivable openings")
        days = costs["production_cost_inr"].keys()
        if not days or any(s["pickup_day"] not in days for s in case["sales"]):
            raise ValueError("Case B requires a production cost for each pickup day")
        with self.db.transaction():
            self.db.execute("select pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", self.scope)
            self.post("farm", [], store_id="POOLED", timezone=ZONE.key, currency="INR")
            for grade, treatment in p["grade_treatment"].items():
                self.post("grade", ["grade"], grade=grade, commercial=treatment == "commercial",
                          treatment=treatment)
            a = p["agreement"]
            self.post("agreement", ["source_id"], source_id=a["id"], buyer=a["buyer"], grade="regular",
                      effective_from=a["effective_from"], effective_until=a.get("effective_until"),
                      discount_paise=whole(a["discount_paise_per_egg"], 0),
                      credit_days=whole(a["credit_calendar_days"], 0))
            for day, rate in case["reference_rates_inr_per_100"].items():
                self.quote(p, day, rate)
            required = {(day, shed, slot) for day in days
                        for shed in opening["birds_by_shed"] for slot in SLOTS}
            seen = set()
            for c in case["egg_collections"]:
                slot = c.get("slot", c["time"])
                key = c["day"], c["shed"], slot
                if key in seen:
                    raise ValueError(f"Duplicate collection {key}")
                seen.add(key)
                if c["flock"] != opening["flock"] or c["counts"].keys() != p["grade_treatment"].keys():
                    raise ValueError("Invalid flock or missing grade (record explicit zeros)")
                self.post("collection", ["source_id"], source_id=c["id"], day=c["day"],
                          shed=c["shed"], flock=c["flock"], slot=slot, collected_at=stamp(c["day"], c["time"]))
                for grade, eggs in c["counts"].items():
                    if eggs and p["grade_treatment"][grade] == "none in this example":
                        raise ValueError("No disposition defined for this grade")
                    self.post("collection_line", ["source_id", "grade"], source_id=c["id"],
                              grade=grade, eggs=whole(eggs, 0))
            if required != seen:
                raise ValueError("Missing or unexpected collection session")
            for day, amount in costs["production_cost_inr"].items():
                self.post("cost_pool", ["day"], day=day, source_id=costs["source"], cost_paise=paise(amount))
            for out in case["stock_dispositions"]:
                treatment = "reject immediately" if out["reason"] == "reject" else "giveaway only"
                if out["day"] not in days or p["grade_treatment"][out["grade"]] != treatment:
                    raise ValueError("Disposition inconsistent with fixture day or grade policy")
                self.post("disposition", ["source_id"], source_id=out["id"], day=out["day"],
                          grade=out["grade"], reason=out["reason"], eggs=whole(out["eggs"]))
            for sale in case["sales"]:
                self.sale(p, sale)
            for r in case["receipts"]:
                self.post("receipt", ["source_id"], source_id=r["id"], value_day=r["day"],
                          method=r["method"], amount_paise=paise(r["amount_inr"]))
                for invoice, applied in r["allocations_inr"].items():
                    self.post("allocation", ["source_id", "invoice_id"], source_id=r["id"],
                              invoice_id=invoice, applied_paise=paise(applied))
            self.validate()


def demo(db):
    org, farm, _ = fixture_inputs()
    return Ledger(db, org, farm)
