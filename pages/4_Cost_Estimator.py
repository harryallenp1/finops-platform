"""Module 4 - Cloud Infrastructure Cost Estimator (Streamlit page)."""
import json
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from core import estimator as est_mod, pricing, scenarios as sc, storage  # noqa: E402

st.set_page_config(page_title="Cost Estimator", layout="wide")
st.title("Module 4: Infrastructure Cost Estimator")
st.caption("Estimates the cost of a Module 3 scenario using prices from Module 1 "
           "(Floci Pricing API first, documented assumptions to fill gaps).")

sc.seed_samples_if_empty()
all_scenarios = sc.list_scenarios()
if not all_scenarios:
    st.info("No scenarios yet. Create one in the Infrastructure Builder (Module 3).")
    st.stop()

FLOCI_QUERIES = [("AmazonEC2", {}), ("AmazonS3", {}), ("AWSLambda", {})]


def refresh_floci_prices() -> str:
    client = pricing.get_pricing_client()
    ok, msg = pricing.check_connection(client)
    if not ok:
        return f"error|{msg}"
    frames = []
    for svc, filters in FLOCI_QUERIES:
        df, _warn = pricing.explore_prices(client, svc, "us-east-1", filters, include_fallback=False)
        frames.append(df)
    live = pd.concat(frames, ignore_index=True)
    if live.empty:
        return "error|Floci returned no prices."
    total = storage.save_prices(live)
    return f"success|Saved {len(live)} Floci prices (price store now holds {total} records)."


def money(x: float) -> str:
    return f"${x:,.2f}" if abs(x) >= 0.01 or x == 0 else f"${x:,.4f}"


# ---------- Controls ----------
with st.sidebar:
    st.header("Prices")
    if st.button("Refresh prices from Floci", width="stretch",
                 help="Fetches EC2, S3 and Lambda prices from Floci and saves them, so the "
                      "estimate uses actual API prices instead of assumptions where possible."):
        st.session_state["refresh_msg"] = refresh_floci_prices()
    if "refresh_msg" in st.session_state:
        kind, msg = st.session_state["refresh_msg"].split("|", 1)
        (st.success if kind == "success" else st.error)(msg)

names = {s["id"]: s["name"] for s in all_scenarios}
c1, c2 = st.columns([3, 2])
scenario_id = c1.selectbox("Scenario", list(names), format_func=names.get, key="est-scenario")
model = c2.radio("Pricing model", ["OnDemand", "Reserved"], horizontal=True,
                 format_func=lambda m: "On-Demand" if m == "OnDemand" else "Reserved (1 yr, No Upfront)",
                 help="Reserved applies to EC2 and RDS instance hours where a Reserved price is known. "
                      "Module 5 compares pricing models in detail.")

scenario = sc.load_scenario(scenario_id)
estimate = est_mod.estimate_scenario(scenario, pricing_model=model)
items = estimate.to_frame()

# ---------- Headline numbers ----------
st.subheader(f"{scenario['name']}")
st.caption(f"{scenario.get('department', '')} · {scenario.get('environment', '')} · "
           f"{scenario.get('region', '')} · {len(scenario['resources'])} resources")

m1, m2, m3, m4 = st.columns(4)
m1.metric("Estimated monthly cost", money(estimate.monthly))
m2.metric("Estimated annual cost", money(estimate.annual))
m3.metric("Daily (average)", money(estimate.daily))
m4.metric("Hourly (average)", money(estimate.hourly))

floci_cost = items.loc[items["price_source"] == config.SOURCE_FLOCI, "monthly_cost"].sum()
share = floci_cost / estimate.monthly * 100 if estimate.monthly else 0
st.caption(f"{share:.0f}% of this estimate uses prices from the Floci Pricing API; the rest uses "
           "documented assumptions. Use 'Refresh prices from Floci' in the sidebar to update.")

if estimate.missing:
    st.warning("Some components could not be priced and are counted as $0: "
               + "; ".join(f"{i.resource} - {i.component}" for i in estimate.missing))

# ---------- Breakdown charts ----------
by_service = estimate.by_service().assign(Service=lambda d: d["service"].map(est_mod.service_label))
by_resource = estimate.by_resource().assign(Service=lambda d: d["service"].map(est_mod.service_label))

left, right = st.columns(2)
with left:
    st.markdown("**Monthly cost by service**")
    if not by_service.empty:
        base = alt.Chart(by_service).encode(
            theta=alt.Theta("monthly_cost:Q", stack=True),
            color=alt.Color("Service:N", legend=alt.Legend(orient="bottom", columns=3)),
            tooltip=["Service", alt.Tooltip("monthly_cost:Q", title="Monthly", format="$,.2f"),
                     alt.Tooltip("share:Q", title="Share", format=".1%")])
        st.altair_chart(base.mark_arc(innerRadius=60), width="stretch")
