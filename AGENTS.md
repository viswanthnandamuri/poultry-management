# Working on the NTR layer farm

Read [PROGRESS.md](PROGRESS.md) first for the current milestone and restart point. [Poultry_Farm_Initialization.md](Poultry_Farm_Initialization.md) is the governing project brief. Use [business rules](docs/BUSINESS_RULES.md), [dated decisions](DECISIONS.md) and [test evidence](docs/TEST_RESULTS.md) to carry context across sessions. Inspect the working tree and preserve existing work.

- Prioritize a traceable physical and financial close. Explain decisions through consequences for birds, feed, eggs, cash and profit. Challenge assumptions that affect those numbers. Keep owner facts separate from proposals and synthetic choices.
- Work locally in Python, PostgreSQL migrations and dbt Core. Keep organization and farm in keys and joins. Use Asia/Kolkata business dates, explicit source IDs and units, integer paise or exact decimals. Separate grains before aggregating. Preserve posted history and original prices.
- Treat the two supplied cases as independent. Only metadata and the relevant inputs enter calculations. Keep expected fields in tests. No real customer records, credentials, paid infrastructure, external uploads or public services during initialization. Defer UI and live invoicing.
- Run `./run example` and `./run test` for pipeline changes. Verify `./run test --target qa` before marking a milestone complete. Use [README.md](README.md) for setup. Never label an unrun check as passing.
- Append dated decisions with reasons, trade-offs and confirmation status. Update rules and the test record when behavior changes. Leave a short progress entry with commands, results, open issues and the next runnable task for a phone session. Keep any later owner decisions unless explicitly changed.
