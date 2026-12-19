
import streamlit as st
import plotly.express as px

from core.billing import load_billing_data

from core.budgets import (
    load_budgets,
    analyze_budgets,
    analyze_organization_budget
)

st.set_page_config(
    page_title="Cloud Budget Management",
    layout="wide"
)

st.title("Module 9 - Cloud Budget Management")

st.caption("Cloud FinOps - Budget Monitoring and Alerts")

st.info("Data Source: Synthetic AWS billing records")

billing = load_billing_data()

month = st.sidebar.selectbox(
    "Select Billing Month",
    sorted(
        billing["month"].unique(),
        reverse=True
    )
)

# Organization-wide budget

st.header("Organization Budget Overview")

organization_budget = st.number_input(
    "Organization Monthly Budget (USD)",
    min_value=1.0,
    value=5000.0,
    step=100.0
)

organization = analyze_organization_budget(
    month,
    organization_budget
)

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Monthly Budget",
    f'${organization["budget"]:,.2f}'
)

col2.metric(
    "Actual Spending",
    f'${organization["actual_cost"]:,.2f}'
)

col3.metric(
    "Remaining Budget",
    f'${organization["remaining"]:,.2f}'
)

col4.metric(
    "Budget Utilization",
    f'{organization["utilization"]:.2f}%'
)

st.progress(
    min(organization["utilization"] / 100, 1.0)
)

if organization["status"] == "Exceeded":
    st.error("Organization budget exceeded!")

elif organization["status"] == "Reached":
    st.error("Organization budget reached!")

elif organization["status"] == "Warning":
    st.warning(
        "Warning: Organization spending has "
        "reached at least 80% of its budget."
    )

else:
    st.success("Organization spending is within budget.")

st.divider()

# Departmental budgets

st.header("Departmental Budget Management")

st.caption(
    "Departmental budgets are monitored separately "
    "from the organization-wide budget."
)

budgets = st.data_editor(
    load_budgets(),
    disabled=["department"],
    column_config={
        "department": "Department",
        "budget": st.column_config.NumberColumn(
            "Monthly Budget (USD)",
            min_value=1.0,
            required=True,
            format="$%.2f"
        )
    },
    hide_index=True,
    use_container_width=True
)

if (
    budgets["budget"].isna().any()
    or (budgets["budget"] <= 0).any()
):
    st.error("All budgets must be greater than zero.")
    st.stop()

result = analyze_budgets(month, budgets)

col1, col2, col3 = st.columns(3)

col1.metric(
    "Total Departmental Budget",
    f'${result["budget"].sum():,.2f}'
)

col2.metric(
    "Total Departmental Spending",
    f'${result["cost"].sum():,.2f}'
)

col3.metric(
    "Remaining Departmental Budget",
    f'${result["remaining"].sum():,.2f}'
)

# Budget comparison chart

st.subheader("Budget vs Actual Spending")

fig = px.bar(
    result,
    x="department",
    y=["budget", "cost"],
    barmode="group",
    labels={
        "value": "Amount (USD)",
        "department": "Department",
        "variable": "Category"
    },
    color_discrete_map={
        "budget": "#3B82F6",
        "cost": "#F59E0B"
    }
)

st.plotly_chart(
    fig,
    use_container_width=True
)

# Departmental alerts

st.subheader("Departmental Budget Alerts")

for _, row in result.iterrows():

    message = (
        f'{row["department"]}: '
        f'{row["utilization"]:.2f}% utilized '
        f'(${row["cost"]:,.2f} / '
        f'${row["budget"]:,.2f})'
    )

    if row["status"] == "Exceeded":
        st.error(message + " - Budget Exceeded")

    elif row["status"] == "Reached":
        st.error(message + " - Budget Reached")

    elif row["status"] == "Warning":
        st.warning(message + " - Warning")

    else:
        st.success(message + " - Normal")

    st.progress(
        min(row["utilization"] / 100, 1.0)
    )

# Utilization chart

st.subheader("Budget Utilization by Department")

fig = px.bar(
    result,
    x="department",
    y="utilization",
    color="status",
    labels={
        "utilization": "Budget Utilization (%)",
        "department": "Department"
    },
    color_discrete_map={
        "Normal": "#22C55E",
        "Warning": "#EAB308",
        "Reached": "#F97316",
        "Exceeded": "#EF4444"
    }
)

fig.add_hline(
    y=80,
    line_dash="dash",
    annotation_text="Warning Threshold (80%)"
)

fig.add_hline(
    y=100,
    line_dash="dash",
    annotation_text="Budget Limit (100%)"
)

st.plotly_chart(
    fig,
    use_container_width=True
)

# Detailed budget report

st.subheader("Detailed Budget Summary")

st.dataframe(
    result.round(2),
    use_container_width=True,
    hide_index=True
)

st.download_button(
    label="Download Budget Report",
    data=result.to_csv(index=False).encode("utf-8"),
    file_name=f"budget_report_{month}.csv",
    mime="text/csv"
)
