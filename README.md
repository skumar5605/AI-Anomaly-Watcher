# AI Anomaly Watcher

A portfolio project for data analysts: monitor business metrics, detect unusual changes, explain the evidence behind them, and alert stakeholders.

## Business problem

A manager should not need to open a dashboard every morning to discover that revenue, order counts, or average order value have changed unexpectedly. This watcher will turn sales data into an actionable exception report.

## How it works

1. Ingest daily retail sales data.
2. Validate the data and calculate daily KPIs.
3. Compare each metric with a historical baseline and identify anomalies.
4. Identify contributing regions and product categories.
5. Produce evidence-grounded explanations, with an optional language model.
6. Display results and preview or record deduplicated alerts in a local SQLite outbox.

## Technology

Python, Pandas, SQLite, statistical anomaly detection, Streamlit, Plotly, unittest, and an optional local LLM.
The project uses a reproducible synthetic retail dataset; no real customer data is required.

## Development status

**v0.1.0 — all 15 development milestones complete.** 72 automated tests pass, including two Streamlit interface tests and the final command-line integration checks. This is a local portfolio prototype, not a deployed or production notification service.

## Quick start

Use Python 3.11 or later. From a terminal:

```sh
git clone https://github.com/skumar5605/AI-Anomaly-Watcher.git
cd AI-Anomaly-Watcher
python -m venv .venv
```

Activate the environment: on macOS/Linux, `source .venv/bin/activate`; on Windows PowerShell, `.venv\Scripts\Activate.ps1`.

```sh
python -m pip install -e ".[dashboard]"
python -m kpi_watcher.runner --demo
python -m streamlit run app.py
```

The first command installs the app, the second prints a JSON exception report using fictional data (no recording), and the third opens the local dashboard. The installed console command `kpi-watcher --demo` is equivalent to the runner module. Follow the local URL shown by Streamlit.

See the [reproducible demo walkthrough](docs/DEMO.md), [actual synthetic preview JSON](docs/demo-preview.json), and [release notes](CHANGELOG.md).

## Architecture

```mermaid
flowchart LR
    A[Sales CSV / seeded demo] --> B[Schema and quality validation]
    B --> C[SQLite orders]
    C --> D[SQL daily KPI aggregation]
    D --> E[Prior-only rolling baseline]
    E --> F[Anomaly and severity screening]
    C --> G[Segment contributions]
    F --> H[Offline explanation]
    G --> H
    H --> I[Streamlit dashboard]
    F --> J[Local alert preview / outbox]
    H -. optional heading selection .-> K[Local Ollama adapter]
```

The optional model is not invoked by the dashboard or CLI; it is a separate opt-in helper and can select a heading only.

### Dataset contract

| Column | Meaning |
| --- | --- |
| order_id | Unique nonblank order identifier |
| date | Calendar date as YYYY-MM-DD |
| region | Nonblank region label |
| category | Nonblank product category |
| quantity | Positive integer units |
| unit_price | Nonnegative integer INR |
| revenue | Quantity multiplied by unit price, integer INR |

Each row represents one single-category order. Upload or run only a complete, approved historical snapshot.



### Generate demo data

Install with `python -m pip install -e .`, then run:

```sh
python -m kpi_watcher.synthetic --output data/raw
python -m unittest discover -s tests -v
```

The default seed produces 8,130 fictional single-category orders over 90 days, four regions and three categories. Prices and revenue are integer INR. A West order drop (2026-02-10) and North order spike (2026-02-25) are recorded separately in anomaly_truth.csv; use this file for evaluation only, never as detector input. Generated CSVs are ignored by Git. This is simulated data, not evidence of real business performance.

### Load sales

```python
from kpi_watcher.ingestion import load_sales
sales = load_sales('data/raw/sales.csv')
```

The loader rejects malformed files rather than silently dropping rows. It requires the seven sales columns, ISO dates, nonblank fields and integer INR amounts. 

### Store validated sales

```python
from kpi_watcher.storage import store_sales
inserted = store_sales('sales.db', sales)
```

Storage rejects duplicate IDs within a batch and inconsistent revenue. Identical previously stored orders are skipped; conflicting IDs roll back the whole batch. The database is local and ignored by Git. Use a single order ID namespace.

### Calculate daily KPIs

```python
from kpi_watcher.kpis import daily_kpis
daily = daily_kpis('sales.db')
west = daily_kpis('sales.db', region='West')
print(daily.tail())
```

