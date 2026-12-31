# Portfolio demo: AI Anomaly Watcher v0.1.0

## 1. Start with fictional sales

Install the package and dashboard extra following the [quick start](../README.md#quick-start). Then run:

```sh
python -m kpi_watcher.runner --demo --outbox demo-alerts.db
```

Use a fresh outbox path for the first run. The command uses default preview mode, so it does not create the database. [The captured preview](demo-preview.json) contains the actual generated evidence, using the default seed and an empty outbox.

| Metric | Verified demo result |
| --- | ---: |
| Observation days | 90 |
| Orders | 8,130 |
| Revenue | INR 32,569,973 |
| Average order value | INR 4,006.15 |
| Scanned scopes | 5 (overall + 4 regions) |
| Alerts eligible at default policy | 5 |

## 2. Investigate an exception

On 2026-02-25, North recorded **80 orders**, compared with its preceding observed-day mean of **22.61** (+253.9%). The high-severity z-score is +24.46. On 2026-02-10, West recorded **3 orders**, against a mean of **23.04** (-87.0%, z-score -6.19).

Both are fictional injected order anomalies. The detector uses the sales records, not the separate truth file. Other flags may be real statistical deviations in the simulated sample, not necessarily injected events or verified business incidents.

A manager can investigate the relevant records and business context. The agent does not invent a causal explanation.

## 3. Explore the dashboard

```sh
python -m streamlit run app.py
```

Select North, the Orders metric, and a date range containing February 25. Compare actual orders with the prior mean, then review the anomaly explanation. Repeat with West and February 10. Observe that date filtering changes the displayed period, not the previously calculated baseline.

## 4. Verify deduplication

Use the same fresh local outbox path in both commands:

```sh
python -m kpi_watcher.runner --demo --record --outbox demo-alerts.db
python -m kpi_watcher.runner --demo --record --outbox demo-alerts.db
```

| Run | Eligible | Newly recorded | Duplicates suppressed |
| --- | ---: | ---: | ---: |
| First | 5 | 5 | 0 |
| Second | 5 | 0 | 5 |

This is local recording, not email delivery. The database is ignored by Git.

## 5. Explain the design in an interview

- **Problem:** reduce manual KPI checks by finding exceptional changes.
- **Pipeline:** CSV validation, SQLite, daily SQL aggregation, prior-only rolling statistics, anomaly evidence, explanations, a dashboard and a local alert outbox.
- **Reliability:** the current date cannot leak into its baseline; invalid input rejects the batch; alert identities suppress repeats across runs.
- **Evaluation:** both injected regional order anomalies are detected in the default sample. The captured demo is not a benchmark or proof of production performance.
- **Next steps:** seasonality-aware baselines, real authorized delivery channels, deployment and access controls.
