# Verification record

## DBeaver guide · 2026-12-27

- Matched the [database guide](DATABASE_GUIDE.md) to PostgreSQL `information_schema.tables` and direct row counts as `farm_reader` in the saved `layer_dev` cycle. All 26 tables and 19 views in `ops` and `report` matched exactly once.
- Ran all five [agreement worksheet](../sql/02_agreement_to_profit.sql) statements as the reader. They returned 1, 2, 3, 2 and 1 rows. For `W-2027-07-05`, 7,707 eggs × ₹5.73 matched the ₹44,161.11 bill. Cost was ₹39,700.65 and gross profit ₹4,460.46. Changing the payment cutoff from July 12 to July 13 reduced outstanding from ₹44,161.11 to zero.
- Checked the July 6 two-date pickup against `report.fct_invoice`. The two cost rows total ₹75,711.00. The separate 13-egg loss cost ₹66.32, equal to period production cost less cost sold. These were read-only documentation checks on the synthetic cycle.

## Milestones 2 and 3 · 2026-12-23

**All 62 supplied expected values now match.** The former cost fixture is gone. Case A uses an independent farm key. Case B explicitly starts with its own later opening. The full-cycle generator has its own configuration and checks.

| Run | Actual outcome |
|---|---|
| `./run example` | Both cases, 16 dbt views, 11 dbt checks passed |
| `./run test`, `./run test --target qa` | 35 Python tests and 11 dbt checks passed in each environment |
| `./run cycle`, `./run cycle --target qa` | Two independent full runs, each with 16 views and 11 passing dbt checks |
| `.dev/bin/python tests/verify_export.py` | ZIPs byte-identical. Independently verified 500 daily closes, 720 invoices and 5 grades |

The example builds the views over A and B. The cycle commands exercise the daily checks on all 500 dates. Python tests also replay a shorter scenario twice into the same database. They reject defective copies without polluting the valid history. Additional controls include mixed cohorts, transfer imbalance, mass mismatch, over-issue, revised purchase prices, uneven bird-days, incomplete sessions, zero output, capped release, count corrections, late bills and tenant isolation.

### Calculated versus expected

| Measure | Actual | Expected |
|---|---:|---:|
| Case A birds by S1, S2, S3, S4 | 0 / 9,900 / 9,900 / 0 | 0 / 9,900 / 9,900 / 0 |
| Birds and flocks | 19,800 and 1 | 19,800 and 1 |
| Pool in S2 and S3, each | ₹19,80,000 | ₹19,80,000 |
| Pool in S1 and S4, each | ₹0 | ₹0 |
| Transfer income and expense | ₹0 and ₹0 | ₹0 and ₹0 |
| Case B raw A weighted average | ₹22/kg | ₹22/kg |
| Mill output value and cost | ₹82,320 at ₹28/kg | ₹82,320 at ₹28/kg |
| Two-day feed consumption value | ₹1,20,000 | ₹1,20,000 |
| Closing kg, raw A / raw B / ready / milled | 2,200 / 300 / 500 / 940 | 2,200 / 300 / 500 / 940 |
| Closing feed value | ₹1,00,320 | ₹1,00,320 |
| Remaining flock pool | ₹36,08,000 | ₹36,08,000 |
| July 1 calculated production cost | ₹80,600 | ₹80,600 |
| July 2 calculated production cost | ₹83,160 | ₹83,160 |

The mill used 3,000 kg and lost 60 kg. ₹78,000 of ingredients plus ₹4,320 of conversion cost funded 2,940 usable kg. Each day consumed ₹60,000 of feed. Add ₹8,600 per service day and ₹1,000 of supplies, then ₹2,560 of extra labour on July 2 only. Operating costs were ₹69,600 and ₹72,160. The release of ₹11,000 per day brought both to the independently checked totals. The prior egg, invoice, receipt and gross profit results below remain unchanged.

### Default synthetic cycle · seed 20271223

| Ledger | Verified close |
|---|---|
| Birds | 20,000 arrived, 1,100 died, 18,900 sold, 0 remaining |
| Feed mass | 9,17,567 kg received less 15,871 kg mill loss, 8,91,114 kg consumed and 7 kg shortage leaves 10,575 kg |
| Feed value | ₹2,52,84,528.50 purchased + ₹11,10,810.40 conversion − ₹2,60,92,989.01 consumed − ₹206.43 shortage = ₹3,02,143.46 |
| Rearing | ₹62,38,413.17 accumulated and fully released |
| Eggs | 56,44,088 collected, 55,11,559 eligible, 55,11,546 sold, 13 storage losses, 0 remaining |
| Production | ₹3,17,08,989.01 equals ₹3,17,08,922.69 sold cost plus ₹66.32 storage loss |
| Egg receipts | ₹17,03,077.04 cash + ₹3,15,74,115.93 bank = ₹3,32,77,192.97 sales, final receivable ₹0 |
| Egg gross profit | ₹15,68,270.28 before separately disclosed shortages. Spent-hen income of ₹23,62,500 is separate. |

The [cycle walkthrough](CYCLE.md) explains timing, stock valuation and the residual ready feed. This is reconciliation evidence for generated data.

---

## Historical milestone 1 test record · 2026-12-21

**Passed locally in DEV and QA.** The data describes July 2027 and is entirely synthetic. PostgreSQL 16.2, Python 3.12.16, dbt Core 1.12.0 and dbt-postgres 1.10.2 on macOS arm64.

