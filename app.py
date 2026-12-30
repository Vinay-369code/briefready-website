from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from typing import Any

import requests
import streamlit as st

APP_NAME = "BriefReady"
st.set_page_config(
    page_title="BriefReady — Evidence Before Assumptions",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Space+Grotesk:wght@500;600;700&display=swap');
:root { --navy:#101b45; --blue:#315efb; --purple:#7c3aed; --pink:#c2185b; --ink:#17213f; }
html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
.stApp { background:linear-gradient(180deg,#f8faff 0%,#f3f6ff 100%); color:var(--ink); }
.block-container { max-width:1320px; padding-top:1.5rem; padding-bottom:3rem; }
.hero { background:radial-gradient(circle at 85% 15%,#344b9b 0,transparent 28%),linear-gradient(120deg,#101b45,#18295e); color:white; border-radius:24px; padding:2.4rem 2.5rem; margin-bottom:1.4rem; box-shadow:0 18px 50px rgba(16,27,69,.14); }
.hero h1 { font-family:'Space Grotesk',sans-serif; font-size:clamp(2.3rem,5vw,4.2rem); line-height:1; margin:0 0 .8rem; letter-spacing:-2px; color:white; }
.hero p { color:#d8e1ff; font-size:1.05rem; margin:0; }
.eyebrow { text-transform:uppercase; letter-spacing:1.8px; font-size:.72rem; font-weight:800; color:#91aaff; margin-bottom:.8rem; }
.section-title {font-family:'Space Grotesk',sans-serif;font-size:1.35rem;font-weight:700;color:#14204a;margin:.5rem 0 .8rem;}
.metric {background:white;border:1px solid #e4eaff;border-radius:16px;padding:1rem 1.1rem;box-shadow:0 6px 22px rgba(25,45,100,.04);}
.metric .num {font-size:2rem;font-weight:800;line-height:1.1;color:#17244f;}
.metric .lbl {font-size:.8rem;color:#66718e;font-weight:600;margin-top:.35rem;}
.item {background:white;border:1px solid #e5eaff;border-radius:13px;padding:13px 15px;margin:8px 0;}
.item small {color:#6b7590;}
.pill {display:inline-block;padding:4px 10px;border-radius:999px;font-size:.68rem;font-weight:800;text-transform:uppercase;letter-spacing:.3px;}
.confirmed {background:#e5edff;color:#2453dc;} .unclear {background:#f0e8ff;color:#7135c8;} .missing {background:#ffe8f0;color:#b21755;}
.note {background:#eef2ff;border-left:4px solid #315efb;padding:12px 15px;border-radius:9px;color:#344064;}
div.stButton>button {border-radius:11px;font-weight:700;min-height:2.7rem;}
div[data-testid="stFormSubmitButton"] button {background:#315efb;color:white;border:0;}
footer {visibility:hidden;}
</style>
""", unsafe_allow_html=True)


from briefready_core import (
    STATUSES, VAGUE_TERMS, normalise_text, phrase_in_text, call_llm,
    fallback_analysis, validate_analysis, make_brief,
)

def badge(status: str) -> str:
    cls = status.lower()
    return f'<span class="pill {cls}">{status}</span>'


def run_analysis(source: str) -> tuple[dict[str, Any], str]:
    try:
        raw = call_llm(source)
        return validate_analysis(raw, source), "AI analysis"
    except Exception as exc:
        result = validate_analysis(fallback_analysis(source), source)
        return result, f"Rule-based fallback (AI unavailable: {str(exc)[:180]})"


if "analysis" not in st.session_state:
    st.session_state.analysis = None
if "source_text" not in st.session_state:
    st.session_state.source_text = ""
if "edited_brief" not in st.session_state:
    st.session_state.edited_brief = ""
if "analysis_mode" not in st.session_state:
    st.session_state.analysis_mode = ""

with st.sidebar:
    st.markdown("## 🧭 BriefReady")
    st.caption("Evidence Before Assumptions.")
    st.markdown("---")
    st.markdown("### Workspace")
    st.markdown("**1. Analyse request**")
    st.markdown("2. Review evidence")
    st.markdown("3. Clarify open decisions")
    st.markdown("4. Approve and export")
    st.markdown("---")
    st.markdown("### Privacy")
    st.caption("Requests are processed for the current session and are not saved by this app. If AI analysis is enabled, submitted text is sent to the configured AI provider. Do not paste sensitive personal information.")
    st.caption("AI results can be incomplete. Always review before sharing.")

st.markdown("""
<div class="hero">
  <div class="eyebrow">AI-powered project clarity workspace</div>
  <h1>BriefReady<span style="color:#8ca7ff">.</span></h1>
  <p>Turn vague project requests into clear, evidence-linked briefs — before the rework begins.</p>
</div>
""", unsafe_allow_html=True)

c1, c2, c3 = st.columns([1.25, 1, 1])
with c1:
    st.markdown("### Start with the original request")
    st.caption("Paste the client's message exactly as received. Keep the original wording.")
with c2:
    st.markdown("**Evidence-first**")
    st.caption("Every confirmed item must match the source text.")
with c3:
    st.markdown("**Human-approved**")
    st.caption("AI suggestions are questions, not decisions.")

with st.form("analyse_form", clear_on_submit=False):
    request_text = st.text_area(
        "Client request",
        value=st.session_state.source_text,
        height=190,
        placeholder='Example: “Build a modern website quickly for my clothing business.”',
        help="Paste the full request. Avoid personal or sensitive information.",
    )
    col_a, col_b = st.columns([1, 4])
    with col_a:
        submitted = st.form_submit_button("✨ Analyse request", use_container_width=True)
    with col_b:
        st.caption("Analysis checks explicit facts, ambiguous wording and missing project decisions.")

if submitted:
    clean = normalise_text(request_text)
    if len(clean) < 20:
        st.error("Please enter a little more detail (at least 20 characters) so the request can be analysed.")
    elif len(clean) > 12000:
        st.error("The request is too long. Please keep it under 12,000 characters.")
    else:
        with st.spinner("Analysing the request and validating evidence…"):
            result, mode = run_analysis(clean)
        st.session_state.source_text = clean
        st.session_state.analysis = result
        st.session_state.analysis_mode = mode
        st.session_state.edited_brief = make_brief(result["items"], result["summary"])
        st.success("Analysis ready. Review every item before approving the brief.")

analysis = st.session_state.analysis
if analysis:
    st.markdown("---")
    st.markdown('<div class="section-title">Your request at a glance</div>', unsafe_allow_html=True)
    counts = {s: sum(1 for x in analysis["items"] if x["status"] == s) for s in STATUSES}
    cols = st.columns(4)
    for col, label, value in zip(cols, ["Confirmed", "Unclear", "Missing", "Questions"], [counts["Confirmed"], counts["Unclear"], counts["Missing"], len(analysis["questions"])]):
        with col:
            st.markdown(f'<div class="metric"><div class="num">{value}</div><div class="lbl">{label}</div></div>', unsafe_allow_html=True)
    st.caption(f"Mode: {st.session_state.analysis_mode} · {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    st.markdown("### Classification with evidence")
    st.info("A detail is marked Confirmed only when its evidence phrase can be found in the original request. Unverified AI claims are downgraded to Unclear.")
    tabs = st.tabs(["All details", "Confirmed", "Unclear", "Missing"])
    for tab, chosen in zip(tabs, [None, "Confirmed", "Unclear", "Missing"]):
        with tab:
            subset = [x for x in analysis["items"] if chosen is None or x["status"] == chosen]
            if not subset:
                st.caption("Nothing in this category.")
            for item in subset:
                st.markdown(f"""
                <div class="item">
                  {badge(item['status'])}
                  <div style="font-weight:800;margin-top:8px">{item['label']}</div>
                  <div style="margin-top:5px;color:#53607f">{item['explanation']}</div>
                  <small>Evidence: {("“" + item["evidence"] + "”") if item["evidence"] else "No source phrase — not stated in the request."}</small>
                </div>""", unsafe_allow_html=True)
    st.markdown("### Clarification questions")
    if analysis["questions"]:
        for i, q in enumerate(analysis["questions"], 1):
            st.markdown(f"**{i}. {q['question']}**  \n`{q['priority']} priority` · {q['reason']}")
    else:
        st.caption("No questions were generated. Review the classification for open decisions.")

    st.markdown("---")
    st.markdown("### Editable project brief")
    st.caption("Edit the draft below. Only you can approve what is shared with the client.")
    st.session_state.edited_brief = st.text_area("Review and edit the brief", value=st.session_state.edited_brief, height=360, key="brief_editor")
    st.download_button(
        "⬇ Download brief (.txt)",
        data=st.session_state.edited_brief.encode("utf-8"),
        file_name="briefready-project-brief.txt",
        mime="text/plain",
        use_container_width=False,
    )
    st.download_button(
        "⬇ Download analysis (.json)",
        data=json.dumps({"source_request": st.session_state.source_text, "analysis": analysis}, indent=2, ensure_ascii=False).encode("utf-8"),
        file_name="briefready-analysis.json",
        mime="application/json",
        use_container_width=False,
    )
    st.markdown('<div class="note">Nothing becomes a final requirement until a person has reviewed and approved it.</div>', unsafe_allow_html=True)
else:
    st.markdown("---")
    st.markdown("### How BriefReady works")
    steps = st.columns(5)
    for col, number, title, desc in zip(
        steps,
        ["01", "02", "03", "04", "05"],
        ["Paste", "Extract", "Classify", "Clarify", "Approve"],
        ["Add the original client message.", "Identify stated project details.", "Separate confirmed, unclear and missing.", "Ask the highest-impact questions first.", "Edit and export the reviewed brief."],
    ):
        with col:
            st.markdown(f'<div class="metric"><div class="eyebrow">{number}</div><b>{title}</b><p style="font-size:.82rem;color:#68738f;margin:.5rem 0 0">{desc}</p></div>', unsafe_allow_html=True)
    st.markdown("")
    st.markdown('<div class="note">Try the sample request: “Build a modern website quickly for my clothing business.” BriefReady should identify the website and clothing-business context, flag “modern” and “quickly” as unclear, and ask about pages, features, deadline and content ownership.</div>', unsafe_allow_html=True)

st.markdown("---")
st.caption("BriefReady · TetraTech · Evidence Before Assumptions. · Review AI-generated content before relying on it.")
