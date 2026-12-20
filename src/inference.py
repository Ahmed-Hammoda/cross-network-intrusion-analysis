"""From raw traffic to an explained prediction: the code behind the dashboard.

    det = Detector("netflow")                 # loads the two final random forests
    X = det.features(raw)                     # raw NetFlow v3 / CICIoT2023 columns -> the model features
    out = det.predict(X)                      # attack probability, verdict and family of every row
    why = det.explain(X.iloc[0], "is_attack") # how much every feature pushed the decision

The transformation parameters (median, scale, Yeo-Johnson lambda) are read from models/<dataset>_meta.json, which
src/build_dashboard_assets.py writes after checking that they reproduce the features of phase 5.
"""
import json

import joblib
import numpy as np
import pandas as pd
from scipy import stats

from src.config import BENIGN, ROOT, _TAXONOMY_NORM, _norm

MODEL_DIR = ROOT / "models"
TARGETS = ["is_attack", "attack_family"]
NAMES = {"netflow": "NetFlow (4 networks)", "iot23": "CICIoT2023 (IoT)"}
FLAG_BITS = {"fin": 1, "syn": 2, "rst": 4, "psh": 8, "ack": 16, "urg": 32, "ece": 64, "cwr": 128}
L7 = {"unknown": 0, "ftp": 1, "dns": 5, "http": 7, "ntp": 9, "netbios": 10, "tls": 91, "ssh": 92}


# ------------------------------------------------------------------------------------------------ raw columns
def _key(c):
    return "".join(ch for ch in str(c).lower() if ch.isalnum())


def tidy_columns(df, meta):
    """Give the columns of a raw file the names used in the project ('Protocol Type' -> 'Protocol_Type')."""
    known = {_key(c): c for c in meta["raw_columns"]}
    df = df.rename(columns={c: known[_key(c)] for c in df.columns if _key(c) in known})
    if "L7_MAIN" in meta["raw_columns"] and "L7_MAIN" not in df and "L7_PROTO" in df:
        df = df.assign(L7_MAIN=pd.to_numeric(df["L7_PROTO"], errors="coerce").fillna(0).astype("int64"))
    return df


def missing_columns(df, meta):
    return [c for c in meta["raw_columns"] if c not in df.columns]


def detect_dataset(columns):
    """Which detector can read a file with these columns: 'netflow', 'iot23' or None."""
    cols = {_key(c) for c in columns}
    if {"inbytes", "inpkts", "clienttcpflags"} <= cols:
        return "netflow"
    if {"headerlength", "rate", "synflagnumber"} <= cols:
        return "iot23"
    return None


def true_labels(df):
    """Family and attack / benign of the rows, if the file carries a label column we know; otherwise None."""
    if "attack_family" in df:
        fam = df["attack_family"].astype(str)
    else:
        col = next((c for c in ("Attack", "attack_label", "Label", "label") if c in df and df[c].dtype.kind not in "iuf"), None)
        if col is None:
            return None
        fam = df[col].map(lambda v: _TAXONOMY_NORM.get(_norm(v), (None, None))[1])
        if fam.isna().any():
            return None
    return fam.to_numpy(dtype=object)


# ------------------------------------------------------------------------------------------------ features
def netflow_created(d, l7_top):
    """The features of 08_features_netflow before the log and the scaling."""
    f = pd.DataFrame(index=d.index)
    f["in_bytes_per_pkt"] = d["IN_BYTES"] / d["IN_PKTS"].replace(0, np.nan)
    f["out_in_ratio"] = d["OUT_BYTES"] / d["IN_BYTES"].replace(0, np.nan)
    f = f.fillna(0)
    f["one_packet"] = d["IN_PKTS"] == 1
    f["syn_only"] = (d["PROTOCOL"] == 6) & (d["CLIENT_TCP_FLAGS"] == 2)
    f["hit_timeout"] = d["FLOW_DURATION_MILLISECONDS"] >= 120_000
    f["port_well_known"] = d["L4_DST_PORT"] <= 1023
    f["port_registered"] = d["L4_DST_PORT"].between(1024, 49151)
    f["proto_udp"] = d["PROTOCOL"] == 17
    f["proto_other"] = ~d["PROTOCOL"].isin([6, 17])
    for side in ("client", "server"):
        for name, bit in FLAG_BITS.items():
            f[f"{side}_{name}"] = (d[f"{side.upper()}_TCP_FLAGS"].astype("int64") & bit) > 0
    names = {v: k for k, v in L7.items()}
    for c in l7_top:
        f[f"l7_{names.get(c, c)}"] = d["L7_MAIN"] == c
    f["l7_other"] = ~d["L7_MAIN"].isin(l7_top)
    return f


