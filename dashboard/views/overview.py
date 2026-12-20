import streamlit as st

from dashboard.store import table
from dashboard.ui import page, tiles
from src.inference import NAMES, load_meta, models_ready

page("Cross-network intrusion detection",
     "Detect cyberattacks in network traffic, name their type, and see why the model decided so. The models learned from five "
     "network environments: a mixed lab, an office, an industrial IoT network, an IoT botnet and real smart devices.")

nf, iot = table("NetFlow_model_test").reset_index(), table("IoT23_model_test").reset_index()


def row(t, target):
    return t[(t["target"] == target) & (t["model"] == "Random forest")].iloc[0]


tiles([("Attacks caught, NetFlow", f"{row(nf, 'is_attack')['attacks detected %']:.1f} %", "on traffic never used for training"),
       ("Attacks caught, IoT devices", f"{row(iot, 'is_attack')['attacks detected %']:.1f} %", "on traffic never used for training"),
       ("Correct type, NetFlow", f"{100 * row(nf, 'attack_family')['accuracy']:.1f} %", "of all test behaviours"),
       ("Correct type, IoT devices", f"{100 * row(iot, 'attack_family')['accuracy']:.1f} %", "of all test windows")])

st.markdown("### From raw traffic to an explained alert")
st.markdown("""<div class="flow">
<div><b>1. Collect</b>112 million rows of traffic from five public datasets</div>
<div><b>2. Clean</b>Remove broken values, duplicates and wrong labels</div>
<div><b>3. Understand</b>Statistics and tests: what makes an attack different</div>
<div><b>4. Prepare</b>44 features for NetFlow, 21 for IoT windows</div>
<div><b>5. Model</b>Compare four algorithms, keep the random forest</div>
<div><b>6. Use</b>This dashboard: detect, explain, control</div></div>""", unsafe_allow_html=True)

a, b = st.columns(2, gap="large")
with a:
    st.markdown("### What you can do here")
    for p, t, d in [("data", "Load data", "open the test traffic or your own CSV file"),
                    ("train", "Train and test", "build a model, change its settings, hide a network"),
                    ("detect", "Detect and explain", "give a connection to the final model and read why it decided"),
                    ("live", "Live monitor", "replay traffic and watch the alerts arrive"),
                    ("results", "Results", "the answers to our research questions")]:
        st.page_link(f"views/{p}.py", label=f"**{t}**: {d}")
with b:
    st.markdown("### Final models")
    for n, label in NAMES.items():
        if models_ready(n):
            m = load_meta(n)
            st.success(f"**{label}**: ready. 2 random forests of 200 trees, {len(m['features'])} features, trained on "
                       f"{m['rows']['train sample']:,} rows, tested on {m['rows']['test part']:,}.", icon=":material/check_circle:")
        else:
            st.warning(f"**{label}**: not built yet. Run `python -m src.build_dashboard_assets`.", icon=":material/warning:")
