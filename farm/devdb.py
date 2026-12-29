"""Persistent, synthetic, loopback-only PostgreSQL DEV workspace for DBeaver."""
import argparse
import hashlib
import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from .cycle import generate, scenario
from .cycle_load import load_cycle
from .load import Ledger
from .local import DATABASES, POSTGRES_BIN_PATH, ROOT, TENANT, build

HOME = ROOT / ".local" / "postgres-dev"
DATA = HOME / "data"
SOCKET = HOME / "socket"
HOST, PORT = "127.0.0.1", 55432
DB = DATABASES["dev"]
READER = "farm_reader"
CONTROL = [POSTGRES_BIN_PATH / "pg_ctl", "-D", DATA, "-s"]


def private_file(path, contents):
    with path.open("x") as f:
        f.write(contents)


def password(user):
    return (HOME / f"{user}.pw").read_text().strip()


def connection(user, database=DB):
    return dict(host=HOST if user == READER else str(SOCKET), port=PORT,
                user=user, dbname=database, password=password(user),
                autocommit=True, row_factory=dict_row, connect_timeout=5)


def initialize():
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    if (DATA / "PG_VERSION").exists():
        if not (HOME / "initialized").is_file():
            raise SystemExit("Unrecognized or unfinished cluster. Inspect .local/postgres-dev first.")
        return
    if DATA.exists():
        raise SystemExit("Existing data directory detected. No changes made.")
    SOCKET.mkdir(mode=0o700, exist_ok=True)
    for user in ("postgres", TENANT, READER):
        path = HOME / f"{user}.pw"
        if not path.exists():
            private_file(path, secrets.token_hex(24) + "\n")
    subprocess.run([POSTGRES_BIN_PATH / "initdb", "-D", DATA, "--no-locale", "-E", "UTF8",
                    "-U", "postgres", "-A", "scram-sha-256", "--pwfile", HOME / "postgres.pw"],
                   stdout=subprocess.DEVNULL, check=True)
    # Only the reader can use TCP. Migrations and the loader use a private socket.
    (DATA / "pg_hba.conf").write_text(
        f"local all postgres scram-sha-256\nlocal {DB} {TENANT} scram-sha-256\n"
        f"host {DB} {READER} {HOST}/32 scram-sha-256\n")
    with (DATA / "postgresql.conf").open("a") as config:
        socket_path = str(SOCKET).replace("'", "''")
        config.write(f"""
listen_addresses = '{HOST}'
port = {PORT}
unix_socket_directories = '{socket_path}'
unix_socket_permissions = 0700
timezone = 'Asia/Kolkata'
log_statement = 'none'
log_min_error_statement = 'panic'
""")
    private_file(HOME / "initialized", "Local synthetic development cluster\n")


def running():
    if not (HOME / "initialized").is_file():
        return False
    result = subprocess.run([*CONTROL, "status"], capture_output=True)
    if result.returncode not in (0, 3):
        raise SystemExit("Could not determine DEV cluster status.")
    return result.returncode == 0


def start():
    if not (HOME / "initialized").is_file():
        raise SystemExit("Run ./run db setup first.")
    if not running():
        subprocess.run([*CONTROL, "-w", "-l", HOME / "postgres.log", "start"],
                       stdin=subprocess.DEVNULL, check=True)
    with psycopg.connect(**connection("postgres", "postgres")) as admin:
        row = admin.execute("select current_setting('data_directory') as path, "
                            "current_setting('listen_addresses') as address").fetchone()
        if Path(row["path"]).resolve() != DATA.resolve() or row["address"] != HOST:
            raise SystemExit("Unexpected server. Refusing to proceed.")


def provision():
    with psycopg.connect(**connection("postgres", "postgres")) as admin:
        if not admin.execute("select 1 from pg_database where datname=%s", (DB,)).fetchone():
            admin.execute(sql.SQL("create database {}").format(sql.Identifier(DB)))
        with admin.transaction():
            if not admin.execute("select 1 from pg_roles where rolname='farm_writer'").fetchone():
                admin.execute("create role farm_writer nologin")
            for user in (TENANT, READER):
                if not admin.execute("select 1 from pg_roles where rolname=%s", (user,)).fetchone():
                    admin.execute(sql.SQL("create role {} login password {}").format(
                        sql.Identifier(user), sql.Literal(password(user))))
            admin.execute(sql.SQL("grant farm_writer to {}").format(sql.Identifier(TENANT)))
            admin.execute(sql.SQL("revoke all on database {} from public").format(sql.Identifier(DB)))
            admin.execute(sql.SQL("grant connect on database {} to {}, {}").format(
                sql.Identifier(DB), sql.Identifier(TENANT), sql.Identifier(READER)))
            admin.execute("alter role farm_reader set default_transaction_read_only = on")
            admin.execute("alter role farm_reader set search_path = pg_catalog, report, ops")
            admin.execute("alter role farm_reader set statement_timeout = '90s'")


