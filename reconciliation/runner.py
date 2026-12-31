"""Separate, reproducible artifacts. Never write the Phase 3 export or post a correction."""
import csv
import json

from farm.local import ROOT,TENANT
from .checks import Audit, RULES, fixed
from .close import reconcile
from .snapshot import FARMS, snapshot

OUTPUT=ROOT/"output"/"reconciliation"


def write_json(path,obj):
    path.write_text(json.dumps(obj,sort_keys=True,indent=2,default=fixed)+"\n")


def table(path,rows):
    with path.open("w",newline="") as f:
        if rows:
            columns=list(dict.fromkeys(key for row in rows for key in row))
            writer=csv.DictWriter(f,fieldnames=columns,lineterminator="\n")
            writer.writeheader()
            writer.writerows({k:fixed(v) for k,v in r.items()} for r in rows)


def publish(a,path):
    path.mkdir(exist_ok=True,parents=True)
    issues=sorted(a.issues,key=lambda r:tuple(fixed(v) for v in r.values()))
    coverage=[dict(rule=rule,checks=a.attempts[rule],errors=a.errors[rule],reviews=a.reviews[rule],
                   passed=a.attempts[rule]-a.errors[rule]-a.reviews[rule]) for rule in sorted(RULES)]
    write_json(path/"issues.json",issues)
    table(path/"rules.csv",coverage)
    table(path/"daily.csv",a.daily)
    table(path/"invoices.csv",sorted(a.sales,key=lambda r:(r["day"],r["invoice_id"])))
    result=dict(org_id=a.org,farm_id=a.farm,checks=sum(a.attempts.values()),errors=sum(a.errors.values()),
                reviews=sum(a.reviews.values()),rules_checked=sum(r["checks"]>0 for r in coverage),
                zero_failure_rules=sum(r["checks"]>0 and not r["errors"] for r in coverage),totals=a.totals)
    write_json(path/"summary.json",result)
    print(f"{a.farm}  {result['checks']} checks, {result['errors']} errors, {result['reviews']} reviews")
    return result["errors"]


def run(db,name):
    from .analysis import explain
    directory=OUTPUT/name
    histories=snapshot(db,TENANT)
    failures=0
    for farm in FARMS:
        a=Audit(TENANT,farm,histories[farm])
        analysis={}
        try:
            reconcile(a)
            if farm==FARMS[0] and not a.errors:
                analysis=explain(a)
        except (KeyError,ValueError,TypeError,IndexError,ArithmeticError) as exc:
            a.eq("RUN","complete inputs",f"{type(exc).__name__} {exc}",{},"required evidence",farm)
            a.finish()
        failures+=publish(a,directory/farm)
        if farm==FARMS[0]:
            write_json(directory/farm/"comparison.json",analysis)
    print("Output",directory.relative_to(ROOT))
    return int(bool(failures))


def saved():
    import psycopg
    from farm.devdb import connection,READER
    with psycopg.connect(**connection(READER)) as db:
        if db.execute("show transaction_read_only").fetchone()["transaction_read_only"]!="on":
            raise RuntimeError("Expected a read-only saved reader")
        return run(db,"saved")