def iot_created(d):
    f = pd.DataFrame(index=d.index)
    f["size_range"] = d["Max"] - d["Min"]
    f["size_cv"] = (d["Std"] / d["AVG"].replace(0, np.nan)).fillna(0)
    for name, code in {"ICMP": 1, "UDP": 17, "GRE": 47}.items():
        f[f"proto_{name}"] = d["Protocol_Type"] == code
    return f


def apply_transform(x, t):
    x = np.asarray(x, dtype="float64")
    if t["how"] == "log1p":
        x = np.log1p(x)
    elif t["how"] == "yeo-johnson":
        x = stats.yeojohnson(x, lmbda=t["lambda"])
    return (x - t["median"]) / t["scale"]


def invert_transform(z, t):
    """Scaled model value -> value in its own unit (bytes, packets, ...)."""
    x = np.asarray(z, dtype="float64") * t["scale"] + t["median"]
    if t["how"] == "log1p":
        return np.expm1(x)
    if t["how"] == "yeo-johnson":
        lam = t["lambda"]
        pos = np.expm1(x) if abs(lam) < 1e-12 else np.power(np.maximum(lam * x + 1, 1e-300), 1 / lam) - 1
        return np.maximum(pos, 0)
    return x


def raw_values(d, name, meta):
    """Every model feature in its own unit, before the log and the scaling."""
    made = netflow_created(d, meta["l7_top"]) if name == "netflow" else iot_created(d)
    return pd.DataFrame({c: made[c] if c in made else d[c] for c in meta["features"]}).astype("float64")


def make_features(d, name, meta):
    R = raw_values(d, name, meta)
    for c, t in meta["transform"].items():
        R[c] = apply_transform(R[c].clip(lower=0), t)
    return R.astype("float32")


# ------------------------------------------------------------------------------------------------ detector
def load_meta(name):
    return json.loads((MODEL_DIR / f"{name}_meta.json").read_text(encoding="utf-8"))


def models_ready(name):
    return all((MODEL_DIR / f"{name}_{t}.joblib").exists() for t in TARGETS)


def tree_contributions(model, x):
    """Split a random-forest probability into one part per feature, exactly.

    The row walks down every tree. Each time a node splits on feature f, the class shares change; that change is
    credited to f. Starting share + all the credits = the probability the forest returns (Saabas, 2014).
    Returns (starting probabilities, array features x classes).
    """
    x32 = np.asarray(x, dtype="float32").reshape(1, -1)
    out, base = np.zeros((x32.shape[1], len(model.classes_))), np.zeros(len(model.classes_))
    for est in model.estimators_:
        t = est.tree_
        nodes = est.decision_path(x32).indices
        share = t.value[nodes, 0, :]
        share = share / share.sum(axis=1, keepdims=True)
        base += share[0]
        np.add.at(out, t.feature[nodes[:-1]], np.diff(share, axis=0))
    n = len(model.estimators_)
    return base / n, out / n


class Detector:
    """The two final random forests of one dataset: attack or benign, and attack family."""

    def __init__(self, name):
        self.name, self.meta = name, load_meta(name)
        self.columns = self.meta["features"]
        self.models = {t: joblib.load(MODEL_DIR / f"{name}_{t}.joblib") for t in TARGETS}

    def features(self, raw):
        return make_features(tidy_columns(raw, self.meta), self.name, self.meta)

    def predict(self, X, threshold=0.5):
        """One row per input row. `threshold` is the attack probability from which an alert is raised."""
        for m in self.models.values():
            m.n_jobs = 1 if len(X) < 200 else -1
        X = X[self.columns]
        b, f = self.models["is_attack"], self.models["attack_family"]
        p = b.predict_proba(X)[:, list(b.classes_).index("Attack")]
        P = pd.DataFrame(f.predict_proba(X), columns=f.classes_, index=X.index)
        attacks = P.drop(columns=BENIGN)
        out = pd.DataFrame({"attack probability": p, "alert": p >= threshold}, index=X.index)
        out["family"] = np.where(out["alert"], attacks.idxmax(axis=1), BENIGN)
        rest = attacks.sum(axis=1).replace(0, np.nan)
        out["family confidence"] = np.where(out["alert"], (attacks.max(axis=1) / rest).fillna(0), 1 - p)
        return out, P

    def explain(self, x, target="is_attack", cls="Attack"):
        """Contribution of every feature to the probability of `cls` for one row, largest first."""
        m = self.models[target]
        base, C = tree_contributions(m, x[self.columns])
        k = list(m.classes_).index(cls)
        c = pd.Series(C[:, k], index=self.columns)
        return float(base[k]), c.reindex(c.abs().sort_values(ascending=False).index)

    def in_units(self, x):
        """The model values of one row (or a table) in their own units."""
        x = x[self.columns].astype("float64").copy()
        for c, t in self.meta["transform"].items():
            x[c] = invert_transform(x[c], t)
        return x
