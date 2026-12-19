"""Module 3 - Cloud Infrastructure Configuration Builder (Streamlit page)."""
import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import pricing, scenarios as sc, storage  # noqa: E402

st.set_page_config(page_title="Infrastructure Builder", layout="wide")
st.title("Module 3: Infrastructure Configuration Builder")
st.caption("Define hypothetical cloud environments. Each saved scenario is stored in "
           "data/scenarios/ and is priced by Module 4 (Cost Estimator).")

NEW = "__new__"
REGIONS = ["us-east-1", "us-west-2", "ca-central-1", "eu-west-1"]
META_KEYS = {"meta-name": "name", "meta-desc": "description", "meta-region": "region",
             "meta-dept": "department", "meta-env": "environment"}

if sc.seed_samples_if_empty():
    st.toast("Added 3 sample scenarios from the project brief.")

# Types already priced in Module 1 are offered in the dropdowns as well
known_prices = pd.concat([storage.load_saved_prices(), pricing.load_fallback_prices()],
                         ignore_index=True)


# ---------- State helpers ----------
def load_into_draft(scenario: dict) -> None:
    st.session_state["draft"] = json.loads(json.dumps(scenario))
    for k in [k for k in st.session_state if str(k).startswith("res-")]:
        del st.session_state[k]  # forget unsaved edits from the previous scenario
    for wkey, field in META_KEYS.items():
        st.session_state[wkey] = scenario.get(field, "")


def on_pick() -> None:
    pick = st.session_state["picker"]
    load_into_draft(sc.new_scenario() if pick == NEW else sc.load_scenario(pick))


def flash(kind: str, msg: str) -> None:
    st.session_state["flash"] = (kind, msg)


def draft_from_widgets() -> dict:
    d = st.session_state["draft"]
    for wkey, field in META_KEYS.items():
        d[field] = st.session_state.get(wkey, d.get(field, ""))
    for r in d["resources"]:
        for key, *_ in sc.SERVICE_SCHEMAS[r["service"]]["fields"]:
            wkey = f"res-{r['id']}-{key}"
            if wkey in st.session_state:
                r["config"][key] = st.session_state[wkey]
        nkey = f"res-{r['id']}-name"
        if nkey in st.session_state:
            r["name"] = st.session_state[nkey]
    return d


def do_save(as_new: bool = False) -> None:
    d = draft_from_widgets()
    if as_new:
        d = {**d, "id": "", "name": d["name"] if d["name"] else "New scenario"}
        if any(s["name"] == d["name"] for s in sc.list_scenarios()):
            d["name"] = f"{d['name']} (copy)"
    try:
        saved = sc.save_scenario(d)
    except ValueError as exc:
        flash("error", f"Not saved: {exc}")
        return
    load_into_draft(saved)
    st.session_state["picker"] = saved["id"]
    flash("success", f"Saved '{saved['name']}' to data/scenarios/{saved['id']}.json")


def do_delete() -> None:
    d = st.session_state["draft"]
    if d.get("id"):
        sc.delete_scenario(d["id"])
        flash("success", f"Deleted '{d['name']}'")
    st.session_state["picker"] = NEW
    load_into_draft(sc.new_scenario())


def do_add_resource() -> None:
    draft_from_widgets()
    service = st.session_state["add-service"]
    st.session_state["draft"]["resources"].append(sc.new_resource(service))


def do_remove(resource_id: str) -> None:
    draft_from_widgets()
    d = st.session_state["draft"]
    d["resources"] = [r for r in d["resources"] if r["id"] != resource_id]


def do_import() -> None:
    upload = st.session_state.get("import-file")
    if upload is None:
        return
    try:
        saved = sc.import_scenario(upload.getvalue().decode("utf-8"))
    except (ValueError, KeyError) as exc:
        flash("error", f"Import failed: {exc}")
        return
    load_into_draft(saved)
    st.session_state["picker"] = saved["id"]
    flash("success", f"Imported '{saved['name']}'")


# ---------- Scenario picker ----------
all_scenarios = sc.list_scenarios()
ids = [s["id"] for s in all_scenarios]
names = {s["id"]: s["name"] for s in all_scenarios}

if "picker" not in st.session_state or (st.session_state["picker"] != NEW
                                        and st.session_state["picker"] not in ids):
    st.session_state["picker"] = ids[0] if ids else NEW
    on_pick()
if "draft" not in st.session_state:
    on_pick()

st.selectbox("Scenario", [NEW] + ids, key="picker", on_change=on_pick,
             format_func=lambda i: "+ New scenario" if i == NEW else names.get(i, i))

if "flash" in st.session_state:
    kind, msg = st.session_state.pop("flash")
    (st.success if kind == "success" else st.error)(msg)

draft = st.session_state["draft"]

# ---------- 1. Scenario details ----------
st.subheader("1. Scenario details")
c1, c2, c3, c4 = st.columns([3, 2, 2, 2])
c1.text_input("Scenario name", key="meta-name", placeholder="e.g. E-commerce peak season")
if st.session_state.get("meta-region") not in REGIONS:
    st.session_state["meta-region"] = "us-east-1"
