"""One private PostgreSQL cluster per invocation. No external DSN or PROD target."""
import os
import secrets
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import psycopg
from pgserver._commands import POSTGRES_BIN_PATH
from psycopg import sql
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[1]
TENANT = "ORG-DEMO"
DATABASES = {"dev": "layer_dev", "qa": "layer_qa"}


def create_login(admin, role):
    password = secrets.token_hex(24)
    admin.execute(sql.SQL("create role {} login password {} in role farm_writer").format(
        sql.Identifier(role), sql.Literal(password)
    ))
    return password


@contextmanager
def sandbox(target):
    database = DATABASES[target]
    with tempfile.TemporaryDirectory(prefix="layer-", dir="/tmp") as private:
        directory = Path(private)
        data = directory / "db"
        password = secrets.token_hex(24)
        pwfile = directory / "initpw"
        pwfile.write_text(password + "\n")
        subprocess.run([POSTGRES_BIN_PATH / "initdb", "-D", data, "--no-locale", "-E", "UTF8",
                        "-U", "postgres", "-A", "scram-sha-256", "--pwfile", pwfile],
                       check=True, stdout=subprocess.DEVNULL)
        pwfile.unlink()
        control = [POSTGRES_BIN_PATH / "pg_ctl", "-D", data, "-s", "-w"]
        options = f"-k {private} -c listen_addresses='' -c unix_socket_permissions=0700 -c timezone=Asia/Kolkata"
        logfile = directory / "pg.log"
        subprocess.run([*control, "-l", logfile, "-o", options, "start"], check=True)
        try:
            dsn = dict(host=private, port=5432, user="postgres", password=password,
                       autocommit=True, row_factory=dict_row)
            with psycopg.connect(dbname="postgres", **dsn) as admin:
                admin.execute(sql.SQL("create database {}").format(sql.Identifier(database)))
            dsn["dbname"] = database
            with psycopg.connect(**dsn) as admin:
                admin.execute("create role farm_writer nologin")
                tenant_password = create_login(admin, TENANT)
                for migration in sorted((ROOT / "migrations").glob("*.sql")):
                    with admin.transaction():
                        admin.execute(migration.read_text())
                admin.execute(sql.SQL("grant create on schema report to {}").format(
                    sql.Identifier(TENANT)))
                dsn.update(user=TENANT, password=tenant_password)
                with psycopg.connect(**dsn) as tenant:
                    yield tenant, admin, dsn
        finally:
            subprocess.run([*control, "stop", "-m", "fast"], check=True)


def build(target, dsn, work=None):
    work = work or dsn["host"]
    env = dict(os.environ, DBT_SEND_ANONYMOUS_USAGE_STATS="false",
               DBT_ENV_SECRET_FARM_PASSWORD=dsn["password"], FARM_SOCKET=dsn["host"],
               DBT_USE_COLORS="false", FARM_PG_PORT=str(dsn["port"]), DBT_TARGET_PATH=work + "/target",
               DBT_LOG_PATH=work + "/logs")
    subprocess.run([Path(sys.executable).with_name("dbt"), "build", "--profiles-dir", ".",
                    "--target", target, "--no-version-check"], env=env,
                   cwd=ROOT / "analytics", check=True)
