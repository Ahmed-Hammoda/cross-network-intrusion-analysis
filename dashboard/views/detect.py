import streamlit as st

from dashboard.report import ADVICE, evidence, sentences, text_report
from dashboard.store import FAMILY_ORDER, choose_dataset, demo, detector, need_models
from dashboard.ui import BLUE, CRIT, GOOD, ORANGE, hbar, name_of, page, show, tiles
from src.config import BENIGN
from src.inference import FLAG_BITS, NAMES, true_labels

page("Detect and explain", "Give traffic to the final model. It decides, names the attack and explains its decision. "
                           "Change a value and watch the decision change.")

S = st.session_state
mode = st.segmented_control("Input", ["One connection", "A whole file"], default="One connection", required=True, key="mode")

if mode == "A whole file":
    if not S.get("loaded"):
        st.info("Load the traffic first on the **Load data** page.")
        st.stop()
    name, df = S["loaded"]["name"], S["loaded"]["df"]
    need_models(name)
    thr = st.slider("Raise an alert from this attack probability (%)", 5, 95, 50, 5) / 100
    det = detector(name)
    pred, _ = det.predict(det.features(df), thr)
    truth = true_labels(df)
    items = [("Rows checked", f"{len(df):,}", NAMES[name]), ("Alerts", f"{int(pred['alert'].sum()):,}", f"{100 * pred['alert'].mean():.0f} % of the traffic")]
    if truth is not None:
        at = truth != BENIGN
        if at.any():
            items.append(("Attacks caught", f"{100 * pred.loc[at, 'alert'].mean():.1f} %", f"of {at.sum():,} attacks"))
        if (~at).any():
            items.append(("Normal traffic flagged", f"{100 * pred.loc[~at, 'alert'].mean():.1f} %", f"of {(~at).sum():,} normal rows"))
    tiles(items)
    a, b = st.columns([1, 1.5], gap="large")
    with a:
        n = pred.loc[pred["alert"], "family"].value_counts()
        if len(n):
            show(hbar(n.index, n.values, "Alerts by attack type", fmt="{:,.0f}"), "file_types")
    with b:
        st.markdown("#### Alerts, most certain first")
        T = pred.assign(**({"true type": truth} if truth is not None else {})).sort_values("attack probability", ascending=False)
        T["attack probability"] = (100 * T["attack probability"]).round(1)
        st.dataframe(T.drop(columns="family confidence").rename(columns={"attack probability": "attack %"}), height=360, width="stretch")
    st.download_button("Download the decisions (CSV)", pred.to_csv().encode(), "decisions.csv", icon=":material/download:")
    st.stop()

# ------------------------------------------------------------------------------------------------ one connection
name = choose_dataset("detect_name")
need_models(name)
D, det = demo(name), detector(name)
c1, c2, c3 = st.columns([1.3, .8, 1.5], gap="medium", vertical_alignment="bottom")
fams = [f for f in FAMILY_ORDER if f in set(D["attack_family"])]
fam = c1.selectbox("Take an example of", fams, index=1, format_func=lambda f: "Normal traffic" if f == BENIGN else f)
pool = D.index[D["attack_family"] == fam]
key = f"pick_{name}_{fam}"
if c2.button("Another example", width="stretch", icon=":material/casino:"):
    S[key] = S.get(key, 0) + 1
thr = c3.slider("Raise an alert from this attack probability (%)", 5, 95, 50, 5) / 100
i = pool[S.get(key, 0) % len(pool)]
raw = D.loc[[i]].copy()

PROTO = {6: "TCP", 17: "UDP", 1: "ICMP", 2: "IGMP", 47: "GRE", 58: "ICMPv6", 0: "Other (non-IP)"}
MAIN = {"netflow": [("L4_DST_PORT", "Destination port"), ("IN_BYTES", "Bytes sent"), ("IN_PKTS", "Packets sent"), ("OUT_BYTES", "Bytes received"),
                    ("OUT_PKTS", "Packets received"), ("FLOW_DURATION_MILLISECONDS", "Duration (ms)"), ("SHORTEST_FLOW_PKT", "Smallest packet (bytes)"),
                    ("RETRANSMITTED_IN_BYTES", "Bytes resent by the client")],
        "iot23": [("Rate", "Packets per second"), ("Header_Length", "Average header (bytes)"), ("Min", "Smallest packet (bytes)"),
                  ("Max", "Largest packet (bytes)"), ("AVG", "Average packet (bytes)"), ("Std", "Spread of packet size"), ("HTTPS", "HTTPS share (0 to 1)"),
                  ("SSH", "SSH share (0 to 1)"), ("syn_flag_number", "SYN share (0 to 1)"), ("psh_flag_number", "PSH share (0 to 1)")]}[name]
