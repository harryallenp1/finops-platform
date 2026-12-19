
"""Module 10 - Resource Utilization Dashboard."""

import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)

import config

from core.utilization import analyze_utilization


st.set_page_config(
    page_title="Resource Utilization",
    layout="wide"
)

st.title(
    "Module 10: Resource Utilization and Rightsizing"
)

st.caption(
    "Identify underutilized infrastructure and "
    "evaluate potential rightsizing opportunities."
)

st.info(
    "Utilization measurements are simulated. "
    "Pricing uses saved Floci records or "
    "documented fallback assumptions."
)

# Load utilization dataset

df = pd.read_csv(
    config.DATA_DIR / "utilization_data.csv",
    parse_dates=["Date"]
)

try:
    analysis = analyze_utilization(df)

except ValueError as exc:
    st.error(str(exc))
    st.stop()

# Summary metrics

underutilized = analysis[
    analysis["Status"] == "Potentially Underutilized"
]

high_utilization = analysis[
    analysis["Status"] == "High Utilization"
]

total_savings = analysis["MonthlySavings"].sum()

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Total Resources",
    len(analysis)
)

c2.metric(
    "Rightsizing Candidates",
    len(underutilized)
)

c3.metric(
    "High Utilization Resources",
    len(high_utilization)
)

c4.metric(
    "Potential Monthly Savings",
    f"${total_savings:,.2f}"
)

# Historical utilization chart

st.divider()

st.header("Historical Resource Utilization")

selected_instance = st.selectbox(
    "Select EC2 instance",
    df["Instance"].unique()
)

selected_data = df[
    df["Instance"] == selected_instance
]

trend_data = selected_data.melt(
    id_vars=["Date"],
    value_vars=[
        "CPU",
        "Memory",
        "PeakCPU",
        "Network",
        "Disk"
    ],
    var_name="Metric",
    value_name="Utilization"
)

trend_chart = alt.Chart(
    trend_data
).mark_line(
    point=True
).encode(
    x=alt.X(
        "Date:T",
        title="Date"
    ),
    y=alt.Y(
        "Utilization:Q",
        title="Utilization (%)",
        scale=alt.Scale(domain=[0, 100])
    ),
    color="Metric:N",
    tooltip=[
        "Date:T",
        "Metric:N",
        "Utilization:Q"
    ]
)

st.altair_chart(
    trend_chart,
    use_container_width=True
)

# Average utilization comparison

st.divider()

st.header("Resource Utilization Comparison")

comparison = analysis.melt(
    id_vars=["Instance"],
    value_vars=[
        "AvgCPU",
        "AvgMemory",
        "MaxPeakCPU"
    ],
    var_name="Metric",
    value_name="Utilization"
)

comparison_chart = alt.Chart(
    comparison
).mark_bar().encode(
    x=alt.X(
        "Instance:N",
        title="EC2 Instance"
    ),
    xOffset="Metric:N",
    y=alt.Y(
        "Utilization:Q",
        title="Utilization (%)",
        scale=alt.Scale(domain=[0, 100])
    ),
    color="Metric:N",
    tooltip=[
        "Instance",
        "Metric",
        "Utilization"
    ]
)

st.altair_chart(
    comparison_chart,
    use_container_width=True
)

# Rightsizing recommendations

st.divider()

st.header("Rightsizing Recommendations")

display_columns = [
    "Instance",
    "InstanceType",
    "AvgCPU",
    "AvgMemory",
    "Status",
    "RecommendedType",
    "Recommendation",
    "CurrentCost",
    "OptimizedCost",
    "MonthlySavings",
    "PricingSource"
]

st.dataframe(
    analysis[display_columns],
    hide_index=True,
    use_container_width=True
)

# Cost comparison

st.subheader("Original vs Optimized Cost")

original_cost = analysis["CurrentCost"].sum()

optimized_cost = analysis["OptimizedCost"].sum()

savings_percentage = (
    total_savings / original_cost * 100
    if original_cost else 0
)

c1, c2, c3 = st.columns(3)

c1.metric(
    "Original Monthly Cost",
    f"${original_cost:,.2f}"
)

c2.metric(
    "Optimized Monthly Cost",
    f"${optimized_cost:,.2f}"
)

c3.metric(
    "Potential Cost Reduction",
    f"{savings_percentage:.2f}%"
)

cost_data = analysis.melt(
    id_vars=["Instance"],
    value_vars=[
        "CurrentCost",
        "OptimizedCost"
    ],
    var_name="Cost Type",
    value_name="Monthly Cost"
)

cost_chart = alt.Chart(
    cost_data
).mark_bar().encode(
    x="Instance:N",
    xOffset="Cost Type:N",
    y=alt.Y(
        "Monthly Cost:Q",
        title="Monthly Cost (USD)"
    ),
    color="Cost Type:N",
    tooltip=[
        "Instance",
        "Cost Type",
        "Monthly Cost"
    ]
)

st.altair_chart(
    cost_chart,
    use_container_width=True
)

# Download report

st.download_button(
    "Download Rightsizing Report",
    analysis.to_csv(index=False),
    file_name="rightsizing_report.csv",
    mime="text/csv"
)

# Assumptions and limitations

with st.expander("Optimization Rules and Assumptions"):

    st.markdown("""
    A resource is a potential rightsizing candidate when:

    - Average CPU utilization is at most 20%.
    - Average memory utilization is at most 35%.
    - Maximum observed peak CPU is below 50%.
    - Maximum observed network utilization is at most 40%.
    - Maximum observed disk utilization is at most 40%.
    - At least five observations are available.

    Monthly costs assume 730 operating hours.

    All utilization measurements are simulated.
    Thresholds are illustrative project assumptions.

    Savings include EC2 compute costs only.
    """)

st.warning(
    "Rightsizing recommendations are hypothetical. "
    "Validate application performance, memory capacity, "
    "network throughput, storage requirements and "
    "availability before changing infrastructure."
)
