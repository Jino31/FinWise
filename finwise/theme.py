"""Visual theme: injected CSS plus small HTML components (header, KPI cards, callouts)."""
import html

import streamlit as st

PALETTE = ["#10B981", "#3B82F6", "#F59E0B", "#EF4444", "#8B5CF6", "#06B6D4", "#EC4899",
           "#84CC16", "#F97316", "#14B8A6", "#6366F1", "#A855F7", "#94A3B8"]

TONES = {"green": "#10B981", "blue": "#3B82F6", "amber": "#F59E0B", "red": "#EF4444", "purple": "#8B5CF6"}

CSS = """
<style>
:root { --fw-card:%CARD%; --fw-border:%BORDER%; --fw-muted:%MUTED%; --fw-text:%TEXT%; --fw-sub:%SUB%; --fw-accent:#10B981; }
.stApp { background: radial-gradient(1200px 600px at 10% -10%, rgba(16,185,129,%GLOW%), transparent 60%),
                     radial-gradient(900px 500px at 100% 0%, rgba(59,130,246,%GLOW%), transparent 55%), %BG%; }
[data-testid="stHeader"] { background: %HEADER%; backdrop-filter: blur(10px); border-bottom: 1px solid var(--fw-border); }
[data-testid="stSidebar"] { background: linear-gradient(180deg,%SIDE1%,%SIDE2%); border-right:1px solid var(--fw-border); }
.block-container { padding-top: 4.2rem; max-width: 1250px; }

/* remove the Deploy button (keep the menu with Settings -> Theme) */
[data-testid="stAppDeployButton"], .stAppDeployButton, .stDeployButton, [data-testid="stDeployButton"] { display:none !important; }

/* hero */
.fw-hero { padding: 22px 28px; border-radius: 18px; margin-bottom: 18px;
           background: linear-gradient(120deg, rgba(16,185,129,.22), rgba(59,130,246,.18) 60%, rgba(139,92,246,.18));
           border: 1px solid var(--fw-border); }
.fw-hero h1 { margin:0; font-size: 2rem; font-weight: 800; letter-spacing:-.5px; padding:0; color:var(--fw-text); }
.fw-hero p { margin:.3rem 0 0; color:var(--fw-sub); font-size:.98rem; }

/* page header */
.fw-header { display:flex; gap:14px; align-items:center; margin: 6px 0 16px; }
.fw-icon { width:46px; height:46px; display:flex; align-items:center; justify-content:center; font-size:1.4rem;
           border-radius:14px; background: linear-gradient(135deg,#10B981,#3B82F6); box-shadow:0 6px 18px rgba(16,185,129,.25); }
.fw-header h2 { margin:0; padding:0; font-size:1.55rem; font-weight:750; color:var(--fw-text); }
.fw-header p { margin:0; color: var(--fw-muted); font-size:.9rem; }

/* KPI cards */
.fw-kpi { background: var(--fw-card); border:1px solid var(--fw-border); border-left:4px solid var(--tone);
          border-radius:14px; padding:14px 18px; height:100%; box-shadow:%SHADOW%;
          transition: transform .15s ease, box-shadow .15s ease; }
.fw-kpi:hover { transform: translateY(-3px); box-shadow:%SHADOW_HOVER%; }
.fw-kpi .l { font-size:.74rem; text-transform:uppercase; letter-spacing:.08em; color:var(--fw-muted); }
.fw-kpi .v { font-size:1.65rem; font-weight:780; margin:.15rem 0; color:var(--fw-text); }
.fw-kpi .s { font-size:.8rem; color:var(--tone); }

/* callouts */
.fw-callout { border-radius:12px; padding:10px 14px; margin:6px 0; font-size:.9rem; color:var(--fw-text);
              background: color-mix(in srgb, var(--tone) 14%, transparent);
              border:1px solid color-mix(in srgb, var(--tone) 40%, transparent);
              border-left:4px solid var(--tone); }
.fw-badge { display:inline-block; padding:2px 10px; border-radius:999px; font-size:.75rem; font-weight:650;
            background: color-mix(in srgb, var(--tone) 22%, transparent); color: var(--tone);
            border:1px solid color-mix(in srgb, var(--tone) 45%, transparent); margin-right:8px; }

/* widgets */
.stButton > button, .stDownloadButton > button { border-radius:10px; font-weight:600; border:1px solid var(--fw-border);
                                                 transition: all .15s ease; }
.stButton > button:hover { transform: translateY(-1px); border-color: var(--fw-accent); color: var(--fw-accent); }
.stButton > button[kind="primary"] { background: linear-gradient(135deg,#10B981,#059669); border:none; color:#fff;
                                     box-shadow:0 6px 16px rgba(16,185,129,.35); }
.stButton > button[kind="primary"]:hover { color:#fff; filter:brightness(1.08); }
[data-baseweb="tab-list"] { gap:6px; border-bottom:1px solid var(--fw-border); }
[data-baseweb="tab"] { border-radius:10px 10px 0 0; padding:8px 16px; }
[data-testid="stDataFrame"], [data-testid="stDataEditor"] { border:1px solid var(--fw-border); border-radius:12px; overflow:hidden; }
[data-testid="stExpander"] { border:1px solid var(--fw-border); border-radius:12px; background: %EXPANDER%; }
[data-testid="stChatMessage"] { background: var(--fw-card); border:1px solid var(--fw-border); border-radius:14px; }
[data-testid="stMetric"] { background: var(--fw-card); border:1px solid var(--fw-border); border-radius:12px; padding:10px 14px; }
hr { border-color: var(--fw-border) !important; }
</style>
"""

