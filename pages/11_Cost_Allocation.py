
import streamlit as st
import plotly.express as px

from core.billing import load_billing_data

from core.tagging import (
    REQUIRED_TAGS,
    load_resource_tags,
    save_resource_tags,
    analyze_tag_compliance,
    get_tag_summary,
    get_cost_by_tag,
    get_untagged_cost,
    get_allocated_costs
)

st.set_page_config(
    page_title="Cost Allocation and Resource Tagging",
    layout="wide"
)

st.title(
    "Module 11 - Cost Allocation and Resource Tagging"
)

st.caption(
    "Cloud FinOps - Resource Governance and Cost Ownership"
)

st.info(
    "Data Source: Synthetic billing records "
    "and local resource tags"
)

billing = load_billing_data()

month = st.sidebar.selectbox(
    "Select Billing Month",
    sorted(
        billing["month"].unique(),
        reverse=True
    )
)

# Resource tag management

st.header("Resource Tag Management")

st.caption(
    "Required tags: Department, Project, "
    "Environment and Owner."
)

tags = load_resource_tags()

edited_tags = st.data_editor(
    tags,
    disabled=[
        "resource_id",
        "service",
        "region"
    ],
    hide_index=True,
    use_container_width=True,
    key="resource_tag_editor"
)

if st.button("Save Resource Tags"):

    save_resource_tags(edited_tags)

    st.success(
        "Resource tags saved successfully!"
    )

# Tag compliance overview

st.header("Tag Compliance Overview")

summary = get_tag_summary(edited_tags)

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Total Resources",
    summary["total"]
)

col2.metric(
    "Compliant Resources",
    summary["compliant"]
)

col3.metric(
    "Non-Compliant Resources",
    summary["non_compliant"]
)

col4.metric(
    "Tag Compliance",
    f'{summary["compliance_percentage"]:.2f}%'
)

st.progress(
    summary["compliance_percentage"] / 100
)

if summary["non_compliant"] > 0:

    st.warning(
        f'{summary["non_compliant"]} resources '
        "have missing required tags."
    )

else:

    st.success(
        "All resources are fully tagged."
    )

compliance = analyze_tag_compliance(
    edited_tags
)

compliance_counts = (
    compliance["status"]
    .value_counts()
    .rename_axis("status")
    .reset_index(name="resources")
)

fig = px.pie(
    compliance_counts,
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

# Missing tags

st.subheader("Resources with Missing Tags")

missing = compliance[
    compliance["status"] == "Non-Compliant"
]

if missing.empty:

    st.success("No missing tags detected.")

else:

    st.dataframe(
        missing[
            [
                "resource_id",
                "service",
                "region",
                "missing_tags",
                "status"
            ]
        ],
        hide_index=True,
        use_container_width=True
    )

# Cost allocation

st.header("Cloud Cost Allocation")

allocation_tag = st.selectbox(
    "Group Costs By",
    REQUIRED_TAGS,
    format_func=str.title
)

allocated = get_cost_by_tag(
    month,
    allocation_tag,
    edited_tags
)

total_cost = allocated["cost"].sum()

untagged_cost = get_untagged_cost(
    month,
    edited_tags
)

col1, col2, col3 = st.columns(3)

col1.metric(
    "Total Cloud Cost",
    f"${total_cost:,.2f}"
)

col2.metric(
    "Fully Tagged Resource Cost",
    f"${total_cost - untagged_cost:,.2f}"
)

col3.metric(
    "Cost of Incompletely Tagged Resources",
    f"${untagged_cost:,.2f}"
)

col1, col2 = st.columns(2)

with col1:

    fig = px.bar(
        allocated,
        x=allocation_tag,
        y="cost",
        color=allocation_tag,
        title="Cost Allocation Breakdown",
        labels={"cost": "Cost (USD)"}
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

with col2:

    fig = px.pie(
        allocated,
        names=allocation_tag,
        values="cost",
        hole=0.4,
        title="Cost Distribution"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

# Detailed report

st.subheader("Detailed Cost Allocation Report")

allocated["percentage"] = (
    allocated["cost"] / total_cost * 100
    if total_cost else 0
)

st.dataframe(
    allocated.round(2),
    hide_index=True,
    use_container_width=True
)

st.download_button(
    label="Download Cost Allocation Report",
    data=allocated.to_csv(
        index=False
    ).encode("utf-8"),
    file_name=f"cost_allocation_{month}.csv",
    mime="text/csv"
)

st.download_button(
    label="Download Tag Compliance Report",
    data=compliance.to_csv(
        index=False
    ).encode("utf-8"),
    file_name="tag_compliance_report.csv",
    mime="text/csv"
)

st.subheader("Resource-Level Billing Records")

st.dataframe(
    get_allocated_costs(month, edited_tags),
    hide_index=True,
    use_container_width=True
)
