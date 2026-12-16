# AI Anomaly Watcher

A portfolio project for data analysts: monitor business metrics, detect unusual changes, explain the evidence behind them, and alert stakeholders.

## Business problem

A manager should not need to open a dashboard every morning to discover that revenue, order counts, or average order value have changed unexpectedly. This watcher will turn sales data into an actionable exception report.

## Planned workflow

1. Ingest daily retail sales data.
2. Validate the data and calculate daily KPIs.
3. Compare each metric with a historical baseline and identify anomalies.
4. Identify contributing regions and product categories.
5. Produce evidence-grounded explanations, with an optional language model.
6. Display results and send deduplicated alerts.

## Technology

Python, Pandas, SQLite, statistical anomaly detection, Streamlit, Plotly, pytest, and an optional LLM API.
The project will start with a reproducible synthetic retail dataset; no real customer data is required.

## Development status

Day 1 of 15: project foundation. Monitoring, anomaly detection, alerts and UI are not implemented yet.

See [the development plan](docs/ROADMAP.md) for upcoming milestones.

## License and credentials

Do not commit API keys, email credentials or personal customer data. Use environment variables for future integrations.
