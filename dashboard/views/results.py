import pandas as pd
import streamlit as st

from dashboard.store import FAMILY_ORDER, table
from dashboard.ui import answer, grouped, hbar, heat, name_of, page, show, tiles
from src.config import BENIGN, TABLE_DIR

page("Results", "The answers to our research questions. Every score comes from test traffic that was never used for training.")
NET = {"UNSW": "UNSW (lab)", "CIC18": "CIC-2018 (office)", "ToN": "ToN-IoT (industry)", "BoT": "BoT-IoT (botnet)"}
NF, IOT = table("NetFlow_model_test").reset_index(), table("IoT23_model_test").reset_index()
BINARY, TYPE = "is_attack", "attack_family"


def get(t, target, model="Random forest"):
    return t[(t["target"] == target) & (t["model"] == model)].iloc[0]


def normal(f):
    return "Normal traffic" if f == BENIGN else f


models, sq1, sq2, sq3 = st.tabs(["Final models", "SQ1: What reveals an attack?", "SQ2: Same attack, same behaviour?",
                                 "SQ3: How accurate, and on a new network?"])
with models:
    a, b, fa, fb = get(NF, BINARY), get(IOT, BINARY), get(NF, TYPE), get(IOT, TYPE)
    tiles([("NetFlow: attacks caught", f"{a['attacks detected %']:.1f} %", f"{a['benign flagged %']:.1f} % of normal traffic flagged"),
           ("NetFlow: correct type", f"{100 * fa['accuracy']:.1f} %", f"macro-F1 {fa['macro-F1']:.2f}"),
           ("IoT devices: attacks caught", f"{b['attacks detected %']:.1f} %", f"{b['benign flagged %']:.1f} % of normal traffic flagged"),
           ("IoT devices: correct type", f"{100 * fb['accuracy']:.1f} %", f"macro-F1 {fb['macro-F1']:.2f}")])
    M = ["Majority class", "Logistic regression", "Gradient boosting", "Random forest"]
    for col, t, title, k in zip(st.columns(2, gap="large"), (NF, IOT), ("NetFlow", "CICIoT2023"), ("m1", "m2")):
        with col:
            show(grouped(M, {"Attack or normal": [get(t, BINARY, m)["macro-F1"] for m in M], "Attack type": [get(t, TYPE, m)["macro-F1"] for m in M]},
                         f"{title}: macro-F1 on the test part", rng=[0, 1.08]), k)
    st.caption("The random forest was chosen on the validation part, where it scored best in all four cases, before the test part was opened. "
               "On the test part, gradient boosting is slightly ahead for NetFlow attack or normal.")
    for col, f, title, k in zip(st.columns(2, gap="large"), ("NetFlow_model_test_per_family", "IoT23_model_test_per_family"),
                                ("NetFlow", "CICIoT2023"), ("r1", "r2")):
        s = (100 * table(f)["random forest recall"]).sort_values(ascending=False)
        with col:
            show(hbar([normal(i) for i in s.index], s.values, f"{title}: rows given the correct type (%)", fmt="{:.0f}", rng=[0, 112]), k)

with sq1:
    answer("Which traffic characteristics best distinguish normal traffic from attack traffic, and how do they differ across attack families?",
           "<b>The service used and the connection flags reveal an attack. The size of the packets tells which attack it is.</b>")
    for col, f, title, k in zip(st.columns(2, gap="large"), ("NetFlow_model_importance", "IoT23_model_importance"), ("NetFlow", "CICIoT2023"), ("i1", "i2")):
        s = table(f).iloc[:, 0].nlargest(8)
        with col:
            show(hbar([name_of(i) for i in s.index], s.values, f"{title}: what separates attack from normal",
                      "macro-F1 lost when the feature is scrambled", "{:.3f}"), k)
    st.markdown("#### The strongest clue of each traffic type")
    for col, f, title in zip(st.columns(2, gap="large"), ("NetFlow_model_importance_per_family", "IoT23_model_importance_per_family"), ("NetFlow", "CICIoT2023")):
        T = table(f)
        with col:
            st.markdown(f"**{title}**")
            st.dataframe(pd.DataFrame([{"Traffic type": normal(c), "Strongest clue": name_of(T[c].idxmax()), "F1 lost without it": round(float(T[c].max()), 2)}
                                       for c in FAMILY_ORDER if c in T.columns]), hide_index=True, width="stretch",
                         column_config={"F1 lost without it": st.column_config.NumberColumn("F1 lost", format="%.2f", width=70), "Traffic type": st.column_config.Column(width=170)})

with sq2:
    answer("How consistent is the traffic behaviour of the same attack type across different network environments?",
           "<b>Not consistent.</b> The kind of clue is similar, but its values change from one network to another, so a detector made for one network "
           "does not fit the next.")
    C = table("NetFlow_model_cross_network").reset_index()
    P = C.pivot(index="trained on", columns="tested on", values="macro-F1").loc[list(NET), list(NET)]
    l, r = st.columns(2, gap="large")
    with l:
        show(heat(P.to_numpy(), NET.values(), NET.values(), "A detector of one network, tested on another (macro-F1)", "tested on", "trained on", ".2f", 430, 1), "x")
        st.caption("Diagonal: each detector at home, 0.88 to 1.00. Everywhere else: 0.20 to 0.74.")
    with r:
        K = table("NetFlow_eda_ks_dos")
        K = K[K["variable"] == "FLOW_DURATION_MILLISECONDS"].sort_values("D", ascending=False)
        show(hbar(K.index, K["D"], "Denial of service: how different is its duration?", "Kolmogorov-Smirnov distance (0 = same, 1 = no overlap)",
                  "{:.2f}", rng=[0, 1.12], height=430), "ks")

with sq3:
    acc = 100 * get(NF, BINARY)["accuracy"]
    answer("How accurately can a model detect attacks and identify their family, and how much does its performance change on a network it was not trained on?",
           f"<b>Accurate on the networks it learned: {acc:.1f} % of the NetFlow attack-or-normal decisions are correct. Not reliable on a new network</b>, "
           "which needs its own training data first.")
    O = table("NetFlow_model_lono").reset_index()
    R = O[(O["target"] == BINARY) & (O["model"] == "Random forest")].set_index("held-out network").loc[list(NET)]
    l, r = st.columns(2, gap="large")
    with l:
        show(grouped(NET.values(), {"Network known from training": R["macro-F1 seen"], "Network never seen": R["macro-F1 unseen"]},
                     "Known or new network (macro-F1)", rng=[0, 1.1], height=420), "lono")
    with r:
        if (TABLE_DIR / "model_new_attack_type.csv").exists():
            A = table("model_new_attack_type").reset_index()
            A = A[A["dataset"] == "NetFlow"].sort_values("caught % when hidden", ascending=False)
            show(grouped(A["hidden"], {"Type known from training": A["caught % when trained"], "Type never seen": A["caught % when hidden"]},
                         "Known or new attack type, NetFlow (attacks caught, %)", rng=[0, 116], height=420, fmt="{:.0f}"), "newtype")
        else:
            st.info("Run `python -m src.new_attack_test` to create this result.")
    st.markdown("**Why does it fail on a new network?** The model learned what normal looks like in its own networks. In a new one, normal looks different. "
                "The same traffic can even carry the opposite label: of the BoT-IoT behaviours that also occur in the other networks, only 11 % have the same "
                "attack or normal label there.")
