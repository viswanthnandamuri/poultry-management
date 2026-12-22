"""Run with ./run test. Only this module inspects the acceptance oracle."""
import json
import unittest
from contextlib import ExitStack
from copy import deepcopy
from decimal import Decimal
from unittest.mock import patch

import psycopg
from psycopg import sql

from farm.load import CASE, DATA, Ledger, demo, inputs, paise
from farm.local import TENANT, create_login


class Acceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not hasattr(cls, "db"):
            raise RuntimeError("Use ./run test to start the isolated PostgreSQL cluster")

    def setUp(self):
        contexts = ExitStack()
        self.addCleanup(contexts.close)
        contexts.enter_context(self.db.transaction(force_rollback=True))
        self.case, self.costs = inputs()
        self.ledger = demo(self.db)
        # Extra scenarios share a login but never the farm's source keys.
        self.fresh = Ledger(self.db, TENANT, self._testMethodName)

    def rows(self, relation, ledger=None):
        query = sql.SQL("select * from {} where org_id=%s and farm_id=%s").format(
            sql.Identifier(*relation.split(".")))
        return self.db.execute(query, (ledger or self.ledger).scope).fetchall()

    def snapshot(self):
        relations = self.db.execute("""
            select table_schema, table_name from information_schema.tables
            where table_schema in ('ops','report') order by 1,2
        """)
        return {name: sorted(map(str, self.rows(name)))
                for r in relations for name in [r['table_schema'] + "." + r['table_name']]}

    def check_fields(self, row, expected):
        for key, value in expected.items():
            with self.subTest(field=key):
                if key == "due_day":
                    self.assertEqual(row[key].isoformat(), value)
                else:
                    self.assertEqual(row[key], Decimal(str(value)))

    def test_acceptance(self):
        expected = json.loads(DATA.read_text(), parse_float=Decimal)[CASE]["expected"]
        daily = {str(r["day"]): r for r in self.rows("report.mart_daily")}
        self.assertEqual(daily.keys(), expected["production_by_day"].keys())
        for day, fields in expected["production_by_day"].items():
            self.check_fields(daily[day], fields)
        invoices = {r["invoice_id"]: r for r in self.rows("report.fct_invoice") if r["buyer"] == "W1"}
        self.assertEqual(invoices.keys(), expected["wholesale_invoices"].keys())
        for invoice, fields in expected["wholesale_invoices"].items():
            self.check_fields(invoices[invoice], fields)
        outstanding = {str(r["day"]): r["outstanding_inr"]
                       for r in self.rows("report.fct_buyer_close") if r["buyer"] == "W1"}
        self.assertEqual(outstanding, expected["buyer_outstanding_at_close_inr"])
        period, = self.rows("report.mart_period")
        fields = dict(expected["period"])
        del fields["flock_pool_remaining_inr"]  # milestone 2, along with feed
        self.check_fields(period, fields)
        self.assertEqual(period["cost_of_eggs_sold_inr"], 163760)

    def test_worked_example(self):
        invoices = {r["invoice_id"]: r for r in self.rows("report.fct_invoice")}
        self.assertEqual(set(invoices), {"C1", "C2", "W1-1", "W1-2"})
        for invoice, price in [("C1", 720), ("C2", 744)]:
            self.assertEqual(invoices[invoice]["invoice_inr"], price)
            self.assertEqual(invoices[invoice]["eggs"], 120)
        self.assertEqual([r["eggs"] for r in sorted(invoices.values(), key=lambda r:r["invoice_id"])
                          if r["buyer"] == "W1"], [12000, 19000])
        self.assertEqual(len(self.rows("ops.collection")), 8)
        self.assertEqual(len(self.rows("ops.collection_line")), 40)
        self.assertEqual(len(self.rows("ops.allocation")), 5)
        self.assertEqual(sum(r["eggs"] for r in self.rows("ops.disposition") if r["reason"] == "reject"), 40)
        self.assertEqual(sum(r["eggs"] for r in self.rows("ops.disposition") if r["grade"] == "small"), 120)
        self.assertTrue(all(r["closing_eggs"] == 0 for r in self.rows("report.fct_stock")
                            if r["grade"] != "regular"))

    def test_expected_fields_not_required(self):
        doc = json.loads(DATA.read_text())
        del doc[CASE]["expected"]
        del doc["case_a_transfer"]
        with patch("farm.load.DATA") as fake:
            fake.read_text.return_value = json.dumps(doc)
            self.assertEqual(inputs(), (self.case, self.costs))
            demo(self.db).load(*inputs())

    def test_exact_replay_all_tables_and_views(self):
        before = self.snapshot()
        self.ledger.load(self.case, self.costs)
        self.assertEqual(self.snapshot(), before)

    def test_later_quote_cannot_reprice_invoice(self):
        before = self.rows("report.fct_invoice")
        self.ledger.quote(self.case["parameters"], "2027-07-02", 880, revision=2)
        self.ledger.load(self.case, self.costs)
        self.assertEqual(len(self.rows("ops.quote")), 5)
        self.assertCountEqual(before, self.rows("report.fct_invoice"))
        with self.assertRaises(psycopg.errors.InsufficientPrivilege), self.db.transaction():
            self.db.execute("update ops.invoice set price_paise = 1")

    def test_partial_bank_payment(self):
        self.case["receipts"].pop()
        self.fresh.load(self.case, self.costs)
        paid = {}
        for row in self.rows("ops.allocation", self.fresh):
            key = row["invoice_id"]
            paid[key] = paid.get(key, 0) + row["applied_paise"]
        self.assertEqual((paid["W1-1"], paid["W1-2"]), (7080000, 2920000))
        period, = self.rows("report.mart_period", self.fresh)
        self.assertEqual(period["sales_inr"] - period["cash_sales_collected_inr"]
                         - period["bank_collections_inr"], 86700)
        self.assertEqual(period["gross_profit_inr"], 24404)

    def rejected(self, pattern):
        with self.assertRaisesRegex(ValueError, pattern):
            self.fresh.load(self.case, self.costs)
        self.assertEqual(self.rows("ops.farm", self.fresh), [])  # atomic rollback

    def test_missing_quote_no_carry_forward(self):
        del self.case["reference_rates_inr_per_100"]["2027-07-02"]
        self.rejected("Missing pickup quote")

    def test_inactive_terms(self):
        self.case["parameters"]["agreement"]["effective_until"] = "2027-07-02"
        self.rejected("No applicable agreement")

    def test_duplicate_collection_different_source(self):
        c = deepcopy(self.case["egg_collections"][0])
        c["id"] = "different-source"
        self.case["egg_collections"].append(c)
        self.rejected("Duplicate collection")

    def test_conflicting_replay_preserves_history(self):
        self.case["egg_collections"][0]["counts"]["regular"] += 1
        with self.assertRaisesRegex(ValueError, "Conflicting replay"):
            self.ledger.load(self.case, self.costs)
        self.assertEqual(self.rows("report.mart_period")[0]["all_eggs"], 31400)

    def test_missing_session(self):
        self.case["egg_collections"].pop()
        self.rejected("Missing or unexpected")

    def test_missing_is_not_zero(self):
        del self.case["egg_collections"][0]["counts"]["double_yolk"]
        self.rejected("missing grade")

    def test_undefined_double_yolk_treatment(self):
        self.case["egg_collections"][0]["counts"]["double_yolk"] = 1
        self.rejected("No disposition defined")

    def test_missing_rejection(self):
        self.case["stock_dispositions"].pop()
        self.rejected("Unresolved noncommercial")

    def test_fractional_tray(self):
        self.case["sales"][0]["trays"] = Decimal("3.99")
        self.rejected("whole number")

    def test_oversell_one_egg(self):
        self.case["sales"][-1]["eggs"] += 1
        self.rejected("Oversell")

    def test_cannot_borrow_evening_stock(self):
        self.case["sales"][1]["pickup_time"] = "14:00"
        self.rejected("Oversell")

    def test_intraday_pickup_exactly_available(self):
        self.case["sales"][1].update(pickup_time="14:00", eggs=9100)
        self.case["receipts"] = []
        self.fresh.load(self.case, self.costs)
        day1, day2 = sorted(self.rows("report.mart_daily", self.fresh), key=lambda r: r["day"])
        self.assertEqual(day1["ending_regular_eggs"], 6900)
        self.assertEqual(day1["ending_egg_value_inr"], 34500)
        self.assertEqual(day2["ending_regular_eggs"], 2900)
        self.assertEqual(day2["ending_egg_value_inr"], 15950)

    def test_unbalanced_receipt(self):
        self.case["receipts"][-1]["amount_inr"] += 1
        self.rejected("Unbalanced")

    def test_overpayment(self):
        r = self.case["receipts"][-1]
        r["amount_inr"] += 1
        r["allocations_inr"]["W1-2"] += 1
        self.rejected("overpaid")

    def test_paise_rounding_conserves_value(self):
        self.costs["production_cost_inr"]["2027-07-01"] += Decimal("0.01")
        self.fresh.load(self.case, self.costs)
        period, = self.rows("report.mart_period", self.fresh)
        self.assertEqual(period["cost_of_eggs_sold_inr"], Decimal("163760.01"))
        with self.assertRaises(ValueError):
            paise("1.001")

    def test_tenant_isolation(self):
        other = "ORG-ISOLATION"
        other_dsn = dict(self.dsn, user=other, password=create_login(self.admin, other))
        with psycopg.connect(**other_dsn) as db:
            self.assertEqual(db.execute("select * from ops.invoice").fetchall(), [])
            self.assertEqual(db.execute("select * from report.mart_period").fetchall(), [])
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                demo(db).load(self.case, self.costs)
            self.case["receipts"].pop()
            Ledger(db, other, self.ledger.scope[1]).load(self.case, self.costs)
            self.assertEqual(db.execute("select org_id, bank_collections_inr from report.mart_period").fetchall(),
                             [{"org_id": other, "bank_collections_inr": 100000}])
            self.assertEqual(self.db.execute("select org_id, bank_collections_inr from report.mart_period").fetchall(),
                             [{"org_id": TENANT, "bank_collections_inr": 186700}])
            self.assertEqual(self.db.execute("select count(*) as n from ops.invoice").fetchone()["n"], 4)
            self.assertEqual(self.admin.execute("select count(*) as n from ops.invoice").fetchone()["n"], 8)
