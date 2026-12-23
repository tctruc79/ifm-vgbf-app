"""VIFC Green Bond Facility (VGBF): interactive companion app for the IFM final group project.

Run locally:  streamlit run app.py
All numbers come from model.py + assumptions.yaml (the same engine as the PDFs, the Excel model and the slides).
"""
from __future__ import annotations

import re
import sys
from fractions import Fraction as Fr
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from model import compute, flat_params, fmt, load_assumptions, pct, stack  # noqa: E402

INK, MOSS, LEAF, LEAFD, OCHRE, BLUE, WARN = "#173b2b", "#55702a", "#9cc66a", "#6f9c43", "#7a5a14", "#1d6a8a", "#b45309"
st.set_page_config(page_title="VIFC Green Bond Facility · IFM", page_icon="🌿", layout="wide")


# ------------------------------------------------------------------ data
# The caches are keyed on each file's modification time: when Streamlit Cloud pulls a new commit, the changed
# files get a new mtime, so the app shows the new text at once instead of waiting for a reboot.
def _mt(p: Path) -> int:
    return p.stat().st_mtime_ns if p.exists() else 0


@st.cache_data
def _load_text(lang: str, mt: int) -> dict:
    return yaml.safe_load((HERE / "i18n" / f"{lang}.yaml").read_text(encoding="utf-8"))


def load_text(lang: str) -> dict:
    return _load_text(lang, _mt(HERE / "i18n" / f"{lang}.yaml"))


@st.cache_data
def _base_params(mt: int) -> dict:
    return flat_params(load_assumptions())


def base_params() -> dict:
    return _base_params(_mt(HERE / "assumptions.yaml") + _mt(HERE / "model.py"))


@st.cache_data
def _load_yaml(rel: str, mt: int):
    p = HERE / rel
    return yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else {}


def load_yaml(rel: str):
    return _load_yaml(rel, _mt(HERE / rel))


for k, v in (("lang", "en"), ("reset_n", 0)):
    if k not in st.session_state:
        st.session_state[k] = v

BASE = base_params()
# slider inputs shown in percent: name -> (min, max, step)
SLIDERS = {
    "ust7": (2.0, 7.0, 0.01), "vnd_funding_cost": (4.0, 11.0, 0.01), "hedge_margin": (0.0, 2.0, 0.01),
    "spread_enhanced": (1.0, 5.0, 0.01), "spread_plain": (2.0, 6.0, 0.01), "pcg_fee": (0.0, 2.0, 0.01),
    "bank_rate": (7.0, 14.0, 0.01), "facility_margin": (0.0, 1.5, 0.01), "pooled_hedge_target": (0.5, 4.0, 0.01),
}


def defaults() -> dict:
    d = {k: float(BASE[k] * 100) for k in SLIDERS}
    d["exempt"] = False
    d["guarantee"] = True
    return d


if "vals" not in st.session_state:
    st.session_state.vals = defaults()
L = load_text(st.session_state.lang)


def T(key: str, **kw) -> str:
    v = L
    for part in key.split("."):
        v = v[part]
    return v.format(**kw) if kw else v


