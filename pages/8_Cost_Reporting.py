
import streamlit as st
import pandas as pd
import plotly.express as px

from core.billing import load_billing_data

from core.reporting import (
    generate_monthly_report,
    generate_recommendations,
    export_excel_report
)

st.set_page_config(
    page_title="Cloud Cost Reporting",
    layout="wide"
)

st.title(
    "Module 8 - Cost Reporting and Visualization"
)

st.caption(
    "Cloud FinOps - Executive Financial Dashboard"
)

st.info(
    "Data Source: Synthetic billing records, "
    "local budgets and resource tags."
)

billing = load_billing_data()

st.sidebar.header("Report Settings")

month = st.sidebar.selectbox(
    "Select Reporting Month",
    sorted(
        billing["month"].unique(),
        reverse=True
    )
)

budget = st.sidebar.number_input(
    "Organization Budget (USD)",
    min_value=1.0,
    value=5000.0,
    step=100.0
)

report = generate_monthly_report(
    month, budget
)

summary = report["summary"]

# Executive summary

st.header("Executive Financial Summary")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Total Cloud Cost",
    f'${summary["total_cost"]:,.2f}'
)

col2.metric(
    "Monthly Budget",
    f'${summary["budget"]:,.2f}'
)

col3.metric(
    "Remaining Budget",
    f'${summary["remaining_budget"]:,.2f}'
)

col4.metric(
    "Budget Utilization",
    f'{summary["budget_utilization"]:.2f}%'
)

col1, col2, col3 = st.columns(3)

change = summary["monthly_change"]

col1.metric(
    "Month-over-Month Change",
    f"{change:.2f}%"
    if change is not None else "N/A"
)

col2.metric(
    "Cloud Resources",
    summary["total_resources"]
)

col3.metric(
    "Tag Compliance",
    f'{summary["tag_compliance"]:.2f}%'
)

if summary["budget_utilization"] >= 100:

    st.error("Monthly budget reached or exceeded.")

elif summary["budget_utilization"] >= 80:

    st.warning("Monthly budget utilization is above 80%.")

else:

    st.success("Cloud spending is within budget.")

st.divider()

# Monthly trend

st.header("Cloud Spending Trends")

fig = px.line(
    report["monthly_cost"],
    x="month",
    y="cost",
    markers=True,
    title="Monthly Cloud Expenditure",
    labels={
        "month": "Billing Month",
        "cost": "Cost (USD)"
    }
)

fig.update_xaxes(type="category")

fig.add_hline(
    y=budget,
    line_dash="dash",
    annotation_text="Organization Budget"
)

st.plotly_chart(
    fig,
    use_container_width=True
)

fig = px.area(
    report["daily_cost"],
    x="date",
    y="cost",
    title="Daily Spending Trend",
    labels={"cost": "Cost (USD)"}
)

st.plotly_chart(
    fig,
    use_container_width=True
)

# Cost distribution

st.header("Cost Distribution Analysis")

col1, col2 = st.columns(2)

with col1:

    fig = px.pie(
        report["service_cost"],
        names="service",
        values="cost",
        hole=0.4,
        title="Cost by AWS Service"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

with col2:

    fig = px.pie(
        report["region_cost"],
        names="region",
        values="cost",
        hole=0.4,
        title="Cost by Region"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

fig = px.bar(
    report["department_cost"],
    x="department",
    y="cost",
    color="department",
    title="Departmental Cloud Expenditure",
    labels={"cost": "Cost (USD)"}
)

st.plotly_chart(
    fig,
    use_container_width=True
)

# Budget performance

st.header("Departmental Budget Performance")

fig = px.bar(
    report["budget_report"],
    x="department",
    y=["budget", "cost"],
    barmode="group",
    title="Budget vs Actual Spending",
    labels={
        "value": "Amount (USD)",
        "variable": "Category"
    }
)

st.plotly_chart(
    fig,
    use_container_width=True
)

st.dataframe(
    report["budget_report"].round(2),
    hide_index=True,
    use_container_width=True
)

# Tag compliance

st.header("Resource Governance")

tag_counts = (
    report["tag_report"]["status"]
    .value_counts()
    .rename_axis("status")
    .reset_index(name="resources")
)

fig = px.pie(
    tag_counts,
    names="status",
    values="resources",
    hole=0.4,
    title="Resource Tag Compliance",
    color="status",
    color_discrete_map={
        "Compliant": "#22C55E",
        "Non-Compliant": "#EF4444"
    }
)

st.plotly_chart(
    fig,
    use_container_width=True
)

# Recommendations

st.header("Financial Recommendations")

st.caption(
    "Rule-based recommendations derived "
    "from the reporting data."
)

for recommendation in generate_recommendations(report):

    st.info(recommendation)

# Report downloads

st.header("Download Financial Reports")

st.caption(
    "Export the selected month's financial data "
    "for further analysis and documentation."
)

col1, col2 = st.columns(2)

with col1:

    st.download_button(
        label="Download Complete Excel Report",
        data=export_excel_report(report),
        file_name=f"finops_report_{month}.xlsx",
        mime=(
            "application/vnd.openxmlformats-"
            "officedocument.spreadsheetml.sheet"
        )
    )

with col2:

    st.download_button(
        label="Download Executive Summary CSV",
        data=pd.DataFrame(
            [summary]
        ).to_csv(index=False).encode("utf-8"),
        file_name=f"executive_summary_{month}.csv",
        mime="text/csv"
    )

with st.expander("View Detailed Billing Records"):

    st.dataframe(
        report["billing_records"],
        hide_index=True,
        use_container_width=True
    )
