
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
    
# Module 12 - Auto Scaling Analysis

from core.scaling import compare_scaling

st.divider()

st.header("Module 12: Auto Scaling Cost Analysis")

st.caption(
    "Compare fixed infrastructure with workload-based "
    "scaling for a constant monthly demand scenario."
)

c1, c2, c3 = st.columns(3)

fixed_instances = c1.number_input(
    "Fixed instances",
    min_value=1,
    value=8
)

min_instances = c2.number_input(
    "Minimum scaling instances",
    min_value=1,
    value=2
)

max_instances = c3.number_input(
    "Maximum scaling instances",
    min_value=min_instances,
    value=max(8, min_instances)
)

lb_cost = st.number_input(
    "Monthly load balancer cost ($)",
    min_value=0.0,
    value=20.0
)

st.caption(
    "Load balancer cost is a configurable assumption."
)

try:
    scaling = compare_scaling(
        fixed_instances,
        result["instances"],
        price.price,
        min_instances,
        max_instances,
        lb_cost
    )

except ValueError as exc:
    st.warning(str(exc))

else:
    m1, m2, m3 = st.columns(3)

    m1.metric(
        "Fixed Monthly Cost",
        f"${scaling['fixed_cost']:,.2f}"
    )

    m2.metric(
        "Scaled Monthly Cost",
        f"${scaling['scaled_cost']:,.2f}"
    )

    m3.metric(
        "Potential Monthly Savings",
        f"${scaling['savings']:,.2f}"
    )

    st.metric(
        "Savings Percentage",
        f"{scaling['savings_percentage']:.2f}%"
    )

    comparison = pd.DataFrame({
        "Infrastructure": [
            "Fixed",
            "Auto Scaling"
        ],
        "Monthly Cost": [
            scaling["fixed_cost"],
            scaling["scaled_cost"]
        ]
    })

    chart = alt.Chart(comparison).mark_bar().encode(
        x="Infrastructure:N",
        y="Monthly Cost:Q",
        color="Infrastructure:N",
        tooltip=[
            "Infrastructure",
            "Monthly Cost"
        ]
    )

    st.altair_chart(
        chart,
        use_container_width=True
    )