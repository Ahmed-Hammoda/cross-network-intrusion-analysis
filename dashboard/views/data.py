import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.store import FAMILY_ORDER, choose_dataset, demo, meta
from dashboard.ui import BLUE, LABEL, ORANGE, amount, hbar, name_of, page, show, style, tiles
from src.config import BENIGN
from src.inference import NAMES, detect_dataset, missing_columns, raw_values, tidy_columns, true_labels

page("Load data", "Open the traffic we kept aside for testing, or load your own file. Every file is checked before the model can use it.")

PROJECT, OWN = "Project test traffic", "My own CSV file"
source = st.segmented_control("Source", [PROJECT, OWN], default=PROJECT, required=True, key="data_source")
if source == PROJECT:
    name = choose_dataset("data_name")
    df = demo(name)
else:
    up = st.file_uploader("NetFlow v3 or CICIoT2023 file (CSV or CSV.GZ, first 200,000 rows)", type=["csv", "gz"])
    if up is None:
        st.info("Choose a file with the original column names of NetFlow v3 or CICIoT2023. A label column is optional: "
                "with it, the dashboard also measures the errors.")
        st.stop()
    df = pd.read_csv(up, nrows=200_000, compression="gzip" if up.name.endswith("gz") else None)
    name = detect_dataset(df.columns)
    if name is None:
        st.error("This file has neither the NetFlow v3 nor the CICIoT2023 columns, so no detector can read it.")
        st.stop()
    df = tidy_columns(df, meta(name))
    miss = missing_columns(df, meta(name))
    if miss:
        st.error("Columns the model needs are missing: " + ", ".join(miss))
        st.stop()

m = meta(name)
num = df[m["raw_columns"]].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
bad = num.isna().any(axis=1)
clean = df[~bad].copy()
clean[m["raw_columns"]] = num[~bad]
clean = clean.reset_index(drop=True)
if clean.empty:
    st.error("No complete row is left in this file.")
    st.stop()
st.session_state["loaded"] = {"name": name, "df": clean, "own": source == OWN}

fam = true_labels(clean)
tiles([("Rows loaded", f"{len(df):,}", NAMES[name]), ("Rows with missing or infinite values", f"{int(bad.sum()):,}", "left out automatically"),
       ("Columns the model needs", f"{len(m['raw_columns'])} of {len(m['raw_columns'])}", "all found"),
       ("Attack share", f"{100 * np.mean(fam != BENIGN):.0f} %" if fam is not None else "unknown",
        "from the labels" if fam is not None else "no label column")])

left, right = st.columns([1, 1.25], gap="large")
with left:
    if fam is not None:
        n = pd.Series(fam).value_counts().reindex([f for f in FAMILY_ORDER if f in set(fam)])
        show(hbar(["Normal traffic" if f == BENIGN else f for f in n.index], n.values, "Rows per traffic type", fmt="{:,.0f}",
                  hover="%{y}: %{x:,} rows"), "types")
with right:
    units = raw_values(clean, name, m)
    cols = list(m["transform"])
    f = st.selectbox("Compare normal and attack traffic on", cols, format_func=name_of,
                     index=cols.index("in_bytes_per_pkt" if name == "netflow" else "Max"))
    x = np.log10(units[f].clip(lower=0) + 1)
    top = max(float(x.max()), .1)
    groups = [("Normal", fam == BENIGN, BLUE), ("Attack", fam != BENIGN, ORANGE)] if fam is not None else [
        ("All rows", np.ones(len(x), bool), BLUE)]
    fig = go.Figure()
    for label, mask, color in groups:
        fig.add_histogram(x=x[mask], name=label, marker_color=color, opacity=.62, histnorm="percent",
                          xbins=dict(start=0, end=top * 1.02, size=top / 45), hovertemplate=f"{label}: %{{y:.1f}} %<extra></extra>")
    style(fig, 350, None, None, "% of each group", legend=len(groups) > 1)
    ticks = np.arange(0, np.ceil(top) + 1)
    fig.update_xaxes(tickvals=ticks, ticktext=[f"{10 ** t:,.0f}" if t else "0" for t in ticks], title=f"{name_of(f)} (log scale)")
    fig.update_layout(barmode="overlay", bargap=.04, barcornerradius=0)
    show(fig, "compare")
    if fam is not None and (fam == BENIGN).any() and (fam != BENIGN).any():
        u = LABEL[f][1]
        st.caption(f"Typical value (median): normal {amount(units.loc[fam == BENIGN, f].median(), u)}, "
                   f"attack {amount(units.loc[fam != BENIGN, f].median(), u)}.")

st.markdown("### The rows")
st.dataframe(clean.head(500), width="stretch", height=280)
st.caption("A sample of the rows no model was trained on, with every traffic type represented, so rare attacks are more frequent "
           "here than in reality. The first 500 rows are shown." if source == PROJECT else "The first 500 rows are shown.")
