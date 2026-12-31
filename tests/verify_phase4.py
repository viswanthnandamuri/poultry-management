"""Default-seed acceptance only. Run after reconciliation. No expected inputs enter the audit."""
import argparse
import json
from decimal import Decimal as D

import psycopg

from farm.devdb import READER,connection
from farm.local import ROOT
from reconciliation.runner import OUTPUT
from reconciliation.snapshot import FARMS
from tests.verify_bags import check


def acceptance(name):
    for farm in FARMS:
        path=OUTPUT/name/farm
        result=json.loads((path/"summary.json").read_text())
        issues=json.loads((path/"issues.json").read_text())
        check(result["errors"]==0 and result["rules_checked"]==result["zero_failure_rules"]>0,farm)
        check(all(i["severity"]=="REVIEW" for i in issues),"Unexpected errors")
        t=result["totals"]
        check((t["dates"],t["all_eggs"],t["sales_inr"],t["unpaid_exit_inr"],t["settlement_days"],
               t["closing_ar_inr"],t["ready_kg"],t["ready_paise"])==
              (500,5644088,"33277192.97","632555.64",13,"0","197",669749),farm+" original history")
        if farm=="NTR-CYCLE":
            check((t["production_cost_inr"],t["gross_profit_inr"])==("31708989.01","1568270.28"),farm)
            what_if=json.loads((path/"comparison.json").read_text())["ready_what_if"]
            check((what_if["purchase_change_inr"],what_if["stock_change_inr"],what_if["issue_cost_change_inr"])==
                  ("-6698","-6697.49","-0.51"),"Isolated order scenario")
        else:
            check((t["production_cost_inr"],t["gross_profit_inr"])==("31712795.36","1564463.93"),farm)
            check(sum(i["rule"]=="DELIVERY_ONLY" for i in issues)==2,"Unflagged proxy")
            check(sum(i["rule"]=="EQUIPMENT" for i in issues)==(2 if farm.endswith("HIDDEN") else 0),"Equipment")
    print("Verified original seed acceptance",name)


def worksheet(db):
    sql=(ROOT/"sql/04_reconciliation.sql").read_text()
    queries=[q for q in sql.split(";") if q.strip()]
    with db.transaction():
        db.execute("set transaction isolation level repeatable read, read only")
        db.execute("set local enable_nestloop=off")
        db.execute("set local jit=off")
        check(not db.execute("""select 1 from pg_class where relnamespace='report'::regnamespace
              and relkind='v' and not coalesce('security_invoker=true'=any(reloptions),false)""").fetchone(),
              "A report view does not enforce reader privileges")
        data=[db.execute(q).fetchall() for q in queries]
        summary,s2,costs,trace,stock,exceptions,settlement,period=data
        for grain,n in (("day",1),("week",7),("month",30)):
            rows=db.execute(queries[0].replace("'month')",f"'{grain}')")).fetchall()
            check(len(rows)==3 and rows[0]["scope"]=="All laying sheds" and rows[0]["days"]==n,grain)
            check(rows[0]["covered_inr"]==sum(r["covered_inr"] for r in rows[1:]),"Shed duplicated")
            check(rows[0]["expected_shed_days"]==2*n and rows[0]["absent"]==0,grain+" coverage")
            check((rows[0]["complete_inr_per_kg"] is None)==(grain!="day"),"Unqualified rate")
        check(summary[0]["unknown_use"]==summary[0]["provisional_days"]==2,"Month evidence")
        check(summary[0]["provisional_inr"]==D("58714.29"),"April provisional amount")
        check(len(s2)==6 and all(r["two_day_inr"]==D("61738.78") for r in s2),"S2 two-day charge")
        for r in s2:
            if r["day"].day==30:
                check(r["used_kg"] is None and r["basis"]=="delivery_proxy" and
                      r["selected_inr"]==D("29357.14"),"April 30 proxy")
            elif r["farm_id"].endswith("HIDDEN"):
                check(r["used_kg"] is None and r["use_inr"] is None,"Hidden use leaked")
            elif r["day"].day==28:
                check(r["equipment_close_kg"]==43,"Visible carry")
            else:
                check((r["equipment_open_kg"],r["delivered_kg"],r["used_kg"],r["use_inr"])==
                      (43,0,1093,D("32254.42")),"Overnight use")
        check(len(costs)==6 and all(r["difference_inr"]==0 for r in costs),"Daily cost bridge")
        amounts={(r["farm_id"],r["day"].day):r["feed_cost_inr"] for r in costs}
        for day,delta in ((28,"-2547.30"),(29,"2547.30"),(30,"0")):
            check(amounts[FARMS[2],day]-amounts[FARMS[1],day]==D(delta),"Timing shift")
        check([(r["lot_code"],r["loaded_kg"]) for r in trace]==[("M-042",775),("P-108",275)],"Lot mix")
        run=trace[0]
        check((run["batch_id"],run["input_kg"],run["loss_kg"],run["output_kg"],run["conversion_inr"],
              run["mill_output_value_inr"])==("RUN-042",5500,110,5390,7700,150700),"Mill")
        check(len(run["receipt_draws"])==3 and sum(x["kg"] for x in run["receipt_draws"])==5500,"Receipts")
        check(trace[1]["purchase_id"] and trace[1]["batch_id"] is None,"Purchased lot")
        ready=[r for r in stock if r["item"]=="ready"]
        check(len(ready)==3 and all(r["closing_kg"]==197 and r["closing_inr"]==D("6697.49")
              and r["change_kg"]==0 for r in ready),"Idle stock")
        unresolved=[r for r in stock if r["unresolved_equipment"]]
        check(len(unresolved)==2 and all(r["farm_id"]==FARMS[1] and r["unresolved_book_kg"]==2100
              for r in unresolved),"Unresolved stock")
        check(len(exceptions)==8 and all(r["used_kg"] is None for r in exceptions),"Review list")
        check(len(settlement)==14 and settlement[0]["receivable_inr"]==D("632555.64")
              and settlement[-1]["receivable_inr"]==0,"Exit to settlement")
        check(len(period)==9 and all(r["expected_days"]==r["observed_days"] and
              (r["period_inr_per_kg"] is None)==bool(r["provisional_days"]) for r in period),"Period completeness")
        print("Verified worksheet, day/week/month and view security. Rows",[len(rows) for rows in data])


def isolated(target):
    from farm.bag_cycle import paired
    from farm.cycle import scenario,generate
    from farm.cycle_load import load_cycle
    from farm.load import Ledger
    from farm.local import TENANT,build,sandbox
    from reconciliation.runner import run
    p=scenario()
    with sandbox(target) as (db,admin,dsn):
        load_cycle(Ledger(db,TENANT,FARMS[0]),p,list(generate(p)))
        paired(db,p["seed"])
        admin.execute("analyze")
        build(target,dsn)
        name=f"{target}-{p['seed']}"
        check(run(db,name)==0,"Isolated audit")
        acceptance(name)
        worksheet(db)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--target",choices=("dev","qa"))
    args=parser.parse_args()
    if args.target:
        isolated(args.target)
    else:
        acceptance("saved")
        with psycopg.connect(**connection(READER)) as db:
            check(db.execute("select current_user as who").fetchone()["who"]==READER,"Reader required")
            worksheet(db)
