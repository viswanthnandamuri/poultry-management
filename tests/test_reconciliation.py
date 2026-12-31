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
        monthly=next(r for r in data["mart_farm_period"] if r["period_type"]=="month")
        self.assertEqual((monthly["absent_shed_days"],monthly["absent_days"]),(1,1))
        self.assertIsNone(monthly["cost_per_commercial_egg_inr"])
        self.assertFalse(monthly["is_complete"])
        self.assertGreater(monthly["covered_inr_per_kg"],0)
        self.check_signal(data,"FEED","required charge")

    def test_clean_counts_need_no_adjustment_key(self):
        data=deepcopy(self.data)
        chosen=[r for r in data["mart_feed_stock_daily"] if r["item"]=="ready"
                and r["observation_day"] is None][:2]
        self.assertEqual(len(chosen),2)
        for n,r in enumerate(chosen):
            data["feed_count"].append(dict(source_id=f"check-{n}",day=r["day"],item=r["item"],
                store_id=r["store_id"],book_kg=r["closing_kg"],observed_kg=r["closing_kg"],correction_id=None))
            r.update(observed_today_kg=r["closing_kg"],observed_variance_kg=0)
        for n,r in enumerate(data["fct_stock"][:2]):
            data["egg_count"].append(dict(source_id=f"egg-check-{n}",day=r["day"],grade=r["grade"],
                book=r["closing_eggs"],observed=r["closing_eggs"],correction_id=None))
        audit=reconcile(Audit(TENANT,self.farm,data))
        self.assertFalse(audit.errors,[r for r in audit.issues if r["severity"]=="ERROR"][:2])

    def test_month_without_commercial_output(self):
        from reconciliation.analysis import month
        from datetime import date
        from decimal import Decimal
        audit=Audit(TENANT,"MONTH-CHECK",{"feed_move":[]})
        audit.daily=[dict(day=date(2027,4,30),receivable_inr=Decimal(0))]
        row=Counter(day=date(2027,5,1),birds_fed=100,all_eggs=2,commercial_eggs=0)
        result,_=month(audit,[row])
        self.assertEqual(result["commercial_share"],0)
        self.assertIsNone(result["large_share_of_commercial"])
        self.assertIsNone(result["effective_feed_inr_per_kg"])
        self.assertEqual(result["zero_or_missing_denominators"],["commercial_eggs","selected_kg"])
        row.update(production_cost_inr=75,sales_inr=15,receivable_inr=15)
        row["selected_kg"]=None
        result,_=month(audit,[row])
        self.assertEqual((result["production_cost_inr"],result["sales_inr"]),(75,15))
        self.assertIsNone(result["production_inr_per_commercial_egg"])
        self.assertIsNone(result["effective_feed_inr_per_kg"])

    def test_duplicate_counts_and_unlinked_corrections(self):
        for name,rule,field in (("feed_count","STOCK","correction movement"),("egg_count","EGG","correction")):
            with self.subTest(source=name):
                data=deepcopy(self.data)
                data[name].append(data[name][0].copy())
                self.check_signal(data,"GRAIN","duplicate")
                data[name][-1]["source_id"]="another-check"
                self.check_signal(data,"GRAIN","duplicate correction")
                data[name][-1]["correction_id"]="no-such-movement"
                self.check_signal(data,rule,field)
                data[name][-1]["correction_id"]=None
                self.check_signal(data,rule,"uncorrected_kg" if name=="feed_count" else "uncorrected count")

    def test_conflicting_counts_are_visible_in_audit(self):
        data=deepcopy(self.data)
        r=data["feed_count"][0]
        data["feed_count"].append(dict(r,source_id="recount",observed_kg=r["book_kg"],correction_id=None))
        a=reconcile(Audit(TENANT,self.farm,data))
        self.assertTrue(any(i["rule"]=="COUNT_CONFLICT" and "recount" in i["source"] for i in a.issues))

    def test_weighted_rates_and_bad_period_cutoff(self):
        from reconciliation.analytics import rate
        days=[r for r in self.data["mart_farm_period"] if r["period_type"]=="day" and r["laying_days"]]
        month=next(r for r in self.data["mart_farm_period"] if r["period_type"]=="month")
        self.assertTrue(month["is_partial"])
        self.assertEqual(month["cost_per_commercial_egg_inr"],rate(sum(r["production_cost_inr"] for r in days),
                                                                  sum(r["commercial_eggs"] for r in days)))
        self.assertNotEqual(month["cost_per_commercial_egg_inr"],
                            rate(sum(r["cost_per_commercial_egg_inr"] for r in days),len(days)))
        data=deepcopy(self.data)
        data["mart_farm_period"][0]["closing_feed_kg"]+=1
        self.check_signal(data,"FARM_PERIOD","closing_feed_kg")
        data=deepcopy(self.data)
        data["mart_shed_period"][0]["bird_days"]+=1
        self.check_signal(data,"SHED_PERIOD","bird_days")
        data=deepcopy(self.data)
        data["mart_buyer_daily"][0]["overdue_inr"]+=1
        self.check_signal(data,"BUYER_DAY","overdue_inr")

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
