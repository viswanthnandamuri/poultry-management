"""Reconciliation primitives. All keyed maps belong to exactly one organization and farm."""
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP

D = Decimal
RULES = {
    "RUN": "Check required datasets, calendar and rule coverage.",
    "GRAIN": "Inspect duplicate or unexpected business keys before any joins.",
    "BIRD": "Inspect the signed event and its shed lines.",
    "TRANSFER": "Check both sides of the internal transfer and placement cost.",
    "PLACEMENT": "Check dated placement, final rearing transfer and release.",
    "STOCK": "Trace the item, location, valuation group and effective order.",
    "PURCHASE": "Compare receipt weight, original unit and landed price.",
    "MILL": "Recount actual draws and check loss and conversion once.",
    "FEED": "Check occupancy, issue tags and approved charge for this shed.",
    "COVERAGE": "Compare expected shed-days with observations and matched rate inputs.",
    "EXPENSE": "Check service period, adjustment link and expense allocations.",
    "RELEASE": "Compare accumulated rearing cost with cumulative releases.",
    "COLLECT": "Check both shed collections and all physical grades.",
    "AVAILABLE": "Check time of collection, pickup and removal.",
    "FIFO": "Trace the oldest available grade and its cost at production.",
    "EGG": "Check grade inventory, valued loss and unassigned production.",
    "COST": "Trace feed, operating expense, adjustments and rearing share.",
    "PRICE": "Check the linked quote revision, unit, agreement and due date.",
    "PAYMENT": "Inspect invoice allocations and the receipt value date.",
    "CASH": "Check cash and bank inflows against the day's receipts.",
    "BALANCE": "Follow the buyer through final settlement.",
    "PROFIT": "Separate egg margin, losses and spent hens.",
    "PERIOD": "Compare summed flows and last balances over the same dates.",
    "FARM_PERIOD": "Inspect the source daily close, income, outflows and cutoff for this farm.",
    "SHED_PERIOD": "Inspect the bird positions, charge basis, releases and collections in this interval.",
    "BUYER_DAY": "Check invoice due dates and only allocations through the selected value date.",
    "CALENDAR": "Compare each local business date against the operating and payment window.",
    "BAG_PAIR": "Inspect the two legs of this transfer or load.",
    "LOT": "Trace receipt, run and possible origins without dividing mixed stock.",
    "EVIDENCE": "Compare the raw observation and movement against the approved revision.",
    "REVISION": "Inspect the first and latest approved calculation and revision reason.",
    "DELIVERY_ONLY": "Obtain a closing count or load. Use remains unknown.",
    "LOAD_ONLY": "Check the equipment opening and close before estimating disappearance.",
    "EQUIPMENT": "Inspect the equipment account. Its book kg have no verified closing measurement.",
    "RESIDUAL": "Review the last order and physical condition before deciding on this balance.",
    "SHORTAGE": "Review the recorded count and the linked adjustment separately from use.",
    "COUNT_CONFLICT": "Check every count ID for this store and item before accepting a physical quantity.",
    "MISSING": "Resolve missing or unpriced evidence before relying on the period."
}
OPTIONAL = {"DELIVERY_ONLY","LOAD_ONLY","EQUIPMENT","RESIDUAL","SHORTAGE","MISSING","COUNT_CONFLICT"}
BAG = {"BAG_PAIR","LOT","EVIDENCE","REVISION"}


def money(paise):
    return D(paise)/100 if paise is not None else None


def post(value):
    return int(D(value).quantize(D(1),rounding=ROUND_HALF_UP))


def fixed(value):
    if isinstance(value,D):
        return format(value.normalize(),"f")
    if isinstance(value,set):
        return str(sorted(value,key=str))
    return "" if value is None else str(value)


def unit(field):
    if "paise" in field:
        return "paise"
    if "inr" in field:
        return "INR"
    if "kg" in field:
        return "kg"
    if "eggs" in field:
        return "eggs"
    if field in ("birds","live_birds","opening_birds","closing_birds","transfers","arrivals","deaths","sold_hens","corrections"):
        return "birds"
    return "value"


class Audit:
    def __init__(self,org,farm,data):
        self.org,self.farm,self.data = org,farm,data
        self.attempts,self.errors,self.reviews = Counter(),Counter(),Counter()
        self.issues, self.daily, self.sales = [],[],[]
        self.totals = {}
        self.unresolved_kg,self.unresolved_stores=Counter(),Counter()
        self.feed_days={}
        self.cache = {}

    def eq(self,rule,expected,actual,where,field,source,units=None,severity="ERROR"):
        self.attempts[rule]+=1
        if expected==actual:
            return
        (self.errors if severity=="ERROR" else self.reviews)[rule]+=1
        numeric = all(isinstance(n,(D,int)) and not isinstance(n,bool) for n in (actual,expected))
        context = {k:where.get(k) for k in ("day","interval","shed","flock","store_id","item","lot_code","invoice_id","buyer","grade")}
        self.issues.append(dict(rule=rule,severity=severity,org_id=self.org,farm_id=self.farm,
            **context,field=field,expected="NULL" if expected is None else fixed(expected),
            actual="NULL" if actual is None else fixed(actual),difference=fixed(actual-expected) if numeric else "",
            unit=units or unit(field),source=source,check=RULES[rule]))

    def review(self,rule,row,field,actual,source,units=None):
        self.eq(rule,"review",actual,row,field,source,units,"REVIEW")

    def index(self,name,keys):
        if (name,keys) in self.cache:
            return self.cache[name,keys]
        result={}
        for row in self.data[name]:
            key=tuple(row[k] for k in keys.split())
            if len(key)==1:
                key=key[0]
            self.eq("GRAIN",False,key in result,row,"duplicate",f"{name} {key}")
            result[key]=row
        self.cache[name,keys]=result
        return result

    def match(self,rule,row,expected,where,source):
        if row is None:
            self.eq(rule,"present",None,where,"record",source)
            return
        for field,value in expected.items():
            self.eq(rule,value,row.get(field),where,field,source)

    def keys(self,name,keys,expected):
        actual=self.index(name,keys)
        for k in actual.keys()-set(expected):
            self.eq("GRAIN","absent","unexpected",actual[k],"key",f"{name} {k}")
        for k in set(expected)-actual.keys():
            parts=k if isinstance(k,tuple) else (k,)
            self.eq("GRAIN","present","missing",dict(zip(keys.split(),parts)),"key",f"{name} {k}")

    def finish(self):
        required=set(RULES)-OPTIONAL
        if not self.farm.startswith("NTR-BAGS-") and not self.data["feed_event"]:
            required-=BAG
        for rule in sorted(required-{"RUN"}):
            self.eq("RUN",True,self.attempts[rule]>0,{},"rule coverage",rule)
        self.eq("RUN",True,bool(self.daily),{},"cycle days","ops.cycle_day")
        return self
