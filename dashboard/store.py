"""Data and models shared by the pages (loaded once, then kept in memory)."""
import pandas as pd
import streamlit as st

from src.config import BENIGN, FAMILIES, ROOT, TABLE_DIR
from src.inference import NAMES, Detector, load_meta, models_ready

DATA = ROOT / "dashboard" / "data"
FAMILY_ORDER = [BENIGN] + FAMILIES


@st.cache_resource(show_spinner="Loading the trained models (about half a minute the first time)...", max_entries=2)
def detector(name):
    return Detector(name)


@st.cache_data
def meta(name):
    return load_meta(name)


@st.cache_data
def demo(name):
    """Traffic of the test part, never used for training, with its raw columns and its true labels."""
    return pd.read_csv(DATA / f"{name}_demo.csv.gz")


@st.cache_data
def lab(name):
    """Model features of a sample of the training and test parts, for quick experiments."""
    return pd.read_parquet(DATA / f"{name}_lab.parquet")


@st.cache_data
def table(name):
    return pd.read_csv(TABLE_DIR / f"{name}.csv", index_col=0)


@st.cache_data(show_spinner="Reading the traffic...")
def demo_predictions(name):
    det = detector(name)
    return det.predict(det.features(demo(name)), threshold=0)[0]      # 0: always name the most likely attack type


@st.cache_data
def replay_weights(name):
    """Chance of every demonstration row to be replayed. Normal rows follow the real share of each network in the
    complete test part; attack rows are equally likely, so that every type is seen."""
    d = demo(name)
    w = pd.Series(1.0, index=d.index)
    if name == "netflow":
        t = table("NetFlow_model_test_per_network").loc["is_attack"].set_index("network")
        normal = t["test behaviours"] * t["benign share %"]
        b = d["attack_family"].eq(BENIGN)
        w[b] = d.loc[b, "source_dataset"].map(normal) / d.loc[b].groupby("source_dataset")["source_dataset"].transform("size")
    return w.to_numpy()


def need_models(name):
    if not models_ready(name):
        st.error("The trained models are not on this computer yet. Build them once with "
                 "`python -m src.build_dashboard_assets`, then reload this page.")
        st.stop()


def choose_dataset(key, label="Network data"):
    return st.segmented_control(label, list(NAMES), format_func=NAMES.get, default="netflow", required=True, key=key)
