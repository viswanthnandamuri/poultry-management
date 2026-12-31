"""Independent Phase 3.1 acceptance numbers, never imported by the generator."""
from decimal import Decimal as D
import unittest

import psycopg

from farm.bag_cycle import line, observe, pack, simulate
from farm.bags import submit
from farm.birds import event, register
from farm.cycle import generate, scenario
from farm.cycle_load import load_cycle
from farm.load import Ledger
from farm.local import TENANT

DAY = "2027-07-01"
NEXT = "2027-07-02"


def row(key,kind,time="08:00",day=DAY,**fields):
    return dict(id=key,by="worker",kind=kind,day=day,time=time,**fields)


def buy(code,n,rate,*,size=50,item="complete",policy="traced",mixed=False,dst="WH"):
    return row("receipt-"+code,"receive","05:00",**line(code,n,size),supplier="supplier",
               supplier_lot="supplier-"+code,invoice="one-invoice",receipt_line="line-"+code,
               item=item,destination=dst,net_kg=n*size,landed_inr=n*size*rate,policy=policy,mixed=mixed)


def truck(key,*lines,src="WH",dst="S2",time="08:00",day=DAY):
    return row(key,"transfer",time,day,origin=src,destination=dst,lines=list(lines))


def count(*lines,day=DAY,shed="S2",**kw):
    return row("count-"+day+"-"+shed,"close","19:00",day,origin=shed,lines=list(lines),**kw)


def supply(policy="traced"):
    return [buy("M",12,28,policy=policy),buy("P",8,32,policy=policy),
            truck("deliver",line("M",12,50),line("P",8,50))]


class BagTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(self.db.transaction(force_rollback=True))
        self.setup_farm("TEST-BAGS")

    def setup_farm(self,farm):
        self.l = Ledger(self.db,TENANT,farm)
        with self.l.batch():
            register(self.l,"F",["S2","S3"],0)
            event(self.l,"start","F",1,"arrival",{"S2":(100,0),"S3":(100,0)},DAY)

    def post(self,*events,**kw):
        return submit(self.l,events,reviewer="owner",reason="test observation",**kw)

    def rows(self,table,tail=""):
        return self.db.execute(f"select * from {table} where org_id=%s and farm_id=%s {tail}",
                               self.l.scope).fetchall()

    def daily(self):
        return self.rows("report.fct_feed_daily","order by day,shed")

    def run_mill(self,pool):
        draws = ([{"lot":"@mix:A","kg":1800}] if pool else [line("X",24,50),line("Y",12,50)])
        batch = row("run","mill",item="milled",formula="v1",targets={"A":1700,"B":1300},
                    draws=draws+[line("Z",24,50)],output_kg=2940,loss_kg=60,conversion_inr=4320,
                    policy="traced",**line("M-042",58,50,40))
        policy = "pooled" if pool else "traced"
        self.post(buy("X",40,20,item="A",mixed=pool,policy=policy),
                  buy("Y",40,24,item="A",mixed=pool,policy=policy),
                  buy("Z",40,32,item="B"),batch)
        return batch

    def test_traced_run_changed_recipe_and_purchase(self):
        batch = self.run_mill(False)
        before, = self.rows("report.fct_mill")
        self.assertEqual((before["mill_output_value_inr"],before["received_kg"]),(81120,2940))
        lot, = self.rows("ops.feed_lot","and lot_code='M-042'")
        self.assertEqual((lot["packs"][0]["bags"],lot["loose_kg"]),(58,40))
        new = dict(batch,id="another",day=NEXT,lot="M-043",targets={"A":100},draws=[line("X",2,50)],
                   output_kg=100,loss_kg=0,packs=[pack(2,50)],loose=0,conversion_inr=0)
        with self.assertRaisesRegex(ValueError,"Conflicting replay"):
            self.post(new)
        self.post(dict(new,formula="v2"),dict(buy("extra",5,60,item="A"),day=NEXT))
        self.assertEqual(self.rows("report.fct_mill","and source_id='run'"),[before])
        self.assertEqual(len(self.rows("ops.feed_recipe")),2)
        self.assertEqual(len(self.rows("ops.feed_move","and lot_code='X' and kind='mill_input'")),2)
        for broken in [dict(new,formula="v3",id="bad",lot="bad",output_kg=0),
                       dict(new,formula="v3",id="bad",lot="bad",loss_kg=3),
                       dict(new,formula="v3",id="bad",lot="bad",loose=1)]:
            with self.assertRaises(ValueError):
                self.post(broken)

    def test_pooled_ingredients_possible_origins(self):
        self.run_mill(True)
        run, = self.rows("report.fct_mill")
        self.assertEqual((run["mill_output_value_inr"],run["mill_output_inr_per_kg"]),(82320,28))
        draw, = self.rows("ops.feed_move","and kind='mill_input' and item='A'")
        self.assertEqual(draw["value_paise"]/draw["kg"],2200)
        self.assertIsNone(draw["lot_code"])
        self.assertEqual({r["lot_code"] for r in self.rows("ops.feed_origin")},{"X","Y"})

    def test_delivery_only_and_late_close(self):
        self.post(*supply())
        d, = self.daily()
        self.assertEqual((d["delivered_kg"],d["delivered_paise"],d["cost_paise"]),(1000,2960000,2960000))
        self.assertEqual((d["basis"],d["closing_kg"],d["loaded_kg"],d["used_kg"]),
                         ("delivery_proxy",None,None,None))
        self.assertTrue(d["provisional"])
        moves = self.rows("ops.feed_move")
        self.assertEqual(sum(r["value_paise"] for r in moves),2960000)
        self.assertFalse(any(r["kind"]=="issue" for r in moves))
        self.post(count(line("P",2,50)))
        d, = self.daily()
        self.assertEqual((d["revision"],d["cost_paise"],d["first_paise"]),(2,2640000,2960000))
        self.assertEqual(len(self.rows("ops.feed_revision")),2)

    def test_different_closes_and_pool_policy(self):
        for code,policy,cost in [("P","traced",26400),("M","traced",26800),
                                 ("M","pooled",26640),("P","pooled",26640)]:
            with self.subTest(code=code,policy=policy):
                self.setup_farm(code+policy)
                self.post(*supply(policy),count(line(code,2,50)))
                d, = self.daily()
                self.assertEqual((d["loaded_kg"],d["loaded_paise"],d["used_kg"]),(900,cost*100,None))
                self.assertEqual(sum(r["loaded_kg"] for r in self.rows("report.fct_feed_lot_day")),900)

    def test_unidentified_stock(self):
        for policy,expected in [("traced",None),("pooled",2664000)]:
            self.setup_farm(policy)
            self.post(*supply(policy),count(unidentified_kg=100))
            d, = self.daily()
            self.assertEqual((d["loaded_kg"],d["cost_paise"],d["confirmed"]),(900,expected,False))
            self.assertIn("unidentified",d["problem"])
            self.assertTrue(all(r["closing_kg"] is None for r in self.rows("report.fct_feed_lot_day")))

    def test_carryover_and_matching_period(self):
        self.post(*supply(),count(line("P",2,50)),count(day=NEXT,all_used=True))
        a,b = self.daily()
        self.assertEqual((a["closing_kg"],b["opening_kg"],b["delivered_kg"]),(100,100,0))
        self.assertEqual((b["loaded_kg"],b["loaded_paise"],b["used_kg"]),(100,320000,None))
        period, = self.rows("report.mart_feed_period")
        self.assertEqual((period["covered_cost_inr"],period["period_inr_per_kg"]),(29600,D("29.6")))

    def test_equipment_carryover(self):
        self.post(buy("U",18,30,dst="S2"),count(all_used=True),
                  row("h","equipment","20:00",origin="S2",opening_kg=0,closing_kg=50),
                  count(day=NEXT,all_used=True),row("h2","equipment","20:00",NEXT,origin="S2",visual="empty"))
        a,b = self.daily()
        self.assertEqual((a["used_kg"],a["cost_paise"],a["equipment_close_paise"]),(850,2550000,150000))
        self.assertEqual((b["equipment_open_kg"],b["used_kg"],b["cost_paise"]),(50,50,150000))
        self.assertEqual(a["basis"],"equipment_balance")

    def test_measured_priority_and_losses(self):
        self.post(*supply(),row("spill","spill","09:00",origin="S2",lines=[dict(lot="P",loose=5)]),
                  count(all_used=True),row("h","equipment","20:00",origin="S2",opening_kg=0,
                  dispensed_kg=940,closing_kg=50,equipment_loss_kg=3,removal_kg=2))
        d, = self.daily()
        self.assertEqual((d["spill_kg"],d["loaded_kg"],d["basis"],d["used_kg"]),(5,995,"dispensed",940))
        self.assertEqual(d["equipment_variance_kg"],0)
        self.assertEqual(d["used_paise"]+d["equipment_loss_paise"]+d["removal_paise"]+
                         d["equipment_close_paise"]+d["spill_paise"],2960000)
        self.assertEqual(len(self.rows("ops.feed_origin","and item='equipment-mix'")),8)

    def test_partial_mixed_sizes_and_unknown_hopper(self):
        data = dict(buy("M",1,30,dst="S2"),packs=[pack(1,50),pack(2,25)],net_kg=100,landed_inr=3000)
        self.post(data,row("open","load","10:00",origin="S2",lines=[dict(lot="M",loose=35,open_size=50)]),
                  count(line("M",2,25,15)),row("check","equipment","20:00",origin="S2",visual="residual"),
                  count(line("M",2,25),day=NEXT))
        a,b = self.daily()
        self.assertEqual((a["loaded_kg"],a["load_variance_kg"],a["used_kg"]),(35,0,None))
        self.assertEqual((b["opening_kg"],b["loaded_kg"]),(65,15))
        lot = self.rows("report.fct_feed_lot_day","order by day")[0]
        self.assertEqual(lot["closing_packs"],{"0":"15","25":"2"})
        self.assertNotIn("50",lot["closing_packs"])

    def test_transfer_retry_return_and_reversal(self):
        a = truck("a",line("M",2,40))
        b = dict(a,id="b")
        self.post(buy("M",5,29,size=40),a,a,b)
        self.post(a,b)
        self.assertEqual(self.daily()[0]["delivered_kg"],160)
        self.assertEqual(len(self.rows("ops.feed_event")),3)
        with self.assertRaisesRegex(ValueError,"Conflicting replay"):
            self.post(dict(a,lines=[line("M",1,40)]))
        self.post(truck("send",line("M",1,40),src="S2",dst="S3",time="09:00"),
                  truck("reverse",line("M",1,40),src="S3",dst="S2",time="10:00"),
                  truck("return",line("M",1,40),src="S2",dst="WH",time="11:00"))
        a,b = self.daily()
        self.assertEqual((a["returned_kg"],b["incoming_kg"],b["outgoing_kg"]),(40,40,40))
        self.assertEqual(sum(r["value_paise"] for r in self.rows("ops.feed_move")),580000)
        with self.assertRaises(ValueError):
            self.post(truck("invalid",line("M",1,40),line("M",3,40),time="12:00"))
        self.assertFalse(self.rows("ops.feed_event","and event_id='invalid'"))

    def test_unknown_weight_exception_and_tenant(self):
        with self.assertRaisesRegex(ValueError,"Unknown pack weight"):
            self.post(dict(buy("M",1,30),packs=[{"bags":1,"size":None}]))
        self.post(row("no-label","exception",origin="S2",reason="unknown weight or label",bags=1))
        d, = self.daily()
        self.assertTrue(d["incomplete"])
        self.assertIsNone(d["cost_paise"])
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            submit(Ledger(self.db,"FOREIGN","TEST-BAGS"),supply(),reviewer="owner",reason="invalid")

    def test_missing_day_interval_and_no_duplicate(self):
        self.post(*supply())
        self.post(count(line("P",2,50),day=NEXT))
        a,b = self.daily()
        self.assertEqual((a["basis"],a["cost_paise"],b["loaded_kg"]),("withdrawn_proxy",None,None))
        self.assertEqual((b["interval_kg"],b["interval_paise"],b["cost_paise"]),(900,2640000,None))
        self.assertEqual(str(b["interval_start"]),DAY)
        self.assertIsNone(self.rows("report.mart_feed_period")[0]["period_inr_per_kg"])

    def test_no_hidden_truth_and_egg_cost(self):
        p = scenario(471)
        p.update(rearing_days=5,lay_days=12,arrival_age_days=145,milling_start_day=3,
                 milling_only_day=10,intraday_lay_day=5,count_lay_day=6)
        rows = list(generate(p))
        dates,truth = simulate(p,rows)
        amounts = {}
        for mode in ["hidden","visible"]:
            history = observe(p,dates,readings=truth if mode=="visible" else None)
            if mode=="hidden":
                self.assertFalse(any(e["kind"]=="equipment" for e in history))
                self.assertFalse(any("closing_kg" in e for e in history))
            self.l = Ledger(self.db,TENANT,mode)
            load_cycle(self.l,p,rows,bag_events=history)
            daily = self.rows("report.fct_feed_daily","and revision is not null order by day,shed")
            self.assertEqual(len(daily),6)
            self.assertEqual((daily[-1]["basis"],daily[-1]["used_kg"]),("delivery_proxy",None))
            self.assertEqual(daily[0]["used_kg"],None if mode=="hidden" else 1050-truth["S2"])
            costs = self.rows("report.mart_daily","order by day")[-3:]
            amounts[mode] = [r["production_cost_inr"] for r in costs]
            for d in costs:
                self.assertEqual(d["feed_cost_inr"]*100,sum(r["cost_paise"] for r in daily if r["day"]==d["day"]))
        self.assertLess(amounts["visible"][0],amounts["hidden"][0])
        self.assertEqual(sum(amounts["visible"]),sum(amounts["hidden"]))

    def test_agree_disagree_and_zero(self):
        for n,variance in [(1,50),(3,-50)]:
            self.setup_farm("disputed-"+str(n))
            self.post(buy("M",4,30,dst="S2"),
                      row("log","load","09:00",origin="S2",lines=[line("M",2,50)]),
                      count(line("M",n,50)))
            d, = self.daily()
            self.assertEqual((d["logged_kg"],d["load_variance_kg"]),(100,variance))
            self.assertEqual((d["basis"],d["cost_paise"]),("logged_load",300000))
            self.assertTrue(d["problem"])
        self.setup_farm("no-load")
        self.post(buy("M",4,30,dst="S2"),count(line("M",4,50)))
        d, = self.daily()
        self.assertEqual((d["loaded_kg"],d["cost_paise"]),(0,0))
        period, = self.rows("report.mart_feed_period")
        self.assertEqual((period["period_inr_per_kg"],period["undefined_reason"]),(None,"Zero kg"))

    def test_bags_stay_with_shed_after_flock_change(self):
        self.post(buy("M",2,30,dst="S2"),count(line("M",1,50)))
        with self.l.batch():
            event(self.l,"exit","F",2,"exit",{"S2":(-100,0)},NEXT)
            register(self.l,"G",["S2"],0)
            event(self.l,"occupy","G",3,"arrival",{"S2":(80,0)},"2027-07-03")
        with self.assertRaises(ValueError):
            self.post(count(day=NEXT,all_used=True))
        self.post(count(day="2027-07-03",all_used=True))
        old,new = self.daily()
        self.assertEqual((old["flock"],new["flock"],new["opening_kg"],new["cost_paise"]),("F","G",50,150000))

    def test_ambiguous_legacy_and_overlapping_issues(self):
        with self.l.batch():
            self.l.post("feed_move",["source_id","item"],source_id="old",item="X",store_id="S2",step=1,
                        kind="issue",kg=-5,value_paise=-15000,day=DAY,shed="S2",flock="F")
        d, = self.daily()
        self.assertEqual((d["basis"],d["used_kg"],d["cost_paise"]),("legacy_unverified",None,15000))
        with self.assertRaisesRegex(ValueError,"overlap"):
            self.post(*supply())
        self.assertFalse(self.rows("ops.feed_event"))

    def test_database_blocks_unbalanced_transfer(self):
        self.post(*supply())
        self.db.execute("set constraints all immediate")
        self.db.execute("set constraints all deferred")
        with self.assertRaisesRegex(psycopg.errors.RaiseException,"Unbalanced bag transfer"):
            with self.db.transaction():
                self.db.execute("""insert into ops.feed_move
                    (org_id,farm_id,source_id,step,day,event_id,leg,item,store_id,lot_code,cost_key,kind,kg,value_paise)
                    values (%s,%s,'unbalanced',999,%s,'deliver',9,'complete','S2','M','M','transfer_in',1,2800)""",
                    (*self.l.scope,DAY))
                self.db.execute("set constraints all immediate")

    def test_late_close_changes_egg_cost_once(self):
        self.post(*supply())
        with self.l.batch():
            self.l.post("flock_release",["flock","day","shed"],flock="F",day=DAY,shed="S2",
                        live_birds=100,released_paise=10000)
            self.l.post("cost_pool",["day"],day=DAY,source_id="first",cost_paise=2970000)
        original, = self.rows("report.fct_cost_pool")
        self.assertEqual(original["cost_paise"],2970000)
        self.post(count(line("P",2,50)))
        self.post(count(line("P",2,50)))
        final, = self.rows("report.fct_cost_pool")
        self.assertEqual((final["original_paise"],final["feed_revision_paise"],final["cost_paise"]),
                         (2970000,-320000,2650000))
        monthly, = self.rows("report.mart_shed_period","and period_type='month'")
        self.assertEqual((monthly["feed_revision_inr"],monthly["production_cost_inr"]),(-3200,26500))

    def test_delivery_proxy_withdrawn_on_later_logged_load(self):
        self.post(*supply())
        self.post(row("log","load","09:00",NEXT,origin="S2",lines=[line("M",12,50),line("P",8,50)]))
        a,b = self.daily()
        self.assertEqual((a["cost_paise"],b["cost_paise"]),(None,2960000))
        self.assertIsNone(b["used_kg"])
        self.assertEqual(len(self.rows("ops.feed_move","and kind='dispense'")),0)

    def test_zero_proxy_absent_and_unpriced_have_distinct_coverage(self):
        self.post(buy("M",4,30,dst="S2"),count(line("M",4,50)),
                  buy("P",4,30,dst="S3"),row("unknown","exception","10:00",NEXT,origin="S3",reason="lost label",bags=1))
        with self.l.batch():
            for day in (DAY,NEXT,"2027-07-03"):
                self.l.post("cycle_day",["day"],day=day,flock="F",phase="lay",chick_paise=0,spent_hen_paise=0)
                for shed in ("S2","S3"):
                    self.l.post("flock_release",["flock","day","shed"],flock="F",day=day,shed=shed,
                                live_birds=100,released_paise=0)
        # The adapter records an explicit incomplete result while there is activity.
        # After the final event the independent calendar alone supplies the missing rows.
        zero,proxy,open_day,unpriced,missing,_=self.rows("report.mart_feed_shed_daily","order by day,shed")
        self.assertTrue(open_day["incomplete"])
        self.assertEqual((zero["loaded_kg"],zero["selected_inr"],zero["observed"]),(0,0,True))
        self.assertIsNone(zero["selected_inr_per_kg"])
        self.assertEqual((proxy["basis"],proxy["selected_inr"],proxy["used_kg"]),("delivery_proxy",6000,None))
        self.assertIsNone(proxy["use_g_per_bird"])
        self.assertEqual((missing["observed"],unpriced["observed"]),(False,True))
        s2,s3=self.rows("report.mart_feed_period","order by shed")
        self.assertEqual((s2["absent_days"],s2["unpriced_days"]),(1,1))
        self.assertEqual((s3["absent_days"],s3["unpriced_days"],s3["provisional_days"]),(1,1,2))
        self.assertEqual((s3["period_inr_per_kg"],s3["covered_inr_per_kg"]),(None,30))