SQL aggregates validated orders into a Pandas DataFrame with date, revenue (integer INR), orders (one row per order), and average order value (revenue / order count, unrounded). Optional region filtering uses an exact region label. Dates without records are omitted rather than assumed to be zero-sales days.

For the default fictional dataset, the complete CSV-to-SQLite-to-KPI workflow produces 90 daily observations, 8,130 orders, total revenue of INR 32,569,973, and overall average order value of INR 4,006.15 (total revenue divided by total orders). These figures are simulated, not real sales.

### Build historical baselines

```python
from kpi_watcher.baseline import rolling_baseline

baseline = rolling_baseline(daily, window_days=28, min_history=14)
west_baseline = rolling_baseline(west)
print(west_baseline.tail())
```

For each observed date, the baseline uses only records from the preceding 28 calendar days, excluding the date being evaluated. It adds the count of historical observations and the rolling mean and sample standard deviation for each KPI. A minimum of 14 observed days is required; otherwise the corresponding baseline statistics are missing (NaN). Missing dates are not filled with zeros. Apply the function to the overall series or separately to each region.

In the synthetic demo, West recorded 3 orders on 2026-02-10 versus a prior mean of 23.04, and North recorded 80 orders on 2026-02-25 versus a prior mean of 22.61. This is baseline evidence only, not a classification. The simple rolling history does not yet adjust for weekday seasonality or remove prior anomalous observations; the detector uses this same historical baseline.

### Screen for anomalies

```python
from kpi_watcher.detection import detect_anomalies
results = detect_anomalies(west)
print(results[results.is_anomaly])
```

Each date and KPI has evidence, a z-score where defined, and a status. Absolute z-scores of at least 3 are flagged. Constant history flags any change without dividing by zero. Insufficient history is not classified as normal. These are statistical screening signals, not proven business causes. Use `detect_anomalies(west, config=SeverityConfig(3, 4, 5))` after importing `SeverityConfig` from `kpi_watcher.config`. Absolute scores at 3, 4 and 5 mark low, medium and high severity by default. Constant-history changes are unrated, and insufficient history is unscored. Severity reflects statistical deviation, not financial impact.

### Analyze segment contributions

```python
from kpi_watcher.contributions import contributions
print(contributions('sales.db', '2026-02-10', dimension='region', metric='orders'))
```

Rank segments by absolute change from their mean over the same prior observed dates (28 calendar days, minimum 14 observations). Revenue and order deltas reconcile separately for each dimension. Missing segments on observed dates count as zero, assuming complete daily coverage; entirely missing dates are excluded. Average order value is nonadditive and is not attributed by this module. Contributions are descriptive, not causal.

### Explain detector evidence offline

```python
from kpi_watcher.explanations import explain_anomaly
for _, row in results[results.is_anomaly].iterrows():
    print(explain_anomaly(row))
```

The deterministic explanation reports actual value, prior mean, change, history count, z-score and severity. Optional segment evidence must come from the same date, scope and metric; additive totals are checked for reconciliation, but matching totals alone cannot prove provenance. No external service is used.

### Optional local LLM

Offline remains the default. With Ollama running locally and a model already installed, explicitly opt in:

```python
from kpi_watcher.llm import explain_with_llm, ollama_selector
result = explain_with_llm(row, selector=ollama_selector("your-local-model"))
print(result)
```

Here row is a detector result as above. The model receives the offline evidence and selects only a predefined presentation heading via JSON. Numerical facts and explanations remain deterministic; invalid output, timeout or unavailable service falls back offline. No cloud API or paid service is required. Only use synthetic evidence or data approved for the selected provider. Local model installation and live inference have not been tested.

### Run the interactive dashboard

Install the optional dashboard dependencies and launch the local application from the repository root:

```sh
python -m pip install -e ".[dashboard]"
python -m streamlit run app.py
```

The default view uses seeded synthetic sales. Optionally upload a valid sales CSV (up to 10 MB; the seven required columns are shown in the ingestion section). The application validates the records and computes evidence using a temporary SQLite database. No hosted model or external alert service is called. Run locally with approved data; this milestone does not include authentication, public deployment, or production data safeguards.

