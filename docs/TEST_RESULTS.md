# Verification record

## Phase 5 analytics

**2026-12-30 · Local synthetic data.** Began with clean `main` at reviewed `2e3650e12ad59b1b17af9607c7f44c42329b913f`. The owner accepted Phase 4. The supplied starter passed `git apply --check` and was applied once after confirming the failures below. Used no new migration and no saved dataset load. [DBeaver and recovery](PHASE_5.md) · [Model definitions](../analytics/models/analytics.yml).

### Prove the three fixes

An isolated DEV harness ran the three supplied regression methods against the unmodified checkout, then against the patched implementation. The same methods run in the explicit test suite.

| Input | Original result · 3 s | Corrected result · 2 s |
|---|---|---|
| 100 kg at ₹30/kg, two clean counts and an idle-day count | Two July 1 rows at 200 kg and ₹6,000. Missing July 2. | One row per date at 100 kg and ₹3,000. Counts C1 and C2 retained. C3 and C4 disagree on July 2, preserving the book balance and leaving the reading null. |
| Two matching feed and egg checks without corrections | Three false `GRAIN` errors | Zero. Duplicate source and correction IDs, unmatched links and uncorrected variances tested separately. Conflicts remain visible in audit. |
| Commercial output zero and positive collected output | Decimal division undefined | Commercial share 0. Undefined rates null with reasons. The extended check preserves ₹75 cost and ₹15 sales with missing selected kg. |

### Acceptance evidence

All amounts below are observed on the synthetic data. Expected totals exist only in tests and documentation. `reconciliation/analytics.py` independently rebuilds dates, aging by outstanding invoice, and all farm and shed periods using the Phase 4 source-side calculation. It checks amounts, coverage, weighted ratios, period edges, snapshots and row keys. Tests changed a cutoff quantity, a shed's bird-days and an overdue amount separately. Each identified the affected reporting grain.

| Default case | Expected | Actual |
|---|---|---|
| Dates, collected and commercial | 500 / 5,644,088 / 5,511,559 | 500 / 5,644,088 / 5,511,559 |
| Production cost, sales, egg gross profit | ₹31,708,989.01 / ₹33,277,192.97 / ₹1,568,270.28 | ₹31,708,989.01 / ₹33,277,192.97 / ₹1,568,270.28 |
| Egg storage loss | ₹66.32 | ₹66.32 |
| June → July cost per commercial egg | ₹6.323803 → ₹5.119279 | ₹6.323803 → ₹5.119279 |
| Sales increase and July closing receivable | ₹688,047.65 / ₹866,204.99 | ₹688,047.65 / ₹866,204.99 |
| June → July egg gross profit | −₹115,695.19 → ₹479,111.22 | −₹115,695.19 → ₹479,111.22 |
| Case B W1 on July 2, 3, 4 and 8 | ₹186,700 / ₹186,700 / ₹86,700 / ₹0 | Same. One ₹100,000 receipt covered two invoices. The second invoice received two allocations. |
| Exit | ₹632,555.64 clears after 13 days | May 1 → May 14. Earlier balances intact. |
| S2 April 28–29 | ₹61,738.78 each, 43 kg visible carry | Same in both histories, with hidden use unknown. |
| April 30 delivery proxy | Two shed-days on one date, ₹58,714.29 | Same. Supported kg and grams per bird null. |
| QA seed 42 | 494 dates and 5,649,755 collected | 494 dates and 5,649,755 collected. Last receipt May 8, seven days after exit. |

The direct default history passed 313,173 comparisons across 29 exercised rules with three reviews. Hidden passed 315,930 across 36 rules with 11 reviews. Visible passed 315,988 across 34 rules with five reviews. **Zero errors in each history.** The original count shortages, ready-feed stock and unsupported equipment or delivery evidence remain review items. July detailed balances reconciled to eight open invoices, ₹631,614.66 current and ₹234,590.33 overdue. The July sales and receipt bridge had zero difference.

### Run record

