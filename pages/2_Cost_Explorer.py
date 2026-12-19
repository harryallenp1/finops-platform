
import streamlit as st
import plotly.express as px

from core.billing import (
    load_billing_data,
    get_total_cost,
    get_service_cost,
    get_department_cost,
    get_region_cost,
    get_daily_cost,
    get_monthly_cost
)

st.set_page_config(
    page_title="Cloud Cost Explorer",
    layout="wide"
)

st.title("Module 2 - Cloud Cost Explorer")
st.caption("Cloud FinOps - Cost and Usage Analytics")

st.info("Data Source: Synthetic AWS billing records")

df = load_billing_data()

st.sidebar.header("Cost Explorer Filters")

months = st.sidebar.multiselect(
    "Select Month",
    sorted(df["month"].unique()),
    default=[df["month"].max()]
)

services = st.sidebar.multiselect(
    "Select AWS Services",
    sorted(df["service"].unique()),
    default=sorted(df["service"].unique())
)

regions = st.sidebar.multiselect(
    "Select Regions",
    sorted(df["region"].unique()),
    default=sorted(df["region"].unique())
)

filtered = df[
    df["month"].isin(months)
    & df["service"].isin(services)
    & df["region"].isin(regions)
]

if filtered.empty:
    st.warning("No billing records match your filters.")
    st.stop()

service_cost = get_service_cost(filtered)

col1, col2, col3 = st.columns(3)

col1.metric(
    "Total Cloud Cost",
    f"${get_total_cost(filtered):,.2f}"
)

col2.metric(
    "Most Expensive Service",
    service_cost.iloc[0]["service"]
)

average_daily = (
    filtered.groupby("date")["cost"].sum().mean()
)

col3.metric(
    "Average Daily Cost",
    f"${average_daily:,.2f}"
)

st.subheader("Daily Cost Trend")

fig = px.line(
    get_daily_cost(filtered),
    x="date",
    y="cost",
    markers=True,
    labels={"cost": "Cost (USD)", "date": "Date"}
)

st.plotly_chart(fig, use_container_width=True)

col1, col2 = st.columns(2)

with col1:
    st.subheader("Cost by AWS Service")

    fig = px.bar(
        service_cost,
        x="service",
        y="cost",
        color="service"
    )

    st.plotly_chart(fig, use_container_width=True)

with col2:
    st.subheader("Cost by Region")

    fig = px.pie(
        get_region_cost(filtered),
        names="region",
        values="cost",
        hole=0.4
    )

    st.plotly_chart(fig, use_container_width=True)

st.subheader("Departmental Expenditure")

fig = px.bar(
    get_department_cost(filtered),
    x="department",
    y="cost",
    color="department"
)

st.plotly_chart(fig, use_container_width=True)

st.subheader("Monthly Cost Comparison - All Records")

fig = px.bar(
    get_monthly_cost(df),
    x="month",
    y="cost",
    color="month"
)

st.plotly_chart(fig, use_container_width=True)

st.subheader("Detailed Billing Records")

st.dataframe(
    filtered,
    use_container_width=True,
    hide_index=True
)

st.download_button(
    label="Download Billing Report",
    data=filtered.to_csv(index=False).encode("utf-8"),
    file_name="billing_report.csv",
    mime="text/csv"
)
