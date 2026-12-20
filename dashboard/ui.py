"""Look of the dashboard: colours, cards, charts and the plain-language names of the features."""
import plotly.graph_objects as go
import streamlit as st

BLUE, ORANGE, AQUA = "#338ced", "#e76624", "#00a888"
GOOD, WARN, CRIT = "#0aac23", "#fbb315", "#dc3c3d"
INK, INK2, GRID, SURFACE, MUTED = "#e8edf6", "#9aa7bd", "#26324a", "#121a2b", "#56637a"

CSS = f"""
<style>
#MainMenu, footer, [data-testid="stDecoration"], [data-testid="stAppDeployButton"] {{display: none;}}
.block-container {{padding-top: 3.2rem; padding-bottom: 3rem; max-width: 1380px;}}
[data-testid="stSidebar"] {{border-right: 1px solid {GRID};}}
h1 {{font-size: 2rem !important; letter-spacing: -.02em; padding-bottom: .2rem;}}
h2, h3 {{letter-spacing: -.01em;}}
.lead {{color: {INK2}; font-size: 1.05rem; max-width: 60rem; margin: 0 0 1.4rem;}}
.tiles {{display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 14px; margin: .2rem 0 1.2rem;}}
.tile {{background: {SURFACE}; border: 1px solid {GRID}; border-radius: 12px; padding: 16px 18px;}}
.tile .l {{color: {INK2}; font-size: .86rem;}}
.tile .v {{color: {INK}; font-size: 1.85rem; font-weight: 650; line-height: 1.25;}}
.tile .n {{color: {INK2}; font-size: .8rem;}}
.verdict {{border-radius: 14px; padding: 20px 24px; border: 1px solid {GRID}; background: {SURFACE}; margin-bottom: 14px;}}
.verdict .t {{font-size: 1.6rem; font-weight: 680;}}
.verdict .s {{color: {INK2}; margin-top: 2px;}}
.verdict.bad {{border-color: {CRIT}; background: linear-gradient(90deg, rgba(220,60,61,.20), {SURFACE} 70%);}}
.verdict.ok {{border-color: {GOOD}; background: linear-gradient(90deg, rgba(10,172,35,.16), {SURFACE} 70%);}}
.meter {{position: relative; height: 12px; background: {GRID}; border-radius: 6px; margin: 16px 0 6px;}}
.meter .fill {{height: 12px; border-radius: 6px;}}
.meter .thr {{position: absolute; top: -5px; width: 2px; height: 22px; background: {INK};}}
.scale {{display: flex; justify-content: space-between; color: {INK2}; font-size: .8rem;}}
.flow {{display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; margin: .4rem 0 1.4rem;}}
.flow div {{background: {SURFACE}; border: 1px solid {GRID}; border-top: 3px solid {BLUE}; border-radius: 10px; padding: 12px 14px; font-size: .84rem; color: {INK2};}}
.flow b {{display: block; color: {INK}; font-size: .97rem; margin-bottom: 3px;}}
.answer {{background: {SURFACE}; border-left: 4px solid {BLUE}; border-radius: 0 12px 12px 0; padding: 14px 20px; margin: .2rem 0 1.2rem; font-size: 1.04rem;}}
.answer small {{display: block; color: {INK2}; margin-bottom: 4px; font-size: .88rem;}}
.why {{background: {SURFACE}; border: 1px solid {GRID}; border-radius: 12px; padding: 6px 20px 12px;}}
.feed {{font-variant-numeric: tabular-nums; width: 100%; border-collapse: collapse; font-size: .9rem;}}
.feed th {{text-align: left; color: {INK2}; font-weight: 500; border-bottom: 1px solid {GRID}; padding: 7px 10px;}}
.feed td {{border-bottom: 1px solid {GRID}; padding: 7px 10px;}}
.dot {{display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 7px;}}
</style>"""


def page(title, lead):
    st.markdown(f"# {title}")
    st.markdown(f'<p class="lead">{lead}</p>', unsafe_allow_html=True)


def tiles(items):
    """items: (label, value, note)"""
    st.markdown('<div class="tiles">' + "".join(
        f'<div class="tile"><div class="l">{l}</div><div class="v">{v}</div><div class="n">{n}</div></div>'
        for l, v, n in items) + "</div>", unsafe_allow_html=True)


