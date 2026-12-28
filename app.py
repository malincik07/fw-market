"""Local Streamlit interface for the DCA–HPM market."""

import json
import platform
import secrets
from dataclasses import asdict
from importlib.metadata import version

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from scipy.stats import norm

from market import TABLE_1, TABLE_7, Parameters, acf, moments, monte_carlo, simulate, summarize


st.set_page_config(page_title="FW Market", layout="wide", initial_sidebar_state="expanded")
st.html("""
<style>
[data-testid="stMainBlockContainer"] {max-width:1280px; padding:2.2rem 4% 3rem}
[data-testid="stHeader"] {background:transparent; height:2rem}
[data-testid="stSidebar"] {border-right:1px solid #e6e7ea}
[data-testid="stSidebarContent"] {scrollbar-gutter:auto; padding:0 1.35rem}
[data-testid="stSidebarUserContent"] {padding:0 0 2rem}
[data-testid="stSidebarHeader"] {height:2.3rem; padding:.3rem}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap:.68rem}
[data-testid="stSidebar"] [data-testid="stExpander"] details {border:0; border-top:1px solid #e5e6e9; border-radius:0}
[data-testid="stSidebar"] summary {padding:.6rem 0}
[data-testid="stSidebar"] [data-testid="stExpanderDetails"] {padding:0 0 .65rem}
[data-testid="stSidebar"] label p, [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {font-size:13px; color:#595D67!important}
[data-testid="stSidebar"] summary p, button p {font-weight:500; font-size:14px!important}
[data-testid="stSidebar"] button {padding-inline:.45rem}
[data-testid="stSidebar"] .st-key-seed button {display:none}
[data-testid="stCaptionContainer"] {opacity:1!important}
h1 {font-size:1.55rem!important; padding:0!important; letter-spacing:-.04em}
h3 {font-size:1.05rem!important; padding:.3rem 0!important; letter-spacing:-.02em}
.brand {display:flex; align-items:center; gap:10px; font-size:18px; font-weight:650; letter-spacing:-.6px; margin-bottom:13px}
.brand::before {content:""; width:25px; height:25px; border-radius:6px; background:#18191c;
 background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 26 26'%3E%3Cpath d='M5 18L10 11L14 15L21 6' stroke='white' fill='none' stroke-width='2.1'/%3E%3C/svg%3E")}
.stTabs [role="tablist"] {gap:1.65rem}
.stTabs [role="tabpanel"] {padding-top:1.25rem}
.stTabs [role="tab"] {padding-bottom:.55rem}
[data-testid="stTable"] th, [data-testid="stTable"] td {font-size:.87rem; font-variant-numeric:tabular-nums}
[data-testid="stTable"] th {color:#454854}
[data-testid="stTable"] thead th {background:#fafafb; text-align:right}
@media (max-width:700px){[data-testid="stMainBlockContainer"] {padding-top:3.4rem} .stTabs [role="tablist"]{gap:.9rem}}
</style>
""")

s = st.session_state
tables = {"Table 1": TABLE_1, "Table 7": TABLE_7}
colors = ["#2857C5", "#008477"]
settings = {
    "Trading rules": {
        "phi": ("Fundamentalist response", 0., 100., "φ · Order size per unit of log mispricing."),
        "chi": ("Chartist response", 0., 100., "χ · Order size per unit of the last log price change."),
        "sigma_f": ("Fundamentalist noise", 0., 100., "σf · Standard deviation of fundamentalist demand shocks."),
        "sigma_c": ("Chartist noise", 0., 100., "σc · Standard deviation of chartist demand shocks."),
    },
    "Strategy choice": {
        "alpha_n": ("Herding", 0., 30., "αₙ · A larger value favours the current majority."),
        "alpha_0": ("Predisposition", -30., 30., "α₀ · Negative values favour chartism. Positive values favour fundamentalism."),
        "alpha_p": ("Mispricing", 0., 500., "αₚ · Weight on the squared price gap. Larger gaps favour fundamentalists."),
        "beta": ("Choice intensity", 0., 10., "β · Sensitivity of the next share to relative appeal."),
    },
    "Market": {
        "mu": ("Price impact", 0.0001, 1., "μ · Log price change per unit of net demand."),
        "fundamental": ("Fundamental value", 0.01, 1e5, "Constant value used by fundamentalists."),
        "initial_price": ("Initial price", 0.01, 1e5, "Market price before warm-up."),
        "initial_f": ("Initial fundamentalist share", 0., 1., "Fraction using the fundamentalist rule before warm-up."),
    },
    "Simulation": {
        "days": ("Trading days", 102, 100000, "Number of days retained for all nine moments."),
        "warmup": ("Warm-up days", 0, 100000, "Trading days discarded at the start."),
        "first_seed": ("First Monte Carlo seed", 0, 2147483647, "Each pair uses one seed, increasing by one per pair."),
        "runs": ("Replications", 2, 500, "Number of independent Monte Carlo pairs."),
    },
}
fields = {key: spec for group in settings.values() for key, spec in group.items()}
defaults = dict(base="Table 1", seed=4101, days=10000, warmup=2000, first_seed=4100, runs=50,
                **asdict(TABLE_1))


