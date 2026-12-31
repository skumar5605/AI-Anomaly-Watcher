# 15-day development plan

One tested, meaningful development increment per day. Do not implement future milestones early.

| Day | Milestone |
| --- | --- |
| 1 | Project scope, structure and reproducible Python setup |
| 2 | Synthetic retail dataset generator, including known injected anomalies |
| 3 | CSV ingestion and data schema validation |
| 4 | Data quality checks and SQLite storage |
| 5 | SQL/Pandas daily KPI aggregation (revenue, orders, average order value) |
| 6 | Rolling historical baseline with no future-data leakage |
| 7 | Statistical anomaly detection and unit tests |
| 8 | Severity classification and threshold configuration |
| 9 | Region and product-category contribution analysis |
| 10 | Evidence-grounded explanation generation, offline first |
| 11 | Optional LLM integration with safe fallback and structured output |
| 12 | Streamlit dashboard and trend charts |
| 13 | Alert generation and deduplication; local dry-run by default |
| 14 | End-to-end monitoring runner, scheduling example and integration tests |
| 15 | Documentation, demo, final QA, and release |

## Progress log

- Day 1: Defined project scope and initialized the Python package and Git ignore rules. No anomaly logic yet.

- Day 2 (2026-12-17): Added seeded retail order generator, separate anomaly ground truth and CSV CLI. Default run produced 8,130 orders; five unittest cases passed (reproducibility, integrity, injected events, CSV output, minimum range). Assumes one category per order and integer INR prices; simulated events are not exhaustive anomaly labels. Ingestion and detection remain unimplemented.

- Day 3 (2026-12-18): Added strict CSV ingestion with typed Sale records, exact seven-column schema, ISO dates, integer amounts and row-specific errors. Four new unittest cases passed locally using a standalone module import; full repository suite not rerun. Duplicate detection, revenue reconciliation and SQLite storage remain for Day 4.

- Day 4 (2026-12-19): Added SQLite storage with duplicate-ID and revenue checks, atomic batches, identical replay handling and conflict rejection. Five storage unit tests passed locally against the reproduced Sale dataclass; full repository suite and CSV-to-database integration were not run. Storage assumes typed records from ingestion, one category per order, and a single order ID namespace. KPI aggregation remains for Day 5.

- Day 5 (2026-12-21; completed after the original Dec 20 target): Added read-only SQL daily revenue, order count and unrounded average order value aggregation with an optional region filter, typed Pandas output and declared Pandas dependency. All 19 repository unittest cases passed, including five new KPI tests and the complete synthetic CSV-to-SQLite-to-KPI integration. Verified 90 dates, 8,130 orders, INR 32,569,973 total revenue and both injected regional counts. Missing dates are omitted rather than interpreted as zero; one stored row represents one order. Rolling baselines remain for Day 6.

- Day 6 (2026-12-21; requested manually): Added trailing calendar-window KPI baselines, excluding the evaluation date and all future values. Defaults: 28 calendar days, at least 14 observed days, sample standard deviation. All 26 repository tests passed (seven new baseline tests, including integration with synthetic CSV/SQLite and leakage regression). West's injected 3-order day had a prior mean of 23.04; North's 80-order day had a prior mean of 22.61. Missing dates are not treated as zero. Weekday seasonality and historical anomaly contamination are not yet adjusted; no anomalies are classified until Day 7.

- Day 7 (2026-12-22): Added statistical screening for all three KPIs with a fixed absolute z-score threshold of 3, explicit spike/drop/normal/insufficient-history statuses, and a constant-history rule. Added five unit tests. Local checkout failed due to DNS resolution; tests were not executed in this run. Zero-variance changes are flagged without a z-score; seasonality and historical outliers remain limitations. Severity and configurable thresholds remain for Day 8.

- Day 8 (2026-12-24): Added validated configurable low/medium/high z-score thresholds and severity labels, with unrated constant-history anomalies and unscored warmup. Four new tests written; local execution not performed in this run. Day 7 tests also remain unverified. Severity is statistical rather than financial. Contribution analysis remains for Day 9.

