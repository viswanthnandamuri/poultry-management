import argparse
import sys
import unittest
from decimal import Decimal

from .cycle import generate, scenario
from .cycle_load import load_cycle
from .export import export_cycle
from .load import TRANSFER, Ledger, demo, fixture_inputs
from .local import DATABASES, TENANT, build, sandbox


def report(db, cycle=False):
    print("Synthetic · INR · calculated production costs · Asia/Kolkata")
    for relation, columns, order in [
        ("fct_bird_close", "farm_id shed flock closing_birds placement_cost_inr", "farm_id, shed"),
        ("fct_mill", "source_id input_kg output_kg loss_kg mill_output_value_inr mill_output_inr_per_kg", "day"),
        ("fct_cost_pool", "day feed_paise original_expense_paise released_paise cost_paise", "day"),
        ("mart_daily", "day all_eggs commercial_eggs production_cost_inr ending_regular_eggs "
                       "ending_egg_value_inr sales_inr cost_of_eggs_sold_inr gross_profit_inr", "day"),
        ("fct_invoice", "invoice_id day eggs price_paise_per_egg invoice_inr due_day prior_day_eggs "
                        "prior_day_cost_inr prior_day_sales_inr", "day, invoice_id"),
        ("fct_buyer_close", "buyer day outstanding_inr", "buyer, day"),
        ("mart_period", "all_eggs commercial_eggs production_cost_inr cost_per_commercial_egg_inr_6dp "
                        "cost_per_collected_egg_inr_6dp sales_inr gross_profit_inr cash_sales_collected_inr "
                        "bank_collections_inr flock_pool_remaining_inr", "farm_id"),
    ]:
        if cycle and relation != "mart_period":
            continue
        print("\n" + " | ".join(columns.split()))
        for row in db.execute(f"select * from report.{relation} order by {order}"):
            print(" | ".join(format(row[c].normalize(), "f") if isinstance(row[c], Decimal)
                             else str(row[c]) for c in columns.split()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["example", "test", "cycle", "reconcile"])
    parser.add_argument("--saved",action="store_true",help="Read the saved DEV histories as farm_reader")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--bagged",action="store_true",help="Compare two bagged histories with the direct cycle")
    parser.add_argument("--target", choices=DATABASES, default="dev")
    args = parser.parse_args()
    if args.seed is not None and args.action not in ("cycle","reconcile"):
        parser.error("--seed is for generated histories only")
    if args.bagged and args.action != "cycle":
        parser.error("--bagged is for cycle runs only")
    if args.saved:
        if args.action!="reconcile" or args.target!="dev" or args.seed is not None:
            parser.error("--saved is only for reconcile on existing DEV, without --seed")
        from reconciliation.runner import saved
        sys.exit(saved())
    with sandbox(args.target) as (db, admin, dsn):
        if args.action in ("cycle","reconcile"):
            p = scenario(args.seed)
            rows = list(generate(p))
            load_cycle(Ledger(db, TENANT, "NTR-CYCLE"), p, rows)
            if args.bagged or args.action=="reconcile":
                from .bag_cycle import paired, compare
                paired(db,p["seed"])
        else:
            demo(db, TRANSFER).load_transfer(fixture_inputs(TRANSFER)[2])
            demo(db).load(fixture_inputs()[2])
        # Each run has fresh tables. Give the planner real cardinalities before FIFO joins.
        admin.execute("analyze")
        build(args.target, dsn)
        if args.action=="reconcile":
            from reconciliation.runner import run
            sys.exit(run(db, f"{args.target}-{p['seed']}"))
        if args.bagged:
            compare(db)
        elif args.action == "cycle":
            export_cycle(db, p, rows, args.target)
            report(db, cycle=True)
        elif args.action == "example":
            report(db)
        else:
            from tests.test_ledger import Acceptance
            from tests.test_cycle import CycleTests
            from tests.test_bags import BagTests
            from tests.test_reconciliation import ReconciliationTests
            ReconciliationTests.db = db
            BagTests.db = db
            Acceptance.db, Acceptance.admin, Acceptance.dsn = db, admin, dsn
            CycleTests.db = db
            suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(cls)
                                       for cls in (Acceptance,CycleTests,BagTests,ReconciliationTests))
            result = unittest.TextTestRunner(verbosity=2).run(suite)
            if not result.wasSuccessful():
                sys.exit(1)


if __name__ == "__main__":
    main()