def preset():
    if s.calibration in tables:
        s.base = s.calibration
        s.update(asdict(tables[s.base]))


def edit():
    s.calibration = "Custom"


def shuffle():
    s.seed = secrets.randbelow(2**31)


def apply_config(cfg):
    s.update(cfg)
    s.calibration = cfg["base"] if parameters(cfg) == tables[cfg["base"]] else "Custom"
    s.active = cfg
    s.pop("batch", None)


def parameters(cfg):
    return Parameters(**{key: cfg[key] for key in asdict(TABLE_1)})


def load_config():
    if not s.upload:
        return
    try:
        doc = json.loads(s.upload.getvalue())
        cfg = doc["settings"]
        if doc["model"] != "DCA-HPM/1" or set(cfg) != set(defaults) or cfg["base"] not in tables:
            raise ValueError
        for key in set(cfg) - {"base"}:
            _, low, high, _ = fields.get(key, ("Seed", 0, 2147483647, ""))
            if type(cfg[key]) not in (int, float) or not low <= cfg[key] <= high:
                raise ValueError
            if type(low) is int and type(cfg[key]) is not int:
                raise ValueError
            cfg[key] = type(low)(cfg[key])
        apply_config(cfg)
    except (ValueError, KeyError, TypeError, RecursionError):
        s.error_message = "Choose a valid FW Market settings file."


if "active" not in s:
    apply_config(defaults)

with st.sidebar:
    st.html('<div class="brand">FW Market</div>')
    st.selectbox("Calibration", [*tables, "Custom"], key="calibration", on_change=preset,
                 help="Edit a parameter to compare a custom market with the last selected preset.")
    st.caption("Random seed")
    left, right = st.columns([1.45, 1], gap="small")
    left.number_input("Seed", 0, 2147483647, key="seed", label_visibility="collapsed")
    right.button("Random", on_click=shuffle, width="stretch")
    run, reset = st.columns([1.65, 1], gap="small")
    clicked = run.button("Run simulation", type="primary", width="stretch")
    reset.button("Reset", on_click=apply_config, args=({**defaults, "base": s.base,
                                                       **asdict(tables[s.base])},), width="stretch")
    for section, group in settings.items():
        with st.expander(section):
            for key, (label, low, high, hint) in group.items():
                if section == "Simulation":
                    st.number_input(label, low, high, key=key, help=hint)
                else:
                    step = 0.0001 if key == "mu" else 0.001 if key.startswith(("alpha", "sigma")) else 0.01
                    st.number_input(label, low, high, step=step, key=key, help=hint,
                                    format="%.4f" if key == "mu" else "%.3f", on_change=edit)
    with st.popover("Load settings", width="stretch"):
        st.file_uploader("Experiment JSON", type="json", key="upload", on_change=load_config, max_upload_size=1)
    if "error_message" in s:
        st.error(s.pop("error_message"))
    pending = {key: s[key] for key in defaults}
    if clicked and pending != s.active:
        s.active = pending
        s.pop("batch", None)
    if s.calibration == "Custom" and parameters(pending) == tables[s.base]:
        st.caption(f"Edit a parameter to change {s.base}.")
    if pending != s.active:
        st.warning("Run to apply changes.")


