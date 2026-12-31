# Changelog

## 0.1.0 — 2026-12-31

Initial local portfolio version after 15 incremental development milestones.

- Reproducible fictional sales data and validation, with transactional SQLite storage.
- Daily KPI aggregation, trailing no-leakage baselines, anomaly direction and severity.
- Additive regional/category contribution analysis and deterministic explanations.
- Optional local LLM heading selection with offline fallback.
- Interactive Streamlit dashboard for overall/region trends, flags and explanations.
- Deduplicated alert preview/outbox and snapshot monitoring CLI.
- Final QA: improved CLI error handling, canonical date validation, console entry point, log ignore rule, quick start, architecture, and captured synthetic demo.

**Verified:** 72 automated tests passed, including Streamlit AppTest and CLI integration; default demo produced five local alerts and zero new records on replay.

**Limitations:** no live external delivery, installed scheduling, public deployment, production monitoring accuracy claims, or live model verification. See the README for details.
