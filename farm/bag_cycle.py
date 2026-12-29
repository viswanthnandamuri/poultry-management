"""Opt-in paired experiment. The ordinary cycle keeps the original fixture and posting path."""
from decimal import Decimal
from random import Random

from .cycle import generate, scenario
from .cycle_load import load_cycle
from .load import Ledger
from .local import TENANT


def pack(n, size):
    return dict(bags=n,size=size,basis="declared")


def line(code, n, size, loose=0):
    return dict(lot=code,packs=[pack(n,size)],loose=loose)


def simulate(p, rows):
    """Private simulator state. Only observe() may expose a reading to the adapter."""
    dates = [r["day"] for r in rows if r["phase"]=="lay"][-3:]
    rng = Random(p["seed"])
    return dates, {s:rng.randint(31,68) for s in sorted(p["layer_weights"])}


def observe(p, dates, *, readings=None):
    first,second,last = dates
    events = []
    def record(source,day,clock,kind,**kw):
        events.append(dict(id=source,day=day,time=clock,by="synthetic-owner",kind=kind,**kw))

    # Anonymous inputs are for financial mass balance only.
    for i,(item,code,bags,size,rate) in enumerate([
            ("input-A","A-121",60,50,23),("input-A","A-122",30,50,26),
            ("input-B","B-033",25,40,35),("complete","P-108",32,40,33)]):
        record("receive-"+code,first,f"05:0{i}","receive",destination="WH",item=item,
               invoice="DEMO-14",receipt_line=f"DEMO-14/{i}",supplier="synthetic",
               supplier_lot="vendor-"+code,policy="traced",net_kg=bags*size,
               landed_inr=bags*size*rate,**line(code,bags,size))
    record("RUN-042",first,"06:10","mill",formula="trial-1",targets={"input-A":4400,"input-B":1100},
           draws=[line("A-121",60,50),line("A-122",30,50),line("B-033",25,40)],
           item="complete",policy="traced",conversion_inr=7700,output_kg=5390,loss_kg=110,
           **line("M-042",107,50,40))
    for i,shed in enumerate(sorted(p["layer_weights"])):
        record(f"truck-{shed}",first,f"07:0{i}","transfer",origin="WH",destination=shed,
               lines=[line("M-042",30,50),line("P-108",15,40)])
        remaining = [line("M-042",14,50,25),line("P-108",8,40,5)]
        if i:
            record(f"load-{shed}",first,"14:00","load",origin=shed,
                   lines=[line("M-042",15,50,25),line("P-108",6,40,35)])
        record(f"count-{shed}",first,"19:00","close",origin=shed,lines=remaining)
        record(f"next-load-{shed}",second,"10:00","load",origin=shed,lines=remaining)
        record(f"empty-{shed}",second,"19:00","close",origin=shed,all_used=True)
        if readings is not None:
            record(f"hopper-{shed}",first,"20:00","equipment",origin=shed,opening_kg=0,
                   closing_kg=readings[shed],visual="residual")
            record(f"hopper-next-{shed}",second,"20:00","equipment",origin=shed,visual="empty")
        record(f"delivery-only-{shed}",last,"07:15","transfer",origin="WH",destination=shed,
               lines=[line("M-042",21,50)])
    return events


def paired(db, seed=None):
    p = scenario(seed)
    # Separate rearing example S1 and four layer locations, with no per-shed capacity assumed.
    p["sheds"] = [*p["sheds"],"S5"]
    rows = list(generate(p))
    dates, truth = simulate(p,rows)
    for mode in ("hidden","visible"):
        events = observe(p,dates,readings=truth if mode=="visible" else None)
        ledger = Ledger(db,TENANT,"NTR-BAGS-"+mode.upper())
        load_cycle(ledger,p,rows,bag_events=events)
    return dates


def compare(db):
    rows = db.execute("""
        select farm_id,day,all_eggs,commercial_eggs,feed_cost_inr,production_cost_inr,
               cost_per_commercial_egg_inr,feed_provisional from report.mart_daily
        where org_id=%s and farm_id in ('NTR-BAGS-HIDDEN','NTR-BAGS-VISIBLE','NTR-CYCLE')
          and day in (select day from ops.feed_revision where org_id=%s and farm_id='NTR-BAGS-HIDDEN')
        order by day,farm_id
    """,(TENANT,TENANT)).fetchall()
    if not rows:
        raise ValueError("Missing comparison days")
    print(" | ".join(rows[0].keys()))
    for r in rows:
        print(" | ".join(str(x.normalize()) if isinstance(x,Decimal) else str(x) for x in r.values()))
    return rows