@st.cache_data(show_spinner=False, max_entries=12)
def path(params, seed, days, warmup):
    return simulate(params, seed, days, warmup)


def render(fig, title, xlabel, height=305):
    fig.update_layout(
        template="plotly_white", height=height, margin=dict(t=32, b=38, l=50, r=12),
        plot_bgcolor="white", paper_bgcolor="white",
        font=dict(family="Segoe UI, Arial, sans-serif", size=12, color="#636873"),
        xaxis_title=xlabel, hovermode="x unified", dragmode="zoom",
        legend=dict(orientation="h", x=0, xanchor="left", y=1.02, yanchor="bottom"),
    )
    fig.update_xaxes(showgrid=False, title_font_size=12, title_standoff=8, automargin=True)
    fig.update_yaxes(gridcolor="#E9EBF0", zerolinecolor="#CFD2D8", nticks=6, automargin=True,
                     ticklabelstandoff=6)
    st.plotly_chart(fig, theme=None, config={
        "displaylogo": False, "modeBarButtonsToRemove": ["select2d", "lasso2d"],
        "toImageButtonOptions": {"filename": title.lower().replace(" ", "-"), "scale": 2},
    })


def line(fig, x, y, label, color, dash="solid", width=1.7):
    fig.add_scatter(x=x, y=y, name=label, mode="lines",
                    line=dict(color=color, width=width, dash=dash), hovertemplate="%{y:.3f}")


def dynamics(paths, scenarios):
    title, window = st.columns([1.4, 1], vertical_alignment="center")
    title.subheader("Asset price")
    options = [n for n in (600, 2000) if n < cfg["days"]] + [cfg["days"]]
    n = window.segmented_control("Display window", options, default=options[0],
                                 format_func=lambda d: "All" if d == cfg["days"] else f"{d:,} days",
                                 label_visibility="collapsed", width="stretch") or options[0]
    price, returns, vol, shares = [go.Figure() for _ in range(4)]
    for (name, data), color in zip(paths.items(), colors):
        view = data.iloc[:n]
        line(price, view.index, view.price, name, color)
        returns.add_bar(x=view.index, y=view.return_pct, name=name, marker_color=color,
                        opacity=1 if len(paths) == 1 else 0.65)
        line(vol, view.index, view.return_pct.rolling(20).std(), name, color)
        if len(paths) == 1:
            line(shares, view.index, 100 * view.fundamentalists, "Fundamentalists", colors[0])
            line(shares, view.index, 100 * view.chartists, "Chartists", colors[1])
        else:
            line(shares, view.index, 100 * view.chartists, name, color)
    levels = {p.fundamental: name for name, p in scenarios.items()}
    for level, label in levels.items():
        legend = "Fundamental value" if len(levels) == 1 else f"{label} · F"
        line(price, [1, n], [level, level], legend, "#818793", "dash", 1.3)
    returns.update_layout(barmode="overlay", bargap=0, showlegend=len(paths) > 1)
    vol.update_layout(showlegend=len(paths) > 1)
    shares.update_yaxes(range=[0, 100], ticksuffix="%")
    render(price, "Asset price", "Trading day", 360)
    for fig, title in [(returns, "Daily returns (%)"), (vol, "20-day volatility (%)"),
                       (shares, "Market composition" if len(paths) == 1 else "Chartist share")]:
        st.subheader(title)
        render(fig, title, "Trading day")


def statistics(paths):
    hist, signed, absolute = go.Figure(), go.Figure(), go.Figure()
    for (name, data), color in zip(paths.items(), colors):
        r = data.return_pct
        hist.add_histogram(x=r, name=name, histnorm="probability density",
                           nbinsx=80, marker_color=color, opacity=0.65)
        if len(paths) == 1 and r.std() > 0:
            x = np.linspace(r.min(), r.max(), 300)
            line(hist, x, norm.pdf(x, r.mean(), r.std()), "Normal", "#25282C")
        for fig, values in [(signed, r), (absolute, abs(r))]:
            line(fig, np.arange(1, 101), acf(values), name, color)
    hist.update_layout(barmode="overlay", yaxis_title="Density")
    for fig, title, axis in [(hist, "Return distribution", "Log return (%)"),
                             (signed, "Return autocorrelation", "Lag (days)"),
                             (absolute, "Absolute return autocorrelation", "Lag (days)")]:
        st.subheader(title)
        render(fig, title, axis)


