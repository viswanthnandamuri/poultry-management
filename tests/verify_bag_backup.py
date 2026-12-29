"""Restore the local pre-upgrade snapshot into a separate disposable database."""
import os
import subprocess

import psycopg

from farm.devdb import HOME
from farm.local import POSTGRES_BIN_PATH, sandbox


def verify():
    snapshot = HOME / "before-bags.dump"
    if not snapshot.is_file():
        raise SystemExit("No pre-upgrade dump. A fresh installation has no earlier DEV state.")
    with sandbox("qa") as (_,admin,dsn):
        admin.execute("create role farm_reader nologin")
        admin.execute("create database before_bags")
        subprocess.run([POSTGRES_BIN_PATH/"pg_restore","--single-transaction","--exit-on-error",
                        "-h",dsn["host"],"-p",str(dsn["port"]),"-U","postgres",
                        "-d","before_bags",snapshot],check=True,
                       env=dict(os.environ,PGPASSWORD=admin.info.password))
        with psycopg.connect(**dict(dsn,dbname="before_bags",user="postgres",password=admin.info.password)) as db:
            db.execute("analyze")
            db.execute("set role farm_reader")
            result = db.execute("""
                select count(*) as days,sum(all_eggs) as eggs,sum(sales_inr)*100 as sales_paise
                from report.mart_cycle_daily where org_id='ORG-DEMO' and farm_id='NTR-CYCLE'
            """).fetchone()
            if result != dict(days=500, eggs=5644088, sales_paise=3327719297):
                raise ValueError("Unexpected restored cycle")
            print("Verified pre-upgrade snapshot in disposable QA",result)


if __name__=="__main__":
    verify()