- Day 9 (2026-12-25): Added read-only regional and category contribution analysis for additive revenue and order KPIs, ranked by absolute delta against shared prior observed dates. Three unit tests written. Local Git checkout failed due to DNS resolution; test execution remains unverified, including Day 7 and 8. Assumes complete coverage on observed dates; average order value attribution is not supported. Explanations remain for Day 10.

- Day 10 (2026-12-26): Added deterministic offline explanations of detector evidence, including warmup and constant-history handling, optional reconciled additive segment evidence and explicit noncausal wording. Four unit tests written; execution not performed in this run. Segment provenance must be ensured by caller; reconciliation alone is not proof of matching scope. LLM integration remains for Day 11.

- Day 11 (2026-12-27): Added opt-in local Ollama adapter and structured explanation output. Model selects only an allowlisted heading; deterministic evidence remains unchanged. Invalid responses and service failures fall back offline. Five unit tests written, including mocked HTTP; test execution not performed in this run. No live model call made. Days 7–11 tests remain unverified. UI remains for Day 12.

- Day 12 (2026-12-28): Added a local Streamlit/Plotly dashboard with seeded demo or validated CSV input, overall and regional KPIs, date and metric filters, actual-versus-prior-mean trend charts, anomaly markers, severity-filtered review and deterministic explanations. Date filtering happens after full-history detection. Overall additive signals include reconciled regional contributions; AOV and regional signals show detector evidence only. Executed all 54 repository tests successfully (including 47 existing, five dashboard data tests and two Streamlit AppTest integration cases); the previously unverified Days 7–11 tests now pass. Tested with Streamlit 1.69.0 and Plotly 6.9.0; no browser visual inspection or production deployment performed. Local uploads are limited to 10 MB; charts connect observed dates and no missing day is imputed. Alerts remain for Day 13.

- Day 13 (2026-12-30; manually requested after the Dec 29 target): Added deterministic alert messages from detector evidence, medium/high and optional unrated severity filtering, stable dataset/scope/date/metric identities, read-only dry-run preview and an explicitly enabled transactional SQLite outbox. Ten new tests passed, including demo spike/drop evidence, stable identity, null z-score for constant history, replay, concurrent recording and rollback. Full suite ran 64 tests: 62 passed, two optional UI tests skipped because the dashboard packages could not be downloaded in this environment (both passed at Day 12). Seeded data produced five eligible alerts across all scopes; a repeat recording added zero and suppressed five duplicates. No external notifications are sent; the first recorded payload persists across corrections, and preview does not reserve IDs. End-to-end scheduled execution remains for Day 14.

- Day 14 (2026-12-30): Added a complete snapshot monitoring CLI with synthetic demo or validated CSV, overall/regional scanning, JSON output, optional alert-date filtering after full-history scoring, and explicit local recording with persistent deduplication. Added five integration tests and a local cron example. Git CLI checkout failed due to DNS resolution; tests were not executed in this run. Scheduling is documented, not installed; input must contain full history, and external delivery is not supported. Final QA remains for Day 15.

- Day 15 (2026-12-31): Finalized v0.1.0 with strict CLI date format, friendly error exits, installed command entry point, log ignore rule, quick-start and architecture documentation, release notes, a repeatable demo walkthrough and captured JSON preview. Added three CLI regression tests. All 72 tests passed (including Day 14's five previously unverified tests, two Streamlit AppTest tests, and the three new tests). Verified five eligible synthetic alerts, five first-time local records and five suppressed on replay, with no preview database created. Live Ollama, external notification delivery, public deployment and installed scheduling remain outside this local prototype.

## Daily acceptance rules

- Complete only the next unfinished milestone.
- Add or update tests and run them where practical.
- Update this progress log with the actual work, test results, and limitations.
- Commit only meaningful source changes. Never backdate commits or create empty contribution commits.
- Push to the designated repository only after verifying the remote and authorization.
- Never include secret keys, customer information or machine-specific credentials.