def show_table(frame):
    st.table(frame.style.format("{:.5f}", na_rep="—"))
    if frame.isna().any().any():
        st.caption("A dash marks an undefined moment or interval.")


cfg = s.active
params = parameters(cfg)
custom = params != tables[cfg["base"]]
name = "Custom" if custom else cfg["base"]
pair = {cfg["base"]: tables[cfg["base"]], "Custom": params} if custom else tables
comparison = " vs ".join(pair)
header, export = st.columns([4, 1], vertical_alignment="center")
header.title("Franke–Westerhoff")
caption = header.empty()
market, stats, compare, mc = st.tabs(["Market", "Statistics", "Comparison", "Monte Carlo"],
                                    key="view", on_change="rerun")
description = comparison if compare.open or mc.open else name
seed_info = "" if mc.open else f"Seed {cfg['seed']}   ·   "
caption.markdown(f'<span style="font-size:13px;color:#595D67">DCA–HPM　 /　 {description}　 /　 '
                 f'{seed_info}{cfg["days"]:,} trading days</span>', unsafe_allow_html=True)
if not mc.open:
    scenarios = pair if compare.open else {name: params}
    try:
        paths = {label: path(p, cfg["seed"], cfg["days"], cfg["warmup"]) for label, p in scenarios.items()}
    except (ValueError, OverflowError) as error:
        st.error(str(error))
        st.stop()
    values = pd.DataFrame({label: moments(data) for label, data in paths.items()})

if market.open:
    with market:
        dynamics(paths, scenarios)
if stats.open:
    with stats:
        st.subheader("Nine moments")
        show_table(values)
        st.caption("Absolute-return ACF values use adjacent lags. The curves show individual lags.")
        statistics(paths)
if compare.open:
    with compare:
        dynamics(paths, scenarios)
        st.subheader("Nine moments")
        show_table(values)
        statistics(paths)
if mc.open:
    with mc:
        st.subheader("Paired simulations")
        first = cfg["first_seed"]
        runs = cfg["runs"]
        st.caption(f"{runs} pairs　 /　 Seeds {first}–{first + runs - 1}　 /　 95% intervals")
        if st.button("Run Monte Carlo", type="primary", disabled=pending != cfg):
            try:
                with st.spinner("Running paired simulations…"):
                    s.batch = monte_carlo(pair, first, runs, cfg["days"], cfg["warmup"])
            except (ValueError, OverflowError) as error:
                st.error(str(error))
        if "batch" in s:
            summary = summarize(s.batch)
            group = st.selectbox("Estimates", list(summary.index.unique("Scenario")))
            show_table(summary.loc[group])
            metric = st.selectbox("Distribution", s.batch.columns, index=2)
            samples = s.batch[metric].unstack()
            fig = go.Figure()
            for label, color in zip(pair, colors):
                fig.add_histogram(x=samples[label], name=label, marker_color=color, opacity=0.65)
            fig.update_layout(barmode="overlay", yaxis_title="Runs")
            render(fig, metric, metric)


with export.popover("Export", width="stretch"):
    environment = {lib: version(lib) for lib in ("mesa", "numpy", "pandas", "scipy", "streamlit", "plotly")}
    document = {"model": "DCA-HPM/1", "settings": cfg, "scenarios": {k: asdict(p) for k, p in pair.items()},
                "python": platform.python_version(), "packages": environment}
    st.download_button("Save settings", json.dumps(document, indent=2), "fw-settings.json",
                       "application/json", on_click="ignore", width="stretch")
    if mc.open:
        if "batch" in s:
            st.download_button("Run data", s.batch.to_csv(), "fw-runs.csv", "text/csv", on_click="ignore")
            st.download_button("Statistics", summary.to_csv(), "fw-summary.csv", "text/csv", on_click="ignore")
    else:
        series = pd.concat(paths, names=["scenario", "day"])
        st.download_button("Time series", series.to_csv(), "fw-data.csv", "text/csv",
                           on_click="ignore", width="stretch")
        st.download_button("Statistics", values.to_csv(index_label="Moment"), "fw-moments.csv",
                           "text/csv", on_click="ignore", width="stretch")
