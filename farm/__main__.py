import argparse
import sys
import unittest
from decimal import Decimal

from .load import demo, inputs
from .local import DATABASES, build, sandbox


def report(db):
    print("Synthetic Case B · INR · interim production costs · Asia/Kolkata")
    for relation, columns, order in [
        ("mart_daily", "day all_eggs commercial_eggs production_cost_inr ending_regular_eggs "
                       "ending_egg_value_inr sales_inr cost_of_eggs_sold_inr gross_profit_inr", "day"),
        ("fct_invoice", "invoice_id day eggs price_paise_per_egg invoice_inr due_day prior_day_eggs "
                        "prior_day_cost_inr prior_day_sales_inr", "day, invoice_id"),
        ("fct_buyer_close", "buyer day outstanding_inr", "buyer, day"),
        ("mart_period", "all_eggs commercial_eggs production_cost_inr cost_per_commercial_egg_inr_6dp "
                        "cost_per_collected_egg_inr_6dp sales_inr gross_profit_inr cash_sales_collected_inr "
                        "bank_collections_inr", "farm_id"),
    ]:
        print("\n" + " | ".join(columns.split()))
        for row in db.execute(f"select * from report.{relation} order by {order}"):
            print(" | ".join(format(row[c].normalize(), "f") if isinstance(row[c], Decimal)
                             else str(row[c]) for c in columns.split()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["example", "test"])
    parser.add_argument("--target", choices=DATABASES, default="dev")
    args = parser.parse_args()
    with sandbox(args.target) as (db, admin, dsn):
        demo(db).load(*inputs())
        build(args.target, dsn)
        if args.action == "example":
            report(db)
        else:
            from tests.test_ledger import Acceptance
            Acceptance.db, Acceptance.admin, Acceptance.dsn = db, admin, dsn
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(Acceptance)
            result = unittest.TextTestRunner(verbosity=2).run(suite)
            if not result.wasSuccessful():
                sys.exit(1)


if __name__ == "__main__":
    main()
