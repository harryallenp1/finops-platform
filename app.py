"""Intelligent Cloud FinOps Platform - Home page.

Run:  streamlit run app.py
"""
import streamlit as st

import config
from core import pricing, storage

st.set_page_config(page_title="Cloud FinOps Platform", layout="wide")
st.title("Intelligent Cloud FinOps Platform")
st.caption("INFO49971 Cloud Economics · Term Project · Floci + Python + Streamlit")

ok, msg = pricing.check_connection(pricing.get_pricing_client())
(st.success if ok else st.warning)(f"{msg}  ({config.FLOCI_ENDPOINT})")

saved = storage.load_saved_prices()
c1, c2, c3 = st.columns(3)
c1.metric("Saved price records", len(saved))
c2.metric("From Floci API", int((saved["source"] == config.SOURCE_FLOCI).sum()) if len(saved) else 0)
c3.metric("Documented assumptions",
          int((saved["source"] == config.SOURCE_ASSUMPTION).sum()) if len(saved) else 0)

st.markdown("""
### Modules
| # | Module | Status |
|---|---|---|
| 1 | Cloud Service Pricing Explorer | Ready (open Pricing Explorer in the sidebar) |
| 3 | Infrastructure Configuration Builder | Ready (open Infrastructure Builder in the sidebar) |
| 4 | Infrastructure Cost Estimator | Ready (open Cost Estimator in the sidebar) |
| 5 | Pricing Model Comparison (integration) | Reads `data/prices.csv` |

**Data labelling:** every price row carries a `source` column —
*Floci Pricing API* (actual emulator response) or *Documented assumption*
(approximate public list price used where Floci's bundled snapshot has no data).
""")
