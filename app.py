import base64
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd
import plotly.express as px
import streamlit as st

SCORING_RULES = [
    ("Manufacturing behind schedule", 25, "Milestone status"),
    ("Quality check behind schedule", 15, "Milestone status"),
    ("Order formally delayed", 20, "Current stage"),
    ("Shipping delayed", 20, "Milestone status"),
    ("Supplier inventory low", 20, "Contractor signal"),
    ("Tier-2 supplier parts shortage", 15, "Contractor signal"),
    ("OEM production backlog", 20, "Contractor signal"),
    ("Export license hold", 25, "External hold"),
    ("Customs clearance hold", 25, "External hold"),
    ("Funding verification pending", 10, "Administrative"),
    ("Training conflict at facility", 15, "Contractor signal"),
    ("2+ prior delays from same vendor", 15, "Vendor history"),
    ("7–13 days behind plan", 10, "Schedule slip"),
    ("14+ days behind plan", 20, "Schedule slip"),
    ("Due within 30 days and behind", 15, "Time pressure"),
    ("Due within 14 days and behind", 25, "Time pressure"),
    ("Past due date and behind", 20, "Time pressure"),
    ("Minor shipping congestion", 5, "Logistics"),
]

st.set_page_config(
    page_title="FMS Predictive Supply Chain | AFSAC",
    page_icon="assets/favicon.ico" if Path("assets/favicon.ico").exists() else None,
    layout="wide",
    initial_sidebar_state="collapsed",
)

LOGO_PATH = Path("assets/afsac.png")

