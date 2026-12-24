"""Read-only cross-check of the persistent DEV database and DBeaver worksheet."""
import csv
from decimal import Decimal

import psycopg

from farm.devdb import READER, connection
from farm.local import ROOT


def verify():
    sheet = ROOT / "sql" / "01_follow_an_egg_sale.sql"
    with psycopg.connect(**connection(READER)) as db:
        statements = [s.strip() for s in sheet.read_text().split(";") if s.strip()]
        results = [db.execute(statement).fetchall() for statement in statements]
        summary, collections, movement, invoice, costs, fifo, count, payments = results
        regular = sum(r["eggs"] for r in collections)
        sold = invoice[0]["eggs"]
        if regular + summary[0]["ending_regular_eggs"] - sold != summary[1]["ending_regular_eggs"]:
            raise ValueError("July 5 regular quantities do not balance")
        if movement[-1]["regular_eggs_left"] != count[0]["observed"]:
            raise ValueError("July 6 physical stock discrepancy")
        if sum(r["allocation_inr"] for r in payments) != payments[0]["whole_receipt_inr"]:
            raise ValueError("Bank amount differs from allocations")
        if sum(r["allocation_inr"] for r in payments if r["invoice_id"] == invoice[0]["invoice_id"]) != invoice[0]["invoice_inr"]:
            raise ValueError("Invoice settlement mismatch")
        print(f"Worksheet passed {len(results)} queries. Rows per query: {[len(r) for r in results]}")
        print(f"Regular eggs {regular}, sold {sold}, invoice INR {invoice[0]['invoice_inr']}, "
              f"full day cost INR {sum(r['full_cost_inr'] for r in costs)}, FIFO rows {len(fifo)}")
        archive = ROOT / "output" / "cycle-20271223" / "daily.csv"
        if not archive.exists():
            raise SystemExit("Run ./run cycle with the default seed to compare the DEV data with the CSV.")
        with archive.open() as file:
            expected = list(csv.DictReader(file))
        rows = db.execute("select * from report.mart_cycle_daily where farm_id='NTR-CYCLE' order by day").fetchall()
        if not expected or len(rows) != len(expected):
            raise ValueError("Calendar mismatch")
        for actual, reference in zip(rows, expected):
            for column, value in reference.items():
                cell = actual[column]
                if isinstance(cell, (int, Decimal)):
                    same = cell == Decimal(value)
                else:
                    same = (str(cell) if cell is not None else "") == value
                if not same:
                    raise ValueError(f"Mismatch on {actual['day']} in {column}")
        print(f"Matched {len(rows)} daily rows and {len(expected[0])} columns to {archive.name}.")


if __name__ == "__main__":
    verify()