with right:
    st.markdown("**Monthly cost by resource**")
    if not by_resource.empty:
        st.altair_chart(
            alt.Chart(by_resource).mark_bar().encode(
                y=alt.Y("resource:N", sort="-x", title=None),
                x=alt.X("monthly_cost:Q", title="Monthly cost (USD)",
                        scale=alt.Scale(zero=True), axis=alt.Axis(format="$,.0f")),
                color=alt.Color("Service:N", legend=None),
                tooltip=["resource", "Service",
                         alt.Tooltip("monthly_cost:Q", title="Monthly", format="$,.2f"),
                         alt.Tooltip("annual_cost:Q", title="Annual", format="$,.2f")],
            ).properties(height=max(160, 42 * len(by_resource))),
            width="stretch")

# ---------- Tables ----------
st.markdown("**Cost per service**")
st.dataframe(
    by_service[["Service", "monthly_cost", "annual_cost", "share"]],
    hide_index=True, width="stretch",
    column_config={"monthly_cost": st.column_config.NumberColumn("Monthly", format="$%.2f"),
                   "annual_cost": st.column_config.NumberColumn("Annual", format="$%.2f"),
                   "share": st.column_config.ProgressColumn("Share of total", format="percent",
                                                            min_value=0, max_value=1)})

st.markdown("**Cost per resource component**")
show = items.assign(Service=items["service"].map(est_mod.service_label))
st.dataframe(
    show[["resource", "Service", "component", "quantity", "unit", "unit_price", "hourly_rate",
          "monthly_cost", "annual_cost", "price_source", "note"]].style.apply(
        lambda r: ["background-color: rgba(255, 165, 0, 0.18)"] * len(r)
        if r["price_source"] == config.SOURCE_ASSUMPTION else
        (["background-color: rgba(255, 60, 60, 0.18)"] * len(r)
         if r["price_source"] == est_mod.SOURCE_MISSING else [""] * len(r)), axis=1),
    hide_index=True, width="stretch",
    column_config={
        "resource": "Resource", "component": "Component", "quantity": st.column_config.NumberColumn(
            "Quantity", format="%.2f"), "unit": "Unit",
        "unit_price": st.column_config.NumberColumn("Unit price", format="$%.7f"),
        "hourly_rate": st.column_config.NumberColumn("Rate while running ($/h)", format="$%.4f"),
        "monthly_cost": st.column_config.NumberColumn("Monthly", format="$%.2f"),
        "annual_cost": st.column_config.NumberColumn("Annual", format="$%.2f"),
        "price_source": "Price source", "note": "Assumption / note"})
st.caption("Amber rows use documented assumptions; red rows have no price. "
           "Unshaded rows use Floci Pricing API prices.")

with st.expander("Calculation method and assumptions", expanded=False):
    st.markdown("**Formula:** monthly cost = quantity x unit price. "
                "Example from the brief: 3 instances x $0.05/h x 730 h = $109.50/month.")
    for a in estimate.assumptions:
        st.markdown(f"- {a}")
    notes = sorted({n for n in items["note"] if n})
    if notes:
        st.markdown("**Component-specific assumptions**")
        for n in notes:
            st.markdown(f"- {n}")

d1, d2 = st.columns(2)
d1.download_button("Download line items (CSV)", items.to_csv(index=False),
                   file_name=f"estimate_{scenario_id}_{model}.csv", mime="text/csv", width="stretch")
d2.download_button("Download estimate summary (JSON)", json.dumps({
    "scenario": scenario["name"], "region": estimate.region, "pricing_model": model,
    "monthly_usd": round(estimate.monthly, 2), "annual_usd": round(estimate.annual, 2),
    "daily_usd": round(estimate.daily, 2), "hourly_usd": round(estimate.hourly, 4),
    "by_service": by_service[["Service", "monthly_cost"]].round(2).to_dict("records"),
    "assumptions": estimate.assumptions}, indent=2),
    file_name=f"estimate_{scenario_id}_{model}.json", mime="application/json", width="stretch")

# ---------- All scenarios ----------
st.divider()
st.subheader("Compare all scenarios")
comparison = est_mod.compare_scenarios(all_scenarios, model)
st.altair_chart(
    alt.Chart(comparison).mark_bar().encode(
        x=alt.X("Monthly (USD):Q", scale=alt.Scale(zero=True), axis=alt.Axis(format="$,.0f")),
        y=alt.Y("Scenario:N", sort="-x", title=None),
        tooltip=["Scenario", "Department", alt.Tooltip("Monthly (USD):Q", format="$,.2f"),
                 alt.Tooltip("Annual (USD):Q", format="$,.2f")],
    ).properties(height=max(140, 40 * len(comparison))), width="stretch")
st.dataframe(comparison, hide_index=True, width="stretch", column_config={
    "Monthly (USD)": st.column_config.NumberColumn(format="$%.2f"),
    "Annual (USD)": st.column_config.NumberColumn(format="$%.2f"),
    "Daily (USD)": st.column_config.NumberColumn(format="$%.2f"),
    "From Floci (%)": st.column_config.NumberColumn(format="%.0f%%")})
