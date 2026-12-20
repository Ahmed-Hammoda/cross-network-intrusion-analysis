"""Prepare everything the dashboard needs (run once, after the 09 notebooks):

    python -m src.build_dashboard_assets

1. recover the transformation of every feature from phase 5 and check it on all the rows;
2. draw the demonstration samples (test part, raw columns) and the training-lab samples;
3. fit the four final random forests with the settings chosen on the validation part, check on the complete test part
   that they give the predictions reported in the 09 notebooks, and save them in models/ (git-ignored).
"""
import gc
import json
import sys
import time

import joblib
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.ensemble import RandomForestClassifier

from src.config import PROCESSED_DIR, RANDOM_STATE, ROOT
from src.inference import FLAG_BITS, MODEL_DIR, _key, apply_transform, invert_transform, iot_created, make_features, netflow_created

DATA = ROOT / "dashboard" / "data"
LABELS = ["attack_label", "attack_family", "is_attack"]
NETFLOW_RAW = ["L4_DST_PORT", "PROTOCOL", "L7_MAIN", "IN_BYTES", "IN_PKTS", "OUT_BYTES", "OUT_PKTS", "CLIENT_TCP_FLAGS",
               "SERVER_TCP_FLAGS", "FLOW_DURATION_MILLISECONDS", "SHORTEST_FLOW_PKT", "RETRANSMITTED_IN_BYTES",
               "RETRANSMITTED_OUT_BYTES", "SRC_TO_DST_AVG_THROUGHPUT", "DST_TO_SRC_AVG_THROUGHPUT",
               "NUM_PKTS_UP_TO_128_BYTES", "NUM_PKTS_128_TO_256_BYTES", "NUM_PKTS_256_TO_512_BYTES",
               "NUM_PKTS_512_TO_1024_BYTES", "NUM_PKTS_1024_TO_1514_BYTES", "DNS_TTL_ANSWER", "SRC_TO_DST_IAT_MIN",
               "SRC_TO_DST_IAT_MAX", "DST_TO_SRC_IAT_MIN", "DST_TO_SRC_IAT_MAX"]
IOT_RAW = ["Header_Length", "Protocol_Type", "Rate", "syn_flag_number", "rst_flag_number", "psh_flag_number", "HTTP",
           "HTTPS", "DNS", "Telnet", "SMTP", "SSH", "UDP", "DHCP", "ARP", "Min", "Max", "AVG", "Std"]
CFG = {
    "netflow": dict(raw="netflow_merged", feat="netflow_features", split="netflow_split", cache="netflow_validation_cache",
                    raw_columns=NETFLOW_RAW, cell=["source_dataset", "attack_family"], demo=400, lab=(4000, 1500),
                    settings={"is_attack": dict(min_samples_leaf=1, max_features=0.33),
                              "attack_family": dict(min_samples_leaf=1, max_features=0.33)}),
    "iot23": dict(raw="IoT23_clean", feat="IoT23_features", split="iot23_split", cache="iot23_validation_cache",
                  raw_columns=IOT_RAW, cell=["attack_label"], demo=300, lab=(3000, 1000),
                  settings={t: dict(min_samples_leaf=5, max_features=0.33) for t in ("is_attack", "attack_family")}),
}


def pick(meta, mask, cell, n, seed):
    """Up to n rows of every cell among the rows of `mask`."""
    m = meta.loc[mask, cell].copy()
    m["r"] = np.random.default_rng(seed).random(len(m))
    rank = m.groupby(cell, observed=True)["r"].rank(method="first")
    return m.index[rank <= n].to_numpy()