def migrate(admin):
    admin.execute("create schema if not exists dev_admin")
    admin.execute("""create table if not exists dev_admin.migration (
        name text primary key, digest text not null, applied_at timestamptz default now()
    )""")
    admin.execute("""create table if not exists dev_admin.dataset (
        farm_id text primary key, parameters jsonb not null, loaded_at timestamptz default now()
    )""")
    applied = {r["name"]:r["digest"] for r in admin.execute("select * from dev_admin.migration")}
    files = sorted((ROOT / "migrations").glob("*.sql"))
    if sorted(applied) != [p.name for p in files[:len(applied)]]:
        raise SystemExit("Migration history differs from this checkout. Inspect before continuing.")
    for path in files:
        body = path.read_bytes()
        digest = hashlib.sha256(body).hexdigest()
        if path.name in applied:
            if digest != applied[path.name]:
                raise SystemExit(f"Already applied {path.name} changed. Add a new migration instead.")
            continue
        with admin.transaction():
            admin.execute(body.decode())
            admin.execute("insert into dev_admin.migration(name,digest) values (%s,%s)", (path.name,digest))
        print(f"Applied {path.name}", flush=True)
    admin.execute(sql.SQL("grant create on schema report to {}").format(sql.Identifier(TENANT)))
    with admin.transaction():
        admin.execute("grant usage on schema ops, report to farm_reader")
        admin.execute("grant select on all tables in schema ops, report to farm_reader")
        admin.execute(sql.SQL("alter default privileges for role {} in schema report "
                              "grant select on tables to farm_reader").format(sql.Identifier(TENANT)))
        # Existing policies match current_user to org_id. A separate SELECT policy
        # lets the reader see the demo tenant without inheriting any writer access.
        for table in admin.execute("""
            select relname from pg_class where relnamespace='ops'::regnamespace
              and relkind in ('r','p') and relrowsecurity
        """).fetchall():
            name = sql.Identifier("ops",table["relname"])
            admin.execute(sql.SQL("drop policy if exists inspect_demo on {}").format(name))
            admin.execute(sql.SQL("create policy inspect_demo on {} for select to farm_reader "
                                  "using (org_id={})").format(name,sql.Literal(TENANT)))


def backup_before_bags(admin):
    """Capture the old DEV database before its first upgrade. Keep the dump local."""
    if not admin.execute("select to_regclass('dev_admin.migration') as t").fetchone()["t"]:
        return
    if admin.execute("select 1 from dev_admin.migration where name='004_bagged_feed.sql'").fetchone():
        return
    dest = HOME / "before-bags.dump"
    if dest.exists():
        raise SystemExit("Preserve or move the existing before-bags.dump before retrying migration.")
    with tempfile.TemporaryDirectory(dir=HOME) as work:
        path = Path(work) / dest.name
        subprocess.run([POSTGRES_BIN_PATH/"pg_dump","-h",SOCKET,"-p",str(PORT),"-U","postgres",
                        "-Fc","-f",path,DB],check=True,env=dict(os.environ,PGPASSWORD=password("postgres")))
        subprocess.run([POSTGRES_BIN_PATH/"pg_restore","--list",path],check=True,stdout=subprocess.DEVNULL)
        path.rename(dest)
    print("Saved the pre-upgrade DEV snapshot privately in the project.")


def mark_simulated_direct(db,p):
    # Never infer the meaning of an arbitrary historical 'issue' from its name.
    expected = {(r["day"],shed,item):kg for r in generate(p)
                for shed,items in r["issues"].items() for item,kg in items.items()}
    if db.execute("""select 1 from ops.feed_move m left join ops.issue_evidence i
                      using(org_id,farm_id,source_id,item)
                      where org_id=%s and farm_id='NTR-CYCLE' and m.kind='issue'
                        and i.basis is null limit 1""",(TENANT,)).fetchone() is None:
        return
    ledger = Ledger(db,TENANT,"NTR-CYCLE")
    with ledger.batch():
        for r in db.execute("""select * from ops.feed_move where org_id=%s and farm_id=%s
                               and kind='issue'""",ledger.scope):
            day,shed,item = str(r["day"]),r["shed"],r["item"]
            if (r["source_id"]==f"issue:{day}:{shed}" and r["flock"]==p["flock"]
                    and expected.get((day,shed,item))==-r["kg"]):
                ledger.post("issue_evidence",["source_id","item"],source_id=r["source_id"],
                            item=item,basis="simulated_direct")