THEMES = {
    "dark": {"CARD": "#131C31", "BORDER": "rgba(148,163,184,.18)", "MUTED": "#94A3B8", "TEXT": "#F8FAFC",
             "SUB": "#C7D2E5", "BG": "#0B1220", "GLOW": ".10", "HEADER": "rgba(11,18,32,.75)",
             "SIDE1": "#0F1830", "SIDE2": "#0B1220", "SHADOW": "0 8px 24px rgba(0,0,0,.25)",
             "SHADOW_HOVER": "0 14px 30px rgba(0,0,0,.35)", "EXPANDER": "rgba(19,28,49,.6)"},
    "light": {"CARD": "#FFFFFF", "BORDER": "rgba(15,23,42,.12)", "MUTED": "#64748B", "TEXT": "#0F172A",
              "SUB": "#334155", "BG": "#F4F7FB", "GLOW": ".12", "HEADER": "rgba(244,247,251,.85)",
              "SIDE1": "#FFFFFF", "SIDE2": "#EAF0F8", "SHADOW": "0 6px 18px rgba(15,23,42,.08)",
              "SHADOW_HOVER": "0 12px 26px rgba(15,23,42,.14)", "EXPANDER": "rgba(255,255,255,.85)"},
}


def is_dark():
    """True when Streamlit is showing its dark theme (follows Settings -> Theme in the app menu)."""
    try:
        return st.context.theme.type != "light"
    except Exception:  # older Streamlit / no theme info: assume dark
        return True


def inject_css():
    css = CSS
    for key, value in THEMES["dark" if is_dark() else "light"].items():
        css = css.replace(f"%{key}%", value)
    st.markdown(css, unsafe_allow_html=True)


def hero(title, subtitle):
    st.markdown(f'<div class="fw-hero"><h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div>',
                unsafe_allow_html=True)


def page_header(icon, title, caption=""):
    st.markdown(f'<div class="fw-header"><div class="fw-icon">{icon}</div><div><h2>{html.escape(title)}</h2>'
                f'<p>{html.escape(caption)}</p></div></div>', unsafe_allow_html=True)


def kpi_cards(items):
    """items: list of (label, value, sub_text, tone) -> a row of coloured KPI cards."""
    for col, (label, value, sub, tone) in zip(st.columns(len(items)), items):
        col.markdown(
            f'<div class="fw-kpi" style="--tone:{TONES.get(tone, tone)}"><div class="l">{html.escape(label)}</div>'
            f'<div class="v">{html.escape(str(value))}</div><div class="s">{html.escape(str(sub))}&nbsp;</div></div>',
            unsafe_allow_html=True)


def callout(text, tone="amber", badge=None):
    chip = f'<span class="fw-badge">{html.escape(badge)}</span>' if badge else ""
    st.markdown(f'<div class="fw-callout" style="--tone:{TONES.get(tone, tone)}">{chip}{html.escape(text)}</div>',
                unsafe_allow_html=True)


def alert_card(text):
    """Colour an agent alert by its [Tag] prefix."""
    tag, _, rest = text.partition("] ")
    tag = tag.lstrip("[")
    tone = {"High": "red", "Medium": "amber", "Budget": "purple", "Goal": "blue"}.get(tag, "amber")
    callout(rest or text, tone, badge=tag if rest else None)


def status_tone(status):
    return {"On track": "green", "Recoverable": "amber"}.get(status, "red")
