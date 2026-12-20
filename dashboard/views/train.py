import io
import time

import joblib
import numpy as np
import pandas as pd
import streamlit as st
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from dashboard.store import FAMILY_ORDER, choose_dataset, lab, meta
from dashboard.ui import BLUE, ORANGE, hbar, heat, name_of, page, show, tiles
from src.config import BENIGN, RANDOM_STATE
from src.inference import make_features, true_labels

page("Train and test", "Build your own detector in a few seconds. Choose the algorithm and its settings, train it, and test it on traffic it has not seen.")
NETWORKS = {"UNSW": "UNSW (mixed lab)", "CIC18": "CIC-2018 (office)", "ToN": "ToN-IoT (industrial IoT)", "BoT": "BoT-IoT (botnet)"}
S = st.session_state

ctrl, out = st.columns([1, 2.4], gap="large")
with ctrl:
    loaded = S.get("loaded")
    own = bool(loaded and loaded["own"] and true_labels(loaded["df"]) is not None) and st.toggle("Use my uploaded file", value=False)
    if own:
        name = loaded["name"]
        L = make_features(loaded["df"], name, meta(name))
        # identical feature rows stay on one side of the split, as in the notebooks
        L["group"] = pd.util.hash_pandas_object(L, index=False)
        L["attack_family"] = true_labels(loaded["df"])
        L = L[L["attack_family"].map(L["attack_family"].value_counts()) >= 10]
        if L["attack_family"].nunique() < 2:
            st.error("The file needs at least two traffic types with 10 labelled rows each.")
            st.stop()
        first = L.drop_duplicates("group")
        strat = first["attack_family"] if first["attack_family"].value_counts().min() >= 4 else None
        train_groups, _ = train_test_split(first["group"], test_size=.3, stratify=strat, random_state=RANDOM_STATE)
        L["part"] = np.where(L["group"].isin(train_groups), "train", "test")
    else:
        name = choose_dataset("train_name")
        L = lab(name)
    feats = meta(name)["features"]
    target = st.radio("What should it predict?", ["Attack or normal", "Attack type"], horizontal=True)
    algo = st.selectbox("Algorithm", ["Random forest", "Gradient boosting", "Logistic regression"])
    params = {}
    if algo == "Random forest":
        params["n_estimators"] = st.slider("Number of trees", 10, 200, 60, 10)
        params["min_samples_leaf"] = st.slider("Smallest leaf (rows)", 1, 50, 1)
    elif algo == "Gradient boosting":
        params["max_iter"] = st.slider("Boosting rounds", 20, 300, 100, 10)
        params["learning_rate"] = st.slider("Learning rate", .01, .5, .1, .01)
    else:
        params["C"] = st.select_slider("Regularisation C", [.01, .1, 1.0, 10.0], 1.0)
    share = st.slider("Training rows to use (%)", 10, 100, 100, 10)
    hide_net = hide_fam = None
    if "source_dataset" in L:
        hide_net = st.selectbox("Hide a network from training", [None] + list(NETWORKS),
                                format_func=lambda v: NETWORKS.get(v, "None: train on all networks"))
    if hide_net is None:
        fams = [f for f in FAMILY_ORDER[1:] if f in set(L["attack_family"])]
        hide_fam = st.selectbox("Hide an attack type from training", [None] + fams, format_func=lambda v: v or "None: train on all types")
    go = st.button("Train and test", type="primary", width="stretch", icon=":material/play_arrow:")

