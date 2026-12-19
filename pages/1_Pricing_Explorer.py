"""Module 1 - Cloud Service Pricing Explorer (Streamlit page)."""
import json
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from core import pricing, storage  # noqa: E402

st.set_page_config(page_title="Pricing Explorer", layout="wide")
st.title("Module 1: Cloud Service Pricing Explorer")
st.caption("Retrieve cloud service prices from the Floci Pricing API. Gaps are filled with "
           "clearly labelled documented assumptions.")

# ---------- Connection ----------
with st.sidebar:
    st.header("Floci connection")
    endpoint = st.text_input("Endpoint", config.FLOCI_ENDPOINT)
    client = pricing.get_pricing_client(endpoint)
    connected, conn_msg = pricing.check_connection(client)
    (st.success if connected else st.error)(conn_msg)
    use_fallback = st.toggle("Fill gaps with documented assumptions", value=True)


@st.cache_data(ttl=600, show_spinner=False)
def cached_services(ep: str) -> list[dict]:
    return pricing.list_services(pricing.get_pricing_client(ep))


@st.cache_data(ttl=600, show_spinner=False)
def cached_values(ep: str, service_code: str, attribute: str) -> list[str]:
    try:
        return pricing.get_attribute_values(pricing.get_pricing_client(ep), service_code, attribute)
    except Exception:  # noqa: BLE001 - attribute may not exist in Floci's snapshot
        return []


fallback = pricing.load_fallback_prices()


def fallback_values(service_code: str, attribute: str) -> list[str]:
    attrs = fallback.loc[fallback["service_code"] == service_code, "attributes"].map(json.loads)
    return sorted({a[attribute] for a in attrs if attribute in a})


# ---------- Selection ----------
floci_services = [s["ServiceCode"] for s in cached_services(endpoint)] if connected else []
service_codes = list(dict.fromkeys(list(config.SUPPORTED_SERVICES) + floci_services))

c1, c2 = st.columns(2)
service_code = c1.selectbox(
    "Service", service_codes,
    format_func=lambda c: config.SUPPORTED_SERVICES.get(c, c)
    + ("  (in Floci)" if c in floci_services else ""),
)
regions = sorted(set((cached_values(endpoint, service_code, "regionCode") if connected else [])
                     + fallback_values(service_code, "regionCode"))) or [config.AWS_REGION]
region = c2.selectbox("Region", regions,
                      index=regions.index("us-east-1") if "us-east-1" in regions else 0)

filters = {}
filter_attrs = config.SERVICE_FILTERS.get(service_code, [])
if filter_attrs:
    cols = st.columns(len(filter_attrs))
    for col, attr in zip(cols, filter_attrs):
        options = sorted(set((cached_values(endpoint, service_code, attr) if connected else [])
                             + fallback_values(service_code, attr)))
        choice = col.selectbox(attr, ["(any)"] + options, key=f"{service_code}-{attr}")
        if choice != "(any)":
            filters[attr] = choice

if st.button("Get prices", type="primary"):
    with st.spinner("Querying Floci Pricing API..."):
        df, warn = pricing.explore_prices(client, service_code, region, filters, use_fallback)
    st.session_state["results"] = df
    st.session_state["warning"] = warn
    st.session_state["query"] = {"service": service_code, "region": region, **filters}

# ---------- Results ----------
df = st.session_state.get("results")
if df is not None:
    if st.session_state.get("warning"):
        st.warning(st.session_state["warning"])
    st.subheader("Results")
    st.caption(f"Query: {st.session_state['query']}")

    if df.empty:
        st.info("No prices found. Try '(any)' on the filters or another service.")
    else:
        n_floci = int((df["source"] == config.SOURCE_FLOCI).sum())
        m1, m2, m3 = st.columns(3)
        m1.metric("Price records", len(df))
        m2.metric("From Floci API", n_floci)
        m3.metric("Documented assumptions", len(df) - n_floci)

        show = df[["source", "configuration", "description", "pricing_model", "lease_term",
                   "purchase_option", "unit", "price_per_unit_usd", "region", "sku"]]
        st.dataframe(
            show.style.apply(lambda r: ["background-color: rgba(255, 165, 0, 0.18)"] * len(r)
                             if r["source"] == config.SOURCE_ASSUMPTION else [""] * len(r), axis=1),
            width="stretch", hide_index=True,
            column_config={"price_per_unit_usd": st.column_config.NumberColumn(
                "Price (USD / unit)", format="$%.7f")},
        )
        st.caption("Rows shaded amber are documented assumptions, not Floci API responses.")

        # Chart: compare prices that share the most common unit
        unit = df["unit"].mode().iat[0]
        chart = (df[df["unit"] == unit]
                 .assign(label=lambda d: d["configuration"] + " · " + d["pricing_model"])
                 .groupby("label")["price_per_unit_usd"].min().sort_values())
        if len(chart) > 1:
            st.markdown(f"**Price comparison (USD per {unit})**")
            chart_df = chart.reset_index().rename(columns={"label": "Configuration",
                                                           "price_per_unit_usd": "Price (USD)"})
            st.altair_chart(
                alt.Chart(chart_df).mark_bar().encode(
                    x=alt.X("Configuration:N", sort="y", axis=alt.Axis(labelAngle=-30, labelLimit=220)),
                    y=alt.Y("Price (USD):Q", scale=alt.Scale(zero=True, nice=True)),
                    tooltip=["Configuration", alt.Tooltip("Price (USD):Q", format="$.6f")],
                ).properties(height=320),
                width="stretch",
            )

        b1, b2 = st.columns(2)
        if b1.button("Save to price store (used by Modules 4 and 5)"):
            total = storage.save_prices(df)
            st.success(f"Saved. Price store now holds {total} records in data/prices.csv")
        b2.download_button("Download these results (CSV)", df.to_csv(index=False),
                           file_name=f"prices_{service_code}_{region}.csv", mime="text/csv")

# ---------- Saved store ----------
st.divider()
st.subheader("Saved price store")
saved = storage.load_saved_prices()
if saved.empty:
    st.caption("Nothing saved yet. Run a query and click Save.")
else:
    st.caption(f"{len(saved)} records in data/prices.csv")
    st.dataframe(saved[["source", "service_code", "region", "configuration", "pricing_model",
                        "unit", "price_per_unit_usd", "retrieved_at"]],
                 width="stretch", hide_index=True)
    if st.button("Clear price store"):
        storage.clear_saved_prices()
        st.rerun()