def build(name):
    c, t0 = CFG[name], time.time()
    feat_file, raw_file = (pq.ParquetFile(PROCESSED_DIR / f"{c[k]}.parquet") for k in ("feat", "raw"))
    sp = pd.read_parquet(PROCESSED_DIR / f"{c['split']}.parquet")
    part, train = sp["part"].astype(str).to_numpy(), sp["train_sample"].to_numpy()
    del sp
    meta_cols = LABELS + (["source_dataset"] if name == "netflow" else [])
    lab = pd.read_parquet(PROCESSED_DIR / f"{c['feat']}.parquet", columns=meta_cols)
    features = [f for f in feat_file.schema_arrow.names
                if f not in LABELS + ["source_dataset", "count", "ambiguous_across_sources", "conflicting_features"]]
    groups = range(feat_file.metadata.num_row_groups)
    assert [feat_file.metadata.row_group(g).num_rows for g in groups] == [raw_file.metadata.row_group(g).num_rows for g in groups]

    # 1) transformations, fitted on the first rows and checked on every row
    R, F = raw_file.read_row_group(0, columns=c["raw_columns"]).to_pandas(), feat_file.read_row_group(0, columns=features).to_pandas()
    meta = {"dataset": name, "features": features, "raw_columns": c["raw_columns"], "transform": {}, "settings": c["settings"]}
    if name == "netflow":
        meta["l7_top"] = sorted(int(v) for v in pd.concat(
            [pd.read_parquet(PROCESSED_DIR / f"{c['raw']}.parquet", columns=["L7_MAIN"]),
             pd.read_parquet(PROCESSED_DIR / f"{c['feat']}.parquet", columns=["l7_other"])], axis=1)
            .drop_duplicates().query("l7_other == 0")["L7_MAIN"])
        made = netflow_created(R, meta["l7_top"])
        how = {f: ("log1p", None) for f in features if F[f].dtype.kind == "f"}
    else:
        made = iot_created(R)
        tab = pd.read_csv(ROOT / "tables" / "IoT23_fe_transform.csv", index_col=0)
        how = {f: (tab.loc[f, "chosen"], tab.loc[f, "lambda (YJ)"]) for f in features if f in tab.index}
    for f, (h, lam) in how.items():
        t = {"how": h, "median": 0.0, "scale": 1.0} | ({"lambda": float(lam)} if h == "yeo-johnson" else {})
        x = apply_transform((made[f] if f in made else R[f]).to_numpy("float64"), t)
        slope, icpt = np.polyfit(x, F[f].to_numpy("float64"), 1)
        t["scale"], t["median"] = float(1 / slope), float(-icpt / slope)
        meta["transform"][f] = t
    worst = pd.Series(0.0, index=features)
    for g in groups:
        R, F = raw_file.read_row_group(g, columns=c["raw_columns"]).to_pandas(), feat_file.read_row_group(g, columns=features).to_pandas()
        worst = np.maximum(worst, (make_features(R, name, meta) - F.astype("float32")).abs().max())
    print(f"{name}: largest difference from the phase 5 features over all rows {worst.max():.2e} ({worst.idxmax()})", flush=True)
    assert worst.max() < 5e-3

    # 2) samples
    te, tr = part == "test", train
    demo = pick(lab, te, c["cell"], c["demo"], RANDOM_STATE)
    lab_tr, lab_te = pick(lab, tr, c["cell"], c["lab"][0], RANDOM_STATE + 1), pick(lab, te, c["cell"], c["lab"][1], RANDOM_STATE + 2)
    demo_rows, start = [], 0
    for g in groups:
        n = raw_file.metadata.row_group(g).num_rows
        ix = demo[(demo >= start) & (demo < start + n)]
        demo_rows.append(raw_file.read_row_group(g, columns=c["raw_columns"]).to_pandas().iloc[ix - start].set_axis(ix))
        start += n
    demo_df = pd.concat(demo_rows).join(lab.loc[demo].astype(str).drop(columns="is_attack"))
    demo_df.sample(frac=1, random_state=RANDOM_STATE).to_csv(DATA / f"{name}_demo.csv.gz", index=False, float_format="%.7g")

    X = pd.read_parquet(PROCESSED_DIR / f"{c['feat']}.parquet", columns=features)
    keep = np.concatenate([lab_tr, lab_te])
    L = X.loc[keep].join(lab.loc[keep].astype(str).drop(columns="is_attack"))
    L["part"] = np.repeat(["train", "test"], [len(lab_tr), len(lab_te)])
    L.to_parquet(DATA / f"{name}_lab.parquet", index=False, compression="zstd")

    # typical range of every feature in its own unit, for each family (training sample only)
    Xtr, fam_tr = X.loc[tr].astype("float32"), lab.loc[tr, "attack_family"].astype(str).to_numpy()
    units = Xtr.astype("float64")
    for f, t in meta["transform"].items():
        units[f] = invert_transform(units[f], t)
    q = units.groupby(fam_tr).quantile([.05, .25, .5, .75, .95])
    mean = units.groupby(fam_tr).mean()
    meta["typical"] = {fam: {f: [float(f"{v:.6g}") for v in q.loc[fam][f]] + [float(f"{mean.loc[fam, f]:.6g}")] for f in features}
                       for fam in mean.index}
    del units, q; gc.collect()

    # 3) final models
    Xte = X.loc[te].astype("float32"); del X; gc.collect()
    y = {"is_attack": np.where(lab["is_attack"].astype(bool), "Attack", "Benign"), "attack_family": lab["attack_family"].astype(str).to_numpy()}
    cache = joblib.load(PROCESSED_DIR / "models" / f"{c['cache']}.joblib")
    meta["rows"] = {"train sample": int(tr.sum()), "test part": int(te.sum()), "all": len(lab)}
    for t, p in c["settings"].items():
        t1 = time.time()
        m = RandomForestClassifier(n_estimators=200, class_weight="balanced_subsample", n_jobs=-1, random_state=RANDOM_STATE, **p)
        m.fit(Xtr, y[t][tr])
        key = [k for k in cache if isinstance(k, tuple) and k[:3] == ("test", t, "Random forest")][0]
        same = float((m.predict(Xte) == np.asarray(cache[key]["pred"]).astype(str)).mean())
        out = MODEL_DIR / f"{name}_{t}.joblib"
        joblib.dump(m, out, compress=("zlib", 3))
        print(f"{name} {t}: fit + check + save {time.time() - t1:.0f} s, {100 * same:.4f} % of the test predictions equal to the "
              f"09 notebook, {out.stat().st_size / 1e6:.0f} MB", flush=True)
        assert same > 0.9999
        del m; gc.collect()
    (MODEL_DIR / f"{name}_meta.json").write_text(json.dumps(meta), encoding="utf-8")
    print(f"{name}: done in {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    DATA.mkdir(parents=True, exist_ok=True); MODEL_DIR.mkdir(exist_ok=True)
    for name in sys.argv[1:] or ["iot23", "netflow"]:
        build(name)