def setup(seed, bags=False):
    if seed:
        initialize()
    start()
    if seed:
        provision()
    with psycopg.connect(**connection("postgres")) as admin:
        admin.execute("select pg_advisory_lock(hashtext('farm_dev_setup'))")
        backup_before_bags(admin)
        migrate(admin)
        dsn = connection(TENANT)
        record = admin.execute("select parameters from dev_admin.dataset where farm_id='NTR-CYCLE'").fetchone()
        if seed:
            p = scenario()
            if record and record["parameters"] != p:
                raise SystemExit("Existing DEV cycle has different parameters. Preserving it. Use ./run cycle for a separate simulation.")
            if not record:
                print(f"Loading the synthetic cycle with seed {p['seed']} …", flush=True)
                with psycopg.connect(**dsn) as db:
                    load_cycle(Ledger(db, TENANT, "NTR-CYCLE"), p, list(generate(p)))
                admin.execute("insert into dev_admin.dataset(farm_id,parameters) values ('NTR-CYCLE',%s::jsonb)",
                              (json.dumps(p),))
            else:
                print("Keeping the existing DEV cycle.", flush=True)
        if record and record["parameters"]==scenario():
            with psycopg.connect(**dsn) as db:
                mark_simulated_direct(db,record["parameters"])
        if bags:
            from .bag_cycle import paired
            if not record or record["parameters"]!=scenario():
                raise SystemExit("Run db setup for the default DEV cycle before adding the comparison.")
            with psycopg.connect(**dsn) as db, db.transaction():
                present = db.execute("""select farm_id from ops.farm where org_id=%s and
                    farm_id in ('NTR-BAGS-HIDDEN','NTR-BAGS-VISIBLE')""",(TENANT,)).fetchall()
                if not present:
                    paired(db)
                elif len(present)!=2:
                    raise SystemExit("Partial bagged history found. Preserving existing records for review.")
                else:
                    # Register the unused fourth layer location on earlier comparison loads too.
                    for r in present:
                        ledger = Ledger(db,TENANT,r["farm_id"])
                        with ledger.batch():
                            ledger.post("shed",["shed"],shed="S5")
        admin.execute("analyze")
        with tempfile.TemporaryDirectory(prefix="farm-dbt-") as work:
            build("dev", dsn, work=work)
    check()
    if bags:
        from .bag_cycle import compare
        with psycopg.connect(**connection(READER)) as db:
            compare(db)


def check():
    with psycopg.connect(**connection(READER)) as reader:
        role = reader.execute("""
            select current_user as login, current_database() as db,
                current_setting('transaction_read_only') as readonly,
                exists(select from pg_class where relnamespace in ('ops'::regnamespace,'report'::regnamespace)
                    and relkind in ('v','r','p') and has_table_privilege(oid,'INSERT,UPDATE,DELETE,TRUNCATE'))
                    as writable
        """).fetchone()
        if role["writable"] or role["readonly"] != "on" or role["login"] != READER or role["db"] != DB:
            raise SystemExit("Reader privilege check failed.")
        facts = reader.execute("""
            select count(*) as dates, min(day) as first_day, max(day) as last_day,
                   sum(all_eggs) as eggs, sum(sales_inr) as sales,
                   sum(sales_inr - cash_inr - bank_inr) as unpaid
            from report.mart_cycle_daily where farm_id='NTR-CYCLE'
        """).fetchone()
        if not facts["dates"]:
            raise SystemExit("Missing cycle data.")
        print(f"{DB} on {HOST}:{PORT} · {READER} · read-only")
        print(f"{facts['dates']} days ({facts['first_day']} to {facts['last_day']}) · "
              f"{facts['eggs']:,} eggs · INR {facts['sales']:,.2f} sales · INR {facts['unpaid']:,.2f} unpaid")


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["setup","start","status","build","bags","check","stop","copy-password"])
    command = parser.parse_args().command
    if command in ("setup", "build", "bags"):
        setup(command == "setup", bags=command=="bags")
    elif command == "start":
        start()
        print(f"DEV is running on {HOST}:{PORT}.")
    elif command == "stop":
        if running():
            subprocess.run([*CONTROL, "-w", "stop", "-m", "fast"], check=True)
        print("DEV is stopped. Data retained.")
    elif command == "status":
        print(f"DEV is running on {HOST}:{PORT}." if running() else "DEV is stopped or uninitialized.")
    elif command == "check":
        check()
    elif command == "copy-password":
        subprocess.run(["/usr/bin/pbcopy"], input=password(READER), text=True, check=True)
        print("Reader password copied. Paste it in DBeaver, then clear your clipboard.")


if __name__ == "__main__":
    main()
