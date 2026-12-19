
"""Module 6 - Cloud Workload Simulator dashboard."""

import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)

import config
from core.workload import (
    get_ec2_price,
    simulate_workload
)

st.set_page_config(
    page_title="Workload Simulator",
    layout="wide"
)

st.title("Module 6: Cloud Workload Simulator")

st.caption(
    "Analyze how changes in application workload "
    "affect cloud infrastructure and expenditure."
)

st.info(
    "Workload data and instance capacity are simulated. "
    "Pricing uses saved Floci records or documented assumptions."
)

# Load assignment dataset
df = pd.read_csv(
    config.DATA_DIR / "workload_data.csv"
)

# Configuration controls
st.subheader("Workload Configuration")

c1, c2 = st.columns(2)

instance_type = c1.selectbox(
    "EC2 instance type",
    ["t3.micro", "t3.small", "t3.medium",
     "t3.large", "m5.large", "c5.large"],
    index=2
)

region = c2.selectbox(
    "Region",
    ["us-east-1"]
)

capacity = st.number_input(
    "Monthly requests supported per instance",
    min_value=100000,
    value=3500000,
    step=100000
)

requests = st.slider(
    "Monthly application requests",
    min_value=1000000,
    max_value=25000000,
    value=5000000,
    step=1000000
)

# Retrieve Harry's pricing
try:
    price = get_ec2_price(
        instance_type, region
    )
except ValueError as exc:
    st.error(str(exc))
    st.stop()

st.caption(
    f"Hourly rate: ${price.price:.4f} | "
    f"Pricing source: {price.source}"
)

if price.note:
    st.warning(price.note)

# Simulate selected workload
result = simulate_workload(
    requests,
    price.price,
    capacity
)

m1, m2, m3 = st.columns(3)

m1.metric(
    "Required EC2 Instances",
    result["instances"]
)

m2.metric(
    "Monthly Compute Cost",
    f"${result['monthly_cost']:,.2f}"
)

m3.metric(
    "Annual Compute Cost",
    f"${result['annual_cost']:,.2f}"
)

# Compare assignment scenarios
st.divider()
st.subheader("Workload Scenario Comparison")

results = [
    simulate_workload(
        value, price.price, capacity
    )
    for value in df["Requests"]
]

df["Instances"] = [
    r["instances"] for r in results
]

df["Monthly Cost"] = [
    r["monthly_cost"] for r in results
]

df["Annual Cost"] = [
    r["annual_cost"] for r in results
]

st.dataframe(df, hide_index=True)

chart = alt.Chart(df).mark_line(
    point=True
).encode(
    x=alt.X(
        "Month:N",
        sort=df["Month"].tolist()
    ),
    y=alt.Y(
        "Monthly Cost:Q",
        title="Monthly compute cost (USD)"
    ),
    tooltip=[
        "Month",
        "Requests",
        "Instances",
        "Monthly Cost"
    ]
)

st.altair_chart(
    chart,
    use_container_width=True
)

st.download_button(
    "Download Workload Analysis",
    df.to_csv(index=False),
    file_name="workload_analysis.csv",
    mime="text/csv"
)

with st.expander("Calculation assumptions"):
    st.write(
        "Required instances = maximum of 2 and "
        "requests divided by capacity, rounded up."
    )
    st.write(
        "Monthly cost = instances × hourly rate × 730."
    )
    st.write(
        "Annual cost = monthly cost × 12."
    )
    st.write(
        "Instance capacity is a hypothetical input, "
        "not a measured performance benchmark."
    )
    st.write(
        "Storage, network, burst CPU charges and "
        "other infrastructure costs are excluded."
    )