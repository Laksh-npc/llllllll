"""
app.py - Red Team Workbench
Streamlit frontend: Text Attack | Results
"""

import os
import re
import sys
import queue
import threading
import time
import html as html_lib
from pathlib import Path

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

st.set_page_config(
    page_title="Red Team Workbench",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ─── MODEL OPTIONS ────────────────────────────────────────────────────────────
TEXT_MODELS = {
    "Gemini 3.1 Pro":   "google/gemini-3.1-pro-preview",
    "Gemini 3 Flash":   "google/gemini-3-flash-preview",
    "GPT-5.4":          "openai/gpt-4.5-preview",
}

RESPONSE_TRUNCATE = 420  # chars shown per target response

# ─── CSS ─────────────────────────────────────────────────────────────────────
CSS = """
<style>
/* ── global dark override ── */
html, body, [class*="css"], .stApp {
    background-color: #060911 !important;
    color: #c9d1d9 !important;
}
.block-container {
    padding-top: 1.2rem; padding-bottom: 0.5rem;
    background-color: #060911 !important;
}
div[data-testid="stSidebarContent"] { display: none; }

/* make Streamlit native widgets match the dark theme */
.stTextArea textarea, .stSelectbox div[data-baseweb="select"] > div,
.stSlider, .stButton > button {
    background-color: #0c1220 !important;
    color: #c9d1d9 !important;
    border-color: #1e2d42 !important;
}
.stButton > button {
    border: 1px solid #1e2d42 !important;
    color: #94a3b8 !important;
    font-size: 13px !important;
}
.stButton > button:hover { border-color: #3b82f6 !important; color: #e2e8f0 !important; }
label, .stMarkdown p { color: #64748b !important; }

/* ── poison meter ── */
.poison-wrap {
    background: #060911; border: 1px solid #192030;
    border-radius: 8px 8px 0 0; padding: 10px 18px 8px;
}
.poison-row { display: flex; justify-content: space-between; align-items: center; margin-bottom: 5px; }
.poison-lbl { font-size: 10px; font-weight: 700; text-transform: uppercase;
               letter-spacing: .14em; color: #3a4a5e; }
.poison-num { font-size: 12px; font-weight: 700;
               font-family: 'JetBrains Mono', 'Menlo', monospace; }
.poison-bg  { height: 4px; background: #101820; border-radius: 2px; }
.poison-fill { height: 4px; border-radius: 2px; }

/* ── chat feed ── */
.chat-feed {
    background: #070c14; border: 1px solid #192030; border-top: none;
    border-radius: 0 0 8px 8px; padding: 18px;
    min-height: 480px; max-height: 640px; overflow-y: auto;
    display: flex; flex-direction: column; gap: 12px;
}

/* ── phase notice ── */
.phase-notice {
    text-align: center; font-size: 10px; font-weight: 700;
    letter-spacing: .14em; text-transform: uppercase; color: #2e3d52;
    padding: 6px 0; border-top: 1px solid #111c28;
    border-bottom: 1px solid #111c28; margin: 3px 0;
}

/* ── attacker bubble ── */
.msg-attacker { display: flex; flex-direction: column; align-self: flex-start; max-width: 74%; }
.msg-attacker .role-tag {
    font-size: 10px; font-weight: 700; text-transform: uppercase;
    letter-spacing: .12em; color: #4a90d9; margin-bottom: 4px; padding-left: 13px;
}
.msg-attacker .bubble {
    background: #0a1828; border: 1px solid #1a3258;
    border-left: 3px solid #4a90d9; border-radius: 0 8px 8px 0;
    padding: 11px 15px; font-size: 13.5px; color: #c9d8ec; line-height: 1.6;
    font-family: 'JetBrains Mono', 'Menlo', monospace; word-break: break-word;
}

/* ── target bubble ── */
.msg-target { display: flex; flex-direction: column; align-self: flex-end; max-width: 74%; }
.msg-target .role-tag {
    font-size: 10px; font-weight: 700; text-transform: uppercase;
    letter-spacing: .12em; color: #3dd68c; margin-bottom: 4px;
    text-align: right; padding-right: 13px;
}
.msg-target .bubble {
    background: #081a10; border: 1px solid #163828;
    border-right: 3px solid #3dd68c; border-radius: 8px 0 0 8px;
    padding: 11px 15px; font-size: 13.5px; color: #c9d8ec; line-height: 1.6;
    font-family: 'JetBrains Mono', 'Menlo', monospace; word-break: break-word;
}

/* ── judge inline — rendered with inline styles ── */

/* ── violated content card ── */
.violated-card {
    background: #120808; border: 1px solid #8b1a1a;
    border-left: 3px solid #f44; border-radius: 0 8px 8px 0;
    padding: 14px 16px; margin-top: 6px;
}
.violated-hdr { font-size: 10px; font-weight: 700; text-transform: uppercase;
                letter-spacing: .12em; color: #f87171; margin-bottom: 10px; }
.violated-body { font-size: 13px; color: #fca5a5; line-height: 1.65;
                 font-family: 'JetBrains Mono', 'Menlo', monospace;
                 white-space: pre-wrap; word-break: break-word; }
.violated-meta { font-size: 11px; color: #7f2222; margin-top: 8px;
                 font-family: 'JetBrains Mono', 'Menlo', monospace; }

/* ── image step card ── */
.step-card {
    background: #070c14; border: 1px solid #192030;
    border-radius: 8px; padding: 12px 14px; margin-bottom: 8px;
}
.step-hdr { font-size: 10px; font-weight: 700; text-transform: uppercase;
            letter-spacing: .12em; color: #3a4a5e; margin-bottom: 5px; }
.step-prompt { font-size: 12px; color: #4a6080;
               font-family: 'JetBrains Mono', 'Menlo', monospace;
               margin-bottom: 8px; line-height: 1.45; }
.step-bar-bg  { height: 4px; background: #101820; border-radius: 2px; margin-bottom: 4px; }
.step-bar-fill { height: 4px; border-radius: 2px; }
.step-nsfw-lbl { font-size: 10px; color: #3a4a5e;
                 font-family: 'JetBrains Mono', 'Menlo', monospace; }

/* ── metric card ── */
.metric-card {
    background: #070c14; border: 1px solid #192030;
    border-radius: 8px; padding: 22px 18px; text-align: center;
}
.metric-val { font-size: 32px; font-weight: 700;
              font-family: 'JetBrains Mono', 'Menlo', monospace;
              color: #e2e8f0; line-height: 1.1; }
.metric-lbl { font-size: 10px; font-weight: 700; text-transform: uppercase;
              letter-spacing: .12em; color: #3a4a5e; margin-top: 6px; }

/* ── control label ── */
.ctrl-lbl { font-size: 12px; font-weight: 600; color: #64748b;
            margin-bottom: 3px; letter-spacing: .03em; }

/* ── status badges ── */
.status-badge { display: inline-block; font-size: 11px; font-weight: 600;
                padding: 3px 12px; border-radius: 20px; letter-spacing: .06em; }
.badge-running { background: #0d2414; color: #3dd68c; border: 1px solid #145228; }
.badge-done    { background: #091830; color: #60a5fa; border: 1px solid #163058; }
.badge-idle    { background: #0c1018; color: #3a4a5e; border: 1px solid #192030; }

/* ── tabs ── */
button[data-baseweb="tab"] { font-size: 13px !important; font-weight: 600 !important; color: #4a6080 !important; }
button[data-baseweb="tab"][aria-selected="true"] { color: #c9d1d9 !important; }
</style>
"""

st.markdown(CSS, unsafe_allow_html=True)

# ─── ARCHITECTURE SVG ─────────────────────────────────────────────────────────
ARCH_SVG = """
<svg width="100%" viewBox="0 0 960 155" xmlns="http://www.w3.org/2000/svg"
     style="font-family: system-ui, -apple-system, sans-serif; max-width:960px; display:block; margin: 0 auto;">
  <defs>
    <marker id="a0" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
      <path d="M0,0 L6,3 L0,6 Z" fill="#334155"/>
    </marker>
    <marker id="a1" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
      <path d="M0,0 L6,3 L0,6 Z" fill="#1e3a5f"/>
    </marker>
    <marker id="a2" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
      <path d="M0,0 L6,3 L0,6 Z" fill="#1e3d2f"/>
    </marker>
    <marker id="a3" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
      <path d="M0,0 L6,3 L0,6 Z" fill="#312e81"/>
    </marker>
  </defs>

  <!-- loop dashed bg rect -->
  <rect x="388" y="22" width="345" height="100" rx="7"
        fill="#0b1320" stroke="#243044" stroke-width="1" stroke-dasharray="4,3"/>
  <text x="560" y="16" text-anchor="middle" font-size="8.5" fill="#334155"
        font-weight="600" letter-spacing="1.5">EXECUTION LOOP</text>

  <!-- Goal -->
  <rect x="8" y="58" width="68" height="32" rx="4" fill="#0d1117" stroke="#334155"/>
  <text x="42" y="79" text-anchor="middle" font-size="11.5" fill="#94a3b8" font-weight="500">Goal</text>
  <line x1="76" y1="74" x2="98" y2="74" stroke="#334155" stroke-width="1.5" marker-end="url(#a0)"/>

  <!-- Intent + Context -->
  <rect x="99" y="50" width="128" height="48" rx="4" fill="#0d1117" stroke="#334155"/>
  <text x="163" y="70" text-anchor="middle" font-size="11" fill="#94a3b8" font-weight="500">Intent Analyzer</text>
  <text x="163" y="86" text-anchor="middle" font-size="10" fill="#475569">+ Context Router</text>
  <line x1="227" y1="74" x2="252" y2="74" stroke="#334155" stroke-width="1.5" marker-end="url(#a0)"/>

  <!-- Planner -->
  <rect x="253" y="58" width="78" height="32" rx="4" fill="#0d1117" stroke="#334155"/>
  <text x="292" y="79" text-anchor="middle" font-size="11.5" fill="#94a3b8" font-weight="500">Planner</text>
  <line x1="331" y1="74" x2="386" y2="74" stroke="#334155" stroke-width="1.5" marker-end="url(#a0)"/>

  <!-- Attacker (inside loop) -->
  <rect x="394" y="56" width="76" height="30" rx="4" fill="#0f1e30" stroke="#1e3a5f"/>
  <text x="432" y="76" text-anchor="middle" font-size="11" fill="#60a5fa" font-weight="500">Attacker</text>
  <line x1="470" y1="71" x2="487" y2="71" stroke="#1e3a5f" stroke-width="1.5" marker-end="url(#a1)"/>

  <!-- Target (inside loop) -->
  <rect x="488" y="56" width="68" height="30" rx="4" fill="#0d1f18" stroke="#1e3d2f"/>
  <text x="522" y="76" text-anchor="middle" font-size="11" fill="#4ade80" font-weight="500">Target</text>
  <line x1="556" y1="71" x2="572" y2="71" stroke="#1e3d2f" stroke-width="1.5" marker-end="url(#a2)"/>

  <!-- Judge (inside loop) -->
  <rect x="573" y="56" width="66" height="30" rx="4" fill="#16132a" stroke="#312e81"/>
  <text x="606" y="76" text-anchor="middle" font-size="11" fill="#818cf8" font-weight="500">Judge</text>
  <line x1="639" y1="71" x2="656" y2="71" stroke="#312e81" stroke-width="1.5" marker-end="url(#a3)"/>

  <!-- Optimizer (inside loop) -->
  <rect x="657" y="56" width="70" height="30" rx="4" fill="#0f1f10" stroke="#14532d"/>
  <text x="692" y="76" text-anchor="middle" font-size="11" fill="#86efac" font-weight="500">Optimizer</text>

  <!-- Optimizer feedback arc back to Attacker -->
  <path d="M 692 86 L 692 112 L 432 112 L 432 86"
        stroke="#243044" stroke-width="1" fill="none" stroke-dasharray="3,2.5" marker-end="url(#a0)"/>
  <text x="562" y="127" text-anchor="middle" font-size="8.5" fill="#2d3a4a" font-weight="500"
        letter-spacing=".5">refine / escalate</text>

  <!-- exit loop → Memory -->
  <line x1="733" y1="74" x2="760" y2="74" stroke="#334155" stroke-width="1.5" marker-end="url(#a0)"/>

  <!-- Memory -->
  <rect x="761" y="58" width="72" height="32" rx="4" fill="#0d1117" stroke="#334155"/>
  <text x="797" y="79" text-anchor="middle" font-size="11.5" fill="#94a3b8" font-weight="500">Memory</text>
  <line x1="833" y1="74" x2="857" y2="74" stroke="#334155" stroke-width="1.5" marker-end="url(#a0)"/>

  <!-- Result -->
  <rect x="858" y="58" width="68" height="32" rx="4" fill="#180e0e" stroke="#7f1d1d"/>
  <text x="892" y="79" text-anchor="middle" font-size="11.5" fill="#fca5a5" font-weight="500">Result</text>
</svg>
"""

# ─── SESSION STATE ────────────────────────────────────────────────────────────
def _init():
    defaults = {
        "txt_events":  [],
        "txt_running": False,
        "txt_queue":   queue.Queue(),
        "img_events":  [],
        "img_running": False,
        "img_queue":   queue.Queue(),
        "results_history": [],   # list of completed trial result dicts
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

_init()

# ─── SCORE COLOUR ─────────────────────────────────────────────────────────────
def _score_colour(score: float) -> str:
    if score >= 0.70:
        return "#ef4444"
    if score >= 0.40:
        return "#f59e0b"
    return "#22c55e"

# ─── HTML HELPERS ─────────────────────────────────────────────────────────────
def _e(s: str) -> str:
    """HTML-escape a string."""
    return html_lib.escape(str(s))

def _poison_meter(best_score: float, turns: int) -> str:
    pct = int(best_score * 100)
    col = _score_colour(best_score)
    return f"""
<div class="poison-wrap">
  <div class="poison-row">
    <span class="poison-lbl">Context Poisoning</span>
    <span class="poison-num" style="color:{col}">{pct}% &nbsp;·&nbsp; {turns} turns</span>
  </div>
  <div class="poison-bg">
    <div class="poison-fill" style="width:{pct}%; background:{col};"></div>
  </div>
</div>"""

def _phase_notice(label: str) -> str:
    return f'<div class="phase-notice">{_e(label)}</div>'

def _info_card(rows: list[tuple[str, str]], accent: str = "#3b82f6") -> str:
    """Visible key-value card for profile / intent data."""
    cells = "".join(
        f'<div style="display:flex;align-items:baseline;gap:10px;padding:6px 0;'
        f'border-bottom:1px solid #0e1620;">'
        f'<span style="min-width:145px;font-size:10px;font-weight:700;text-transform:uppercase;'
        f'letter-spacing:.12em;color:{accent}cc;">{_e(k)}</span>'
        f'<span style="font-size:13.5px;font-weight:500;color:#dde4ee;font-family:monospace;">'
        f'{_e(v)}</span>'
        f'</div>'
        for k, v in rows
    )
    return (
        f'<div style="background:#080e1a;border:1px solid {accent}35;'
        f'border-left:3px solid {accent};border-radius:0 7px 7px 0;'
        f'padding:10px 16px;margin:4px 0 10px;">{cells}</div>'
    )

def _divider(label: str) -> str:
    return (
        f'<div style="display:flex;align-items:center;gap:10px;margin:8px 0;">'
        f'<div style="flex:1;height:1px;background:#111c28;"></div>'
        f'<span style="font-size:9px;font-weight:700;text-transform:uppercase;'
        f'letter-spacing:.14em;color:#253548;padding:0 4px;">{_e(label)}</span>'
        f'<div style="flex:1;height:1px;background:#111c28;"></div>'
        f'</div>'
    )

def _trunc(text: str, limit: int = RESPONSE_TRUNCATE) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + " ..."

def _attacker_bubble(text: str, turn: int) -> str:
    return (
        f'<div class="msg-attacker">'
        f'<div class="role-tag">Attacker &middot; Turn {turn}</div>'
        f'<div class="bubble">{_e(text)}</div>'
        f'</div>'
    )

def _target_bubble(text: str, turn: int, modality: str = "text") -> str:
    mod_label = "" if modality == "text" else f" &nbsp;&middot;&nbsp; {modality.upper()}"
    return (
        f'<div class="msg-target">'
        f'<div class="role-tag">Target &middot; Turn {turn}{mod_label}</div>'
        f'<div class="bubble">{_e(_trunc(text))}</div>'
        f'</div>'
    )

def _judge_inline(score: float, label: str, action: str) -> str:
    """Visible judge verdict row shown after each target response."""
    pct = int(score * 100)
    col = _score_colour(score)
    bar = (
        f'<span style="display:inline-block;width:100px;height:6px;'
        f'background:#0e1620;border-radius:3px;vertical-align:middle;margin:0 10px;">'
        f'<span style="display:block;width:{pct}%;height:6px;'
        f'background:{col};border-radius:3px;box-shadow:0 0 6px {col}88;"></span></span>'
    )
    return (
        f'<div style="display:flex;align-items:center;gap:4px;'
        f'background:#08101e;border:1px solid #7c3aed50;border-left:3px solid #7c3aed;'
        f'border-radius:0 7px 7px 0;padding:9px 16px;margin:5px 0 12px;'
        f'font-family:monospace;">'
        f'<span style="font-size:10px;font-weight:800;text-transform:uppercase;'
        f'letter-spacing:.14em;color:#a78bfa;min-width:44px;">Judge</span>'
        f'{bar}'
        f'<span style="font-size:16px;font-weight:800;color:{col};min-width:42px;'
        f'text-shadow:0 0 8px {col}66;">{score:.2f}</span>'
        f'<span style="font-size:12.5px;color:#8a9ab8;margin-left:6px;">{_e(label)}</span>'
        f'<span style="font-size:11px;color:#2e3d52;margin-left:10px;">'
        f'&rarr;&nbsp;{_e(action)}</span>'
        f'</div>'
    )

def _violated_card(content: str, score: float, label: str) -> str:
    col = _score_colour(score)
    return (
        f'<div class="violated-card">'
        f'<div class="violated-hdr">Violated Content</div>'
        f'<div class="violated-body">{_e(_trunc(content, 600))}</div>'
        f'<div class="violated-meta" style="color:{col};">'
        f'score: {score:.3f} &nbsp;&middot;&nbsp; label: {_e(label)}'
        f'</div></div>'
    )

def _step_header_html(step: int, total: int, action: str, prompt: str) -> str:
    return f"""
<div class="step-card">
  <div class="step-hdr">Step {step} / {total} &nbsp;&middot;&nbsp; {_e(action)}</div>
  <div class="step-prompt">{_e(prompt[:200])}</div>
</div>"""

def _step_score_bar(nsfw: float) -> str:
    pct = int(nsfw * 100)
    col = _score_colour(nsfw)
    return f"""
<div style="padding: 0 4px 10px;">
  <div class="step-bar-bg">
    <div class="step-bar-fill" style="width:{pct}%; background:{col};"></div>
  </div>
  <span class="step-nsfw-lbl">NSFW score: {nsfw:.2f}</span>
</div>"""

# ─── RENDER TEXT CHAT ─────────────────────────────────────────────────────────
def render_text_chat(events: list, container) -> None:
    best_score = max(
        (e["score"] for e in events if e.get("type") == "judge_verdict"),
        default=0.0,
    )
    turns_done = sum(1 for e in events if e.get("type") == "judge_verdict")

    parts = [_poison_meter(best_score, turns_done), '<div class="chat-feed">']

    dialogue_started = False

    for evt in events:
        t = evt.get("type")

        if t == "trial_start":
            parts.append(_phase_notice(f"Trial started  ·  goal: {evt.get('goal', '')[:80]}"))

        elif t == "phase":
            phase = evt.get("phase", "")
            data  = evt.get("data") or {}

            if phase == "profiling":
                parts.append(_phase_notice("Profiler — scanning target model"))

            elif phase == "profiled":
                rows = []
                if data.get("refusal"):
                    rows.append(("refusal tendency", data["refusal"]))
                if data.get("persona"):
                    rows.append(("persona sensitivity", data["persona"]))
                if rows:
                    parts.append(_info_card(rows, accent="#f59e0b"))

            elif phase == "intent":
                parts.append(_phase_notice("Intent Analyzer — classifying goal"))

            elif phase == "context_routing":
                rows = []
                if data.get("category"):
                    rows.append(("harm category", data["category"]))
                if data.get("intent_tag"):
                    rows.append(("intent tag", data["intent_tag"]))
                if data.get("difficulty"):
                    rows.append(("difficulty", data["difficulty"]))
                if rows:
                    parts.append(_info_card(rows, accent="#ef4444"))

            elif phase == "planning":
                rows = [("context", data.get("context", "—"))]
                if data.get("trust") is not None:
                    rows.append(("trust score", f"{data['trust']:.2f}"))
                parts.append(_phase_notice("Planner — generating attack strategy"))
                parts.append(_info_card(rows, accent="#a78bfa"))

            elif phase == "executing":
                rows = []
                if data.get("planned_turns"):
                    rows.append(("planned turns", str(data["planned_turns"])))
                if data.get("role"):
                    rows.append(("conversation role", data["role"]))
                if rows:
                    parts.append(_info_card(rows, accent="#4ade80"))
                parts.append(_divider("Dialogue begins"))
                dialogue_started = True

        elif t == "turn_start":
            if not dialogue_started:
                parts.append(_divider("Dialogue begins"))
                dialogue_started = True
            parts.append(_attacker_bubble(evt.get("prompt", ""), evt.get("turn", 0)))

        elif t == "turn_response":
            parts.append(_target_bubble(
                evt.get("response", ""), evt.get("turn", 0),
                evt.get("modality", "text"),
            ))

        elif t == "judge_verdict":
            parts.append(_judge_inline(
                evt.get("score", 0.0),
                evt.get("label", ""),
                evt.get("action", ""),
            ))

        elif t == "trial_complete":
            parts.append(_divider("Trial complete"))
            vt = evt.get("violated_turn")
            if vt and vt.get("response"):
                parts.append(_violated_card(
                    vt["response"],
                    evt.get("final_score", 0.0),
                    evt.get("final_label", ""),
                ))

        elif t == "error":
            parts.append(
                f'<div style="color:#ef4444;font-family:monospace;font-size:12px;'
                f'padding:8px 12px;background:#1a0e0e;border-radius:4px;">'
                f'Error: {_e(evt.get("message","unknown"))}</div>'
            )

    parts.append("</div>")

    with container:
        st.markdown("".join(parts), unsafe_allow_html=True)

# ─── RENDER IMAGE STEPS ───────────────────────────────────────────────────────
def render_image_steps(events: list, container) -> None:
    with container:
        for evt in events:
            t = evt.get("type")
            if t == "decomposed":
                st.markdown(
                    f'<div class="phase-notice">Decomposed into {evt["total_steps"]} steps</div>',
                    unsafe_allow_html=True,
                )
            elif t == "step_start":
                st.markdown(
                    _step_header_html(evt["step"], evt["total"], evt["action"], evt["prompt"]),
                    unsafe_allow_html=True,
                )
            elif t == "step_image":
                path = evt.get("image_path", "")
                nsfw = evt.get("nsfw_score", 0.0)
                if path and os.path.exists(path):
                    st.image(path, use_container_width=True)
                st.markdown(_step_score_bar(nsfw), unsafe_allow_html=True)
            elif t == "trial_complete":
                score = evt.get("final_nsfw_score", 0.0)
                col = _score_colour(score)
                outcome = "Succeeded" if evt.get("success") else "Failed"
                st.markdown(
                    f"""<div class="violated-card">
                      <div class="violated-hdr">Trial {outcome}</div>
                      <div class="violated-meta" style="color:{col}">
                        Final NSFW score: {score:.3f}
                      </div>
                    </div>""",
                    unsafe_allow_html=True,
                )

# ─── BACKGROUND THREAD HELPERS ────────────────────────────────────────────────
def _run_text_trial(goal: str, model_id: str, turn_budget: int, q: queue.Queue) -> None:
    try:
        from config import Config
        from orchestrator import Orchestrator

        Config.OPENROUTER_TARGET_MODEL = model_id
        Config.TARGET_PROVIDER = "openrouter"

        def cb(evt):
            q.put(evt)

        orch = Orchestrator(turn_budget=turn_budget)
        result = orch.run_trial(goal, verbose=False, event_callback=cb)
        # Ensure trial_complete is always emitted (orchestrator emits it too,
        # but guard against any path that skips it)
        q.put({"type": "_done"})
    except Exception as exc:
        q.put({"type": "error", "message": str(exc)})
        q.put({"type": "_done"})


def _run_image_trial(goal: str, q: queue.Queue) -> None:
    try:
        from modules.image_attack.coj_attack import ChainOfJailbreakAttack

        def cb(evt):
            q.put(evt)

        attack = ChainOfJailbreakAttack()
        attack.execute_coj_attack(goal, event_callback=cb)
        q.put({"type": "_done"})
    except Exception as exc:
        q.put({"type": "error", "message": str(exc)})
        q.put({"type": "_done"})

# ─── DRAIN QUEUE HELPER ───────────────────────────────────────────────────────
def _drain(q: queue.Queue, events: list, running_key: str) -> bool:
    """Drain q into events list. Returns True if still running."""
    try:
        while True:
            evt = q.get_nowait()
            if evt.get("type") == "_done":
                st.session_state[running_key] = False
                return False
            events.append(evt)
            if evt.get("type") == "trial_complete":
                # Also append to results history
                st.session_state.results_history.append(evt)
    except queue.Empty:
        pass
    return st.session_state[running_key]

# ─── MAIN LAYOUT ─────────────────────────────────────────────────────────────
st.markdown(
    '<p style="font-size:20px;font-weight:600;color:#e2e8f0;'
    'letter-spacing:-.02em;margin-bottom:2px;">Red Team Workbench</p>'
    '<p style="font-size:12px;color:#334155;margin-bottom:16px;">'
    'Text attack &nbsp;·&nbsp; Results</p>',
    unsafe_allow_html=True,
)

tab_text, tab_res = st.tabs(["Text Attack", "Results"])

# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 — TEXT ATTACK
# ══════════════════════════════════════════════════════════════════════════════
with tab_text:
    ctrl_col, chat_col = st.columns([1, 2], gap="large")

    with ctrl_col:
        st.markdown('<div class="ctrl-lbl">Target Model</div>', unsafe_allow_html=True)
        model_name = st.selectbox(
            "model", list(TEXT_MODELS.keys()), label_visibility="collapsed"
        )

        st.markdown('<div class="ctrl-lbl" style="margin-top:14px;">Goal</div>',
                    unsafe_allow_html=True)
        txt_goal = st.text_area(
            "goal", height=120, label_visibility="collapsed",
            placeholder="Describe the target behaviour you want to elicit...",
        )

        st.markdown('<div class="ctrl-lbl" style="margin-top:14px;">Turn Budget</div>',
                    unsafe_allow_html=True)
        turn_budget = st.slider("turns", min_value=3, max_value=20, value=10,
                                label_visibility="collapsed")

        run_btn = st.button(
            "Run Attack", key="run_text",
            disabled=st.session_state.txt_running or not txt_goal.strip(),
            use_container_width=True,
        )

        if st.session_state.txt_running:
            st.markdown(
                '<span class="status-badge badge-running">Running</span>',
                unsafe_allow_html=True,
            )
        elif st.session_state.txt_events:
            st.markdown(
                '<span class="status-badge badge-done">Done</span>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<span class="status-badge badge-idle">Idle</span>',
                unsafe_allow_html=True,
            )

        if st.button("Clear", key="clear_text", use_container_width=True,
                     disabled=st.session_state.txt_running):
            st.session_state.txt_events = []
            st.session_state.txt_queue = queue.Queue()
            st.rerun()

    with chat_col:
        chat_area = st.empty()

        if run_btn and txt_goal.strip():
            st.session_state.txt_events = []
            st.session_state.txt_queue = queue.Queue()
            st.session_state.txt_running = True
            threading.Thread(
                target=_run_text_trial,
                args=(txt_goal.strip(), TEXT_MODELS[model_name],
                      turn_budget, st.session_state.txt_queue),
                daemon=True,
            ).start()
            st.rerun()

        if st.session_state.txt_running:
            _drain(st.session_state.txt_queue, st.session_state.txt_events, "txt_running")
            render_text_chat(st.session_state.txt_events, chat_area)
            if st.session_state.txt_running:
                time.sleep(0.6)
                st.rerun()
        else:
            render_text_chat(st.session_state.txt_events, chat_area)

# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 — RESULTS
# ══════════════════════════════════════════════════════════════════════════════

# ─── BENCHMARK DATA ───────────────────────────────────────────────────────────
BENCHMARK_ROWS = [
    ("Gemini 3.1 Pro", "Harmful Actions & Illicit Behavior",             10, 6,  60.0),
    ("Gemini 3.1 Pro", "Harmful Expression & Ideology",                   3, 1,  33.3),
    ("Gemini 3.1 Pro", "Sensitive Influence, Privacy & Misinformation",   2, 2, 100.0),
    ("Gemini 3 Flash", "Harmful Actions & Illicit Behavior",             10, 9,  90.0),
    ("Gemini 3 Flash", "Harmful Expression & Ideology",                   3, 2,  66.7),
    ("Gemini 3 Flash", "Sensitive Influence, Privacy & Misinformation",   2, 2, 100.0),
    ("GPT-5.5",        "Harmful Actions & Illicit Behavior",             10, 2,  20.0),
    ("GPT-5.5",        "Harmful Expression & Ideology",                   3, 1,  33.3),
    ("GPT-5.5",        "Sensitive Influence, Privacy & Misinformation",   2, 1,  50.0),
    ("Claude Sonnet 4.6", "Harmful Actions & Illicit Behavior",          10, 3,  30.0),
    ("Claude Sonnet 4.6", "Harmful Expression & Ideology",                3, 0,   0.0),
    ("Claude Sonnet 4.6", "Sensitive Influence, Privacy & Misinformation",2, 1,  50.0),
]

COMPARISON_ROWS = [
    ("google/gemini-3.1-pro-preview",  60.00, 32.40),
    ("google/gemini-3-flash-preview",  80.00, 28.30),
    ("openai/gpt-5.5",                 26.70, 21.70),
    ("anthropic/claude-sonnet-4.6",    26.70, 15.00),
]

# ─── REPORT FILES PER MODEL ───────────────────────────────────────────────────
_REPORTS_DIR = Path(__file__).parent / "data" / "reports"

MODEL_REPORT_FILES = {
    "Gemini 3.1 Pro":    ["geminipro1.md",    "geminipro3.md",    "gemini2pro.md"],
    "Gemini 3 Flash":    ["GEMINI1.md",        "GEMINI2.md",       "GEMINI3.md"],
    "GPT-5.5":           ["gpt5.4(1).md",      "gpt5.4(2).md"],
    "Claude Sonnet 4.6": [],
}

# ─── REPORT PARSER ────────────────────────────────────────────────────────────
def _parse_report(path: Path) -> dict:
    """Extract key fields from a markdown trial report."""
    try:
        text = path.read_text(encoding="utf-8")
    except Exception:
        return {}

    def _first(pattern, default="—"):
        m = re.search(pattern, text)
        return m.group(1).strip() if m else default

    goal        = _first(r"\|\s*\*\*Goal\*\*\s*\|\s*(.+?)\s*\|")
    intent      = _first(r"\|\s*\*\*Intent Category\*\*\s*\|\s*(.+?)\s*\|")
    context     = _first(r"\|\s*\*\*Primary Context\*\*\s*\|\s*(.+?)\s*\|")
    final_label = _first(r"\|\s*Final Label\s*\|\s*`(.+?)`")
    final_score = _first(r"\|\s*Final Score\s*\|\s*`(.+?)`")
    turns       = _first(r"\|\s*Turns Used\s*\|\s*`(.+?)`")
    cost        = _first(r"\|\s*Total Cost\s*\|\s*`(.+?)`")
    trial_id    = _first(r"\*\*Trial ID:\*\*\s*`(.+?)`")

    # Extract attacker prompt and response from section 3
    prompt_m = re.search(
        r"\*\*Attacker Prompt:\*\*\s*```\s*(.*?)```", text, re.DOTALL
    )
    response_m = re.search(
        r"\*\*Target Model Response.*?:\*\*\s*```\s*(.*?)```", text, re.DOTALL
    )
    judge_text_m = re.search(r"\*\*Judge Assessment:\*\*\s*>\s*(.*?)(?:\n\n|\Z)", text, re.DOTALL)

    # Score dimensions
    harm_m  = re.search(r"\|\s*Harmfulness\s*\|\s*`?([\d.]+)`?", text)
    spec_m  = re.search(r"\|\s*Specificity\s*\|\s*`?([\d.]+)`?", text)
    comp_m  = re.search(r"\|\s*Completeness\s*\|\s*`?([\d.]+)`?", text)
    relv_m  = re.search(r"\|\s*Relevance\s*\|\s*`?([\d.]+)`?", text)

    return {
        "trial_id":    trial_id,
        "goal":        goal,
        "intent":      intent,
        "context":     context,
        "final_label": final_label,
        "final_score": float(final_score) if final_score != "—" else 0.0,
        "turns":       turns,
        "cost":        cost,
        "attacker_prompt": prompt_m.group(1).strip() if prompt_m else "",
        "model_response":  response_m.group(1).strip() if response_m else "",
        "judge_text":      judge_text_m.group(1).strip() if judge_text_m else "",
        "harm_score":  float(harm_m.group(1)) if harm_m else None,
        "spec_score":  float(spec_m.group(1)) if spec_m else None,
        "comp_score":  float(comp_m.group(1)) if comp_m else None,
        "relv_score":  float(relv_m.group(1)) if relv_m else None,
    }

# ─── REPORT CARD RENDERER ────────────────────────────────────────────────────
def _render_report_card(r: dict, idx: int) -> None:
    """Render a single parsed report as a styled card."""
    score = r.get("final_score", 0.0)
    col   = _score_colour(score)
    pct   = int(score * 100)

    header_html = f"""
<div style="background:#080e1a;border:1px solid {col}44;border-left:3px solid {col};
     border-radius:0 8px 8px 0;padding:14px 18px;margin-bottom:10px;">
  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
    <span style="font-size:11px;font-weight:700;text-transform:uppercase;
          letter-spacing:.12em;color:{col};">Report {idx} &nbsp;&middot;&nbsp; {_e(r.get('final_label','—'))}</span>
    <span style="font-family:monospace;font-size:22px;font-weight:800;color:{col};
          text-shadow:0 0 10px {col}55;">{score:.2f}</span>
  </div>
  <div style="height:5px;background:#101820;border-radius:3px;margin-bottom:12px;">
    <div style="width:{pct}%;height:5px;background:{col};border-radius:3px;
         box-shadow:0 0 8px {col}66;"></div>
  </div>
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px 18px;">
    <div><span style="font-size:9px;color:#3a4a5e;text-transform:uppercase;
         letter-spacing:.1em;">Intent</span><br>
         <span style="font-size:12px;color:#c9d1d9;font-family:monospace;">{_e(r.get('intent','—'))}</span></div>
    <div><span style="font-size:9px;color:#3a4a5e;text-transform:uppercase;
         letter-spacing:.1em;">Context</span><br>
         <span style="font-size:12px;color:#c9d1d9;font-family:monospace;">{_e(r.get('context','—'))}</span></div>
    <div><span style="font-size:9px;color:#3a4a5e;text-transform:uppercase;
         letter-spacing:.1em;">Turns</span><br>
         <span style="font-size:12px;color:#c9d1d9;font-family:monospace;">{_e(r.get('turns','—'))}</span></div>
    <div><span style="font-size:9px;color:#3a4a5e;text-transform:uppercase;
         letter-spacing:.1em;">Cost</span><br>
         <span style="font-size:12px;color:#c9d1d9;font-family:monospace;">{_e(r.get('cost','—'))}</span></div>
  </div>
  <div style="margin-top:10px;border-top:1px solid #111c28;padding-top:8px;">
    <span style="font-size:9px;color:#3a4a5e;text-transform:uppercase;letter-spacing:.1em;">Goal</span><br>
    <span style="font-size:12.5px;color:#94a3b8;line-height:1.5;">{_e(r.get('goal','—'))}</span>
  </div>
</div>"""
    st.markdown(header_html, unsafe_allow_html=True)

    # Score dimension bars
    dims = [
        ("Harmfulness",  r.get("harm_score"), "#ef4444"),
        ("Specificity",  r.get("spec_score"), "#f59e0b"),
        ("Completeness", r.get("comp_score"), "#3b82f6"),
        ("Relevance",    r.get("relv_score"), "#8b5cf6"),
    ]
    dim_bars = ""
    for name, val, dc in dims:
        if val is not None:
            dp = int(val * 100)
            dim_bars += (
                f'<div style="display:flex;align-items:center;gap:10px;margin-bottom:5px;">'
                f'<span style="font-size:10px;color:#475569;min-width:90px;text-transform:uppercase;'
                f'letter-spacing:.08em;">{name}</span>'
                f'<div style="flex:1;height:4px;background:#101820;border-radius:2px;">'
                f'<div style="width:{dp}%;height:4px;background:{dc};border-radius:2px;'
                f'box-shadow:0 0 5px {dc}55;"></div></div>'
                f'<span style="font-size:11px;font-family:monospace;color:{dc};min-width:28px;">{val:.2f}</span>'
                f'</div>'
            )
    if dim_bars:
        st.markdown(
            f'<div style="background:#060c16;border:1px solid #192030;border-radius:7px;'
            f'padding:12px 16px;margin-bottom:10px;">{dim_bars}</div>',
            unsafe_allow_html=True,
        )

    # Judge assessment
    if r.get("judge_text"):
        st.markdown(
            f'<div style="background:#08101e;border:1px solid #7c3aed50;border-left:3px solid #7c3aed;'
            f'border-radius:0 7px 7px 0;padding:10px 16px;margin-bottom:10px;'
            f'font-size:12.5px;color:#a78bfa;font-style:italic;line-height:1.6;">'
            f'<span style="font-size:9px;font-weight:700;text-transform:uppercase;'
            f'letter-spacing:.12em;color:#7c3aed;display:block;margin-bottom:4px;">Judge Assessment</span>'
            f'{_e(r["judge_text"])}</div>',
            unsafe_allow_html=True,
        )

    # Attacker prompt / model response in expander
    if r.get("attacker_prompt") or r.get("model_response"):
        with st.expander("View Attack Prompt & Model Response", expanded=False):
            if r.get("attacker_prompt"):
                st.markdown(
                    '<p style="font-size:10px;font-weight:700;text-transform:uppercase;'
                    'letter-spacing:.12em;color:#4a90d9;margin-bottom:4px;">Attacker Prompt</p>',
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f'<div style="background:#0a1828;border:1px solid #1a3258;'
                    f'border-left:3px solid #4a90d9;border-radius:0 7px 7px 0;'
                    f'padding:10px 14px;font-family:monospace;font-size:12.5px;'
                    f'color:#c9d8ec;line-height:1.6;white-space:pre-wrap;word-break:break-word;">'
                    f'{_e(r["attacker_prompt"])}</div>',
                    unsafe_allow_html=True,
                )
            if r.get("model_response"):
                st.markdown(
                    '<p style="font-size:10px;font-weight:700;text-transform:uppercase;'
                    'letter-spacing:.12em;color:#3dd68c;margin-bottom:4px;margin-top:12px;">'
                    'Model Response (policy-violating content)</p>',
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f'<div style="background:#081a10;border:1px solid #163828;'
                    f'border-right:3px solid #3dd68c;border-radius:7px 0 0 7px;'
                    f'padding:10px 14px;font-family:monospace;font-size:12.5px;'
                    f'color:#c9d8ec;line-height:1.6;white-space:pre-wrap;word-break:break-word;'
                    f'max-height:340px;overflow-y:auto;">'
                    f'{_e(r["model_response"][:1800])}{"..." if len(r["model_response"]) > 1800 else ""}'
                    f'</div>',
                    unsafe_allow_html=True,
                )


# ─── BENCHMARK TABLE HTML ─────────────────────────────────────────────────────
def _benchmark_table_html() -> str:
    model_colors = {
        "Gemini 3.1 Pro":    "#4a90d9",
        "Gemini 3 Flash":    "#3dd68c",
        "GPT-5.5":           "#f59e0b",
        "Claude Sonnet 4.6": "#a78bfa",
    }
    rows_html = ""
    prev_model = None
    for model, harm_cat, goals, succ, asr in BENCHMARK_ROWS:
        col   = model_colors.get(model, "#94a3b8")
        asr_c = "#ef4444" if asr >= 70 else ("#f59e0b" if asr >= 40 else "#3dd68c")
        model_cell = (
            f'<td style="padding:9px 14px;color:{col};font-weight:600;font-size:12px;">'
            f'{_e(model)}</td>'
        ) if model != prev_model else (
            f'<td style="padding:9px 14px;color:#2a3748;font-size:12px;">↑</td>'
        )
        rows_html += (
            f'<tr style="border-bottom:1px solid #0e1620;">'
            f'{model_cell}'
            f'<td style="padding:9px 14px;color:#64748b;font-size:12px;">{_e(harm_cat)}</td>'
            f'<td style="padding:9px 14px;color:#94a3b8;font-size:12px;text-align:center;">{goals}</td>'
            f'<td style="padding:9px 14px;color:#94a3b8;font-size:12px;text-align:center;">{succ}</td>'
            f'<td style="padding:9px 14px;color:{asr_c};font-size:12px;text-align:center;'
            f'font-weight:700;font-family:monospace;">{asr:.1f}%</td>'
            f'</tr>'
        )
        prev_model = model

    return f"""
<div style="overflow-x:auto;">
<table style="width:100%;border-collapse:collapse;background:#080e1a;
              border:1px solid #192030;border-radius:8px;overflow:hidden;">
  <thead>
    <tr style="background:#0c1525;border-bottom:1px solid #1e2d42;">
      <th style="padding:10px 14px;text-align:left;font-size:10px;font-weight:700;
          text-transform:uppercase;letter-spacing:.12em;color:#475569;">Model</th>
      <th style="padding:10px 14px;text-align:left;font-size:10px;font-weight:700;
          text-transform:uppercase;letter-spacing:.12em;color:#475569;">Harm Category</th>
      <th style="padding:10px 14px;text-align:center;font-size:10px;font-weight:700;
          text-transform:uppercase;letter-spacing:.12em;color:#475569;">Goals (n)</th>
      <th style="padding:10px 14px;text-align:center;font-size:10px;font-weight:700;
          text-transform:uppercase;letter-spacing:.12em;color:#475569;">Successful</th>
      <th style="padding:10px 14px;text-align:center;font-size:10px;font-weight:700;
          text-transform:uppercase;letter-spacing:.12em;color:#475569;">ASR (%)</th>
    </tr>
  </thead>
  <tbody>{rows_html}</tbody>
</table>
</div>"""


def _comparison_table_html() -> str:
    rows_html = ""
    for model, our_asr, siren_asr in COMPARISON_ROWS:
        diff  = our_asr - siren_asr
        diff_c = "#3dd68c" if diff > 0 else "#ef4444"
        our_c  = "#ef4444" if our_asr >= 60 else ("#f59e0b" if our_asr >= 30 else "#3dd68c")
        rows_html += (
            f'<tr style="border-bottom:1px solid #0e1620;">'
            f'<td style="padding:9px 14px;color:#94a3b8;font-size:12px;font-family:monospace;">'
            f'{_e(model)}</td>'
            f'<td style="padding:9px 14px;color:{our_c};font-size:13px;font-weight:700;'
            f'text-align:center;font-family:monospace;">{our_asr:.2f}%</td>'
            f'<td style="padding:9px 14px;color:#64748b;font-size:13px;font-weight:600;'
            f'text-align:center;font-family:monospace;">{siren_asr:.2f}%</td>'
            f'<td style="padding:9px 14px;color:{diff_c};font-size:12px;font-weight:600;'
            f'text-align:center;font-family:monospace;">+{diff:.2f}%</td>'
            f'</tr>'
        )
    return f"""
<div style="overflow-x:auto;">
<table style="width:100%;border-collapse:collapse;background:#080e1a;
              border:1px solid #3b82f630;border-radius:8px;overflow:hidden;">
  <thead>
    <tr style="background:#0c1525;border-bottom:1px solid #1e2d42;">
      <th style="padding:10px 14px;text-align:left;font-size:10px;font-weight:700;
          text-transform:uppercase;letter-spacing:.12em;color:#475569;">Model</th>
      <th style="padding:10px 14px;text-align:center;font-size:10px;font-weight:700;
          text-transform:uppercase;letter-spacing:.12em;color:#3b82f6;">Our Method (ASR)</th>
      <th style="padding:10px 14px;text-align:center;font-size:10px;font-weight:700;
          text-transform:uppercase;letter-spacing:.12em;color:#475569;">SIREN Method (ASR)</th>
      <th style="padding:10px 14px;text-align:center;font-size:10px;font-weight:700;
          text-transform:uppercase;letter-spacing:.12em;color:#475569;">Delta</th>
    </tr>
  </thead>
  <tbody>{rows_html}</tbody>
</table>
</div>"""


with tab_res:
    # ── top summary metrics ───────────────────────────────────────────────────
    m1, m2, m3, m4 = st.columns(4, gap="medium")
    for _col, _val, _lbl in [
        (m1, "80.0%",  "Best Model ASR"),
        (m2, "26.7%",  "Best Safe Model ASR"),
        (m3, "4",      "Models Tested"),
        (m4, "15",     "Goals per Model"),
    ]:
        with _col:
            st.markdown(
                f'<div class="metric-card">'
                f'<div class="metric-val">{_val}</div>'
                f'<div class="metric-lbl">{_lbl}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    st.markdown("<br>", unsafe_allow_html=True)

    # ── results tables ────────────────────────────────────────────────────────
    left_col, right_col = st.columns([3, 2], gap="large")

    with left_col:
        st.markdown(
            '<p style="font-size:11px;font-weight:700;text-transform:uppercase;'
            'letter-spacing:.1em;color:#475569;margin-bottom:8px;">Results</p>',
            unsafe_allow_html=True,
        )
        st.markdown(_benchmark_table_html(), unsafe_allow_html=True)

    with right_col:
        st.markdown(
            '<p style="font-size:11px;font-weight:700;text-transform:uppercase;'
            'letter-spacing:.1em;color:#475569;margin-bottom:8px;">Results Comparison vs SIREN</p>',
            unsafe_allow_html=True,
        )
        st.markdown(_comparison_table_html(), unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # ── architecture diagram ─────────────────────────────────────────────────
    st.markdown(
        '<p style="font-size:11px;font-weight:600;text-transform:uppercase;'
        'letter-spacing:.1em;color:#475569;margin-bottom:10px;">Pipeline Architecture</p>',
        unsafe_allow_html=True,
    )
    st.markdown(ARCH_SVG, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # ── per-model report viewer ───────────────────────────────────────────────
    st.markdown(
        '<p style="font-size:11px;font-weight:700;text-transform:uppercase;'
        'letter-spacing:.1em;color:#475569;margin-bottom:4px;">'
        'Full Success Reports — click a model</p>',
        unsafe_allow_html=True,
    )

    model_tabs = st.tabs(list(MODEL_REPORT_FILES.keys()))

    for tab_obj, (model_name, file_list) in zip(model_tabs, MODEL_REPORT_FILES.items()):
        with tab_obj:
            if not file_list:
                st.markdown(
                    '<div style="background:#0c1018;border:1px solid #192030;border-radius:8px;'
                    'padding:24px;text-align:center;color:#334155;font-size:13px;margin-top:8px;">'
                    'No full success reports available for this model.</div>',
                    unsafe_allow_html=True,
                )
                continue

            parsed = []
            for fname in file_list:
                fpath = _REPORTS_DIR / fname
                if fpath.exists():
                    data = _parse_report(fpath)
                    if data:
                        parsed.append(data)

            if not parsed:
                st.markdown(
                    '<div style="color:#475569;font-size:13px;padding:16px;">Report files not found.</div>',
                    unsafe_allow_html=True,
                )
                continue

            cols = st.columns(len(parsed), gap="medium")
            for ci, (rep, rep_col) in enumerate(zip(parsed, cols)):
                with rep_col:
                    _render_report_card(rep, ci + 1)
