# Milestone 1 test record · 2026-12-21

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
