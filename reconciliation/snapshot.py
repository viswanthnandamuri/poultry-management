"""One read-only snapshot, split into independent synthetic farm histories."""
from psycopg import sql

FARMS=("NTR-CYCLE","NTR-BAGS-HIDDEN","NTR-BAGS-VISIBLE")
SOURCES={
 "ops": """farm grade collection collection_line cost_pool disposition quote agreement dispatch invoice
        receipt allocation bird_event bird_line cycle_day flock flock_release expense expense_split
        egg_count feed_event feed_purchase feed_lot mill_batch feed_move feed_count feed_revision
        feed_origin issue_evidence""".split(),
 "report": """fct_feed_ledger fct_feed_carry fct_mill mart_feed_stock_daily fct_feed_lot_day
        fct_feed_daily mart_feed_shed_daily mart_feed_period fct_bird_daily fct_shed_cost fct_cost_pool
        fct_fifo fct_invoice fct_stock mart_daily mart_cycle_daily mart_period fct_buyer_close
        dim_farm_date dim_buyer_terms fct_receipt_allocation fct_receipt_balance
        mart_buyer_daily mart_farm_period mart_shed_period""".split()
}


def snapshot(db,org,farms=FARMS):
    histories={farm:{} for farm in farms}
    with db.transaction():
        db.execute("set transaction isolation level repeatable read, read only")
        db.execute("set local time zone 'Asia/Kolkata'")
        db.execute("set local jit=off")
        db.execute("set local enable_nestloop=off")
        for schema,names in SOURCES.items():
            for name in names:
                for data in histories.values():
                    data[name]=[]
                query=sql.SQL("select * from {} where org_id=%s and farm_id=any(%s)").format(
                    sql.Identifier(schema,name))
                for row in db.execute(query,(org,list(farms))):
                    histories[row["farm_id"]][name].append(row)
    return histories