Wall seconds on the Mac, rounded per invocation. Some independent runs overlapped. Python commands use `.dev/bin/python`. The `--target` runs create disposable clusters. The saved checks use `farm_reader`. No check combined the three alternative histories.

| Command or check | Seconds | Outcome |
|---|---:|---|
| Before changes, `./run db status`, `./run db check`, `./run reconcile --saved` and reader source inspection | status <1, 10, 5, 3 | Running and read-only. Three histories, 32 source tables, 23 report views. |
| `./run example` | 2 | Independent fixtures unchanged. |
| `./run test` and `./run test --target qa` | 5 / 6 | 74 tests on each, all 62 supplied expectations retained. Each build included 30 views and 15 dbt checks. |
| `./run cycle` and `./run cycle --target qa` | 47 / 47 | Both full regular cycles passed. |
| `tests/verify_export.py` | <1 | 500 closes, 720 invoices, five grades. Same SHA-256 as before Phase 5, `d51e8ad2ea70bef6806dcabcb95ad138991a49486109281dfcf05df7d11edb49`. |
| `./run cycle --bagged` with DEV and `--target qa` | 167 / 167 | Both paired comparisons passed. |
| `-m tests.verify_phase4 --target dev` and `--target qa` | 168 / 168 | Eight prior worksheet queries, reader view security, original values and new period checks passed. |
| `./run reconcile --seed 42 --target qa` and `-m tests.verify_phase5 --check-seed-42` | 161 + <1 | Shorter payment tail, all three histories passed. |
| `-m tests.verify_phase5 --target dev` and `--target qa` | 230 / 231 | Two builds on the same data per target. The ten worksheet result sets and all generated audit artifacts matched between builds. |
| `./run reconcile --target dev` and `--target qa` | 158 / 158 | Final artifacts byte-identical between targets. |
| Saved `./run db build`, repeat source inspection, `./run db check` | 57 + 3 + 10 | 30 views and 15 dbt tests passed. Read-only restrictions intact. All 32 original per-farm table counts and fingerprints including audit timestamps matched. All three histories retained their original totals. See [Phase 4 counts](#before-and-after). |
| `./run reconcile --saved` | 7 | All result files byte-identical to both final disposable targets. Daily and invoice CSVs unchanged from the pre-build baseline. Same reviews with the feed count table name added to its source reference. |
| `-m tests.verify_phase5` | 6 | All ten statements as `farm_reader` returned 2, 1, 2, 8, 1, 3, 6, 1, 14 and 0 rows. |
| `-m tests.verify_phase4`, `-m tests.verify_bags`, `sql/02_agreement_to_profit.sql`, `-m tests.verify_devdb` | 3 / 20 / <1 / 20 | All earlier reader checks passed, including the five agreement queries (1, 2, 3, 2, 1 rows) and all 500 × 40 daily CSV values. |

**Other development failures fixed before saved build.** A dbt compile exposed the missing `ops.disposition` source declaration, corrected without DDL. Two added test cases initially assumed the calendar ended at the last due date and tried to add a null quantity via Python Counter. The source includes a service period through July 31 even though actual collections ended July 8. The revised checks preserve both dates and set a true null. All reruns passed.

Other cases covered ISO week/year, leap day, calendar gaps, changed and overlapping terms, immutable invoice prices, no activity, unapplied receipts, missing shed evidence, a revised charge, repeated IDs across farms and tenants, and weighted cost versus the mean of daily rates. The independent checks use exact amounts and six-decimal display ratios. The dbt overlap and unapplied receipt checks flag ambiguity for review. They do not change source records.

No required automated check remains unrun. The server was already running. No restart, reseed, production action, commit or push. Owner review in DBeaver is pending.

## Phase 4 reconciliation

**December 29, 2026 · Local synthetic data only.** Owner confirmed Phase 3.1 review and authorized Phase 4. Started clean on `main` at `098af5d`, including `9073289`. The saved `layer_dev` was running. Initial `./run db status` and `./run db check` succeeded. Reader inspection used `farm_reader` with read-only mode on. Default scenario seed 20271223, organization `ORG-DEMO`, January 1, 2027 through May 14, 2028. Both alternative histories already existed. The direct history was checked first. [Worked amounts and assumptions](PHASE_4.md) · [Run these queries](../sql/04_reconciliation.sql)

### Before and after

| History | Pre-build production → actual | Egg gross profit before → actual | Checks | Rules with zero failures / exercised | Reviews |
|---|---:|---:|---:|---:|---:|
| NTR-CYCLE | ₹31,708,989.01 → ₹31,708,989.01 | ₹1,568,270.28 → ₹1,568,270.28 | 162,770 | 25 / 25 | 3 |
| NTR-BAGS-HIDDEN | ₹31,712,795.36 → ₹31,712,795.36 | ₹1,564,463.93 → ₹1,564,463.93 | 165,527 | 32 / 32 | 11 |
| NTR-BAGS-VISIBLE | ₹31,712,795.36 → ₹31,712,795.36 | ₹1,564,463.93 → ₹1,564,463.93 | 165,585 | 30 / 30 | 5 |

Each history separately retained **500 dates, 5,644,088 collected eggs, ₹33,277,192.97 sales and ₹632,555.64 unpaid at exit**. Each cleared 13 days later to ₹0. The new checks found zero errors. Review rows are counted separately from failures. The original flags are −7 kg of feed and −13 eggs on July 6, 2027 plus 197 kg of ready feed carried at ₹6,697.49. Both bag histories add two April 30 delivery-only flags. Hidden adds four load-only charges and two unresolved equipment balances. No physical quantity was inferred from a proxy.

The original 21 `report` views were `dim_grade`, `fct_bird_close`, `fct_bird_daily`, `fct_buyer_close`, `fct_cost_pool`, `fct_feed_carry`, `fct_feed_daily`, `fct_feed_ledger`, `fct_feed_lot_day`, `fct_fifo`, `fct_invoice`, `fct_layer`, `fct_mill`, `fct_shed_cost`, `fct_stock`, `mart_cycle_daily`, `mart_daily`, `mart_feed_period`, `mart_period`, `stg_feed_revision` and `stg_movement`. Added `mart_feed_shed_daily` and `mart_feed_stock_daily`. All 23 enforce `security_invoker`. No migration changed.

**Operational rows per farm.** A single number applies to each history independently. Triples follow direct / hidden / visible order. The reader compared per-farm row counts and order-independent fingerprints of complete stored rows including audit timestamps across all 32 tables. All counts and fingerprints matched before and after. The repeat inspection took 49 seconds.

| Tables in `ops` | Counts in listed order |
|---|---|
| farm, flock, grade, bird_count, bird_event, bird_line | 1, 1, 5, 0, 600, 844 |
| shed, cycle_day, flock_release, cost_pool | 4/5/5, 500, 720, 360 |
| collection, collection_line, disposition, egg_count | 1,440, 7,200, 1,081, 1 |
| expense, expense_split, agreement, quote | 1,972, 3,412, 1, 360 |
| dispatch, invoice, receipt, allocation | 720, 720, 629, 812 |
| feed_move, feed_purchase, issue_evidence | 1181/1208/1212, 86/89/89, 970/964/964 |
| feed_event, feed_revision, feed_recipe, feed_lot, feed_origin | 0/16/20, 0/6/6, 0/1/1, 0/5/5, 0/8/16 |
| feed_count, mill_batch | 1, 62 |

### Commands and elapsed time

Wall seconds per invocation on the Mac, rounded to whole seconds. DEV and QA refer to separate disposable PostgreSQL databases unless labelled saved. Some runs overlapped. Setup, queries and Python checks are included. Python commands use `.dev/bin/python`.

| Command | Seconds | Evidence |
|---|---:|---|
| Pre-build `./run db check` and reader baseline | 10 + 49 | Role, histories, source counts, fingerprints and totals. Status checked separately. |
| `./run example` | 3 | Two independent fixtures. |
| `./run test` and `./run test --target qa` | 5 / 5 | 63 Python tests per target, including the original 62 supplied expectations across Cases A and B. 23 views and 12 dbt tests per build. |
| `./run cycle` and `./run cycle --target qa` | 44 / 43 | Same archive as before Phase 4. |
| `tests/verify_export.py` | <1 | 500 closes, 720 invoices, five grades and byte-identical ZIPs. SHA-256 `d51e8ad2ea70bef6806dcabcb95ad138991a49486109281dfcf05df7d11edb49`. |
| `./run cycle --bagged` and `./run cycle --bagged --target qa` | 144 / 151 | Both paired comparisons passed. |
| `./run reconcile --target dev` and `./run reconcile --target qa` | 145 / 145 | Default seed. All three histories passed on both targets. |
| `./run reconcile --seed 42 --target qa` | 147 | 5,649,755 collected eggs per independent history. Zero failures on a second seed. |
| Final full isolated DEV / QA with worksheet | 151 / 149 | Local harness ran the build, `reconciliation.runner.run`, `tests.verify_phase4.acceptance` and `worksheet`. Reproduce with `-m tests.verify_phase4 --target dev` or `--target qa`. Byte-identical final artifacts between targets. |
| Saved `./run db build` and `./run db check` | 47 + 10 | Successful build, same reader restrictions and original totals. |
| `./run reconcile --saved` | 5 | All result files byte-identical to final isolated DEV. |
| `-m tests.verify_phase4` | 3 | Reader checked all eight statements, row counts 3, 6, 6, 2, 16, 8, 14, 9 and all three period selectors. |
| `-m tests.verify_devdb` | 20 | All eight sale worksheet statements and all 500 × 40 daily cells matched. |
| `-m tests.verify_bags` | 21 | Both original statements and the three histories reconciled. |

**Fault detection.** A missing S2 issue while S3 reported triggered `FEED` and a blank farm use and production cost. A duplicate joined row triggered `GRAIN`. One paise on a FIFO slice triggered `FIFO`. A broken bird transfer triggered `TRANSFER`. A changed bank value date triggered `CASH`. Tests also rejected an empty history and omitted rule. Reposting identical business keys in the same isolated database preserved counts, values, balances and allocations. Existing tests covered late revision, repeated retry versus a second valid trip, unbalanced feed transfer, expense true-up and tenant access including both new views.

**Development failure and correction.** The first expanded DEV test run failed one of 63 checks in 5 seconds. A day inside the active bag interval had an explicit incomplete observation. The corrected fixture also places an occupied day beyond the final event to test a genuinely absent record. Both targets then passed. The original 54-test suite, exploratory full snapshot and repeated seed run also passed. No required check remains unrun. Skipped `db start` because the server was already running and `db bags` because both histories existed. No migration, restoration, new database load into saved DEV, commit or push.

## Batch identifier compatibility

**2026-12-29 · Documentation review.** Exercised the existing `farm.bags.submit` path in a disposable `farm.local.sandbox("dev")` using the [worked example](BATCH_BARCODES.md#worked-example). The two runs drew from the same two ingredient lots. The two-lot transfer posted four distinct legs. Its identical retry kept the shed at 52.5 kg. The second trip posted two more legs, bringing S2 to 60 kg. Both transfers conserved value. Changing the second trip under the same ID was rejected. Attempting 25 + 26 kg against 50.5 kg left the balances unchanged. Use remained unknown and the basis was `delivery_proxy`.

The check used manual event records only. Scanner operation, label printing and concurrent device submissions remain future checks. No pipeline changes or full regression rerun were needed for this documentation update.

## Phase 3.1 bagged feed

**2026-12-29 · Seed 20271223.** Reference values are confined to the tests and this evidence. The original two acceptance cases and full cycle remained independent. All five requested groups ran against actual PostgreSQL records and reporting views.

| Check | Expected | Observed |
|---|---|---|
| Actual traced mill draws | ₹81,120 for 2,940 kg, 58 × 50 kg and 40 kg loose | ₹81,120, 2,940 kg, 58 bags and 40 loose. A new formula and purchase preserved the old run. |
| Explicitly mixed raw stock | ₹22/kg input, ₹82,320 output, ₹28/kg | ₹22, ₹82,320 and ₹28. Both possible origin lots retained. |
| Delivery only | 1,000 kg, ₹29,600 unchanged inventory, unknown close and use | 1,000 kg and ₹29,600 transferred. No issue or recorded use. Both fields null. |
| Two P or two M bags left | 900 kg, ₹26,400 or ₹26,800 traced | 900 kg in each. ₹26,400 with P left, ₹26,800 with M left. |
| Same close under pooled valuation | ₹26,640 either way | ₹26,640 with either pair. Unlabelled stock kept no physical split. Traced cost unknown. |
| Next day, two P bags | 100 kg and ₹3,200, two days ₹29,600 | 100 kg, ₹3,200, ₹29,600 total at ₹29.60/kg. No verified use. |
| Equipment at ₹30/kg | 850 kg, ₹25,500 and ₹1,500 carried | 850 kg at ₹25,500. Next opening 50 kg and ₹1,500. |
| Partial bag with a second size | 35 kg out of 50, 15 loose, two untouched 25 kg bags | 35 loaded. 15 loose carried with two 25 kg bags. No remaining full 50 kg bag. |
| Control cases | Block unknown pack weight, overdraft, tenant breach and conflicting retry. Accept two genuine trips. | Passed. Replayed ID gave one transfer. Two distinct IDs moved 160 kg. Return, second shed, reversal, change of flock and missing label were exercised. |
| Later count and interval | Replace proxy once. Keep missing daily distribution unknown. | ₹29,600 → ₹26,400 once. Separate two-day gap reconciled to 900 kg, ₹26,400 without a last-day charge. |

- `./run example`, `./run test` and `./run test --target qa` each built 21 views and passed 12 dbt checks. Each test suite passed **54 Python tests** including the original 35. The two-day example still gave ₹1,63,760 cost and ₹24,404 gross profit. Covered meter priority, losses, signed load discrepancies, direct issue flags, zero kg and deferred database guards.
- Before editing, `./run cycle --seed 20271223` and `./run cycle --target qa` each passed the original 11 dbt checks. Final runs passed 12. An intermediate QA export picked up three extra report fields while the exporter was running. Fresh runs with the 40-column compatibility list restored byte equality. `.dev/bin/python tests/verify_export.py` checked 500 days, 720 invoices and five grades. The before/after ZIP SHA-256 was `d51e8ad2ea70bef6806dcabcb95ad138991a49486109281dfcf05df7d11edb49`.
- `./run cycle --bagged` and `./run cycle --bagged --target qa` ran paired 500-day histories. The final QA rerun also included the unused fourth layer location. Both bagged histories produced 56,44,088 eggs, ₹3,17,12,795.36 production cost and ₹3,32,77,192.97 sales. Hidden use was null. Visible hopper checks shifted ₹2,547.30 one day later. [Daily amounts](BAGGED_FEED.md#what-changes-in-cost-per-egg).
- `./run db bags` including a repeat, `./run db build`, `.dev/bin/python -m tests.verify_devdb` and `.dev/bin/python -m tests.verify_bags` passed. The original eight queries and 500 × 40 fields matched. The two new read-only statements returned four S2 rows and one mill trace with three receipt lines. Shed and mill differences were zero.
- Final reader check matched all 56 table and view names to the guide. All 846 original shed-days retain explicit direct simulation evidence. Each comparison has 840 direct shed-days, four load or balance days and two delivery-only days. The nine QA comparison rows matched saved DEV. S2 on April 30 shows ₹29,357.14 provisional with both load and use null.
- `.dev/bin/python -m tests.verify_bag_backup` restored the pre-upgrade dump to disposable QA. The first slow query without statistics was cancelled. With `ANALYZE` the restored reader returned 500 dates, 56,44,088 eggs and ₹3,32,77,192.97 sales. No production or database cutover was run. Physical hopper operation, weights and field translations still need on-farm checks.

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
