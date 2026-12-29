"""Read-only independent checks of the saved DBeaver exercise and history isolation."""
from decimal import Decimal as D

import psycopg

from farm.devdb import READER,connection
from farm.local import ROOT,TENANT


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def verify():
    worksheet = (ROOT / "sql/03_bagged_feed.sql").read_text()
    with psycopg.connect(**connection(READER)) as db:
        first,second = [db.execute(q).fetchall() for q in worksheet.split(";") if q.strip()]
        check(len(first)==4 and len(second)==1,"Unexpected worksheet grain")
        for r in first:
            check(r["bag_difference"]==0,"Bag movements do not balance")
            if r["day"].day==29:
                check(r["overnight_difference"]==0,"Opening bags do not match the previous close")
            if r["farm_id"].endswith("HIDDEN"):
                check(r["used_kg"] is None and r["hopper_difference"] is None,"Hidden reading leaked")
            else:
                check(r["hopper_difference"]==0,"Hopper balance")
            print(r["farm_id"],r["day"],"load",r["loaded_kg"],"use",r["used_kg"],
                  "INR",r["egg_feed_inr"],"two-day INR",r["two_day_feed_inr"])
        check(len({r["two_day_feed_inr"] for r in first})==1,"Feed carryover charged more than once")
        trace = second[0]
        expected_run = 3000*23 + 1500*26 + 1000*35 + 7700
        check(len(trace["receipt_draws"])==3 and trace["batch_inr"]==expected_run and
              trace["shed_difference_paise"]==trace["mill_difference_paise"]==trace["mill_difference_kg"]==0,
              "Run, receipts or posted cost mismatch")
        print(trace)
        totals = list(db.execute("""
            select farm_id,count(*) as dates,sum(all_eggs) as eggs,sum(production_cost_inr) as cost,
                   sum(sales_inr) as sales,sum(bank_inr+cash_inr) as received,
                   sum(release_inr) as released
            from report.mart_cycle_daily where org_id=%s and
                 farm_id in ('NTR-CYCLE','NTR-BAGS-HIDDEN','NTR-BAGS-VISIBLE')
            group by farm_id order by farm_id
        """,(TENANT,)))
        check(len(totals)==3,"Missing scenario")
        for t in totals:
            print(t)
            check((t["dates"],t["eggs"],t["sales"],t["received"],t["released"])==
                  (500,5644088,D("33277192.97"),D("33277192.97"),D("6238413.17")),"Baseline drift")
        check(totals[0]["cost"]==totals[1]["cost"] and totals[2]["cost"]==D("31708989.01"),
              "Production cost comparison")
        check(not db.execute("""
            select 1 from ops.feed_event where org_id=%s and farm_id='NTR-BAGS-HIDDEN'
              and (kind='equipment' or payload ? 'closing_kg')""",(TENANT,)).fetchone(),"Hidden evidence exists")
        print("Both statements and the three full histories reconcile.")


if __name__=="__main__":
    verify()