AFSAC_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@400;600;700&display=swap');
    #MainMenu, footer, header {visibility: hidden;}
    .block-container {padding-top: 0 !important; max-width: 100% !important; padding-left: 2rem; padding-right: 2rem;}
    html, body {font-family: "Helvetica Neue", Helvetica, Arial, sans-serif; color: #333; color-scheme: light;}
    .stApp, [data-testid="stAppViewContainer"], .main, .block-container {background: #fff !important; color: #333 !important;}
    .main p, .main span, .main label, .stMarkdown p, .stCaption,
    [data-testid="stWidgetLabel"] p, [data-testid="stChatInput"] textarea {color: #333 !important;}
    [data-testid="stChatInput"] textarea {background: #fff !important; -webkit-text-fill-color: #333 !important;}
    .info-banner {background: #ececec; border-bottom: 1px solid #d0d0d0; padding: 0.45rem 2rem; font-size: 0.82rem; text-align: center;}
    .afsac-topnav {background: #1c2f4a; padding: 0 2rem; display: flex; align-items: center; justify-content: space-between; min-height: 52px; border-bottom: 3px solid #214c62;}
    .afsac-topnav .brand {color: #fff; font-size: 1.15rem; font-weight: 700;}
    .afsac-topnav .brand span {color: #8eb4d4; font-weight: 400; font-size: 0.9rem; margin-left: 0.5rem;}
    .hero-strip {background: linear-gradient(rgba(28,47,74,0.85), rgba(28,47,74,0.85)), url('https://www.af.mil/Portals/1/images/2024/02/240214-F-XX000-1001.JPG'); background-size: cover; background-position: center; padding: 2rem; color: #fff; border-bottom: 1px solid #d0d0d0;}
    .hero-strip h1 {font-size: 2rem; font-weight: 700; margin: 0 0 0.35rem; color: #fff !important;}
    .hero-strip .tagline {font-size: 1.1rem; font-weight: 600; color: #d8e8f4; margin-bottom: 0.5rem;}
    .hero-strip .desc {font-size: 0.95rem; color: #c8d8e8; max-width: 760px; line-height: 1.5;}
    .section-title {color: #214c62; font-size: 1.35rem; font-weight: 700; border-bottom: 2px solid #e0e0e0; padding-bottom: 0.4rem; margin: 1.5rem 0 1rem;}
    .module-grid {display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin-bottom: 1.5rem;}
    .module-card {background: #f8f9fa; border: 1px solid #d8dde2; border-top: 3px solid #214c62; padding: 1rem;}
    .module-card .label {font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.6px; color: #666; font-weight: 600;}
    .module-card .value {font-size: 1.75rem; font-weight: 700; color: #1c2f4a;}
    .module-card .sub {font-size: 0.78rem; color: #0066cc; margin-top: 0.15rem;}
    .risk-badge {display: inline-block; padding: 2px 10px; border-radius: 3px; font-size: 0.78rem; font-weight: 700;}
    .risk-high {background: #fde8e8; color: #9b1c1c; border: 1px solid #f5b8b8;}
    .risk-medium {background: #fff8e6; color: #8a6d00; border: 1px solid #f0d878;}
    .risk-low {background: #e8f5ec; color: #1f6b35; border: 1px solid #a8d5b8;}
    .alert-card {background: #fff5f5; border: 1px solid #f5b8b8; border-left: 4px solid #c0392b; padding: 1rem 1.25rem; margin-bottom: 0.75rem; color: #333;}
    .alert-card .title {font-weight: 700; color: #9b1c1c; font-size: 1rem;}
    .timeline-step {display: inline-block; padding: 0.4rem 0.9rem; margin: 0.2rem; border-radius: 4px; font-size: 0.82rem; font-weight: 600; border: 1px solid #d0d5da;}
    .step-done {background: #e8f5ec; color: #1f6b35;}
    .step-warn {background: #fff8e6; color: #8a6d00;}
    .step-pending {background: #f0f2f4; color: #666;}
    .step-active {background: #e8f0f8; color: #1c4a7a; border-color: #214c62;}
    .briefing-box {background: #f8f9fa; border: 1px solid #d0d5da; border-left: 4px solid #214c62; padding: 1.5rem; color: #333; line-height: 1.75; font-size: 0.92rem;}
    .chat-user {background: #e8f0f8; border: 1px solid #c8d8e8; border-radius: 4px; padding: 0.85rem 1.1rem; margin: 0.5rem 0 0.5rem 3rem; color: #1c2f4a !important;}
    .chat-assistant {background: #fff; border: 1px solid #d0d5da; border-left: 3px solid #214c62; border-radius: 4px; padding: 0.85rem 1.1rem; margin: 0.5rem 3rem 0.5rem 0; color: #333 !important;}
    .chat-label {font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.5px; color: #666; font-weight: 700; margin-bottom: 0.3rem;}
    .quote-bar {background: #214c62; color: #fff; text-align: center; padding: 0.75rem; font-style: italic; margin: 1.5rem 0;}
    .usg-footer {background: #f0f0f0; border-top: 1px solid #d0d0d0; padding: 1.25rem 2rem; font-size: 0.75rem; color: #555; line-height: 1.6; margin-top: 2rem;}
    .stTabs [data-baseweb="tab-list"] {background: #f0f2f4; border-bottom: 2px solid #214c62;}
    .stTabs [data-baseweb="tab"] {background: #e8eaed !important; color: #333 !important; font-weight: 600;}
    .stTabs [aria-selected="true"] {background: #fff !important; color: #214c62 !important; border-top: 3px solid #214c62 !important;}
    h2, h3 {color: #214c62 !important;}
    .stButton > button[kind="primary"] {background: #214c62; color: #fff; font-weight: 600; text-transform: uppercase; font-size: 0.82rem;}
</style>
"""


def _yes(value) -> bool:
    return str(value).strip().lower() in {"yes", "y", "true", "1"}


def _behind(status: str) -> bool:
    return "behind" in str(status).lower()


def calculate_risk(row: pd.Series, today: Optional[datetime] = None) -> dict:
    today = today or datetime.now()
    breakdown: list[tuple[str, int]] = []
    reasons: list[str] = []

    if str(row.get("Delivered", "")).lower() == "complete":
        return {
            "Risk Score": 5,
            "Delay Probability": 2,
            "Risk Level": "LOW",
            "Risk Reason": "Delivered on schedule",
            "Recommended Action": "Archive order record",
            "Risk Breakdown": [("Delivered on schedule", 5)],
        }

    score = 8
    breakdown.append(("Baseline monitoring", 8))

    mfg = str(row.get("Manufacturing", ""))
    qc = str(row.get("Quality Check", ""))
    shipped = str(row.get("Shipped", ""))
    stage = str(row.get("Current Stage", ""))

    if _behind(mfg):
        score += 25
        breakdown.append(("Manufacturing behind schedule", 25))
        reasons.append("Manufacturing behind schedule")
    if _behind(qc):
        score += 15
        breakdown.append(("Quality check behind schedule", 15))
        reasons.append("Quality check behind schedule")
    if stage.lower() == "delayed":
        score += 20
        breakdown.append(("Order formally delayed", 20))
        reasons.append("Order formally delayed")
    if "delayed" in shipped.lower():
        score += 20
        breakdown.append(("Shipping delayed", 20))
        reasons.append("Shipping delayed")
    elif _yes(row.get("Shipping Congestion")):
        score += 5
        breakdown.append(("Minor shipping congestion", 5))
        reasons.append("Minor shipping congestion")

    flag_rules = [
        ("Supplier Inventory Low", 20, "Supplier inventory low"),
        ("Tier2 Supplier Issue", 15, "Tier-2 supplier parts shortage"),
        ("OEM Backlog", 20, "OEM production backlog"),
        ("Export Hold", 25, "Export license hold"),
        ("Customs Hold", 25, "Customs clearance hold"),
        ("Funding Pending", 10, "Funding verification pending"),
        ("Training Conflict", 15, "Training conflict at contractor facility"),
    ]
    for col, pts, reason in flag_rules:
        if _yes(row.get(col)):
            score += pts
            breakdown.append((reason, pts))
            reasons.append(reason)

    prior = int(row.get("Prior Vendor Delays", 0) or 0)
    if prior >= 2:
        score += 15
        label = f"{prior} prior delays from same vendor"
        breakdown.append((label, 15))
        reasons.append(label)

    days_behind = int(row.get("Days Behind", 0) or 0)
    if days_behind >= 14:
        score += 20
        breakdown.append((f"{days_behind} days behind plan", 20))
        reasons.append(f"{days_behind} days behind plan")
    elif days_behind >= 7:
        score += 10
        breakdown.append((f"{days_behind} days behind plan", 10))
        reasons.append(f"{days_behind} days behind plan")

    due = row["Due Date"].to_pydatetime() if hasattr(row["Due Date"], "to_pydatetime") else row["Due Date"]
    days_until = (due - today).days
    behind_any = (
        days_behind > 0
        or _behind(mfg)
        or _behind(qc)
        or "delayed" in shipped.lower()
        or stage.lower() == "delayed"
    )

    if behind_any and days_until < 0:
        score += 20
        breakdown.append(("Past due date and behind", 20))
        reasons.append("Past due date and already behind")
    elif behind_any and days_until < 14:
        score += 25
        breakdown.append(("Due within 14 days and behind", 25))
        reasons.append("Due date within 14 days and already behind")
    elif behind_any and days_until < 30:
        score += 15
        breakdown.append(("Due within 30 days and behind", 15))
        reasons.append("Due date within 30 days and already behind")

    score = min(100, score)
    delay_bonus = 10 if behind_any and days_until < 14 else (5 if behind_any and days_until < 30 else 0)
    delay_prob = min(100, score + delay_bonus)

    if score >= 70:
        level = "HIGH"
    elif score >= 40:
        level = "MEDIUM"
    else:
        level = "LOW"

    if not reasons:
        reasons = ["On track; no anomalies detected"] if score < 25 else ["Tracking normally"]

    return {
        "Risk Score": int(score),
        "Delay Probability": int(delay_prob),
        "Risk Level": level,
        "Risk Reason": "; ".join(reasons),
        "Recommended Action": _recommended_action(row, reasons),
        "Risk Breakdown": breakdown,
    }


def _recommended_action(row: pd.Series, reasons: list[str]) -> str:
    if str(row.get("Delivered", "")).lower() == "complete":
        return "Archive order record"

    priority = [
        ("Customs Hold", "Engage customs broker for expedited clearance"),
        ("Export Hold", "Coordinate with DSCA liaison for expedited review"),
        ("Supplier Inventory Low", "Escalate supplier review and source alternate inventory"),
        ("OEM Backlog", "Engage OEM for recovery plan within 5 business days"),
        ("Tier2 Supplier Issue", "Initiate supplier inventory audit"),
        ("Training Conflict", "Reschedule production window"),
        ("Funding Pending", "Await funding confirmation before escalation"),
    ]
    for col, action in priority:
        if _yes(row.get(col)):
            return action
    if _behind(row.get("Quality Check", "")):
        return "Request expedited QC slot"
    if "delayed" in str(row.get("Shipped", "")).lower() or str(row.get("Current Stage", "")).lower() == "delayed":
        return "Coordinate alternate shipping lane"
    if _behind(row.get("Manufacturing", "")):
        return "Request recovery plan from contractor within 5 business days"
    if _yes(row.get("Shipping Congestion")):
        return "Track shipment via logistics portal"
    if "on track" in "; ".join(reasons).lower():
        return "No action required"
    return "Continue standard monitoring"


def apply_risk_scores(df: pd.DataFrame) -> pd.DataFrame:
    assessed = df.apply(lambda row: pd.Series(calculate_risk(row)), axis=1)
    return pd.concat([df, assessed], axis=1)


@st.cache_data
def load_order_data() -> pd.DataFrame:
    df = pd.read_csv("data/orders.csv")
    df["Due Date"] = pd.to_datetime(df["Due Date"])
    return df


def load_orders() -> pd.DataFrame:
    return apply_risk_scores(load_order_data())


@st.cache_data
def get_logo_data_uri() -> str:
    if LOGO_PATH.exists():
        return "data:image/png;base64," + base64.b64encode(LOGO_PATH.read_bytes()).decode()
    return ""


def render_scoring_methodology():
    rules_df = pd.DataFrame(SCORING_RULES, columns=["Risk Factor", "Points", "Category"])
    st.dataframe(rules_df, use_container_width=True, hide_index=True)
    st.caption(
        "Scores are calculated in real time: each active risk factor adds points. "
        "Total is capped at 100. HIGH = 70+, MEDIUM = 40–69, LOW = below 40."
    )


def render_score_breakdown(row: pd.Series):
    breakdown = row.get("Risk Breakdown", [])
    if not breakdown:
        st.caption("No risk factors detected.")
        return

    rows = [{"Risk Factor": factor, "Points Added": f"+{pts}"} for factor, pts in breakdown]
    rows.append({"Risk Factor": "TOTAL RISK SCORE", "Points Added": str(int(row["Risk Score"]))})
    st.table(pd.DataFrame(rows))
    st.caption(f"Delay Probability: {int(row['Delay Probability'])}% (risk score plus time-pressure adjustment)")


def risk_badge(score: int) -> str:
    if score >= 70:
        return f'<span class="risk-badge risk-high">HIGH — {score}%</span>'
    if score >= 40:
        return f'<span class="risk-badge risk-medium">MEDIUM — {score}%</span>'
    return f'<span class="risk-badge risk-low">LOW — {score}%</span>'


def milestone_css(status: str) -> str:
    s = status.lower()
    if "complete" in s or "delivered" in s or "on schedule" in s or "in transit" in s:
        return "step-done"
    if "behind" in s or "delayed" in s:
        return "step-warn"
    if "in progress" in s or "not started" in s:
        return "step-active"
    return "step-pending"


def render_timeline(row) -> str:
    steps = ["Ordered", "Manufacturing", "Quality Check", "Shipped", "Delivered"]
    html = ""
    for step in steps:
        status = row[step]
        css = milestone_css(status)
        html += f'<span class="timeline-step {css}">{step}: {status}</span> '
    return html


def render_chrome():
    logo = get_logo_data_uri()
    logo_html = f'<img src="{logo}" alt="AFSAC Seal" style="width:110px;height:auto;">' if logo else ""
    st.markdown(f"""
        <div class="info-banner">
            <strong>Info:</strong> FMS Predictive Supply Chain Platform — Demonstration environment.
            Contractor milestone data is simulated. Risk scores calculated live from milestone signals. &nbsp;|&nbsp; UNCLASSIFIED // FOUO
        </div>
        <div class="afsac-topnav">
            <div class="brand">AFSAC Online <span>| Supply Chain Visibility</span></div>
            <div style="color:#8eb4d4;font-size:0.82rem;">AFLCMC/WF &nbsp;·&nbsp; Washington, D.C.</div>
        </div>
        <div class="hero-strip">
            <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:2rem;">
                <div>
                    <h1>FMS Predictive Supply Chain Platform</h1>
                    <div class="tagline">Real-Time Visibility. Predictive Analytics. Proactive Action.</div>
                    <div class="desc">
                        Contractors, manufacturers, and shippers see problems before the Air Force does.
                        This platform aggregates contractor milestone updates and uses predictive analytics
                        to identify delay risks before they impact FMS delivery schedules.
                    </div>
                </div>
                {logo_html}
            </div>
        </div>
    """, unsafe_allow_html=True)


def render_kpis(df: pd.DataFrame):
    high_risk = len(df[df["Risk Score"] >= 70])
    delayed = len(df[df["Current Stage"] == "Delayed"])
    on_time = len(df[df["Risk Score"] < 40])
    on_time_pct = round(on_time / len(df) * 100)

    st.markdown(f"""
        <div class="module-grid">
            <div class="module-card"><div class="label">Active Orders</div><div class="value">{len(df)}</div><div class="sub">Across {df['Country'].nunique()} partner nations</div></div>
            <div class="module-card"><div class="label">High-Risk Orders</div><div class="value">{high_risk}</div><div class="sub">Risk score 70% or above</div></div>
            <div class="module-card"><div class="label">Delayed Orders</div><div class="value">{delayed}</div><div class="sub">Already impacting schedule</div></div>
            <div class="module-card"><div class="label">On-Time Rate</div><div class="value">{on_time_pct}%</div><div class="sub">Low risk orders</div></div>
        </div>
    """, unsafe_allow_html=True)


def plotly_layout(fig, title):
    fig.update_layout(paper_bgcolor="#fff", plot_bgcolor="#f8f9fa", font_color="#333",
                      title={"text": title, "font": {"size": 14, "color": "#214c62"}},
                      legend=dict(font=dict(color="#333")))
    return fig


def page_dashboard(df: pd.DataFrame):
    render_kpis(df)
    stage_counts = df["Current Stage"].value_counts().reset_index()
    stage_counts.columns = ["Stage", "Count"]
    fig = px.pie(stage_counts, values="Count", names="Stage",
                 color_discrete_sequence=["#214c62", "#0066cc", "#c0392b", "#d4a017", "#27ae60"])
    st.plotly_chart(plotly_layout(fig, "Orders by Production Stage"), use_container_width=True)

    with st.expander("How Risk Scores Are Calculated (live scoring rules)"):
        render_scoring_methodology()
        example_id = st.selectbox("See live calculation for order", df["Order ID"].tolist(), key="dash_example")
        example = df[df["Order ID"] == example_id].iloc[0]
        st.markdown(f"**{example_id} — {example['Part']} ({example['Country']})**")
        render_score_breakdown(example)

    st.markdown('<div class="section-title">Predictive Risk Alerts</div>', unsafe_allow_html=True)
    alerts = df[df["Risk Score"] >= 70].sort_values("Risk Score", ascending=False)
    for _, row in alerts.iterrows():
        st.markdown(f"""
            <div class="alert-card">
                <div class="title">ALERT: {row['Order ID']} — {row['Part']} ({row['Country']}) — Risk Score {int(row['Risk Score'])}%</div>
                <div style="margin-top:0.4rem;">
                    <strong>Delay Probability:</strong> {row['Delay Probability']}% &nbsp;|&nbsp;
                    <strong>Due:</strong> {row['Due Date'].strftime('%Y-%m-%d')} &nbsp;|&nbsp;
                    <strong>Contractor:</strong> {row['Contractor']}
                </div>
                <div style="margin-top:0.3rem;"><strong>Reason:</strong> {row['Risk Reason']}</div>
                <div style="margin-top:0.3rem;"><strong>Recommended Action:</strong> {row['Recommended Action']}</div>
            </div>
        """, unsafe_allow_html=True)
        with st.expander(f"Show score breakdown — {row['Order ID']}"):
            render_score_breakdown(row)


def page_orders(df: pd.DataFrame):
    st.markdown('<div class="section-title">Active FMS Orders</div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    country_options = ["All Countries"] + sorted(df["Country"].unique().tolist())
    with c1:
        country = st.selectbox("Country", country_options, index=0)
    with c2:
        stages = st.multiselect(
            "Stage",
            sorted(df["Current Stage"].unique().tolist()),
            default=sorted(df["Current Stage"].unique().tolist()),
            placeholder="Select stages...",
        )
    with c3:
        min_risk = st.slider("Minimum Risk Score", 0, 100, 0)

    filtered = df[df["Risk Score"] >= min_risk].copy()
    if country != "All Countries":
        filtered = filtered[filtered["Country"] == country]
    if stages:
        filtered = filtered[filtered["Current Stage"].isin(stages)]

    if filtered.empty:
        st.info("No orders match the current filters. Try broadening your selection.")
        return

    display = filtered.copy()
    display["Due"] = display["Due Date"].dt.strftime("%Y-%m-%d")
    st.dataframe(
        display[[
            "Order ID", "Country", "Part", "Contractor", "Current Stage",
            "Risk Score", "Delay Probability", "Due", "Risk Reason", "Recommended Action",
        ]],
        use_container_width=True,
        hide_index=True,
    )
    st.caption(f"Showing {len(filtered)} of {len(df)} orders")

    if country != "All Countries":
        st.markdown(
            f'<div class="section-title">Order Details — {country}</div>',
            unsafe_allow_html=True,
        )
        for _, row in filtered.iterrows():
            with st.expander(f"{row['Order ID']} — {row['Part']} ({row['Current Stage']})"):
                col1, col2 = st.columns([2, 1])
                with col1:
                    st.markdown(f"**Contractor:** {row['Contractor']}")
                    st.markdown(f"**Due Date:** {row['Due Date'].strftime('%Y-%m-%d')}")
                    st.markdown("**Milestone Progress:**")
                    st.markdown(render_timeline(row), unsafe_allow_html=True)
                    st.markdown(f"**Risk Reason:** {row['Risk Reason']}")
                    st.markdown(f"**Recommended Action:** {row['Recommended Action']}")
                with col2:
                    st.markdown("**Risk Score**")
                    st.markdown(risk_badge(int(row["Risk Score"])), unsafe_allow_html=True)
                    st.metric("Delay Probability", f"{row['Delay Probability']}%")
                    st.markdown("**Score Breakdown**")
                    render_score_breakdown(row)


def page_timeline(df: pd.DataFrame):
    st.markdown('<div class="section-title">Manufacturing Milestone Tracker</div>', unsafe_allow_html=True)
    st.caption("Contractors submit milestone updates. The platform tracks progress across the full production lifecycle.")

    order_id = st.selectbox("Select Order", df["Order ID"].tolist(),
                            index=df["Risk Score"].idxmax())
    row = df[df["Order ID"] == order_id].iloc[0]

    col1, col2 = st.columns([2, 1])
    with col1:
        st.markdown(f"**{row['Part']}** — {row['Country']}")
        st.markdown(f"Contractor: **{row['Contractor']}** | Due: **{row['Due Date'].strftime('%Y-%m-%d')}**")
        st.markdown(render_timeline(row), unsafe_allow_html=True)
    with col2:
        st.markdown(f"**Risk Score**")
        st.markdown(risk_badge(int(row["Risk Score"])), unsafe_allow_html=True)
        st.metric("Delay Probability", f"{row['Delay Probability']}%")
        st.markdown(f"**Reason:** {row['Risk Reason']}")
        st.markdown(f"**Action:** {row['Recommended Action']}")

    st.markdown("**Live Score Calculation**")
    render_score_breakdown(row)

    st.markdown('<div class="section-title">The Japan Story (FMS-102)</div>', unsafe_allow_html=True)
    japan = df[df["Order ID"] == "FMS-102"].iloc[0]
    calc_line = " + ".join(f"{factor} (+{pts})" for factor, pts in japan["Risk Breakdown"])
    st.markdown(f"""
    **Scenario:** {japan['Country']} orders **{japan['Part']}** through FMS.

    1. Order placed and approved — milestone: **Ordered** (Complete)
    2. Contractor experiences parts shortage — **Manufacturing falls behind schedule**
    3. Platform calculates risk live: {calc_line} = **{int(japan['Risk Score'])}% risk score**
    4. **Delay prediction: {japan['Delay Probability']}% probability of missing delivery deadline**
    5. **Recommended action:** {japan['Recommended Action']}

    **Without this platform:** Air Force learns about the delay 2–3 weeks later, after the schedule is already impacted.

    **With this platform:** Alert generated immediately. Air Force acts before the partner nation is affected.
    """)


def _normalize_order_id(token: str) -> str:
    digits = re.search(r"\d+", token)
    return f"FMS-{digits.group()}" if digits else token.upper()


def _find_orders(query: str, df: pd.DataFrame) -> pd.DataFrame:
    q = query.lower()
    ids = [_normalize_order_id(m) for m in re.findall(r"fms[-\s]*\d+", q, flags=re.I)]
    if ids:
        hits = df[df["Order ID"].isin(ids)]
        if not hits.empty:
            return hits

    for country in sorted(df["Country"].unique(), key=len, reverse=True):
        if country.lower() in q:
            return df[df["Country"] == country]

    for contractor in sorted(df["Contractor"].unique(), key=len, reverse=True):
        if contractor.lower() in q:
            return df[df["Contractor"] == contractor]

    for _, row in df.iterrows():
        part = str(row["Part"]).lower()
        if part in q:
            return df[df["Order ID"] == row["Order ID"]]
        for word in re.findall(r"[a-z0-9]{5,}", q):
            if word in part:
                return df[df["Order ID"] == row["Order ID"]]

    return df.iloc[0:0]


def _format_breakdown_lines(row: pd.Series) -> list[str]:
    lines = []
    for factor, pts in row.get("Risk Breakdown", []):
        lines.append(f"- {factor}: **+{pts}**")
    lines.append(f"- **Total Risk Score: {int(row['Risk Score'])}%**")
    lines.append(
        f"- Delay Probability: **{int(row['Delay Probability'])}%** "
        f"(risk score plus time-pressure bonus)"
    )
    return lines


def _format_order_summary(row: pd.Series) -> str:
    due = row["Due Date"].strftime("%Y-%m-%d")
    milestones = (
        f"Ordered: {row['Ordered']} | Manufacturing: {row['Manufacturing']} | "
        f"QC: {row['Quality Check']} | Shipped: {row['Shipped']} | Delivered: {row['Delivered']}"
    )
    return (
        f"**{row['Order ID']} — {row['Part']} ({row['Country']})**\n\n"
        f"- **Contractor:** {row['Contractor']}\n"
        f"- **Current Stage:** {row['Current Stage']}\n"
        f"- **Due Date:** {due}\n"
        f"- **Risk Score:** {int(row['Risk Score'])}% ({row['Risk Level']})\n"
        f"- **Delay Probability:** {int(row['Delay Probability'])}%\n"
        f"- **Milestones:** {milestones}\n"
        f"- **Risk Reason:** {row['Risk Reason']}\n"
        f"- **Recommended Action:** {row['Recommended Action']}"
    )


def _format_order_list(title: str, orders: pd.DataFrame) -> str:
    if orders.empty:
        return f"No orders found for: {title}"
    lines = [f"**{title} ({len(orders)}):**\n"]
    for _, r in orders.sort_values("Risk Score", ascending=False).iterrows():
        lines.append(
            f"- **{r['Order ID']}** — {r['Part']} ({r['Country']}) | "
            f"Risk **{int(r['Risk Score'])}%** | Delay **{int(r['Delay Probability'])}%** | {r['Current Stage']}"
        )
    return "\n".join(lines)


def _explain_delay_probability(row: pd.Series) -> str:
    score = int(row["Risk Score"])
    delay = int(row["Delay Probability"])
    bonus = delay - score
    bonus_text = (
        f"a **+{bonus}** time-pressure bonus because the order is behind and the due date is near or past."
        if bonus > 0
        else "no extra time-pressure bonus because the due date is still far out or the order is on track."
    )
    return (
        f"**Delay Probability for {row['Order ID']} ({row['Country']})**\n\n"
        f"- Risk Score: **{score}%**\n"
        f"- Time-pressure adjustment: {bonus_text}\n"
        f"- **Delay Probability = {delay}%**\n\n"
        f"This estimates how likely the order is to miss its **{row['Due Date'].strftime('%Y-%m-%d')}** due date."
    )


def _explain_scoring() -> str:
    rule_lines = [f"- {factor}: **+{pts}**" for factor, pts, _ in SCORING_RULES]
    return (
        "**How risk scoring works**\n\n"
        "Each problem adds points. Multiple problems add together (max 100).\n\n"
        + "\n".join(rule_lines)
        + "\n\n**Levels:** HIGH = 70+, MEDIUM = 40–69, LOW = below 40.\n"
        "Ask about a specific order (e.g. *Why is FMS-102 high risk?*) to see its live breakdown."
    )


def _filter_by_flags(df: pd.DataFrame, query: str) -> pd.DataFrame:
    q = query.lower()
    if any(k in q for k in ["export", "license", "dsca"]):
        return df[df["Export Hold"].apply(_yes)]
    if any(k in q for k in ["customs", "clearance", "port"]):
        return df[df["Customs Hold"].apply(_yes)]
    if any(k in q for k in ["supplier", "inventory", "parts shortage"]):
        return df[df["Supplier Inventory Low"].apply(_yes) | df["Tier2 Supplier Issue"].apply(_yes)]
    if any(k in q for k in ["funding"]):
        return df[df["Funding Pending"].apply(_yes)]
    return df.iloc[0:0]


def generate_ai_response(query: str, df: pd.DataFrame) -> str:
    q = query.lower().strip()
    if not q:
        return "Ask me about any order, country, contractor, risk score, milestones, or delay probability."

    high = df[df["Risk Score"] >= 70].sort_values("Risk Score", ascending=False)
    matched = _find_orders(query, df)

    if any(k in q for k in ["how is", "how are", "how does", "calculated", "formula", "metrics", "scoring"]):
        if matched.shape[0] == 1 and ("delay" in q or "probability" in q):
            return _explain_delay_probability(matched.iloc[0])
        if matched.shape[0] == 1 and "risk" in q:
            row = matched.iloc[0]
            return (
                f"**Risk score breakdown for {row['Order ID']}**\n\n"
                + "\n".join(_format_breakdown_lines(row))
            )
        return _explain_scoring()

    if matched.shape[0] == 1:
        row = matched.iloc[0]
        if any(k in q for k in ["why", "reason", "high risk", "risk score", "breakdown", "explain"]):
            return (
                f"**Why {row['Order ID']} is {row['Risk Level']} risk ({int(row['Risk Score'])}%)**\n\n"
                f"**Issues detected:** {row['Risk Reason']}\n\n"
                "**Score breakdown:**\n"
                + "\n".join(_format_breakdown_lines(row))
            )
        if any(k in q for k in ["what should", "recommend", "action", "do about", "next step"]):
            return (
                f"**Recommended action for {row['Order ID']} ({row['Country']})**\n\n"
                f"**{row['Recommended Action']}**\n\n"
                f"**Context:** {row['Risk Reason']}\n"
                f"**Delay Probability:** {int(row['Delay Probability'])}%"
            )
        if any(k in q for k in ["delay prob", "probability", "likely", "miss", "forecast", "predict"]):
            return _explain_delay_probability(row)
        if any(k in q for k in ["milestone", "manufacturing", "status", "progress", "timeline", "where", "stage", "qc", "shipped"]):
            return (
                f"**Milestone status for {row['Order ID']}**\n\n"
                f"- **Ordered:** {row['Ordered']}\n"
                f"- **Manufacturing:** {row['Manufacturing']}\n"
                f"- **Quality Check:** {row['Quality Check']}\n"
                f"- **Shipped:** {row['Shipped']}\n"
                f"- **Delivered:** {row['Delivered']}\n"
                f"- **Current Stage:** {row['Current Stage']}\n"
                f"- **Days Behind:** {int(row.get('Days Behind', 0) or 0)}"
            )
        if any(k in q for k in ["when", "due date", "due", "deadline"]):
            return (
                f"**{row['Order ID']}** ({row['Country']}) is due **{row['Due Date'].strftime('%Y-%m-%d')}**.\n\n"
                f"Current delay probability: **{int(row['Delay Probability'])}%**."
            )
        if any(k in q for k in ["who", "contractor", "vendor", "built by", "made by"]):
            return (
                f"**{row['Order ID']}** ({row['Part']}) is handled by **{row['Contractor']}** "
                f"for **{row['Country']}**."
            )
        return _format_order_summary(row)

    if matched.shape[0] > 1:
        label = "Matching orders"
        if any(k in q for k in ["high risk", "riskiest", "worst", "urgent"]):
            matched = matched[matched["Risk Score"] >= 70]
            label = "High-risk orders in selection"
        return _format_order_list(label, matched)

    flagged = _filter_by_flags(df, query)
    if not flagged.empty:
        topic = "orders matching that issue"
        if "export" in q:
            topic = "orders with export license holds"
        elif "customs" in q:
            topic = "orders with customs holds"
        elif "supplier" in q or "inventory" in q:
            topic = "orders with supplier or inventory issues"
        elif "funding" in q:
            topic = "orders with funding pending"
        return _format_order_list(topic, flagged)

    if any(k in q for k in ["high risk", "highest risk", "urgent", "worst", "alert"]):
        return _format_order_list("High-risk orders (70%+)", high)

    if any(k in q for k in ["delay prob", "probability", "predict", "forecast", "likely to miss"]):
        n = 5 if "top" in q or "highest" in q else 3
        return _format_order_list(f"Top {n} delay probabilities", df.nlargest(n, "Delay Probability"))

    if any(k in q for k in ["delayed", "late", "behind schedule", "behind"]):
        delayed = df[df["Current Stage"] == "Delayed"]
        behind_mfg = df[df["Manufacturing"].str.contains("Behind", case=False, na=False)]
        parts = [_format_order_list("Formally delayed orders", delayed)]
        if "manufacturing" in q or "mfg" in q:
            return _format_order_list("Orders with manufacturing behind schedule", behind_mfg)
        parts.append(_format_order_list("Orders with manufacturing behind schedule", behind_mfg))
        return "\n\n".join(parts)

    if any(k in q for k in ["manufacturing", "production"]):
        mfg = df[df["Current Stage"] == "Manufacturing"]
        return _format_order_list("Orders currently in manufacturing", mfg)

    if any(k in q for k in ["shipped", "transit", "shipping"]):
        shipped = df[df["Current Stage"].isin(["Shipped", "Delayed"]) | df["Shipped"].str.contains("Transit|Delayed", case=False, na=False)]
        return _format_order_list("Orders in shipping or transit", shipped)

    if any(k in q for k in ["low risk", "on track", "on time", "healthy"]):
        low = df[df["Risk Score"] < 40].sort_values("Risk Score")
        return _format_order_list("Low-risk orders", low)

    if any(k in q for k in ["medium risk"]):
        med = df[(df["Risk Score"] >= 40) & (df["Risk Score"] < 70)]
        return _format_order_list("Medium-risk orders", med)

    if any(k in q for k in ["overview", "summary", "portfolio", "how many", "total"]):
        return (
            f"**Supply Chain Overview**\n\n"
            f"- **Active Orders:** {len(df)}\n"
            f"- **High Risk (70%+):** {len(high)}\n"
            f"- **Medium Risk (40–69):** {len(df[(df['Risk Score'] >= 40) & (df['Risk Score'] < 70)])}\n"
            f"- **Low Risk (below 40):** {len(df[df['Risk Score'] < 40])}\n"
            f"- **Formally Delayed:** {len(df[df['Current Stage'] == 'Delayed'])}\n"
            f"- **On-Time Rate:** {round(len(df[df['Risk Score'] < 40]) / len(df) * 100)}%\n"
            f"- **Partner Nations:** {df['Country'].nunique()}\n"
            f"- **Contractors Tracked:** {df['Contractor'].nunique()}\n\n"
            f"**Highest risk right now:** {high.iloc[0]['Order ID']} ({high.iloc[0]['Country']}) at **{int(high.iloc[0]['Risk Score'])}%**."
            if not high.empty
            else ""
        )

    if "contractor" in q or "vendor" in q:
        counts = df.groupby("Contractor").size().sort_values(ascending=False)
        lines = ["**Orders by contractor:**\n"]
        for name, count in counts.items():
            lines.append(f"- **{name}:** {count} order(s)")
        return "\n".join(lines)

    if "country" in q or "countries" in q or "nation" in q:
        counts = df.groupby("Country").size().sort_values(ascending=False)
        lines = ["**Orders by country:**\n"]
        for name, count in counts.items():
            riskiest = df[df["Country"] == name].sort_values("Risk Score", ascending=False).iloc[0]
            lines.append(
                f"- **{name}:** {count} order(s) — highest risk: {riskiest['Order ID']} ({int(riskiest['Risk Score'])}%)"
            )
        return "\n".join(lines)

    for word in re.findall(r"[a-z]{4,}", q):
        hits = df[
            df["Risk Reason"].str.contains(word, case=False, na=False)
            | df["Part"].str.contains(word, case=False, na=False)
            | df["Country"].str.contains(word, case=False, na=False)
        ]
        if not hits.empty:
            return _format_order_list(f"Orders related to '{word}'", hits.drop_duplicates("Order ID"))

    return (
        "I can answer questions from the live order data. Try:\n"
        "- **Why is FMS-102 high risk?**\n"
        "- **What is the delay probability for Taiwan?**\n"
        "- **Show me orders with export holds**\n"
        "- **Which Lockheed Martin orders are behind?**\n"
        "- **What should we do about Saudi Arabia?**\n"
        "- **Milestone status for FMS-221**\n"
        "- **How is delay probability calculated for Japan?**"
    )


def page_ai_center(df: pd.DataFrame):
    st.markdown('<div class="section-title">AI Risk Center</div>', unsafe_allow_html=True)

    risk_display = df[["Order ID", "Country", "Part", "Risk Score", "Delay Probability", "Risk Reason"]].copy()
    risk_display["Risk Level"] = risk_display["Risk Score"].apply(
        lambda x: "HIGH" if x >= 70 else ("MEDIUM" if x >= 40 else "LOW")
    )
    risk_display = risk_display.sort_values("Risk Score", ascending=False)
    st.dataframe(risk_display, use_container_width=True, hide_index=True)

    with st.expander("Risk scoring rules and live calculation"):
        render_scoring_methodology()
        pick = st.selectbox("Order", df["Order ID"].tolist(), key="ai_example")
        render_score_breakdown(df[df["Order ID"] == pick].iloc[0])

    top = df.loc[df["Risk Score"].idxmax()]
    st.markdown(f"""
        <div class="alert-card">
            <div class="title">AI Recommendation — {top['Order ID']}</div>
            <div style="margin-top:0.5rem;">
                <strong>{top['Part']}</strong> ({top['Country']}) has an elevated risk of delay
                (<strong>{top['Delay Probability']}% probability</strong>) due to {top['Risk Reason'].lower()}.
            </div>
            <div style="margin-top:0.4rem;"><strong>Recommended Action:</strong> {top['Recommended Action']}</div>
        </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="section-title">Supply Chain Intelligence</div>', unsafe_allow_html=True)
    if "messages" not in st.session_state:
        st.session_state.messages = [{
            "role": "assistant",
            "content": (
                "Supply chain intelligence online — ask me about any order, country, contractor, "
                "risk score, milestones, or delay probability. I answer from the live order data."
            ),
        }]

    for msg in st.session_state.messages:
        css = "chat-user" if msg["role"] == "user" else "chat-assistant"
        label = "Operator" if msg["role"] == "user" else "AI Analyst"
        st.markdown(f'<div class="{css}"><div class="chat-label">{label}</div></div>', unsafe_allow_html=True)
        st.markdown(msg["content"])

    suggestions = [
        "Why is FMS-102 high risk?",
        "What is the delay probability for Taiwan?",
        "Show orders with export holds",
        "What should we do about Saudi Arabia?",
    ]
    cols = st.columns(len(suggestions))
    for i, s in enumerate(suggestions):
        if cols[i].button(s, key=f"s_{i}"):
            st.session_state.messages += [{"role": "user", "content": s}, {"role": "assistant", "content": generate_ai_response(s, df)}]
            st.rerun()

    if prompt := st.chat_input("Ask about orders, risks, or predictions..."):
        st.session_state.messages += [{"role": "user", "content": prompt}, {"role": "assistant", "content": generate_ai_response(prompt, df)}]
        st.rerun()


def generate_briefing(df: pd.DataFrame) -> str:
    today = datetime.now().strftime("%B %d, %Y")
    high = df[df["Risk Score"] >= 70].sort_values("Risk Score", ascending=False)
    delayed = df[df["Current Stage"] == "Delayed"]
    on_time = round(len(df[df["Risk Score"] < 40]) / len(df) * 100)

    return f"""FMS SUPPLY CHAIN INTELLIGENCE BRIEFING
Date: {today}
Classification: UNCLASSIFIED // FOR OFFICIAL USE ONLY

EXECUTIVE SUMMARY

{len(high)} of {len(df)} active FMS orders are flagged as high-risk for delivery delay.
On-time delivery rate: {on_time}%. {len(delayed)} orders are already delayed.
Primary risk drivers: manufacturing bottlenecks, supplier inventory shortages,
and shipping/customs disruptions.

HIGH-RISK ORDERS ({len(high)})

{chr(10).join(f"  {r['Order ID']} — {r['Country']} | {r['Part']} | {r['Delay Probability']}% delay probability | {r['Risk Reason']}" for _, r in high.iterrows())}

PRIORITY ACTIONS

{chr(10).join(f"  {i}. {r['Order ID']} ({r['Country']}) — {r['Delay Probability']}% delay probability. {r['Recommended Action']}" for i, (_, r) in enumerate(high.head(5).iterrows(), 1))}

DELAYED ORDERS ({len(delayed)})

{chr(10).join(f"  {r['Order ID']} — {r['Country']} | {r['Risk Reason']}" for _, r in delayed.iterrows()) or "  None this period."}

RECOMMENDATION

Move from reactive delay management to proactive risk identification.
Expand contractor milestone reporting to all active FMS supply chain orders.

Generated by FMS Predictive Supply Chain Platform · AFSAC · Washington, D.C."""


def page_briefing(df: pd.DataFrame):
    st.markdown('<div class="section-title">Supply Chain Intelligence Briefing</div>', unsafe_allow_html=True)
    col1, col2 = st.columns([3, 1])
    with col1:
        st.markdown("Generate a predictive supply chain briefing for AFSAC leadership.")
    with col2:
        if st.button("Generate Briefing", type="primary", use_container_width=True):
            st.session_state.briefing = generate_briefing(df)

    if "briefing" not in st.session_state:
        st.session_state.briefing = generate_briefing(df)

    st.markdown(f'<div class="briefing-box">{st.session_state.briefing.replace(chr(10), "<br>")}</div>', unsafe_allow_html=True)


def render_footer():
    st.markdown("""
        <div class="quote-bar">"From reactive delay management to proactive decision-making."</div>
        <div class="usg-footer">
            <strong>USG Information System Notice:</strong> Demonstration environment for FMS supply chain visibility prototype.<br><br>
            &copy; Air Force Security Assistance and Cooperation Directorate — 2026
            &nbsp;|&nbsp; AFLCMC/WF &nbsp;|&nbsp; Washington, D.C.
        </div>
    """, unsafe_allow_html=True)


def main():
    st.markdown(AFSAC_CSS, unsafe_allow_html=True)
    df = load_orders()
    render_chrome()

    t1, t2, t3, t4, t5 = st.tabs([
        "Dashboard", "Active Orders", "Milestone Tracker", "AI Risk Center", "Intelligence Briefing",
    ])
    with t1:
        page_dashboard(df)
    with t2:
        page_orders(df)
    with t3:
        page_timeline(df)
    with t4:
        page_ai_center(df)
    with t5:
        page_briefing(df)
    render_footer()


if __name__ == "__main__":
    main()
