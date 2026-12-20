import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.store import choose_dataset, demo, demo_predictions, need_models, replay_weights
from dashboard.ui import BLUE, GOOD, ORANGE, WARN, hbar, page, show, style, tiles
from src.config import BENIGN

page("Live monitor", "A simulation of a security team's screen. Test traffic is replayed, the final model checks every connection, "
                     "and you control the alarm.")
S = st.session_state
c = st.columns([1.5, 1, 1, 1], gap="medium", vertical_alignment="bottom")
with c[0]:
    name = choose_dataset("live_name")
need_models(name)
share = c[1].slider("Attacks in the traffic (%)", 0, 100, 10, 5)
thr = c[2].slider("Alert from (%)", 5, 95, 50, 5, help="Lower: more attacks caught, more false alarms. Higher: the opposite.") / 100
speed = c[3].slider("Connections per second", 5, 100, 40, 5)
D, pred = demo(name), demo_predictions(name)
TRUTH, PROB, FAM = D["attack_family"].to_numpy(), pred["attack probability"].to_numpy(), pred["family"].to_numpy()
W, ATT = replay_weights(name), TRUTH != BENIGN
PORT = D["L4_DST_PORT"].to_numpy() if "L4_DST_PORT" in D else None

if S.get("live_for") != name:
    S["live_for"], S["live"], S["on"] = name, [], False
b = st.columns([1, 1, 4])
if b[0].button("Pause" if S["on"] else "Start", type="primary", width="stretch", icon=":material/pause:" if S["on"] else ":material/play_arrow:"):
    S["on"] = not S["on"]
    st.rerun()
if b[1].button("Reset", width="stretch", icon=":material/restart_alt:"):
    S["live"], S["on"] = [], False
    st.rerun()


@st.fragment(run_every=1.0 if S["on"] else None)
def monitor():
    if S["on"]:
        rng = np.random.default_rng()
        n_att = rng.binomial(speed, share / 100)
        pick = np.concatenate([rng.choice(np.flatnonzero(ATT), n_att),
                               rng.choice(np.flatnonzero(~ATT), speed - n_att, p=W[~ATT] / W[~ATT].sum())])
        S["live"].append(rng.permutation(pick).astype(int))
        if len(S["live"]) >= 600:
            S["on"] = False
    if not S["live"]:
        st.info("Press **Start** to replay the traffic.", icon=":material/play_arrow:")
        return
    ix = np.concatenate(S["live"])
    sec = np.repeat(np.arange(1, len(S["live"]) + 1), [len(p) for p in S["live"]])
    p, truth, fam = PROB[ix], TRUTH[ix], FAM[ix]
    alert, att = p >= thr, truth != BENIGN
    tiles([("Connections checked", f"{len(ix):,}", f"{len(S['live'])} seconds"), ("Alerts", f"{alert.sum():,}", f"{100 * alert.mean():.0f} % of the traffic"),
           ("Attacks caught", f"{100 * alert[att].mean():.0f} %" if att.any() else "-", f"{(alert & att).sum():,} of {att.sum():,}"),
           ("Attacks missed", f"{(~alert & att).sum():,}", "passed without an alert"),
           ("False alarms", f"{(alert & ~att).sum():,}", f"{100 * alert[~att].mean():.1f} % of normal traffic" if (~att).any() else "no normal traffic")])
    l, r = st.columns([1.5, 1], gap="large")
    with l:
        T = pd.DataFrame({"s": sec, "Normal": ~alert, "Alerts": alert}).groupby("s")[["Normal", "Alerts"]].sum().tail(60)
        fig = go.Figure([go.Bar(x=T.index, y=T[k], name=k, marker_color=col, hovertemplate=f"second %{{x}}<br>{k}: %{{y}}<extra></extra>")
                         for k, col in [("Normal", BLUE), ("Alerts", ORANGE)]])
        style(fig, 290, "Connections checked each second", "second", None, legend=True)
        fig.update_layout(barmode="stack", bargap=.18, barcornerradius=0)
        fig.update_xaxes(range=[T.index.min() - .6, max(T.index.max(), T.index.min() + 19) + .6])
        show(fig, "timeline")
    with r:
        if alert.any():
            v = pd.Series(fam[alert]).value_counts().head(7)
            show(hbar(v.index, v.values, "Alerts by attack type", fmt="{:,.0f}", height=290), "bytype")
    st.markdown("#### Latest alerts")
    rows = "".join(
        f"<tr><td>{sec[k]} s</td><td>{fam[k]}</td>" + (f"<td>{PORT[ix[k]]}</td>" if PORT is not None else "") +
        f"<td>{100 * p[k]:.0f} %</td><td><span class='dot' style='background:{GOOD if att[k] else WARN}'></span>"
        f"{'Real attack: ' + truth[k] if att[k] else 'False alarm'}</td></tr>" for k in np.flatnonzero(alert)[::-1][:9])
    st.markdown("<table class='feed'><tr><th>Time</th><th>Type given by the model</th>" + ("<th>Port</th>" if PORT is not None else "") +
                f"<th>Attack probability</th><th>Truth (from the labels)</th></tr>{rows}</table>", unsafe_allow_html=True)


monitor()
st.caption("A replay of labelled test traffic, not a live network. Normal traffic follows the real mix of the test part; every attack type is equally "
           "likely, so rare attacks appear more often than in reality. The official scores are on the Results page.")
