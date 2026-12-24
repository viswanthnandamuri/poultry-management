"""Independent check on portable outputs. Run after DEV and QA cycle exports."""
import csv
import json
import sys
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal as D
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def check(actual, expected, label):
    if actual != expected:
        raise ValueError(f"{label} — {actual!r} differs from {expected!r}")


def verify(archive):
    def table(name):
        with archive.open(name + ".csv") as stream:
            yield from csv.DictReader(TextIOWrapper(stream, encoding="utf-8"))

    p = json.loads(archive.read("scenario.json"))
    days = list(table("daily"))
    events = [json.loads(line) for line in archive.read("events.jsonl").splitlines()]
    check(len(events),len(days),"event history")
    check(sum(d["phase"]=="lay" for d in days),p["lay_days"],"production days")
    check(sum(d["phase"]=="rearing" for d in days),p["rearing_days"],"rearing days")
    quantities, collected, sold, stock = Counter(), Counter(), Counter(), Counter()
    for c in table("collections"):
        quantities[c["day"],c["grade"]] += int(c["eggs"])
    for e in table("eggs"):
        day, grade = e["day"],e["grade"]
        check(int(e["collected"]),quantities[day,grade],(day,grade,"collection"))
        collected[day] += int(e["collected"])
        sold[day,grade] += int(e["sold"])
        stock[grade] += int(e["collected"]) - sum(int(e[k]) for k in ("sold","rejected","gifts","stock_loss"))
        check(stock[grade],int(e["closing_eggs"]),(day,grade,"stock"))
    check(sum(stock.values()),0,"closing egg quantity")
    invoices, paid, sales, bank, cash = [Counter() for _ in range(5)]
    for i in table("invoices"):
        day = i["day"]
        sold[day,i["grade"]] -= int(i["eggs"])
        amount = D(i["invoice_inr"])
        check(amount*100,int(i["eggs"])*int(i["price_paise_per_egg"]),i["invoice_id"])
        invoices[i["invoice_id"]] += amount
        sales[day] += amount
    check(sum(abs(n) for n in sold.values()),0,"dispatch linkage")
    for r in table("payments"):
        applied = D(r["applied_paise"])/100
        paid[r["invoice_id"]] += applied
        ledger = cash if r["method"]=="cash" else bank
        ledger[r["value_day"]] += applied
    check(invoices,paid,"invoice settlement")
    feed_qty, feed_value = Counter(),Counter()
    for f in table("feed"):
        feed_qty[f["day"]] += D(f["kg"])
        feed_value[f["day"]] += D(f["value_paise"])/100
    birds = kg = value = pool = ar = egg_value = 0
    for n,(d,r) in enumerate(zip(days,events)):
        day = d["day"]
        check(day,(date.fromisoformat(p["start"])+timedelta(days=n)).isoformat(),"calendar")
        check(day,r["day"],"source date")
        birds += sum(r.get("arrival",{}).values())-sum(r["deaths"].values())-sum(r.get("sold_hens",{}).values())
        kg += feed_qty[day]
        value += feed_value[day]
        pool += D(d["rearing_inr"])-D(d["release_inr"])
        egg_value += D(d["production_cost_inr"])-D(d["unassigned_cost_inr"])-D(d["cost_of_eggs_sold_inr"])-D(d["stock_loss_inr"])
        ar += sales[day]-bank[day]-cash[day]
        for key,amount in dict(closing_birds=birds,closing_feed_kg=kg,closing_feed_inr=value,
                               remaining_pool_inr=pool,ending_egg_value_inr=egg_value,all_eggs=collected[day],
                               sales_inr=sales[day],cash_inr=cash[day],bank_inr=bank[day],receivable_inr=ar).items():
            check(D(d[key]),amount,(day,key))
    check((birds,pool,ar,egg_value),(0,0,0,0),"cycle exit")
    print(f"Verified {len(days)} daily closes, {len(invoices)} invoices and {len(stock)} grades.")


if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv)>1 else json.loads((ROOT/"fixtures/cycle.json").read_text())["seed"]
    dev = ROOT / "output" / f"cycle-{seed}.zip"
    qa = ROOT / "output" / f"cycle-{seed}-qa.zip"
    check(dev.read_bytes()==qa.read_bytes(),True,"DEV and QA archives match")
    with ZipFile(dev) as bundle:
        verify(bundle)
    print("DEV and QA archives are byte-identical.")