def answer(question, text):
    st.markdown(f'<div class="answer"><small>{question}</small>{text}</div>', unsafe_allow_html=True)


def style(fig, height=340, title=None, x=None, y=None, legend=False):
    fig.update_layout(
        height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color=INK2, size=13),
        title=dict(text=title, font=dict(color=INK, size=15), x=0, xanchor="left") if title else None,
        margin=dict(l=8, r=24, t=72 if title and legend else 44 if title else 16, b=8), showlegend=legend, bargap=.35,
        barcornerradius=4,
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, font=dict(color=INK2)),
        hoverlabel=dict(bgcolor="#1c2740", font=dict(color=INK), bordercolor=GRID))
    fig.update_xaxes(title=x, gridcolor=GRID, zerolinecolor=MUTED, linecolor=GRID, automargin=True)
    fig.update_yaxes(title=y, gridcolor=GRID, zerolinecolor=MUTED, linecolor=GRID, automargin=True)
    return fig


def show(fig, key=None):
    st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False})


def hbar(labels, values, title=None, x=None, fmt="{:.1f}", color=BLUE, height=None, hover=None, rng=None):
    """Horizontal bars, first label on top, value at the tip."""
    labels, values = list(labels)[::-1], [float(v) for v in values][::-1]
    color = color[::-1] if isinstance(color, list) else color
    fig = go.Figure(go.Bar(y=labels, x=values, orientation="h", marker_color=color, width=.62, cliponaxis=False,
                           text=[fmt.format(v) for v in values], textposition="outside", textfont=dict(color=INK),
                           hovertemplate=(hover or "%{y}: %{x:.3g}") + "<extra></extra>"))
    style(fig, height or 70 + 30 * len(labels), title, x)
    fig.update_yaxes(gridcolor="rgba(0,0,0,0)")
    if rng:
        fig.update_xaxes(range=rng)
    return fig


def grouped(labels, series, title=None, y=None, height=360, fmt="{:.2f}", rng=None, colors=(BLUE, ORANGE, AQUA)):
    """Grouped columns; series: {name: values}"""
    fig = go.Figure([go.Bar(name=n, x=list(labels), y=list(v), marker_color=c, text=[fmt.format(i) for i in v], textposition="outside",
                            textfont=dict(color=INK), cliponaxis=False, hovertemplate=f"%{{x}}<br>{n}: %{{y:.3g}}<extra></extra>")
                     for (n, v), c in zip(series.items(), colors)])
    style(fig, height, title, None, y, legend=len(series) > 1)
    fig.update_layout(bargroupgap=.06)
    if rng:
        fig.update_yaxes(range=rng)
    return fig


def heat(z, xs, ys, title=None, x=None, y=None, fmt=".0f", height=430, zmax=None, unit=""):
    ramp = [[0, "#152036"], [.5, "#1757ac"], [1, "#338ced"]]
    fig = go.Figure(go.Heatmap(z=z, x=list(xs), y=list(ys), colorscale=ramp, zmin=0, zmax=zmax, xgap=2, ygap=2, showscale=False,
                               texttemplate=f"%{{z:{fmt}}}", textfont=dict(size=13, color="#ffffff"),
                               hovertemplate=f"{y or 'row'}: %{{y}}<br>{x or 'column'}: %{{x}}<br>%{{z:{fmt}}}{unit}<extra></extra>"))
    style(fig, height, title, x, y)
    fig.update_yaxes(autorange="reversed", gridcolor="rgba(0,0,0,0)")
    fig.update_xaxes(gridcolor="rgba(0,0,0,0)", tickangle=-35)
    return fig


