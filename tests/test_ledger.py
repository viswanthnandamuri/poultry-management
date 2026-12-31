"""Run with ./run test. Only this module inspects the acceptance oracle."""
import json
import unittest
from contextlib import ExitStack
from copy import deepcopy
from decimal import Decimal
from unittest.mock import patch

import psycopg
from psycopg import sql

from farm.load import CASE, DATA, TRANSFER, Ledger, demo, fixture_inputs, paise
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
        self.case = fixture_inputs()[2]
        self.rearing = fixture_inputs(TRANSFER)[2]
        self.a = demo(self.db, TRANSFER)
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

    def test_buyer_payment_carry(self):
        rows = {str(r["day"]): r for r in self.rows("report.mart_buyer_daily") if r["buyer"]=="W1"}
        for day,closing in ((2,186700),(3,186700),(4,86700),(7,86700),(8,0)):
            self.assertEqual(rows[f"2027-07-{day:02d}"]["closing_ar_inr"],closing)
        self.assertEqual(rows["2027-07-03"]["sales_inr"],0)
        self.assertEqual(rows["2027-07-04"]["bank_applied_inr"],100000)
        self.assertEqual(sum(r["sales_inr"] for r in rows.values()),186700)
        allocations=self.rows("report.fct_receipt_allocation")
        self.assertEqual(sum(r["applied_paise"] for r in allocations if r["receipt_id"]=="PAY-W1"),10000000)
        self.assertEqual(sum(r["invoice_id"]=="W1-2" for r in allocations),2)

    def test_recounts_do_not_multiply_stock(self):
        from farm.feed import Stock
        with self.fresh.batch():
            stock=Stock(self.fresh)
            stock.receive(dict(id="R",item="ready",quantity=100,unit="kg",landed_inr_per_kg=30,day="2027-07-01"))
            for number in (1,2,3):
                stock.count(dict(id=f"C{number}",item="ready",kg=100),
                            "2027-07-02" if number==3 else "2027-07-01")
        rows=self.rows("report.mart_feed_stock_daily",self.fresh)
        self.assertEqual(len(rows),2)
        self.assertEqual(sum(r["change_kg"] for r in rows),100)
        for r in rows:
            self.assertEqual((r["closing_kg"],r["closing_inr"],r["observed_today_kg"]),(100,3000,100))
        with self.fresh.batch():
            stock.count(dict(id="C4",item="ready",kg=99),"2027-07-02")
        rows=self.rows("report.mart_feed_stock_daily",self.fresh)
        last=max(rows,key=lambda r:r["day"])
        self.assertEqual(len(rows),2)
        self.assertEqual(last["closing_kg"],100)
        self.assertEqual(last["observation_kind"],"conflicting counts")
        self.assertIsNone(last["observed_today_kg"])
        self.assertTrue(last["observation_conflict"])
        self.assertEqual(last["count_ids"],["C3","C4"])
        self.assertEqual(min(rows,key=lambda r:r["day"])["count_ids"],["C1","C2"])

    def test_due_day_is_current_and_later_payment_does_not_leak(self):
        self.case["receipts"][-1]["day"]="2027-07-12"
        self.fresh.load(self.case)
        rows={r["day"].day:r for r in self.rows("report.mart_buyer_daily",self.fresh) if r["buyer"]=="W1"}
        self.assertEqual((rows[9]["current_inr"],rows[9]["overdue_inr"]),(86700,0))
        self.assertEqual((rows[10]["current_inr"],rows[10]["overdue_inr"]),(0,86700))
        self.assertEqual((rows[12]["opening_ar_inr"],rows[12]["closing_ar_inr"]),(86700,0))
        self.assertEqual(rows[2]["closing_ar_inr"],186700)
        self.assertEqual(len([r for r in self.rows("report.mart_buyer_daily") if r["buyer"]=="W1"]),8)
        dates={str(r["day"]):r for r in self.rows("report.dim_farm_date")}
        self.assertEqual(max(dates),self.case["production_expenses"]["monthly_service_period"][1])
        self.assertFalse(dates["2027-07-09"]["covered"])

    def test_immutable_agreement_boundary_and_overlap(self):
        self.case["parameters"]["agreement"]["effective_until"]="2027-07-02"
        sale=next(s for s in self.case["sales"] if s["invoice_id"]=="W1-2")
        self.case["sales"].remove(sale)
        self.case["receipts"]=[]
        self.fresh.load(self.case)
        with self.fresh.batch():
            self.fresh.post("agreement",["source_id"],source_id="later",buyer="W1",grade="regular",
                effective_from="2027-07-02",credit_days=2,discount_paise=20)
            with self.assertRaisesRegex(ValueError,"No applicable agreement"):
                self.fresh.sale(self.case["parameters"],sale)
            self.fresh.sale(self.case["parameters"],dict(sale,agreement_id="later"))
        def prices():
            return {r["invoice_id"]:r["price_paise"] for r in self.rows("ops.invoice",self.fresh)}
        self.assertEqual((prices()["W1-1"],prices()["W1-2"]),(590,600))
        self.assertFalse(any(t["has_overlap"] for t in self.rows("report.dim_buyer_terms",self.fresh)))
        before=prices()
        with self.fresh.batch():
            self.fresh.post("agreement",["source_id"],source_id="ambiguous",buyer="W1",grade="regular",
                effective_from="2027-07-02",credit_days=9,discount_paise=30)
            self.fresh.quote(self.case["parameters"],"2027-07-02",999,revision=2)
        self.assertEqual(before,prices())
        self.assertEqual({t["agreement_id"] for t in self.rows("report.dim_buyer_terms",self.fresh)
                          if t["has_overlap"]},{"later","ambiguous"})
        second=next(r for r in self.rows("ops.dispatch",self.fresh) if r["source_id"]=="W1-2")
        self.assertEqual(second["agreement_id"],"later")

    def test_unapplied_receipt_is_not_a_buyer_payment(self):
        with self.ledger.batch():
            self.ledger.post("receipt",["source_id"],source_id="unmatched",method="bank",
                             value_day="2027-07-03",amount_paise=500)
        unmatched=next(r for r in self.rows("report.fct_receipt_balance") if r["receipt_id"]=="unmatched")
        self.assertEqual((unmatched["allocations"],unmatched["unapplied_inr"]),(0,5))
        row=next(r for r in self.rows("report.mart_buyer_daily") if r["buyer"]=="W1" and r["day"].day==3)
        self.assertEqual(row["closing_ar_inr"],186700)

    def test_date_gaps_leap_day_iso_and_partial_month(self):
        with self.fresh.batch():
            for day in ("2027-01-01","2028-03-01"):
                self.fresh.quote(self.case["parameters"],day,640)
        dates={str(r["day"]):r for r in self.rows("report.dim_farm_date",self.fresh)}
        jan=dates["2027-01-01"]
        self.assertEqual((jan["iso_year"],jan["iso_week"],str(jan["week_start"])),(2026,53,"2026-12-28"))
        self.assertTrue(jan["partial_week"])
        self.assertTrue(jan["partial_month"])
        self.assertFalse(jan["covered"])
        self.assertEqual(str(dates["2028-02-29"]["month_end"]),"2028-02-29")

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
        self.check_fields(period, expected["period"])
        feed = expected["feed"]
        mill, = self.rows("report.fct_mill")
        self.check_fields(mill, {k: v for k,v in feed.items() if k.startswith("mill_")})
        stock = {r["item"]: r for r in self.rows("report.fct_feed_ledger") if r["is_last"]}
        self.assertEqual({k:r["closing_kg"] for k,r in stock.items()}, feed["ending_kg"])
        self.assertEqual(sum(r["closing_inr"] for r in stock.values()), feed["ending_value_inr"])
        self.assertEqual(stock["raw-A"]["average_inr_per_kg"], feed["raw_A_average_inr_per_kg"])
        self.assertEqual(period["feed_cost_inr"], feed["two_day_issue_cost_inr"])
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
            self.assertEqual(fixture_inputs()[2], self.case)
            demo(self.db).load(fixture_inputs()[2])

    def test_exact_replay_all_tables_and_views(self):
        before = self.snapshot()
        self.ledger.load(self.case)
        self.assertEqual(self.snapshot(), before)

    def test_later_quote_cannot_reprice_invoice(self):
        before = self.rows("report.fct_invoice")
        self.ledger.quote(self.case["parameters"], "2027-07-02", 880, revision=2)
        self.ledger.load(self.case)
        self.assertEqual(len(self.rows("ops.quote")), 5)
        self.assertCountEqual(before, self.rows("report.fct_invoice"))
        with self.assertRaises(psycopg.errors.InsufficientPrivilege), self.db.transaction():
            self.db.execute("update ops.invoice set price_paise = 1")

    def test_partial_bank_payment(self):
        self.case["receipts"].pop()
        self.fresh.load(self.case)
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
            self.fresh.load(self.case)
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
            self.ledger.load(self.case)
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
        self.fresh.load(self.case)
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
        self.case["production_expenses"]["direct_costs_by_day_inr"]["2027-07-01"]["supplies"] += Decimal("0.01")
        self.fresh.load(self.case)
        period, = self.rows("report.mart_period", self.fresh)
        self.assertEqual(period["cost_of_eggs_sold_inr"], Decimal("163760.01"))
        with self.assertRaises(ValueError):
            paise("1.001")

    def test_tenant_isolation(self):
        other = "ORG-ISOLATION"
        other_dsn = dict(self.dsn, user=other, password=create_login(self.admin, other))
        with psycopg.connect(**other_dsn) as db:
            for table in ("ops.invoice","ops.bird_event","ops.feed_move","ops.flock_release",
                          "ops.expense_split","report.fct_bird_close","report.fct_shed_cost",
                          "report.mart_feed_shed_daily","report.mart_feed_stock_daily","report.mart_feed_period",
                          "report.dim_farm_date","report.dim_buyer_terms",
                          "report.fct_receipt_allocation","report.mart_buyer_daily","report.fct_receipt_balance",
                          "report.mart_farm_period","report.mart_shed_period"):
                self.assertEqual(db.execute(f"select * from {table}").fetchall(), [])
            self.assertEqual(db.execute("select * from report.mart_period").fetchall(), [])
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                demo(db).load(self.case)
            self.case["receipts"].pop()
            Ledger(db, other, self.ledger.scope[1]).load(self.case)
            for conn,org,due in ((db,other,86700),(self.db,TENANT,0)):
                rows=conn.execute("""select org_id,closing_ar_inr from report.mart_buyer_daily
                    where buyer='W1' and farm_id=%s order by day desc limit 1""",(self.ledger.scope[1],)).fetchall()
                self.assertEqual(rows,[dict(org_id=org,closing_ar_inr=due)])
            self.assertEqual(db.execute("select org_id, bank_collections_inr from report.mart_period").fetchall(),
                             [{"org_id": other, "bank_collections_inr": 100000}])
            self.assertEqual(self.db.execute("select org_id, bank_collections_inr from report.mart_period").fetchall(),
                             [{"org_id": TENANT, "bank_collections_inr": 186700}])
            self.assertEqual(self.db.execute("select count(*) as n from ops.invoice").fetchone()["n"], 4)
            self.assertEqual(self.admin.execute("select count(*) as n from ops.invoice").fetchone()["n"], 8)

    def test_transfer_acceptance_and_replay(self):
        expected = json.loads(DATA.read_text())[TRANSFER]["expected"]
        def results():
            sheds = self.rows("report.fct_bird_close", self.a)
            move, = [e for e in self.rows("ops.bird_event", self.a) if e["kind"] == "transfer"]
            return {
                "closing_birds": {s["shed"]:s["closing_birds"] for s in sheds},
                "cost_by_shed_inr": {s["shed"]:s["placement_cost_inr"] for s in sheds},
                "farm_birds": sum(s["closing_birds"] for s in sheds),
                "flock_count": len(self.rows("ops.flock", self.a)),
                "move_revenue_inr": Decimal(move["revenue_paise"]) / 100,
                "move_expense_inr": Decimal(move["expense_paise"]) / 100,
            }
        self.assertEqual(results(), expected)
        self.a.load_transfer(self.rearing)
        self.assertEqual(results(), expected)
        self.assertTrue(all(e["day"] is None for e in self.rows("ops.bird_event", self.a)))
        self.assertFalse(self.rows("ops.invoice", self.a))

    def test_unbalanced_transfer_rolls_back(self):
        self.rearing["movement"]["to"][0]["birds"] -= 1
        with self.assertRaisesRegex(ValueError,"surviving birds"):
            self.fresh.load_transfer(self.rearing)
        self.assertFalse(self.rows("ops.bird_event", self.fresh))

    def test_mixed_age_denied(self):
        from farm.birds import event
        with self.assertRaisesRegex(psycopg.errors.RaiseException, "mixed age"), self.a.batch():
            self.a.post("flock", ["flock"], flock="OTHER", original_paise=0, already_released_paise=0)
            event(self.a,"mixed","OTHER",5,"arrival",{"S2":(15,0)})
        self.assertEqual(len(self.rows("ops.flock",self.a)),1)

    def test_physical_count_corrections(self):
        self.rearing["closing_bird_counts"] = [
            dict(id="c",shed="S2",birds=9898,correction_reason="verified recount")]
        self.case["closing_feed_counts"] = [
            dict(id="feed-count",item="ready",kg=490,correction_reason="verified shortage")]
        for _ in range(2):
            self.a.load_transfer(self.rearing)
            self.fresh.load(self.case)
        count, = self.rows("ops.bird_count",self.a)
        self.assertEqual((count["book"],count["observed"]),(9900,9898))
        self.assertEqual(sum(r["closing_birds"] for r in self.rows("report.fct_bird_close",self.a)),19798)
        adj, = [r for r in self.rows("ops.feed_move",self.fresh) if r["kind"]=="count_adjustment"]
        self.assertEqual((adj["kg"],adj["value_paise"]),(-10,-32000))
        self.assertEqual(self.rows("report.mart_period",self.fresh)[0]["production_cost_inr"],163760)

    def test_mill_mass_and_overissue(self):
        self.case["mill_run"]["recorded_loss_kg"] += 1
        self.rejected("Mill mass")
        self.case["mill_run"]["recorded_loss_kg"] -= 1
        self.case["feed_issues"][0]["kg"]["ready"] = 3000
        self.rejected("Insufficient stock")

    def test_independent_cost_drivers(self):
        self.case["opening"]["birds_by_shed"]["S3"] = 4950
        self.case["feed_receipts_before_mill_run"][-1]["landed_inr_per_kg"] += 1
        self.fresh.load(self.case)
        daily = sorted(self.rows("report.mart_daily",self.fresh),key=lambda r:r["day"])
        self.assertEqual([r["production_cost_inr"] for r in daily],[81600,84160])
        sheds = sorted(self.rows("report.fct_shed_cost",self.fresh),key=lambda r:(r["day"],r["shed"]))
        self.assertEqual([r["original_expense_paise"] for r in sheds[:2]], [640000,320000])

    def test_rearing_release_capped(self):
        self.case["opening"]["flock_cost_already_released_inr"] = 3959999
        self.fresh.load(self.case)
        period, = self.rows("report.mart_period", self.fresh)
        self.assertEqual((period["release_inr"],period["flock_pool_remaining_inr"]),(1,0))

    def test_late_bill_one_delta_and_original_preserved(self):
        costs = self.case["production_expenses"]
        costs["estimated_categories"] = ["electricity_excluding_mill"]
        self.fresh.load(self.case)
        before = self.rows("ops.cost_pool",self.fresh)
        invoices = self.rows("ops.invoice",self.fresh)
        costs["late_bills"] = [dict(id="bill",category="electricity_excluding_mill",
                                   posted_day="2027-08-02",actual_inr=52700,reason="Actual meter bill")]
        for _ in range(2):
            self.fresh.load(self.case)
        self.assertCountEqual(before,self.rows("ops.cost_pool",self.fresh))
        self.assertCountEqual(invoices,self.rows("ops.invoice",self.fresh))
        days = self.rows("report.mart_daily",self.fresh)
        self.assertEqual([r["adjustment_inr"] for r in days],[100,100])
        self.assertEqual(sum(r["gross_profit_inr"] for r in days),24204)

    def test_zero_output_preserves_unassigned_cost(self):
        for c in self.case["egg_collections"]:
            c["counts"] = dict.fromkeys(c["counts"],0)
        for name in ("sales","receipts","stock_dispositions"):
            self.case[name] = []
        self.fresh.load(self.case)
        period, = self.rows("report.mart_period",self.fresh)
        self.assertIsNone(period["cost_per_commercial_egg_inr_6dp"])
        self.assertIsNone(period["cost_per_collected_egg_inr_6dp"])
        self.assertTrue(period["undefined_reason"])
        self.assertEqual(period["unassigned_cost_inr"],163760)
        for row in self.rows("report.mart_shed_period",self.fresh):
            self.assertIsNone(row["cost_per_commercial_egg_inr"])
            self.assertIsNone(row["cost_per_collected_egg_inr"])
            self.assertEqual(row["undefined_reason"],"No commercial eggs")
