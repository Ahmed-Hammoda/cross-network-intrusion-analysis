"""Check the detectors on raw files: python -m dashboard.check

1. the first rows of the original raw files are read, converted and scored;
2. the explanation of a prediction adds up to the predicted probability;
3. the demonstration samples give sensible scores.
"""
import numpy as np
import pandas as pd

from dashboard.report import evidence, text_report
from dashboard.store import DATA
from src.config import BENIGN, RAW_DIR
from src.inference import NAMES, Detector, detect_dataset, missing_columns, tidy_columns, true_labels

RAW = {"netflow": RAW_DIR / "NF-UNSW-NB15-v3.csv", "iot23": RAW_DIR / "CICIoT2023" / "MERGED_CSV" / "Merged01.csv"}

for name in NAMES:
    det = Detector(name)
    if RAW[name].exists():
        raw = pd.read_csv(RAW[name], nrows=20_000)
        assert detect_dataset(raw.columns) == name
        raw = tidy_columns(raw, det.meta)
        assert not missing_columns(raw, det.meta)
        raw = raw[np.isfinite(raw[det.meta["raw_columns"]].astype("float64")).all(axis=1)].reset_index(drop=True)
        truth, pred = true_labels(raw), det.predict(det.features(raw))[0]
        print(f"{name}: raw file, {len(raw):,} rows (some were used for training), attack or normal correct {100 * (pred['alert'].to_numpy() == (truth != BENIGN)).mean():.1f} %")
    demo = pd.read_csv(DATA / f"{name}_demo.csv.gz")
    X, truth = det.features(demo), demo["attack_family"].to_numpy()
    pred, types = det.predict(X)
    att = truth != BENIGN
    print(f"{name}: demonstration sample, caught {100 * pred.loc[att, 'alert'].mean():.1f} %, normal flagged {100 * pred.loc[~att, 'alert'].mean():.1f} %, "
          f"correct type {100 * (types.idxmax(axis=1).to_numpy() == truth).mean():.1f} %")
    gap = 0.
    for i in range(0, 40):
        base, c = det.explain(X.iloc[i])
        gap = max(gap, abs(base + c.sum() - pred["attack probability"].iloc[i]))
    print(f"{name}: explanation and probability differ by at most {gap:.1e} on 40 rows")
    assert gap < 1e-6
    i = int(np.flatnonzero(att)[0])
    base, _, ev = evidence(det, X.iloc[i])
    assert "ATTACK" in text_report(NAMES[name], pred.iloc[i], .5, base, ev) or not pred["alert"].iloc[i]
print("all checks passed")