if go:
    tr, te = L["part"].eq("train").to_numpy(copy=True), L["part"].eq("test").to_numpy(copy=True)
    if hide_net:
        tr &= L["source_dataset"].ne(hide_net).to_numpy()
        te &= L["source_dataset"].eq(hide_net).to_numpy()
    if hide_fam:
        tr &= L["attack_family"].ne(hide_fam).to_numpy()
    if share < 100:
        tr &= np.random.default_rng(RANDOM_STATE).random(len(L)) < share / 100
    binary = target == "Attack or normal"
    fam = L["attack_family"].astype(str).to_numpy()
    y = np.where(fam == BENIGN, "Normal", "Attack") if binary else fam
    if len(set(y[tr])) < 2 or not te.any():
        st.error("The training rows contain a single class. Use more rows or hide less.")
        st.stop()
    model = {"Random forest": lambda: RandomForestClassifier(class_weight="balanced_subsample", n_jobs=-1, random_state=RANDOM_STATE, **params),
             "Gradient boosting": lambda: HistGradientBoostingClassifier(class_weight="balanced", l2_regularization=10, early_stopping=False,
                                                                         random_state=RANDOM_STATE, **params),
             "Logistic regression": lambda: make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=500, **params))}[algo]()
    with out, st.spinner(f"Training on {tr.sum():,} rows..."):
        t0 = time.time()
        model.fit(L.loc[tr, feats], y[tr])
        sec = time.time() - t0
        p = model.predict(L.loc[te, feats])
    yt, attack_t = y[te], fam[te] != BENIGN
    attack_p = p == "Attack" if binary else p != BENIGN
    classes = ["Normal", "Attack"] if binary else [f for f in FAMILY_ORDER if f in set(yt) | set(p)]
    shown = [c for c in classes if c in set(yt)]
    buf = io.BytesIO()
    joblib.dump(model, buf, compress=3)
    run = {"name": name, "algo": algo, "target": target, "seconds": sec, "n_train": int(tr.sum()), "n_test": int(te.sum()),
           "hidden": NETWORKS.get(hide_net) or hide_fam or "nothing", "shown": shown, "classes": classes, "hide_fam": hide_fam,
           "f1": f1_score(yt, p, average="macro", labels=shown, zero_division=0),
           "caught": float(attack_p[attack_t].mean()) if attack_t.any() else np.nan,
           "false": float(attack_p[~attack_t].mean()) if (~attack_t).any() else np.nan,
           "cm": 100 * confusion_matrix(yt, p, labels=classes, normalize="true")[[classes.index(c) for c in shown]],
           "fam_caught": pd.Series(attack_p[attack_t]).groupby(fam[te][attack_t]).mean() * 100,
           "imp": pd.Series(model.feature_importances_, feats).nlargest(10) if algo == "Random forest" else None, "file": buf.getvalue()}
    S["run"] = run
    S.setdefault("runs", []).append({
        "Algorithm": algo, "Predicts": target, "Data": name, "Hidden from training": run["hidden"], "Training rows": run["n_train"],
        "Macro-F1": round(run["f1"], 3), "Attacks caught %": round(100 * run["caught"], 1),
        "Normal flagged %": round(100 * run["false"], 1), "Seconds": round(sec, 1)})

with out:
    r = S.get("run")
    if r is None:
        st.info("Choose the settings on the left and press **Train and test**. The results appear here.", icon=":material/arrow_back:")
    else:
        st.markdown(f"#### {r['algo']}, {r['target'].lower()}" + (f", without {r['hidden']} in training" if r["hidden"] != "nothing" else ""))
        pct = lambda v: "-" if np.isnan(v) else f"{100 * v:.1f} %"
        tiles([("Macro-F1", f"{r['f1']:.3f}", "1 is perfect, every class counts the same"), ("Attacks caught", pct(r["caught"]), f"{r['n_test']:,} test rows"),
               ("Normal traffic flagged", pct(r["false"]), "false alarms, lower is better"),
               ("Training time", f"{r['seconds']:.1f} s", f"{r['n_train']:,} training rows")])
        many = len(r["shown"]) > 3
        a, b = st.columns([1.35, 1] if many else [1, 1.1], gap="medium")
        with a:
            show(heat(r["cm"], r["classes"], r["shown"], "Where each true class goes (%)", "predicted", "true", height=540 if many else 330,
                      zmax=100, unit=" %"), "cm")
        with b:
            s = r["fam_caught"].sort_values(ascending=False)
            show(hbar(s.index, s.values, "Attacks caught by type (%)", fmt="{:.0f}", rng=[0, 115],
                      color=[ORANGE if f == r["hide_fam"] else BLUE for f in s.index]), "caught")
            if r["hide_fam"]:
                st.caption(f"Orange: {r['hide_fam']}, which the model never saw in training.")
        if r["imp"] is not None:
            show(hbar([name_of(f) for f in r["imp"].index], 100 * r["imp"].values, "The 10 features the model uses most", "% of importance"), "imp")
        st.markdown("#### Your experiments")
        st.dataframe(pd.DataFrame(S["runs"]).iloc[::-1], hide_index=True, width="stretch")
        st.download_button("Download this model", r["file"], "my_detector.joblib", icon=":material/download:")
        st.caption("These are quick experiments on a balanced sample. The final models were trained on far more rows and tested on the "
                   "complete test part; their scores are on the Results page.")