c2.selectbox("Region", REGIONS, key="meta-region")
if st.session_state.get("meta-dept") not in sc.DEPARTMENTS:
    st.session_state["meta-dept"] = sc.DEPARTMENTS[0]
c3.selectbox("Department", sc.DEPARTMENTS, key="meta-dept")
if st.session_state.get("meta-env") not in sc.ENVIRONMENTS:
    st.session_state["meta-env"] = sc.ENVIRONMENTS[0]
c4.selectbox("Environment", sc.ENVIRONMENTS, key="meta-env")
st.text_input("Description", key="meta-desc", placeholder="What this environment is for")
if st.session_state["meta-region"] != "us-east-1":
    st.info("Prices in Module 1 (Floci snapshot and documented assumptions) are for us-east-1. "
            "Module 4 will flag resources it cannot price in this region.")

# ---------- 2. Resources ----------
st.subheader("2. Resources")


def field_widget(container, rid: str, key: str, label: str, kind: str, opts, current):
    wkey = f"res-{rid}-{key}"
    if wkey not in st.session_state:
        st.session_state[wkey] = current
    if kind == "select":
        options = sc.resolve_options(opts, known_prices)
        if st.session_state[wkey] not in options:
            options = [st.session_state[wkey]] + options
        return container.selectbox(label, options, key=wkey)
    lo, hi = opts
    cast = int if kind == "int" else float
    st.session_state[wkey] = min(max(cast(st.session_state[wkey]), cast(lo)), cast(hi))
    if kind == "int":
        return container.number_input(label, min_value=int(lo), max_value=int(hi), step=1, key=wkey)
    return container.number_input(label, min_value=float(lo), max_value=float(hi), step=0.5, key=wkey)


if not draft["resources"]:
    st.caption("No resources yet. Add one below.")

for r in draft["resources"]:
    schema = sc.SERVICE_SCHEMAS[r["service"]]
    header = f"{r['name']}  |  {schema['label']}  |  {sc.describe_resource(r)}"
    with st.expander(header, expanded=False):
        top = st.columns([3, 1])
        nkey = f"res-{r['id']}-name"
        if nkey not in st.session_state:
            st.session_state[nkey] = r["name"]
        top[0].text_input("Resource name", key=nkey)
        top[1].button("Remove", key=f"rm-{r['id']}", on_click=do_remove, args=(r["id"],),
                      width="stretch")
        cols = st.columns(3)
        for i, (key, label, kind, opts, _d) in enumerate(schema["fields"]):
            field_widget(cols[i % 3], r["id"], key, label, kind, opts, r["config"][key])

a1, a2 = st.columns([3, 1])
a1.selectbox("Service to add", list(sc.SERVICE_SCHEMAS), key="add-service",
             format_func=lambda s: sc.SERVICE_SCHEMAS[s]["label"])
a2.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
a2.button("Add resource", on_click=do_add_resource, width="stretch")

# Live summary of the draft (reflects unsaved edits)
current = draft_from_widgets()
if current["resources"]:
    st.dataframe(pd.DataFrame([{"Resource": r["name"],
                                "Service": sc.SERVICE_SCHEMAS[r["service"]]["label"],
                                "Configuration": sc.describe_resource(r)}
                               for r in current["resources"]]),
                 width="stretch", hide_index=True)

# ---------- 3. Save ----------
st.subheader("3. Save")
problems = sc.validate_scenario(current)
for p in problems:
    st.caption(f"To fix before saving: {p}")

b1, b2, b3, b4 = st.columns(4)
b1.button("Save scenario" if draft.get("id") else "Create scenario", type="primary",
          on_click=do_save, disabled=bool(problems), width="stretch")
b2.button("Save as new scenario", on_click=do_save, kwargs={"as_new": True},
          disabled=bool(problems) or not draft.get("id"), width="stretch")
b3.download_button("Download JSON", json.dumps(current, indent=2),
                   file_name=f"{sc.slugify(current['name'] or 'scenario')}.json",
                   mime="application/json", width="stretch")
confirm = b4.checkbox("Confirm delete", key=f"confirm-del-{draft.get('id')}",
                      disabled=not draft.get("id"))
b4.button("Delete scenario", on_click=do_delete, disabled=not (draft.get("id") and confirm),
          width="stretch")

with st.expander("Import a scenario from JSON"):
    st.file_uploader("Scenario JSON file", type="json", key="import-file", on_change=do_import)

# ---------- 4. All scenarios ----------
st.divider()
st.subheader("All saved scenarios")
all_scenarios = sc.list_scenarios()
if not all_scenarios:
    st.caption("No saved scenarios yet.")
else:
    summary = pd.DataFrame([sc.scenario_summary(s) for s in all_scenarios])
    st.dataframe(summary, width="stretch", hide_index=True)
    st.caption(f"{len(all_scenarios)} scenario(s) in data/scenarios/. "
               "Module 4 estimates the cost of each one.")