changed = []
with st.expander("Change the values of this connection (what if?)", icon=":material/tune:"):
    cols = st.columns(4)
    for k, (c, label) in enumerate(MAIN):
        v, whole = float(raw[c].iloc[0]), D[c].dtype.kind in "iu"
        new = cols[k % 4].number_input(label, value=int(v) if whole else v, min_value=0 if whole else 0., key=f"{c}_{i}_{name}",
                                       max_value=1. if "0 to 1" in label else 65535 if c == "L4_DST_PORT" else None, format=None if whole else "%.4g")
        if abs(new - v) > 1e-9 * max(1, abs(v)):
            changed.append(label)
            raw[c] = new
    pc = "PROTOCOL" if name == "netflow" else "Protocol_Type"
    v = int(raw[pc].iloc[0])
    new = cols[len(MAIN) % 4].selectbox("Protocol", list(dict.fromkeys([v] + list(PROTO))), format_func=lambda p: PROTO.get(p, f"Protocol {p}"),
                                        key=f"{pc}_{i}_{name}")
    if new != v:
        changed.append("Protocol")
        raw[pc] = new
    if name == "netflow":
        for c, label in [("CLIENT_TCP_FLAGS", "Flags sent by the client"), ("SERVER_TCP_FLAGS", "Flags sent by the server")]:
            v = int(raw[c].iloc[0])
            sel = st.pills(label, list(FLAG_BITS), selection_mode="multi", default=[f for f, b in FLAG_BITS.items() if v & b],
                           format_func=str.upper, key=f"{c}_{i}")
            new = sum(FLAG_BITS[f] for f in sel)
            if new != v:
                changed.append(label)
                raw[c] = new

X = det.features(raw)
pred, P = det.predict(X, thr)
r = pred.iloc[0]
p = r["attack probability"]
about, steps = ADVICE[r["family"]]
truth = D.loc[i, "attack_family"]

left, right = st.columns([1.25, 1], gap="large")
with left:
    cls, color = ("bad", CRIT) if r["alert"] else ("ok", GOOD)
    head = f"⚠ Attack: {r['family']}" if r["alert"] else "✓ Normal traffic"
    st.markdown(f"""<div class="verdict {cls}"><div class="t">{head}</div><div class="s">{about}</div>
<div class="meter"><div class="fill" style="width:{100 * p:.1f}%;background:{color}"></div><div class="thr" style="left:{100 * thr:.0f}%"></div></div>
<div class="scale"><span>Attack probability <b style="color:#e8edf6">{100 * p:.1f} %</b></span><span>alert from {100 * thr:.0f} %</span></div></div>""",
                unsafe_allow_html=True)
    if changed:
        st.warning("You changed: " + ", ".join(changed) + ". The true label no longer applies.", icon=":material/edit:")
    else:
        label = D.loc[i, "attack_label"]
        right_call = r["family"] == truth
        text = "The model is right." if right_call else "The model sees the attack but names another type." if r["alert"] and truth != BENIGN \
            else "The model is wrong on this one."
        box = st.success if right_call else st.warning
        box(f"True label in the dataset: **{label}**" + (f" ({truth})" if label != truth else "") + f". {text}",
            icon=":material/check:" if right_call else ":material/close:")
with right:
    s = P.iloc[0].sort_values(ascending=False).head(5) * 100
    show(hbar(["Normal traffic" if f == BENIGN else f for f in s.index], s.values, "What type of traffic is it? (probability, %)", fmt="{:.0f}",
              rng=[0, 112], height=230), "types")

if not r["alert"] and P.iloc[0].idxmax() != BENIGN:
    st.info(f"The two models do not agree: the first one sees normal traffic, but the second one, which names the type, leans towards "
            f"**{P.iloc[0].idxmax()}** ({100 * P.iloc[0].max():.0f} %). An analyst should look at this connection.", icon=":material/info:")

base, contrib, ev = evidence(det, X.iloc[0])
st.markdown("### Why this decision?")
w1, w2 = st.columns([1, 1.15], gap="large")
with w1:
    top = contrib.head(9) * 100
    fig = hbar([name_of(f) for f in top.index], top.values, None, "points of attack probability", "{:+.0f}",
               [ORANGE if v > 0 else BLUE for v in top.values], hover="%{y}: %{x:+.1f} points")
    lim = max(top.abs().max(), 4) * 1.35
    fig.update_xaxes(range=[-lim if top.min() < 0 else 0, lim if top.max() > 0 else 0])
    st.markdown("**Push of each clue.** Orange pushes towards attack, blue towards normal.")
    show(fig, "why")
    st.caption(f"The model starts from {100 * base:.0f} %. Adding the pushes of all {len(contrib)} features gives exactly {100 * p:.1f} %.")
with w2:
    st.markdown("**In words**")
    st.markdown("\n".join(f"{n}. {s}" for n, s in enumerate(sentences(ev), 1)))
    st.markdown("**What to do**")
    st.markdown("\n".join(f"- {s}" for s in steps))
    st.download_button("Download this report", text_report(NAMES[name], r, thr, base, ev, None if changed else truth).encode("utf-8"),
                       "detection_report.md", icon=":material/download:")
