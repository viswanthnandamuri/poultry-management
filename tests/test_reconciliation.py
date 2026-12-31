"""Fault injection is confined to the disposable cluster and copies of its query results."""
import unittest
from collections import Counter,defaultdict
from copy import deepcopy
from datetime import timedelta

from farm.cycle import generate,scenario
from farm.cycle_load import load_cycle
from farm.load import Ledger
from farm.local import TENANT
from reconciliation.analysis import bridge
from reconciliation.checks import Audit
from reconciliation.close import reconcile
from reconciliation.snapshot import snapshot


class OmitIssue(Ledger):
    def post(self,table,keys,**fields):
        if table in ("issue_evidence","feed_move") and fields["source_id"]==self.omit:
            return False
        return super().post(table,keys,**fields)


class ReconciliationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=scenario(471)
        p.update(rearing_days=5,lay_days=12,arrival_age_days=145,milling_start_day=3,
                 milling_only_day=10,intraday_lay_day=5,count_lay_day=6)
        cls.p,cls.rows=p,list(generate(p))
        cls.farm="RECONCILE"
        cls.ledger=Ledger(cls.db,TENANT,cls.farm)
        load_cycle(cls.ledger,p,cls.rows)
        cls.data=snapshot(cls.db,TENANT,[cls.farm])[cls.farm]

    def check_signal(self,data,rule,field):
        a=reconcile(Audit(TENANT,self.farm,data))
        self.assertGreater(a.errors[rule],0)
        self.assertTrue(any(i["rule"]==rule and i["field"]==field and i["source"] for i in a.issues))

    def test_replay_keeps_keys_counts_balances_and_allocations(self):
        load_cycle(self.ledger,self.p,self.rows)
        after=snapshot(self.db,TENANT,[self.farm])[self.farm]
        for table,rows in self.data.items():
            with self.subTest(table=table):
                self.assertEqual(Counter(map(str,rows)),Counter(map(str,after[table])))
        a=reconcile(Audit(TENANT,self.farm,after))
        self.assertFalse(a.errors,[r for r in a.issues if r["severity"]=="ERROR"][:2])

    def test_missing_occupied_shed_while_neighbor_reports(self):
        ledger=OmitIssue(self.db,TENANT,"PARTIAL")
        day=self.rows[self.p["rearing_days"]]["day"]
        ledger.omit=f"issue:{day}:S2"
        load_cycle(ledger,self.p,self.rows)
        data=snapshot(self.db,TENANT,["PARTIAL"])["PARTIAL"]
        rows={r["shed"]:r for r in data["mart_feed_shed_daily"] if str(r["day"])==day}
        self.assertTrue(rows["S3"]["observed"])
        self.assertFalse(rows["S2"]["observed"])
        self.assertTrue(rows["S2"]["incomplete"])
        self.assertIsNone(rows["S2"]["selected_inr"])
        self.assertIsNone(rows["S2"]["used_kg"])
        period=next(r for r in data["mart_feed_period"] if r["shed"]=="S2")
        self.assertEqual((period["absent_days"],period["unpriced_days"],period["missing_cost_days"]),(1,0,1))
        self.assertIsNone(period["period_inr_per_kg"])
        self.assertGreater(period["covered_inr_per_kg"],0)
        farm=next(r for r in data["mart_cycle_daily"] if str(r["day"])==day)
        self.assertTrue(farm["feed_incomplete"])
        for field in ("consumed_kg","feed_used_inr","production_cost_inr","selected_lay_feed_inr"):
            self.assertIsNone(farm[field])
        self.check_signal(data,"FEED","required charge")

    def test_duplicate_join(self):
        data=deepcopy(self.data)
        data["mart_feed_shed_daily"].append(data["mart_feed_shed_daily"][0])
        self.check_signal(data,"GRAIN","duplicate")

    def test_one_paise(self):
        data=deepcopy(self.data)
        data["fct_fifo"][0]["assigned_paise"]+=1
        self.check_signal(data,"FIFO","assigned_paise")

    def test_transfer_out_of_balance(self):
        data=deepcopy(self.data)
        src=next(e["source_id"] for e in data["bird_event"] if e["kind"]=="transfer")
        next(r for r in data["bird_line"] if r["source_id"]==src)["birds"]+=1
        self.check_signal(data,"TRANSFER","birds")

    def test_moved_bank_value_date(self):
        data=deepcopy(self.data)
        r=min((r for r in data["receipt"] if r["method"]=="bank"),key=lambda r:r["value_day"])
        r["value_day"]+=timedelta(days=1)
        self.check_signal(data,"CASH","bank_inr")

    def test_empty_and_omitted_rule(self):
        a=reconcile(Audit(TENANT,self.farm,{k:[] for k in self.data}))
        self.assertGreater(a.errors["RUN"],0)
        a=reconcile(Audit(TENANT,self.farm,self.data))
        del a.attempts["FIFO"]
        a.finish()
        self.assertTrue(any(r["source"]=="FIFO" and r["rule"]=="RUN" for r in a.issues))

    def test_new_and_absent_groups(self):
        old,new=defaultdict(Counter),defaultdict(Counter)
        old["prior","regular"].update(eggs=10,paise=5300)
        new["new","large"].update(eggs=12,paise=7300)
        effects=bridge(old,new)
        self.assertEqual({r["status"] for r in effects},{"new","absent"})
        self.assertEqual(sum(r["new_or_absent_inr"] for r in effects),20)
        self.assertTrue(all(r["price_inr"]==r["volume_inr"]==0 for r in effects))
