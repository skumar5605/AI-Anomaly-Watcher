"""Run from the repository root: streamlit run app.py."""
import csv

import plotly.graph_objects as go
import streamlit as st

from kpi_watcher.dashboard import build_dashboard, period_summary, select_period

LABELS = {
    "revenue": "Revenue (INR)",
    "orders": "Orders",
    "average_order_value": "Average order value (INR)",
}
COLORS = {"actual": "#2878B8", "baseline": "#8995A6", "spike": "#D97706", "drop": "#BC3657"}

st.set_page_config(page_title="AI Anomaly Watcher", page_icon="📈", layout="wide")


@st.cache_data(max_entries=4, show_spinner="Preparing KPI evidence…")
def cached_evidence(csv_bytes):
    return build_dashboard(csv_bytes)


def make_chart(data, metric):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=data.date, y=data.actual, mode="lines+markers",
                             name="Actual", line=dict(color=COLORS["actual"], width=2),
                             marker=dict(size=4), connectgaps=False))
    fig.add_trace(go.Scatter(x=data.date, y=data.baseline_mean, mode="lines",
                             name="Prior mean", line=dict(color=COLORS["baseline"], dash="dash"),
                             connectgaps=False))
    for status, symbol in (("spike", "triangle-up"), ("drop", "triangle-down")):
        flagged = data.loc[data.is_anomaly & data.status.eq(status)]
        fig.add_trace(go.Scatter(x=flagged.date, y=flagged.actual, mode="markers",
                                 name=status.title(), marker=dict(color=COLORS[status], symbol=symbol, size=12),
                                 text=flagged.severity, hovertemplate="%{x|%Y-%m-%d}<br>%{y:,.2f}<br>Severity: %{text}<extra></extra>"))
    fig.update_layout(height=370, margin=dict(l=10, r=10, t=15, b=20),
                      yaxis_title=LABELS[metric], hovermode="x unified",
                      legend=dict(orientation="h", y=1.12))
    return fig


st.title("AI Anomaly Watcher")
st.caption("Business KPI monitoring • Historical comparison • Evidence-based anomaly review")

with st.sidebar:
    st.header("Data and filters")
    upload = st.file_uploader("Sales CSV (optional)", type="csv",
                              help="Use the seven-column sales schema documented in the README.")
    csv_bytes = upload.getvalue() if upload is not None else None
    if csv_bytes is not None and len(csv_bytes) > 10 * 1024 * 1024:
        st.error("Please use a sales CSV no larger than 10 MB.")
        st.stop()

try:
    evidence = cached_evidence(csv_bytes)
except (ValueError, UnicodeError, csv.Error) as exc:
    st.error(f"Unable to load sales: {exc}")
    st.stop()

if upload is None:
    st.info("Demo data • Fictional retail sales, January–March 2026.")
else:
    st.caption("Uploaded sales data • Analyzed in the local Streamlit process.")

with st.sidebar:
    region = st.selectbox("Region", list(evidence), format_func=lambda r: "All regions" if r is None else f"Region: {r}")
    full = evidence[region]
    first = full.date.min().date()
    last = full.date.max().date()
    selected_dates = st.date_input("Date range", value=(first, last), min_value=first, max_value=last,
                                   key=f"period-{region!r}-{first}-{last}")
    metric = st.selectbox("Trend metric", list(LABELS), format_func=LABELS.get)
    severity = st.multiselect("Anomaly severity", ["high", "medium", "low", "unrated"],
                              default=["high", "medium", "low", "unrated"])
    st.caption("Baseline: preceding 28 calendar days; at least 14 observed days. Filters do not change historical evidence.")

if len(selected_dates) != 2:
    st.info("Select both the start and end dates to view the report.")
    st.stop()

period = select_period(full, *selected_dates)
if period.empty:
    st.info("There are no observed sales in the selected period.")
    st.stop()
summary = period_summary(period)
metrics = st.columns(4)
metrics[0].metric("Revenue", f"₹{summary['revenue']:,.0f}")
metrics[1].metric("Orders", f"{summary['orders']:,}")
metrics[2].metric("Average order value", f"₹{summary['average_order_value']:,.2f}" if summary["average_order_value"] is not None else "—")
metrics[3].metric("Flagged signals", str(summary["anomalies"]))
st.caption(f"{summary['unscored']} date/metric observations have insufficient history. Counts include all three KPIs for the selected region and period.")

st.subheader(LABELS[metric] + " trend")
trend = period.loc[period.metric.eq(metric)]
st.plotly_chart(make_chart(trend, metric), width="stretch")
st.caption("Prior mean uses only earlier observations. Lines connect observed dates; missing dates are not imputed. Markers identify statistical spikes and drops, not proven causes.")

st.subheader("Anomaly review")
st.caption("Review signals across all three metrics, filtered by the selected severity levels.")
flagged = period.loc[period.is_anomaly & period.severity.isin(severity)].sort_values(
    ["date", "metric"], ascending=[False, True])
if flagged.empty:
    st.success("No flagged signals match the current filters.")
else:
    display = flagged[["date", "metric", "actual", "baseline_mean", "delta", "z_score", "severity", "status"]].copy()
    display["date"] = display.date.dt.strftime("%Y-%m-%d")
    display["metric"] = display.metric.map(LABELS)
    st.dataframe(display, hide_index=True, width="stretch", column_config={
        "actual": st.column_config.NumberColumn("Actual", format="%.2f"),
        "baseline_mean": st.column_config.NumberColumn("Prior mean", format="%.2f"),
        "delta": st.column_config.NumberColumn("Change", format="%+.2f"),
        "z_score": st.column_config.NumberColumn("Z-score", format="%.2f"),
    })
    selected = st.selectbox("Choose a signal to investigate", flagged.index.tolist(),
                            format_func=lambda i: f"{flagged.loc[i, 'date']:%Y-%m-%d} · {LABELS[flagged.loc[i, 'metric']]} · {flagged.loc[i, 'status'].title()}")
    st.write(flagged.loc[selected, "explanation"])
    st.caption("The explanation is computed offline. Regional contribution evidence is shown only for overall revenue and order signals.")

st.caption("Screening limitations: the rolling baseline does not adjust for weekday seasonality or historical anomalies. A missing date is not assumed to mean zero sales; severity is statistical, not financial.")