- Compare actual KPI values with the trailing prior mean and review spike/drop markers.
- Filter by region, date range, KPI, and anomaly severity. The severity filter applies to the anomaly review table; the KPI cards count all signals in the selected region and dates.
- Inspect a selected anomaly and its deterministic offline explanation. Overall revenue and order signals include reconciled regional contributions.
- Period revenue and order count are totals; period average order value is total revenue divided by total orders, not an average of daily averages. Date filters apply after detection so they do not truncate the historical baseline.

Missing dates are not filled with zero. Statistical screening is not causal analysis and the simple rolling baseline does not account for weekday seasonality. The dashboard is a local monitoring interface, not yet a running alert service.

Run the full test suite (including dashboard integration tests when the optional dependencies are installed):

```sh
python -m unittest discover -s tests -v
```

### Preview and record deduplicated alerts

Generate actionable local alerts from any already-computed detector result. Reuse the same dataset ID for every run against the same source; use a different ID for unrelated sources or demo data.

```python
from kpi_watcher.alerts import generate_alerts, publish_alerts
from kpi_watcher.dashboard import build_dashboard

evidence = build_dashboard()  # Seeded fictional data
alerts = generate_alerts(evidence["North"], dataset_id="retail-demo",
                         region="North")

# Default: preview only; does not create or modify a database.
preview = publish_alerts("alerts.db", alerts)
for alert in preview.new_alerts:
    print(alert.subject)
    print(alert.message)

# Explicit opt-in: record new alerts in the local SQLite outbox.
recorded = publish_alerts("alerts.db", alerts, dry_run=False)
print(len(recorded.new_alerts), len(recorded.duplicate_ids))
```

Medium/high severity anomalies and unrated constant-history changes qualify by default. Set `min_severity="low"` to include low-severity anomalies, or `include_unrated=False` to omit unrated signals. Normal and insufficient-history observations do not generate alerts. Each alert includes the detection date, scope, metric, actual value, prior mean, change, severity, optional z-score, and an offline interpretation.

The persistent alert identity combines dataset ID, region (or overall scope), date and metric. A repeated signal does not create another entry even if the evidence, severity or direction has changed. The first recorded JSON payload is retained; corrections and escalation policies are not implemented. Overall and regional signals are separate identities. Pass the correct region for the evidence. The SQLite primary-key constraint and transactional insert prevent duplicate and partial batches; preview is read-only and does not reserve IDs. Use a writable local path for explicit recording.

The default synthetic dataset produces five eligible alerts across all scopes at the default policy. Recording them twice creates five records on the first pass and none on the second. No email, SMS, webhook or other external notification is delivered; the outbox is local only, and the monitoring runner below connects the pipeline. Do not commit real customer data or the local outbox database.

### Run scheduled monitoring locally

```sh
python -m kpi_watcher.runner --demo
python -m kpi_watcher.runner --demo --record --outbox alerts.db
python -m kpi_watcher.runner --csv data/raw/sales.csv --dataset-id retail-source --since 2026-02-01
```

The runner reads a complete historical CSV snapshot, validates it, builds overall and regional KPI evidence in temporary SQLite storage, and generates JSON alert output. Preview is the default; only --record persists alerts. Reuse the dataset ID and outbox across runs. The --since option filters alerts after scoring, preserving historical baselines. No external delivery occurs. The CSV must contain complete history, not only today's orders.

Example local cron entry (replace paths with your own; cron uses the host timezone):

```cron
0 8 * * * cd /path/to/AI-Anomaly-Watcher && .venv/bin/python -m kpi_watcher.runner --csv data/raw/sales.csv --dataset-id retail-source --record --outbox alerts.db >> monitor.log 2>&1
```

Create the virtual environment and install the package first. Keep the CSV, outbox and logs private; JSON output contains KPI evidence. This is a scheduling example, not an installed or verified cron job. Use a dedicated source namespace and atomically replace the input snapshot before each run. No external alerts are sent.

See [the development plan](docs/ROADMAP.md) for the complete 15-day history.

## Limitations and credentials

- Demo data and results are fictional; the injected order changes are not a comprehensive ground-truth label set. No production accuracy claim is made.
- The statistical baseline does not model seasonality, remove historical outliers, or infer causation. Missing dates are not treated as zero sales.
- The CLI outputs JSON; the outbox is local and no email/SMS/webhook delivery or hosted dashboard is included. Cron is an example, not a running service.
- The LLM adapter has mocked tests only; no live local model inference was verified.
- No authentication or production privacy controls are implemented. Do not commit API keys, credentials, private sales data, logs or outbox files.
