"""Mutate only private in-memory copies for rejection scenarios."""
from collections import Counter
from copy import deepcopy
from decimal import Decimal
import unittest

from farm.cycle import generate, scenario
from farm.cycle_load import load_cycle
from farm.load import Ledger
from farm.local import TENANT


class CycleTests(unittest.TestCase):
    def test_full_generation_is_reproducible(self):
        p = scenario()
        events = list(generate(p))
        self.assertEqual(events, list(generate(scenario())))
        self.assertNotEqual(events, list(generate(scenario(p["seed"]+1))))
        phases = Counter(r["phase"] for r in events)
        self.assertEqual(phases["rearing"],p["rearing_days"])
        self.assertEqual(phases["lay"],p["lay_days"])
        self.assertEqual(phases["exit"],1)
        self.assertGreater(phases["settlement"],0)
        payments = Counter(invoice for r in events for invoice in r["bank_allocations_paise"])
        self.assertGreater(max(payments.values()),1)
        self.assertTrue(any(len(r["bank_allocations_paise"])>1 for r in events))
        self.assertTrue(any("observed_regular" in r for r in events))
        self.assertEqual(events[-1]["phase"],"settlement")
        self.assertTrue(events[-1]["bank_allocations_paise"])

    def test_layout_is_configurable(self):
        p = scenario()
        p.update(rearing_shed="S4", layer_weights={"S1":1,"S3":2})
        events = list(generate(p))
        self.assertEqual(events[0]["arrival"],{"S4":p["chicks"]})
        transfer = events[p["rearing_days"]-1]["transfer"]
        self.assertLessEqual(abs(transfer["S3"] - 2*transfer["S1"]),1)
        p["layer_weights"]["S4"] = 1
        with self.assertRaises(ValueError):
            list(generate(p))

    def small_cycle(self):
        # Exercise an accelerated test case without modifying the full scenario.
        p = scenario(471)
        p.update(rearing_days=5, lay_days=12, arrival_age_days=145, milling_start_day=3,
                 milling_only_day=10, intraday_lay_day=5, count_lay_day=6)
        return p, list(generate(p))

    def test_cycle_replay_and_daily_close(self):
        p, rows = self.small_cycle()
        ledger = Ledger(self.db, TENANT, "TEST-CYCLE")
        with self.db.transaction(force_rollback=True):
            for attempt in range(2):
                load_cycle(ledger,p,rows)
                daily = self.db.execute("""
                    select * from report.mart_cycle_daily where org_id=%s and farm_id=%s order by day
                """,ledger.scope).fetchall()
                self.assertEqual(len(daily), len(rows))
                if attempt:
                    self.assertEqual(daily,first)
                else:
                    first = daily
            self.assertEqual(daily[-1]["remaining_pool_inr"],0)
            self.assertEqual(daily[-1]["receivable_inr"],0)
            self.assertEqual(daily[-1]["closing_birds"],0)
            self.assertEqual(sum(d["feed_adjustment_kg"] for d in daily),-p["feed_shortage_kg"])
            self.assertEqual(sum(d["deaths"]+d["sold_hens"] for d in daily),p["chicks"])
            self.assertEqual(sum(d["rearing_inr"]-d["release_inr"] for d in daily),0)
            self.assertEqual(sum(d["production_cost_inr"]-d["cost_of_eggs_sold_inr"]-d["stock_loss_inr"]
                                 for d in daily),0)
            self.assertEqual(sum(d["stock_loss_inr"]>0 for d in daily),1)
            outstanding = Decimal(0)
            for d in daily:
                outstanding += d["sales_inr"] - d["bank_inr"] - d["cash_inr"]
                self.assertEqual(d["receivable_inr"],outstanding)
            sale = self.db.execute("""
                select * from report.fct_invoice where org_id=%s and farm_id=%s and invoice_id=%s
            """, (*ledger.scope,"W-"+rows[9]["day"])).fetchone()
            self.assertEqual(sale["price_paise_per_egg"], rows[9]["quote_inr_per_100"]-p["discount_paise"])
            self.assertGreater(sale["cost_of_eggs_sold_inr"],0)

    def test_bad_cycle_never_posts(self):
        p, valid = self.small_cycle()
        ledger = Ledger(self.db, TENANT, "REJECT-CYCLE")
        for defect in ("missing_grade","bad_transfer","short_inventory"):
            rows = deepcopy(valid)
            if defect == "missing_grade":
                del rows[6]["collections"][0]["counts"]["regular"]
            if defect == "bad_transfer":
                rows[4]["transfer"]["S2"] += 1
            if defect == "short_inventory":
                rows[10]["observed_regular"] = 1000000
            with self.subTest(defect=defect), self.assertRaises(ValueError):
                load_cycle(ledger,p,rows)
            self.assertIsNone(self.db.execute("select 1 from ops.farm where org_id=%s and farm_id=%s",
                                             ledger.scope).fetchone())
