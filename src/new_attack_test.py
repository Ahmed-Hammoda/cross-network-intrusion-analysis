"""Can the detector catch an attack type it has never seen, on a network it knows? (part of SQ3)

    python -m src.new_attack_test

For every attack family: remove it from the training sample, fit the final attack / benign random forest again, and
count how many attacks of that family it still catches in the complete test part. The final model, trained on every
family, is the reference. Result: tables/model_new_attack_type.csv
"""
import gc
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from src.build_dashboard_assets import CFG
from src.config import BENIGN, PROCESSED_DIR, RANDOM_STATE, TABLE_DIR

NOT_FEATURES = ["attack_label", "attack_family", "is_attack", "source_dataset", "count", "ambiguous_across_sources", "conflicting_features"]

rows = []
for name, label in [("iot23", "IoT23"), ("netflow", "NetFlow")]:
    c = CFG[name]
    df = pd.read_parquet(PROCESSED_DIR / f"{c['feat']}.parquet")
    sp = pd.read_parquet(PROCESSED_DIR / f"{c['split']}.parquet")
    tr, te = sp["train_sample"].to_numpy(), sp["part"].eq("test").to_numpy()
    X = [f for f in df.columns if f not in NOT_FEATURES]
    Xtr, Xte = df.loc[tr, X].astype("float32"), df.loc[te, X].astype("float32")
    fam = df["attack_family"].astype(str).to_numpy()
    ftr, fte = fam[tr], fam[te]
    ytr = np.where(ftr == BENIGN, "Benign", "Attack")
    del df, sp, fam
    gc.collect()
    cache = joblib.load(PROCESSED_DIR / "models" / f"{c['cache']}.joblib")
    key = next(k for k in cache if isinstance(k, tuple) and k[:3] == ("test", "is_attack", "Random forest"))
    settings = c["settings"]["is_attack"]
    assert key[3] == ", ".join(f"{k}={v}" for k, v in settings.items()), "not the settings of the final model"
    final = np.asarray(cache[key]["pred"]).astype(str) == "Attack"
    del cache
    gc.collect()
    for hidden in sorted(set(ftr) - {BENIGN}):
        t0, keep, q = time.time(), ftr != hidden, fte == hidden
        m = RandomForestClassifier(n_estimators=200, class_weight="balanced_subsample", n_jobs=-1, random_state=RANDOM_STATE, **settings)
        alert = m.fit(Xtr[keep], ytr[keep]).predict(Xte) == "Attack"
        del m
        gc.collect()
        rows.append({"hidden": hidden, "dataset": label, "test rows": int(q.sum()), "caught % when trained": 100 * final[q].mean(),
                     "caught % when hidden": 100 * alert[q].mean(), "benign flagged % when trained": 100 * final[fte == BENIGN].mean(),
                     "benign flagged % when hidden": 100 * alert[fte == BENIGN].mean()})
        pd.DataFrame(rows).set_index("hidden").round(2).to_csv(TABLE_DIR / "model_new_attack_type.csv")
        print(label, hidden, f"{rows[-1]['caught % when trained']:.1f} -> {rows[-1]['caught % when hidden']:.1f} ({time.time() - t0:.0f} s)", flush=True)