# ------------------------------------------------------------------ style
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stDataFrame {{ font-family: 'Montserrat', sans-serif; }}
.block-container {{ padding-top: 1.6rem; max-width: 1280px; }}
.st-key-hero {{ background: radial-gradient(circle at 80% 45%, #dceac8 0%, #eef6e8 65%); border: 1px solid #d6e2c8;
        border-radius: 16px; padding: 18px 32px; }}
.st-key-hero iframe {{ background: transparent; }}
.eyebrow {{ color: {MOSS}; font-weight: 700; letter-spacing: 3px; font-size: 0.78rem; text-transform: uppercase; }}
.st-key-hero h2 {{ color: {INK}; margin: 6px 0 8px; font-size: 1.5rem; line-height: 1.25; }}
.st-key-hero p {{ color: #4b5d53; margin: 0 0 6px; }}
.rule {{ width: 64px; height: 4px; background: {LEAF}; border-radius: 2px; margin: 10px 0; }}
.meta {{ color: #4b5d53; font-size: 0.85rem; }}
.crumb {{ color: {MOSS}; font-size: 0.85rem; margin: 2px 0 12px; }}
.kcard {{ background: #f7fcf3; border: 1px solid #d6e2c8; border-radius: 14px; padding: 14px 16px; height: 100%;
         box-shadow: 0 2px 8px rgba(23,59,43,0.06); }}
.kcard .lab {{ color: #4b5d53; font-size: 0.8rem; font-weight: 600; }}
.kcard .lab span {{ cursor: help; color: {MOSS}; }}
.kcard .val {{ color: {INK}; font-size: 1.45rem; font-weight: 700; margin: 4px 0; }}
.pill {{ display: inline-block; background: #e8f2dc; color: {MOSS}; border-radius: 999px; padding: 1px 10px; font-size: 0.72rem; font-weight: 600; }}
.pill.warn {{ background: #fbefe1; color: {WARN}; }}
.statement {{ background: {INK}; color: #eef6e8; border-radius: 14px; padding: 16px 20px; }}
.statement b {{ color: #e3f1c8; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 8px; }}
.stTabs [data-baseweb="tab"] {{ background: #f7fcf3; border: 1px solid #d6e2c8; border-radius: 12px 12px 0 0; padding: 10px 18px; font-weight: 600; }}
.stTabs [aria-selected="true"] {{ background: #e1edd0; color: {INK}; }}
.foot {{ color: #4b5d53; font-size: 0.78rem; margin-top: 28px; border-top: 1px solid #d6e2c8; padding-top: 8px; }}
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------ header
top_l, top_r = st.columns([5, 1])
with top_l:
    st.title(T("app_title"))
with top_r:
    st.write("")
    if st.button(T("lang_button"), width="stretch"):
        st.session_state.lang = "vi" if st.session_state.lang == "en" else "en"
        st.rerun()

# header: the words on the left, the cover slide's animated scene on the right (written by _build/make_slides.py)
with st.container(key="hero"):
    h_txt, h_pic = st.columns([3, 2], vertical_alignment="center")
    h_txt.markdown(f"""<div class="txt">
<div class="eyebrow">{T('eyebrow')}</div>
<h2>{T('hero_title')}</h2>
<p>{T('hero_desc')}</p>
<div class="rule"></div>
<div class="meta">{T('group')}<br>{T('date_line')}</div>
</div>""", unsafe_allow_html=True)
    with h_pic:
        st.iframe((HERE / "assets" / "cover_scene.html").read_text(encoding="utf-8"), height=400)

with st.expander(T("map_title")):
    st.markdown(T("map_body"))


# ------------------------------------------------------------------ sidebar inputs
def slider(name: str):
    lo, hi, step = SLIDERS[name]
    lab, hlp = L["in"][name]
    key = f"w_{name}_{st.session_state.lang}_{st.session_state.reset_n}"
    st.session_state.vals[name] = st.slider(lab, lo, hi, float(st.session_state.vals[name]), step, key=key, help=hlp, format="%.2f")


def toggle(name: str):
    lab, hlp = L["in"][name]
    key = f"t_{name}_{st.session_state.lang}_{st.session_state.reset_n}"
    st.session_state.vals[name] = st.toggle(lab, value=bool(st.session_state.vals[name]), key=key, help=hlp)


with st.sidebar:
    st.header(T("sb_title"))
    st.caption(T("sb_note"))
    if st.button(T("sb_reset"), width="stretch"):
        st.session_state.vals = defaults()
        st.session_state.reset_n += 1
        st.rerun()
    st.subheader(T("sb_market"))
    for n in ("ust7", "vnd_funding_cost", "hedge_margin"):
        slider(n)
    st.subheader(T("sb_credit"))
    toggle("guarantee")
    for n in ("spread_enhanced", "spread_plain", "pcg_fee"):
        slider(n)
    st.subheader(T("sb_bank"))
    for n in ("bank_rate", "facility_margin"):
        slider(n)
    st.subheader(T("sb_policy"))
    toggle("exempt")
    slider("pooled_hedge_target")


def params() -> dict:
    p = dict(BASE)
    for k in SLIDERS:
        p[k] = Fr(repr(round(float(st.session_state.vals[k]), 6))) / 100
    return p


P = params()
R = compute(P)
EXEMPT = bool(st.session_state.vals["exempt"])
GUAR = bool(st.session_state.vals["guarantee"])
S = stack(P, enhanced=GUAR, grossup=not EXEMPT)          # the stack the user has chosen


def pp(x) -> str:
    return fmt(x * 100, sign=True) + " pp"


def kcard(col, key, value, pill, warn=False):
    lab, hlp = L["kpi"][key]
    col.markdown(f"<div class='kcard'><div class='lab'>{lab} <span title=\"{hlp}\">ⓘ</span></div>"
                 f"<div class='val'>{value}</div><span class='pill{' warn' if warn else ''}'>{pill}</span></div>",
                 unsafe_allow_html=True)


def table(rows, cols):
    st.dataframe(pd.DataFrame(rows, columns=cols), hide_index=True, width="stretch")


def fill_placeholders(text: str) -> str:
    """{{r.key}}, {{r%.key}}, {{pp.key}}, {{p.key}}, {{p%.key}} -> numbers from the current model."""
    def rep(m):
        kind, key = m.group(1).split(".", 1)
        src = R if kind in ("r", "r%", "pp") else P
        v = src[key]
        return {"r": fmt, "p": fmt, "r%": pct, "p%": pct, "pp": pp}[kind](v)
    return re.sub(r"\{\{([^}]+)\}\}", rep, text)


tab_ov, tab_sl, tab_app, tab_mt = st.tabs(L["tabs"])

# ------------------------------------------------------------------ overview
with tab_ov:
    st.markdown(f"<div class='crumb'>{T('crumb_overview')}</div>", unsafe_allow_html=True)
    c = st.columns(4)
    kcard(c[0], "vnd", pct(S["vnd_allin"]), T("pill_vnd"))
    kcard(c[1], "bank", pct(S["bank_allin"]), T("pill_bank"))
    kcard(c[2], "gap", pp(S["gap"]), T("pill_gap_bad") if S["gap"] > 0 else T("pill_gap_good"), warn=S["gap"] > 0)
    kcard(c[3], "be", pct(S["breakeven_hedge"]), T("pill_be", h=pct(S["hedge"])))
    st.write("")
    a, b = st.columns(2)
    with a:
        st.subheader(T("ov_problem_title"))
        st.markdown(fill_placeholders(T("ov_problem")))
    with b:
        st.subheader(T("ov_solution_title"))
        st.markdown(fill_placeholders(T("ov_solution")))
    st.subheader(T("ov_workflow_title"))
    st.caption(T("ov_workflow_caption"))
    # slide 13's animated diagram (the workflow slide) (written by _build/make_slides.py): the steps 0-8 light up one by one
    st.iframe((HERE / "assets" / f"flow_{st.session_state.lang}.html").read_text(encoding="utf-8"), height=600)
    st.markdown(f"<div class='statement'>{fill_placeholders(T('ov_statement'))}</div>", unsafe_allow_html=True)

# ------------------------------------------------------------------ slides
with tab_sl:
    st.markdown(f"<div class='crumb'>{T('crumb_slides')}</div>", unsafe_allow_html=True)
    links = load_yaml("assets/links.yaml") or {}
    deck_html = (HERE / "assets" / "deck.html").read_text(encoding="utf-8")   # the whole deck, written by _build/export_deck.py
    head, b1, b2 = st.columns([3, 1, 1], vertical_alignment="center")
    head.subheader(T("sl_deck_title"))
    b1.download_button(T("sl_download"), deck_html, file_name="VGBF_IFM_Slides.html", mime="text/html", width="stretch")
    if links.get("deck_url"):
        b2.link_button(T("sl_open"), links["deck_url"], width="stretch")
    st.caption(T("sl_deck_caption"))
    st.iframe(deck_html, height=760)

# ------------------------------------------------------------------ application
with tab_app:
    st.markdown(f"<div class='crumb'>{T('crumb_app')}</div>", unsafe_allow_html=True)
    # order: what it costs, what drives the gap, how to close it, the credit safety net, the tenor, the bank
    t_cost, t_hedge, t_opt, t_def, t_tenor, t_bank = st.tabs(L["sub"])

    with t_cost:
        st.markdown(T("stack_intro"))
        lines = [("spread", "spread"), ("coupon", "coupon"), ("pcg", "pcg"), ("issue", "issue"), ("running", "running"),
                 ("wht", "wht"), ("margin", "margin"), ("usd_allin", "usd_allin"), ("hedge", "hedge"),
                 ("vnd_allin", "vnd_allin"), ("bank_allin", "bank_allin")]
        rows = [[L["stack"][lab], pct(S[k])] for k, lab in lines]
        rows.append([L["stack"]["gap"], pp(S["gap"])])
        rows.append([L["stack"]["gap_vnd"], fmt(S["gap"] * R["loan_vnd"])])
        table(rows, [T("col_line"), T("col_value")])
        parts = [("coupon", MOSS), ("pcg", LEAF), ("issue", "#a9c79a"), ("running", "#c7dcb6"), ("wht", OCHRE), ("margin", INK), ("hedge", BLUE)]
        fig = go.Figure()
        for k, colr in parts:
            fig.add_bar(name=L["stack"][k], y=["VGBF"], x=[float(S[k] * 100)], orientation="h", marker_color=colr)
        fig.add_bar(name=L["stack"]["bank_allin"], y=[T("bank_short")], x=[float(S["bank_allin"] * 100)], orientation="h", marker_color="#8a6d2b")
        fig.update_layout(barmode="stack", height=260, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="% / year",
                          legend=dict(orientation="h", y=-0.35), plot_bgcolor="white")
        st.plotly_chart(fig, width="stretch")
        st.info(T("stack_cip", diff=pct(P["vnd_funding_cost"] - P["ust7"]), margin=pct(R["bank_margin"])))

    with t_opt:
        st.markdown(T("opt_intro"))
        nw = stack(P, grossup=False)
        base = stack(P)
        opts = [
            (T("opt.o0"), base["vnd_allin"], T("opt.r0")),
            (T("opt.o1"), R["opt1_min_vnd"], T("opt.r1")),
            (T("opt.o2"), R["opt2_vnd"], T("opt.r2")),
            (T("opt.o3"), nw["usd_allin"] + P["pooled_hedge_target"], T("opt.r3")),
        ]
        table([[n, pct(v), pp(v - base["bank_allin"]), role] for n, v, role in opts],
              [T("col_route"), T("col_cost"), T("col_gap"), T("col_role")])
        fig = go.Figure(go.Bar(x=[o[0].split(":")[0] for o in opts], y=[float(o[1] * 100) for o in opts],
                               marker_color=[OCHRE, "#a9c79a", LEAF, MOSS], text=[pct(o[1]) for o in opts], textposition="outside"))
        fig.add_hline(y=float(base["bank_allin"] * 100), line_dash="dash", line_color=INK, annotation_text=T("bank_short"))
        fig.update_layout(height=330, margin=dict(l=10, r=10, t=20, b=10), yaxis_title="% / year", plot_bgcolor="white")
        st.plotly_chart(fig, width="stretch")
        st.markdown(fill_placeholders(T("opt_why")))

    with t_hedge:
        st.markdown(T("hedge_intro"))
        hs = [Fr(x, 1000) for x in range(10, 46)]
        fig = go.Figure()
        fig.add_scatter(x=[float(h * 100) for h in hs], y=[float((S["usd_allin"] + h) * 100) for h in hs], name="VGBF", line=dict(color=MOSS, width=3))
        fig.add_scatter(x=[1, 4.5], y=[float(S["bank_allin"] * 100)] * 2, name=T("bank_short"), line=dict(color=INK, dash="dash"))
        fig.add_vline(x=float(S["hedge"] * 100), line_color=OCHRE, annotation_text=T("today"))
        fig.add_vline(x=float(P["pooled_hedge_target"] * 100), line_color=BLUE, annotation_text=T("target"))
        fig.update_layout(height=360, margin=dict(l=10, r=10, t=20, b=10), xaxis_title=T("hedge_axis"), yaxis_title="% / year", plot_bgcolor="white")
        st.plotly_chart(fig, width="stretch")
        st.markdown(T("hedge_be", be=pct(S["breakeven_hedge"]), today=pct(S["hedge"]), cut=pp(S["hedge"] - S["breakeven_hedge"])))
        st.markdown(T("unhedged_title"))
        table([[pct(d["d"]), pct(stack(P, enhanced=GUAR, grossup=not EXEMPT)["usd_allin"] + d["d"])] for d in R["dep_rows"]],
              [T("col_dep"), T("col_cost")])

    with t_tenor:
        st.markdown(T("tenor_intro"))
        names = [T("tenor.t7"), T("tenor.t10"), T("tenor.t10r")]
        rows = []
        for key in ("coupon", "vnd", "bank", "gap", "be_free", "shock_gap"):
            row = [L["tenor"][key]]
            for tr in R["tenor_rows"]:
                row.append(pp(tr[key]) if key in ("gap", "shock_gap") else pct(tr[key]))
            rows.append(row)
        table(rows, [T("col_line")] + names)
        st.markdown(T("tenor_why"))

    with t_def:
        st.markdown(T("credit_intro", loss=fmt(R["loss_per_default"]), cap=fmt(R["guaranteed_usd"]), k=R["defaults_absorbed"]))
        table([[row["k"], fmt(row["loss"]), fmt(row["guarantor"]), fmt(row["investors"]), pct(row["inv_pct"])] for row in R["credit_rows"]],
              [T("col_k"), T("col_loss"), T("col_guar"), T("col_inv"), T("col_invpct")])

    with t_bank:
        st.markdown(T("bank_intro"))
        table([[T("vb.income"), fmt(R["fac_income"])], [T("vb.opex"), fmt(-P["opex_usd"])], [T("vb.pretax"), fmt(R["fac_pretax"])],
               [T("vb.after_vifc"), fmt(R["fac_after_vifc"])], [T("vb.after_std"), fmt(R["fac_after_std"])],
               [T("vb.saving7"), fmt(R["fac_tax_saving_7y"])], [T("vb.be"), pct(R["fac_breakeven_margin"])],
               [T("vb.arranger"), fmt(R["arranger_fee_usd"])], [T("vb.guarantor"), fmt(R["pcg_usd_year"])]],
              [T("col_line"), "USD"])
        st.markdown(T("bank_note"))

# ------------------------------------------------------------------ materials
with tab_mt:
    st.markdown(f"<div class='crumb'>{T('crumb_materials')}</div>", unsafe_allow_html=True)
    links = load_yaml("assets/links.yaml") or {}
    if links.get("hub_url"):
        st.link_button(T("mt_hub"), links["hub_url"])
    DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    def dl(fn, mime, primary=False):
        p = HERE / "materials" / fn
        if not p.exists():
            p = HERE.parent / fn
        if p.exists():
            st.download_button(f"⬇️ {fn}", p.read_bytes(), file_name=fn, mime=mime, key=f"dl_{fn}",
                               type="primary" if primary else "secondary")

    # the group report the lecturer receives comes first
    st.markdown(f"#### {T('mt_report')}")
    st.caption(T("mt_report_note"))
    dl("IFM_GreenBond_Group_Report.docx", DOCX, True)
    dl("IFM_GreenBond_Group_Report.pdf", "application/pdf", True)
    st.markdown(f"#### {T('mt_other')}")
    files = [("IFM_Project_01_Topic_and_Implementation_Guide.pdf", "application/pdf"),
             ("IFM_Project_02_FAQ_Explained.pdf", "application/pdf"),
             ("IFM_Project_03_Expected_QA_Thay_Vu.pdf", "application/pdf"),
             ("IFM_GreenBond_Quantitative_Model.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
             ("IFM_GreenBond_Term_Sheet.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
             ("GiaiThich.pdf", "application/pdf")]
    for fn, mime in files:
        dl(fn, mime)

st.markdown(f"<div class='foot'>{T('footer')}</div>", unsafe_allow_html=True)