# ------------------------------------------------------------------------------------------------ names and units
LABEL = {
    "in_bytes_per_pkt": ("Average size of the packets sent", "bytes"), "out_in_ratio": ("Bytes received per byte sent", ""),
    "DST_TO_SRC_AVG_THROUGHPUT": ("Speed of the server's answer", "bit/s"), "SRC_TO_DST_AVG_THROUGHPUT": ("Speed of the client's traffic", "bit/s"),
    "NUM_PKTS_UP_TO_128_BYTES": ("Very small packets (up to 128 bytes)", "packets"), "SRC_TO_DST_IAT_MAX": ("Longest pause between client packets", "ms"),
    "SRC_TO_DST_IAT_MIN": ("Shortest pause between client packets", "ms"), "DST_TO_SRC_IAT_MAX": ("Longest pause between server packets", "ms"),
    "DST_TO_SRC_IAT_MIN": ("Shortest pause between server packets", "ms"), "IN_PKTS": ("Packets sent by the client", "packets"),
    "OUT_PKTS": ("Packets sent back by the server", "packets"), "RETRANSMITTED_IN_BYTES": ("Bytes the client had to resend", "bytes"),
    "RETRANSMITTED_OUT_BYTES": ("Bytes the server had to resend", "bytes"), "SHORTEST_FLOW_PKT": ("Smallest packet", "bytes"),
    "NUM_PKTS_128_TO_256_BYTES": ("Packets of 128 to 256 bytes", "packets"), "NUM_PKTS_256_TO_512_BYTES": ("Packets of 256 to 512 bytes", "packets"),
    "NUM_PKTS_512_TO_1024_BYTES": ("Packets of 512 to 1,024 bytes", "packets"), "NUM_PKTS_1024_TO_1514_BYTES": ("Full-size packets (over 1,024 bytes)", "packets"),
    "DNS_TTL_ANSWER": ("Lifetime of the DNS answer", "s"), "server_psh": ("Server pushed data (PSH flag)", "yes"),
    "client_psh": ("Client pushed data (PSH flag)", "yes"), "port_well_known": ("Goes to a well-known service port (0–1023)", "yes"),
    "port_registered": ("Goes to a registered port (1024–49151)", "yes"), "one_packet": ("Client sent a single packet", "yes"),
    "client_syn": ("Client opened a connection (SYN flag)", "yes"), "server_fin": ("Server closed the connection (FIN flag)", "yes"),
    "client_fin": ("Client closed the connection (FIN flag)", "yes"), "syn_only": ("Client sent only a SYN (half-open connection)", "yes"),
    "l7_unknown": ("Application not recognised", "yes"), "l7_other": ("Rare application protocol", "yes"), "l7_tls": ("Encrypted web traffic (TLS)", "yes"),
    "l7_netbios": ("NetBIOS traffic", "yes"), "l7_88": ("Remote desktop traffic (nDPI code 88)", "yes"), "l7_36": ("Application nDPI code 36", "yes"),
    "l7_37": ("Application nDPI code 37", "yes"), "l7_41": ("Application nDPI code 41", "yes"),
    "server_rst": ("Server refused or reset (RST flag)", "yes"), "client_rst": ("Client reset (RST flag)", "yes"),
    "server_ack": ("Server acknowledged (ACK flag)", "yes"), "server_ece": ("Server congestion flag (ECE)", "yes"),
    "client_cwr": ("Client congestion flag (CWR)", "yes"), "proto_udp": ("Uses UDP", "yes"), "proto_other": ("Neither TCP nor UDP", "yes"),
    "hit_timeout": ("Lasted 120 s or more", "yes"),
    "Header_Length": ("Average header length", "bytes"), "Rate": ("Packet rate", "packets/s"), "Min": ("Smallest packet", "bytes"),
    "Max": ("Largest packet", "bytes"), "size_range": ("Largest minus smallest packet", "bytes"), "size_cv": ("Variation of the packet sizes", ""),
    "syn_flag_number": ("Packets with the SYN flag", "share"), "rst_flag_number": ("Packets with the RST flag", "share"),
    "psh_flag_number": ("Packets with the PSH flag", "share"), **{p: (f"{p} packets", "share") for p in
    ("HTTP", "HTTPS", "DNS", "Telnet", "SMTP", "SSH", "UDP", "DHCP", "ARP")}, "proto_ICMP": ("Window is mainly ICMP", "yes"),
    "proto_UDP": ("Window is mainly UDP", "yes"), "proto_GRE": ("Window is mainly GRE tunnel packets", "yes"),
}


def name_of(f):
    return LABEL.get(f, (f, ""))[0]


def amount(v, unit):
    """1234.5 -> '1,234 bytes', with sensible rounding."""
    if unit == "yes":
        return "yes" if v >= .5 else "no"
    if unit == "share":
        return f"{100 * v:.0f} %"
    v = 0.0 if abs(v) < 5e-3 else float(v)
    s = f"{v:,.0f}" if abs(v) >= 20 or abs(v - round(v)) < 5e-3 else f"{v:,.2f}"
    return f"{s} {unit}".strip()
