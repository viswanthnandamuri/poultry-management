"""Original-seed worksheet oracle. No acceptance amounts are used in the reporting models."""
import argparse
import json
from collections import defaultdict
from decimal import Decimal as D

import psycopg

from farm.devdb import READER, connection
from farm.local import ROOT, TENANT
from reconciliation.runner import OUTPUT, run
from reconciliation.snapshot import FARMS
from tests.verify_bags import check
from tests.verify_phase4 import acceptance


def worksheet(db):
    statements = (ROOT/"sql/05_analytics.sql").read_text().split(";")
    with db.transaction():
        db.execute("set transaction isolation level repeatable read, read only")
        db.execute("set local jit=off")
        db.execute("set local enable_nestloop=off")
        results = [db.execute(q).fetchall() for q in statements if q.strip()]
        trend, bridge, sheds, unpaid, pickup, payments, bags, proxy, tail, exceptions = results
        june, july = trend
        check((june["cost_per_commercial_egg_inr"], july["cost_per_commercial_egg_inr"]) ==
              (D("6.323803"), D("5.119279")), "June/July weighted cost")
        check((july["sales_inr"]-june["sales_inr"], june["gross_profit_inr"], july["gross_profit_inr"]) ==
              (D("688047.65"), D("-115695.19"), D("479111.22")), "Sales and FIFO margin")
        check(july["stock_loss_inr"] == D("66.32") and july["receivable_inr"] == D("866204.99"), "July close")
        b, = bridge
        check((b["opening_ar_inr"], b["closing_ar_inr"], b["sales_inr"], b["receipts_inr"]) ==
              (D("727522.79"), D("866204.99"), D("3246429.62"), D("3107747.42")), "July payment timing")
        check(b["difference_inr"] == b["profit_difference_inr"] == 0 and
              b["sales_less_receipts_inr"] == b["ar_change_inr"] == D("138682.20"), "July movement")
        check(len(sheds)==2 and sum(r["production_cost_inr"] for r in sheds)==july["production_cost_inr"]
              and all(r["weighted_farm_rate"] == july["cost_per_commercial_egg_inr"] for r in sheds), "Shed costs")
        check(len(unpaid)==len({r["invoice_id"] for r in unpaid})>0 and
              sum(r["outstanding_inr"] for r in unpaid)==b["closing_ar_inr"], "July 31 balances")
        aging = db.execute("""select current_inr,overdue_inr from report.mart_buyer_daily
            where org_id=%s and farm_id=%s and buyer='W1' and day=date '2027-07-31'""",(TENANT,FARMS[0])).fetchone()
        check(aging["overdue_inr"]==sum(r["outstanding_inr"] for r in unpaid if r["days_overdue"]>0)
              and sum(aging.values())==b["closing_ar_inr"], "Aging")
        sale, = pickup
        check((sale["eggs"],sale["price_paise_per_egg"],sale["invoice_inr"],sale["egg_margin_inr"]) ==
              (7707,573,D("44161.11"),D("4460.46")), "July 5 terms and cost")
        applied = defaultdict(int)
        for r in payments:
            applied[r["receipt_id"]] += r["applied_inr"]
        check(sum(r["applied_inr"] for r in payments if r["invoice_id"]==sale["invoice_id"])==sale["invoice_inr"]
              and all(applied[r["receipt_id"]]==r["receipt_inr"] and r["unapplied_inr"]==0 for r in payments),
              "Receipt grain")
        for farm in FARMS[1:]:
            rows = [r for r in bags if r["farm_id"]==farm]
            check(len(rows)==3 and sum(r["selected_inr"] for r in rows[:2])==D("61738.78"),farm+" S2")
            check(rows[2]["used_kg"] is None and rows[2]["basis"]=="delivery_proxy",farm+" proxy")
            if farm==FARMS[2]:
                check(rows[0]["equipment_close_kg"]==rows[1]["equipment_open_kg"]==43,"Overnight equipment")
            else:
                check(all(r["used_kg"] is None for r in rows),"Unsupported use")
        p, = proxy
        check(p["unknown_use_shed_days"]==p["provisional_shed_days"]==2 and
              p["affected_days"]==p["provisional_days"]==1 and not p["is_complete"] and
              p["delivery_proxy_inr"]==p["selected_feed_inr"]==D("58714.29") and
              p["supported_kg"] is None and p["supported_g_per_bird"] is None,"Proxy grain")
        check(len(tail)==14 and tail[0]["closing_ar_inr"]==D("632555.64") and
              tail[-1]["closing_ar_inr"]==0 and (tail[-1]["day"]-tail[0]["day"]).days==13, "Settlement")
        check(not exceptions,"Unexpected agreements or unapplied receipts")
        full = db.execute("""select count(*) as dates,sum(all_eggs) as collected,sum(commercial_eggs) as commercial,
            sum(production_cost_inr) as cost,sum(sales_inr) as sales,sum(gross_profit_inr) as profit,
            sum(stock_loss_inr) as loss from report.mart_farm_period
            where org_id=%s and farm_id=%s and period_type='day'""",(TENANT,FARMS[0])).fetchone()
        check(tuple(full.values())==(500,5644088,5511559,D("31708989.01"),D("33277192.97"),
              D("1568270.28"),D("66.32")),"Full history")
        print("Verified Phase 5 statement rows", [len(rows) for rows in results], "aging", aging)
        return results


def isolated(target):
    from farm.cycle import generate,scenario
    from farm.cycle_load import load_cycle
    from farm.load import Ledger
    from farm.bag_cycle import paired
    from farm.local import build,sandbox
    p = scenario()
    name = f"{target}-{p['seed']}"
    with sandbox(target) as (db,admin,dsn):
        load_cycle(Ledger(db,TENANT,FARMS[0]),p,list(generate(p)))
        paired(db,p["seed"])
        admin.execute("analyze")
        for attempt in range(2):
            build(target,dsn)
            check(run(db,name)==0,"Source reconciliation failed")
            acceptance(name)
            results = worksheet(db)
            artifacts = {f:f.read_bytes() for f in (OUTPUT/name).glob("*/*") if f.is_file()}
            if attempt:
                check(results==original and artifacts==prior,"Identical build changed results")
            else:
                original, prior = results, artifacts
    print("Verified repeat build",target)


def second_seed():
    for farm in FARMS:
        result = json.loads((OUTPUT/"qa-42"/farm/"summary.json").read_text())
        t = result["totals"]
        check((result["errors"],t["dates"],t["all_eggs"],t["closing_ar_inr"])==(0,494,5649755,"0"),
              "QA 42 "+farm)
        check(t["last_day"]==t["last_payment"],"Final payment cutoff")
    print("Verified seed 42 across all histories")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--target",choices=("dev","qa"))
    flags.add_argument("--check-seed-42",action="store_true")
    args = parser.parse_args()
    if args.target:
        isolated(args.target)
    elif args.check_seed_42:
        second_seed()
    else:
        acceptance("saved")
        with psycopg.connect(**connection(READER)) as db:
            check(db.execute("select current_user as who").fetchone()["who"]==READER,"Reader required")
            worksheet(db)
