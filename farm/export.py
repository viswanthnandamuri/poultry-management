"""Deterministic portable outputs without server clocks, credentials or invalid test rows."""
import csv
import json
from decimal import Decimal
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .local import ROOT


QUERIES = {
    "daily": "select * from report.mart_cycle_daily order by day",
    "birds": "select * from report.fct_bird_daily order by day,shed",
    "collections": """select org_id,farm_id,day,shed,flock,slot,collected_at,source_id,grade,eggs
                      from ops.collection join ops.collection_line using (org_id,farm_id,source_id)
                      order by day,shed,slot,grade""",
    "eggs": """with movements as (
                   select org_id,farm_id,day,grade,store_id,
                       sum(case when kind='collection' then delta else 0 end) as collected,
                       -sum(case when kind='sale' then delta else 0 end) as sold,
                       -sum(case when kind='reject' then delta else 0 end) as rejected,
                       -sum(case when kind like '%gift' then delta else 0 end) as gifts,
                       -sum(case when kind='stock_loss' then delta else 0 end) as stock_loss
                   from report.stg_movement group by org_id,farm_id,day,grade,store_id
               )
               select * from movements join report.fct_stock using (org_id,farm_id,day,grade,store_id)
               order by day,grade""",
    "invoices": """select i.*,d.pickup_at from report.fct_invoice i join ops.dispatch d
                   on (d.org_id,d.farm_id,d.source_id)=(i.org_id,i.farm_id,i.invoice_id)
                   order by i.day,i.invoice_id""",
    "fifo": "select * from report.fct_fifo order by day,source_id,laid_day",
    "feed": "select * from report.fct_feed_ledger order by step",
    "mill": "select * from report.fct_mill order by day,source_id",
    "costs": """select org_id,farm_id,day,shed,flock,live_birds,feed_kg,feed_paise,original_expense_paise,
                       adjustment_paise,estimated_paise,operating_paise,released_paise
                from report.fct_shed_cost order by day,shed""",
    "expenses": """select org_id,farm_id,source_id,category,day,shed,flock,rule_version,s.amount_paise
                   from ops.expense_split s join ops.expense using (org_id,farm_id,source_id)
                   order by day,shed,source_id""",
    "payments": """select org_id,farm_id,value_day,method,source_id,invoice_id,applied_paise
                   from ops.receipt join ops.allocation using (org_id,farm_id,source_id)
                   order by value_day,source_id,invoice_id""",
}


def export_cycle(db, p, rows, target):
    label = f"cycle-{p['seed']}" + ("-qa" if target == "qa" else "")
    folder = ROOT / "output" / label
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "scenario.json").write_text(json.dumps(p, indent=2) + "\n")
    (folder / "events.jsonl").write_text("".join(json.dumps(r, sort_keys=True)+"\n" for r in rows))
    for filename, query in QUERIES.items():
        cursor = db.execute(query)
        with (folder / f"{filename}.csv").open("w", newline="") as file:
            # Keep the original Phase 3 portable contract. Bag comparisons have their own worksheet.
            exclude = {"recorded_at","actor","feed_provisional","feed_incomplete","selected_lay_feed_inr"}
            names = [d.name for d in cursor.description if d.name not in exclude]
            writer = csv.writer(file)
            writer.writerow(names)
            for row in cursor:
                writer.writerow(format(row[c].normalize(), "f") if isinstance(row[c], Decimal)
                                else row[c] for c in names)

    # Include only generated files. Freeze ZIP timestamps for byte-for-byte QA comparisons.
    archive = folder.with_suffix(".zip")
    with ZipFile(archive, "w") as bundle:
        for name in ["scenario.json", "events.jsonl", *(key+".csv" for key in QUERIES)]:
            bundle.writestr(ZipInfo(name), (folder / name).read_bytes(), compress_type=ZIP_DEFLATED)
    print(f"Cycle {p['seed']} · {len(rows)} days · {archive}")