| Command run | Actual result |
|---|---|
| `./run example` | Built 9 views, passed 5 dbt checks and printed the DEV reconciliation |
| `./run test` | DEV passed 22 Python integration tests and 5 dbt checks |
| `./run test --target qa` | QA passed the same 22 integration tests and 5 dbt checks |

Matched **40 of 40 in-scope Case B fields**. These cover 18 daily measures, 9 wholesale invoice measures, 4 balances and 9 period measures. The production costs are passed through from the separate test input. Case A, nine feed fields and the remaining flock pool were excluded pending milestone 2.

## Actual and expected

Amounts in INR. Each pair shows actual / expected. The expected numbers come from the supplied JSON and worked example.

| Metric | July 1 | July 2 |
|---|---:|---:|
| Collected | 16,200 / 16,200 | 15,200 / 15,200 |
| Eligible | 16,120 / 16,120 | 15,120 / 15,120 |
| Temporary cost | 80,600 / 80,600 | 83,160 / 83,160 |
| Cost per eligible egg | 5.00 / 5.00 | 5.50 / 5.50 |
| Closing regular eggs | 4,000 / 4,000 | 0 / 0 |
| Closing egg value | 20,000 / 20,000 | 0 / 0 |
| W1 price, paise per egg | 590 / 590 | 610 / 610 |
| W1 invoice | 70,800 / 70,800 | 115,900 / 115,900 |
| W1 due day | Jul 8 / Jul 8 | Jul 9 / Jul 9 |
| Walk-in invoice | 720 / 720 | 744 / 744 |
| Net sales | 71,520 / 71,520 | 116,644 / 116,644 |
| Cost sold | 60,600 / 60,600 | 103,160 / 103,160 |
| Gross profit | 10,920 / 10,920 | 13,484 / 13,484 |

| Period or settlement metric | Actual | Expected |
|---|---:|---:|
| Collected eggs | 31,400 | 31,400 |
| Commercial eggs | 31,240 | 31,240 |
| Production cost | 163,760 | 163,760 |
| Cost per eligible egg | 5.241997 | 5.241997 |
| Cost per collected egg | 5.215287 | 5.215287 |
| Net sales | 188,164 | 188,164 |
| Gross profit | 24,404 | 24,404 |
| Cash receipts | 1,464 | 1,464 |
| Bank receipts | 186,700 | 186,700 |
| W1 balance, July 1 | 70,800 | 70,800 |
| W1 balance, July 2 | 186,700 | 186,700 |
| W1 balance, July 4 | 86,700 | 86,700 |
| W1 balance, July 8 | 0 | 0 |

**Physical proof.** Eight collections gave 31,400 eggs. The four invoices sold 31,000 regular and 240 large eggs. Gifts accounted for 120 small eggs and rejection accounted for 40 broken eggs. All grades ended at zero.

**Value proof.** July 1 carried ₹20,000 forward. On July 2, ₹20,000 + ₹83,160 = ₹103,160 charged to sales. W1-2 used 4,000 older eggs at ₹20,000 cost and ₹24,400 revenue, matching all three expected figures. The bank receipt on July 4 allocated ₹70,800 to W1-1 and ₹29,200 to W1-2. July 8 settled the remaining ₹86,700. Cash plus bank equalled ₹188,164 without a second sale.

## Controls exercised

- Replayed into the same database. Every operational row and report view stayed identical, including 4 invoices, 4 receipts and 5 allocations. Removed the expected section in a test and reloaded successfully.
- Rejected conflicting retries, duplicate slots, missing sessions, missing grade counts, unclassified double-yolk output, missing rejection and fractional tray entry. Invalid batches rolled back.
- Rejected a missing quote and expired agreement. A later ₹880 per 100 quote revision left the original invoices unchanged. Direct invoice updates were denied.
- Rejected a one-egg oversell. At 14:00 on July 1, 9,100 was possible and 12,000 failed. An extra paise of production cost reconciled exactly.
- Checked partial payment, overpayment and unbalanced allocations. Two authenticated tenants used matching farm and invoice keys with different settlement totals. Both raw records and report views stayed isolated. Cross-organization insertion failed.
- dbt verified physical balances, issue coverage, value rollforward, invoice terms and receipt conservation. Live profitability, scale and production readiness remain unverified.

## Persistent DEV and DBeaver · 2026-12-23

- Initialized the dedicated local cluster, applied three migrations and ran 16 dbt models and 11 checks. Repeating setup retained the loaded cycle. A stop, start and reconnect preserved the totals.
- Verified the saved DBeaver 26.3.1 profile and active PostgreSQL main, metadata and SQL editor sessions as `farm_reader`. The same PgPass login read 720 invoices. There are 26 source tables, 3 operational views and 16 reporting views.
- Checked that the reader lacks table write grants and cannot see a second dummy organization in a rolled-back test. PostgreSQL denied TCP connections for both private roles.
- Ran `.dev/bin/python -m tests.verify_devdb` as the reader. The eight [worksheet queries](../sql/01_follow_an_egg_sale.sql) returned 3, 4, 11, 1, 2, 3, 1 and 3 rows. All 500 dates × 40 columns matched `daily.csv`. July 5 yielded 16,714 regular eggs, a 7,707-egg wholesale pickup and a ₹44,161.11 invoice.
- Re-ran `./run example`, `./run test` and `./run test --target qa`. Each build passed 11 dbt checks. Both suites passed 35 Python tests. The new server remained separate throughout.
