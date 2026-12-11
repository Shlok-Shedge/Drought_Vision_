import os
import json
import glob
import datetime
import re

import numpy as np
import streamlit as st
import streamlit.components.v1 as components
import folium

from streamlit_folium import st_folium

from src.gee_pipeline import (
    initialize_gee,
    run_pbl_phase1_drought_analysis,
    fetch_live_sentinel2_patch,
    fetch_monthly_trajectory,
    DISTRICT_CONFIGS,
    CACHE_DIR,
    is_tile_url_valid,
    DEFAULT_TARGET_YEAR,
    get_baseline_years,
    get_window_options_for_year,
    window_label_to_code,
    window_code_to_label,
    window_cache_suffix,
)

from src.components.map_3d import render_3d_maharashtra_map, get_available_cache_months
from src.components.taluka_view import render_taluka_page

from src.utils import (
    DSI_CLASSES,
    generate_synthetic_multispectral_tile,
)

try:
    from src.inference import DroughtInferenceEngine
    INFERENCE_AVAILABLE = True
except Exception:
    DroughtInferenceEngine = None
    INFERENCE_AVAILABLE = False


# ============================================================
# HTML RENDER FIX
# Streamlit treats indented / multi-line HTML as markdown code
# blocks. Collapse whitespace for st.markdown(..., unsafe_allow_html=True).
# ============================================================

_original_markdown = st.markdown


def _markdown_html_safe(body, *args, **kwargs):
    if kwargs.get("unsafe_allow_html") and isinstance(body, str):
        body = re.sub(r"\s*\n\s*", " ", body).strip()
    return _original_markdown(body, *args, **kwargs)


st.markdown = _markdown_html_safe


# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="DroughtVision AI",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
# THEME
# ============================================================

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Sora:wght@500;600;700&family=Manrope:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

    :root {
        --bg: #0F1F1B;
        --surface: #16302A;
        --ink: #F3EEE8;
        --muted: #A5B5AE;
        --text: var(--ink);
        --sub: var(--muted);
        --line: #27443C;
        --border: var(--line);
        --iot: #5FB39A;
        --pred: #86C9B4;
        --free: #48D597;
        --green: var(--free);
        --busy: #F07A6E;
        --shadow: rgba(0,0,0,.55);
        --font-display: 'Sora', system-ui, sans-serif;
        --font-body: 'Manrope', system-ui, sans-serif;
        --font-mono: 'JetBrains Mono', ui-monospace, monospace;
        --pl1: #F3EEE8;
        --pr1: #2F6B5B;
    }

    :root[data-theme="light"], :root[data-pal="green"][data-theme="light"] {
        --bg: #F3EEE8; --surface: #FBF8F4; --ink: #16302A; --muted: #5F716B; --line: #DCD4C8;
        --iot: #2F6B5B; --pred: #245647; --free: #1F8F5F; --busy: #C4453A; --shadow: rgba(22,48,42,.22);
        --pl1: #F8F4EE; --pr1: #37785F; color-scheme: light;
    }
    :root[data-theme="dark"], :root[data-pal="green"][data-theme="dark"] {
        --bg: #0F1F1B; --surface: #16302A; --ink: #F3EEE8; --muted: #A5B5AE; --line: #27443C;
        --iot: #5FB39A; --pred: #86C9B4; --free: #48D597; --busy: #F07A6E; --shadow: rgba(0,0,0,.55);
        --pl1: #F3EEE8; --pr1: #2F6B5B; color-scheme: dark;
    }
    :root[data-pal="lavender"] {
        --bg: #F3EEFB; --surface: #FBF8FF; --ink: #2A1B4A; --muted: #6B5E8A; --line: #DDD2EE;
        --iot: #8057CC; --pred: #5E3AA6; --free: #8751C9; --busy: #C4453A; --shadow: rgba(42,27,74,.2);
        --pl1: #E9DFF8; --pr1: #AB84DE; color-scheme: light;
    }
    :root[data-pal="lavender"][data-theme="dark"] {
        --bg: #17102A; --surface: #211840; --ink: #EFE7FB; --muted: #B3A6D1; --line: #35295C;
        --iot: #B28EF0; --pred: #CDB1F7; --free: #48D597; --busy: #F07A6E; --shadow: rgba(0,0,0,.55);
        --pl1: #D9C8F0; --pr1: #A57EDB; color-scheme: dark;
    }
    :root[data-pal="pink"] {
        --bg: #FDF1F5; --surface: #FFF9FB; --ink: #4A0F27; --muted: #8A5A6C; --line: #F1D3DE;
        --iot: #B8124D; --pred: #8E0E3C; --free: #C92065; --busy: #C4453A; --shadow: rgba(74,15,39,.2);
        --pl1: #FDE3EC; --pr1: #C21A55; color-scheme: light;
    }
    :root[data-pal="pink"][data-theme="dark"] {
        --bg: #240A15; --surface: #331221; --ink: #FDE9F0; --muted: #D2A3B6; --line: #5A2339;
        --iot: #F0679B; --pred: #F7A1BF; --free: #48D597; --busy: #F59A8E; --shadow: rgba(0,0,0,.55);
        --pl1: #F9C8DA; --pr1: #B8124D; color-scheme: dark;
    }
    :root[data-pal="blue"] {
        --bg: #F5FAFD; --surface: #FFFFFF; --ink: #0B3350; --muted: #52718A; --line: #D5E4EE;
        --iot: #1478B5; --pred: #0F5C8E; --free: #0284C7; --busy: #C4453A; --shadow: rgba(11,51,80,.2);
        --pl1: #FFFFFF; --pr1: #1B86C6; color-scheme: light;
    }
    :root[data-pal="blue"][data-theme="dark"] {
        --bg: #07202F; --surface: #0D3047; --ink: #EAF5FB; --muted: #9DBBCD; --line: #1D4A66;
        --iot: #3FA9E8; --pred: #7CC6F0; --free: #48D597; --busy: #F07A6E; --shadow: rgba(0,0,0,.55);
        --pl1: #FFFFFF; --pr1: #1478B5; color-scheme: dark;
    }

    html {
        scroll-behavior: smooth !important;
        scrollbar-width: none !important;
        -ms-overflow-style: none !important;
    }

    html, body, #root, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMainBlockContainer"], .block-container, * {
        scrollbar-width: none !important;
        -ms-overflow-style: none !important;
    }

    *::-webkit-scrollbar,
    ::-webkit-scrollbar,
    *::-webkit-scrollbar-thumb,
    *::-webkit-scrollbar-track {
        display: none !important;
        width: 0px !important;
        height: 0px !important;
        background: transparent !important;
    }

    /* Completely hide Streamlit default sidebar and collapse button */
    [data-testid="stSidebar"], [data-testid="collapsedControl"] {
        display: none !important;
    }

    html, body, [class*="css"] {
        font-family: var(--font-body);
        color: var(--ink);
    }

    .main .block-container {
        max-width: 1260px !important;
        padding: 96px 24px 80px 24px !important;
    }

    /* ======================================================== */
    /* PARKSENSE EXACT AMBIENT BACKGROUND & DRIFTING BLURRED ORBS */
    /* ======================================================== */
    .stApp {
        background: radial-gradient(900px 520px at 88% 4%, color-mix(in srgb, var(--pred) 20%, transparent), transparent 70%),
                    radial-gradient(760px 520px at 4% 96%, color-mix(in srgb, var(--iot) 20%, transparent), transparent 70%),
                    var(--bg) !important;
        background-attachment: fixed !important;
        color: var(--ink);
    }

    .stApp::before,
    .stApp::after {
        content: "";
        position: fixed;
        width: 48vmax;
        height: 48vmax;
        border-radius: 50%;
        filter: blur(80px);
        opacity: 0.22;
        pointer-events: none;
        z-index: 0;
        will-change: transform;
    }

    .stApp::before {
        background: var(--pred);
        top: -20vmax;
        right: -14vmax;
        animation: parkDrift1 26s ease-in-out infinite alternate;
    }

    .stApp::after {
        background: var(--iot);
        bottom: -24vmax;
        left: -16vmax;
        animation: parkDrift2 30s ease-in-out infinite alternate;
    }

    @keyframes parkDrift1 {
        to { transform: translate(-6vmax, 6vmax) scale(1.1); }
    }

    @keyframes parkDrift2 {
        to { transform: translate(8vmax, -5vmax) scale(0.92); }
    }

    /* Calm smooth theme transition from ParkSense */
    ::view-transition-old(root), ::view-transition-new(root) {
        animation-duration: .85s;
        animation-timing-function: cubic-bezier(.2, .8, .2, 1);
    }
    .themeanim, .themeanim *, .themeanim .stApp, .themeanim .story-card-vertical, .themeanim .park-fixed-header {
        transition: background-color .8s cubic-bezier(.2, .8, .2, 1),
                    background .8s cubic-bezier(.2, .8, .2, 1),
                    color .8s cubic-bezier(.2, .8, .2, 1),
                    border-color .8s cubic-bezier(.2, .8, .2, 1),
                    fill .8s cubic-bezier(.2, .8, .2, 1),
                    stroke .8s cubic-bezier(.2, .8, .2, 1),
                    box-shadow .8s cubic-bezier(.2, .8, .2, 1) !important;
    }

    /* ======================================================== */
    /* TOP HEADER SCROLL CURTAIN: Limits scrolling text at the bottom of the float bar */
    /* ======================================================== */
    .park-header-curtain {
        position: fixed;
        top: 0;
        left: 0;
        right: 0;
        height: 76px;
        z-index: 999990;
        pointer-events: none;
        background: radial-gradient(900px 520px at 88% 4%, color-mix(in srgb, var(--pred) 20%, transparent), transparent 70%),
                    radial-gradient(760px 520px at 4% 96%, color-mix(in srgb, var(--iot) 20%, transparent), transparent 70%),
                    var(--bg) !important;
        background-attachment: fixed !important;
        mask-image: linear-gradient(to bottom, black 0px, black 52px, transparent 76px);
        -webkit-mask-image: linear-gradient(to bottom, black 0px, black 52px, transparent 76px);
        transition: background 0.8s cubic-bezier(0.2, 0.8, 0.2, 1);
    }

    #story-section, #map-3d-section, #analytics-section, .section-banner-title {
        scroll-margin-top: 88px !important;
    }

    /* ======================================================== */
    /* PARKSENSE EXACT FLOATING FIXED TOP NAVBAR */
    /* ======================================================== */
    .park-fixed-header {
        position: fixed;
        top: 14px;
        left: 50%;
        transform: translateX(-50%);
        width: min(1520px, calc(100% - 36px));
        z-index: 999999;
        background: color-mix(in srgb, var(--surface) 86%, transparent);
        backdrop-filter: blur(18px);
        -webkit-backdrop-filter: blur(18px);
        border: 1px solid var(--line);
        border-radius: 22px;
        box-shadow: 0 16px 36px -12px var(--shadow), 0 0 0 1px rgba(255, 255, 255, 0.05);
        transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
    }

    .park-nav-inner {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 11px 30px;
        width: 100%;
        gap: 20px;
    }

    .park-brand {
        display: flex;
        align-items: center;
        gap: 10px;
        text-decoration: none !important;
        color: var(--ink) !important;
        cursor: pointer;
    }

    .park-brand-icon {
        width: 28px;
        height: 28px;
        border-radius: 8px;
        background: var(--pr1, #2F6B5B);
        color: #FFFFFF;
        display: grid;
        place-items: center;
        font-family: var(--font-display);
        font-weight: 700;
        font-size: 0.9rem;
        box-shadow: 0 4px 10px color-mix(in srgb, var(--pr1, #2F6B5B) 35%, transparent);
        transition: background .4s ease;
    }

    .park-brand-name {
        font-family: var(--font-display);
        font-weight: 700;
        font-size: 1.05rem;
        letter-spacing: -0.015em;
        color: var(--ink);
    }

    .park-nav-links {
        display: flex;
        align-items: center;
        gap: 4px;
    }

    .park-nav-link {
        text-decoration: none !important;
        color: var(--muted) !important;
        font-family: var(--font-body);
        font-weight: 600;
        font-size: 0.88rem;
        padding: 6px 14px;
        border-radius: 999px;
        transition: color 0.2s, background 0.2s;
    }

    .park-nav-link:hover {
        color: var(--ink) !important;
        background: color-mix(in srgb, var(--surface) 80%, transparent);
    }

    /* Right Palette & Pop-out Tray Mechanism */
    .park-header-right {
        display: flex;
        align-items: center;
        gap: 12px;
    }

    .pal {
        position: relative;
        display: flex;
        align-items: center;
    }

    .palbtn {
        width: 36px;
        height: 36px;
        border-radius: 10px;
        border: 1px solid var(--line);
        padding: 0;
        background: linear-gradient(135deg, var(--pl1, #F3EEE8) 50%, var(--pr1, #2F6B5B) 50%);
        cursor: pointer;
        transition: transform .4s cubic-bezier(.2,.8,.2,1), box-shadow .3s;
        box-shadow: 0 4px 12px rgba(0,0,0,0.1);
    }

    .palbtn:hover {
        transform: rotate(8deg) scale(1.07);
    }

    .pal.open .palbtn {
        box-shadow: 0 0 0 3px color-mix(in srgb, var(--free) 40%, transparent);
        transform: scale(1.04);
    }

    /* Pop-out Swatch Tray (Smooth drawer popping out to the left) */
    .palrow {
        position: absolute;
        right: calc(100% + 10px);
        top: 50%;
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 5px 10px;
        border-radius: 999px;
        background: color-mix(in srgb, var(--surface) 92%, transparent);
        backdrop-filter: blur(16px);
        -webkit-backdrop-filter: blur(16px);
        border: 1px solid var(--line);
        box-shadow: 0 16px 32px -16px var(--shadow);
        opacity: 0;
        visibility: hidden;
        transform: translateY(-50%) translateX(14px) scale(.96);
        transition: opacity .35s ease, visibility .35s, transform .5s cubic-bezier(.2,.8,.2,1);
        pointer-events: none;
        z-index: 1000;
    }

    .pal.open .palrow {
        opacity: 1;
        visibility: visible;
        transform: translateY(-50%) translateX(0) scale(1);
        pointer-events: auto;
    }

    .sw {
        width: 25px;
        height: 25px;
        border-radius: 50%;
        border: 0;
        padding: 0;
        background: linear-gradient(90deg, var(--a) 50%, var(--b) 50%);
        box-shadow: inset 0 0 0 1px rgba(0,0,0,.18);
        opacity: 0;
        transform: scale(.55);
        transition: transform .5s cubic-bezier(.2,.9,.3,1.3), opacity .35s ease, box-shadow .3s;
        transition-delay: calc(var(--i) * 55ms);
        cursor: pointer;
    }

    .pal.open .sw {
        opacity: 1;
        transform: none;
    }

    .pal.open .sw:hover {
        transform: scale(1.22);
        transition-delay: 0s;
    }

    .sw.on {
        box-shadow: inset 0 0 0 1px rgba(0,0,0,.18), 0 0 0 2px var(--surface), 0 0 0 4px var(--free);
    }

    .theme-btn {
        width: 36px;
        height: 36px;
        border-radius: 50%;
        border: 1px solid var(--line);
        background: var(--surface);
        color: var(--ink);
        display: grid;
        place-items: center;
        font-size: 1.05rem;
        cursor: pointer;
        transition: transform .25s ease, background .25s ease, border-color .25s ease;
    }

    .theme-btn:hover {
        transform: scale(1.12);
        border-color: var(--free);
    }

    /* ======================================================== */
    /* STORY SECTION (Asymmetric 2-Column ParkSense Layout)     */
    /* ======================================================== */
    .story-section {
        padding: 24px 0 40px 0;
        position: relative;
    }

    .story-split-layout {
        display: grid;
        grid-template-columns: 1.05fr 0.95fr;
        gap: 52px;
        align-items: center;
        margin-bottom: 32px;
        min-height: 480px;
    }

    @media (max-width: 960px) {
        .story-split-layout {
            grid-template-columns: 1fr;
            gap: 28px;
            min-height: auto;
        }
    }

    .story-hero-side {
        display: flex;
        flex-direction: column;
        justify-content: center;
        padding: 38px 0 24px 0;
    }

    .hero-badge {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        font-family: var(--font-mono);
        font-size: 0.72rem;
        font-weight: 600;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        padding: 6px 14px;
        border-radius: 999px;
        background: color-mix(in srgb, var(--free) 12%, transparent);
        color: var(--free);
        border: 1px solid color-mix(in srgb, var(--free) 24%, transparent);
        margin-bottom: 18px;
        width: fit-content;
    }
    .hero-badge::before {
        content: "";
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: var(--free);
        animation: heroPulse 1.8s ease-in-out infinite;
    }
    @keyframes heroPulse {
        0%, 100% { opacity: 1; transform: scale(1); }
        50% { opacity: 0.4; transform: scale(0.85); }
    }

    .hero-main-title {
        font-family: var(--font-display);
        font-size: clamp(2.3rem, 4.4vw, 3.6rem);
        font-weight: 700;
        color: var(--ink);
        letter-spacing: -0.03em;
        line-height: 1.12;
        margin: 0 0 18px 0;
        text-wrap: balance;
    }

    .hero-main-title em {
        font-style: normal;
        background: linear-gradient(100deg, var(--free), var(--pr1));
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }

    .hero-lead {
        font-family: var(--font-body);
        font-size: 1.05rem;
        color: var(--muted);
        line-height: 1.7;
        margin: 0 0 24px 0;
    }

    .story-key-tags {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 6px;
    }

    .story-key-tags span {
        font-family: var(--font-body);
        font-weight: 600;
        font-size: 0.84rem;
        padding: 7px 14px;
        border-radius: 999px;
        background: color-mix(in srgb, var(--surface) 80%, transparent);
        border: 1px solid var(--line);
        color: var(--ink);
        transition: transform 0.2s ease, border-color 0.2s ease;
    }
    .story-key-tags span:hover {
        transform: translateY(-2px);
        border-color: var(--free);
    }

    /* Stacked Sequence Step Cards Container (Right Side) */
    .story-steps-container {
        display: flex;
        flex-direction: column;
        gap: 10px;
        min-width: 0;
        position: relative;
    }

    .story-steps-nav {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 0 4px;
        margin-bottom: 2px;
    }

    .steps-nav-title {
        font-family: var(--font-mono);
        font-size: 0.68rem;
        font-weight: 700;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        color: var(--muted);
    }

    .steps-nav-pills {
        display: flex;
        align-items: center;
        gap: 6px;
    }

    .step-pill {
        font-family: var(--font-mono);
        font-size: 0.72rem;
        font-weight: 600;
        padding: 4px 11px;
        border-radius: 999px;
        background: color-mix(in srgb, var(--surface) 60%, transparent);
        border: 1px solid var(--line);
        color: var(--muted);
        cursor: pointer;
        transition: all 0.2s ease;
    }

    .step-pill:hover, .step-pill.on {
        background: color-mix(in srgb, var(--free) 15%, var(--surface));
        border-color: var(--free);
        color: var(--free);
    }

    .story-steps-side {
        display: flex;
        flex-direction: column;
        gap: 0px !important;
        min-width: 0;
        height: 285px;
        max-height: 285px;
        overflow-y: auto;
        overflow-x: hidden;
        scroll-snap-type: y mandatory;
        scroll-behavior: smooth;
        padding: 0;
        scrollbar-width: none !important;
        -ms-overflow-style: none !important;
    }

    .story-steps-side::-webkit-scrollbar {
        display: none !important;
        width: 0px !important;
        height: 0px !important;
        background: transparent !important;
    }

    .story-step-card {
        scroll-snap-align: start;
        scroll-snap-stop: always;
        flex: 0 0 285px;
        height: 285px;
        min-height: 285px;
        max-height: 285px;
        box-sizing: border-box;
        display: grid;
        grid-template-columns: auto 1fr;
        gap: 18px;
        align-items: center;
        padding: 22px 26px;
        border-radius: 20px;
        background: color-mix(in srgb, var(--surface) 72%, transparent);
        backdrop-filter: blur(18px) saturate(1.15);
        -webkit-backdrop-filter: blur(18px) saturate(1.15);
        border: 1px solid var(--line);
        box-shadow: none !important;
        margin: 0 !important;
        transition: border-color 0.28s ease, background 0.28s ease;
    }

    .story-step-card:hover {
        border-color: color-mix(in srgb, var(--free) 50%, var(--line));
    }

    .step-num {
        width: 44px;
        height: 44px;
        border-radius: 13px;
        display: grid;
        place-items: center;
        font-family: var(--font-mono);
        font-weight: 600;
        font-size: 0.95rem;
        background: color-mix(in srgb, var(--free) 15%, transparent);
        color: var(--free);
        border: 1px solid color-mix(in srgb, var(--free) 28%, transparent);
        flex-shrink: 0;
        margin-top: 2px;
    }

    .step-body {
        min-width: 0;
    }

    .step-badge {
        font-family: var(--font-mono);
        font-size: 0.68rem;
        font-weight: 600;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: var(--free);
        display: block;
        margin-bottom: 4px;
    }

    .step-body h3 {
        font-family: var(--font-display);
        font-size: 1.15rem;
        font-weight: 700;
        color: var(--ink);
        letter-spacing: -0.015em;
        line-height: 1.25;
        margin: 0 0 6px 0;
    }

    .step-body p {
        font-family: var(--font-body);
        font-size: 0.88rem;
        color: var(--muted);
        line-height: 1.62;
        margin: 0;
    }

    .step-micro-tags {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        margin-top: 10px;
    }

    .step-micro-tag {
        font-family: var(--font-mono);
        font-size: 0.66rem;
        padding: 3px 8px;
        border-radius: 6px;
        background: color-mix(in srgb, var(--surface) 90%, transparent);
        border: 1px solid var(--line);
        color: var(--muted);
    }

    /* Key Impact Stats Bar below pillars (like ParkSense .feats) */
    .impact-feats {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 16px;
        margin-top: 24px;
    }

    @media (max-width: 900px) {
        .impact-feats {
            grid-template-columns: repeat(2, 1fr);
        }
    }

    .impact-feat {
        padding: 18px 20px;
        border-radius: 18px;
        border: 1px solid var(--line);
        background: color-mix(in srgb, var(--surface) 65%, transparent);
        backdrop-filter: blur(14px);
        transition: transform 0.25s ease, border-color 0.25s ease;
    }

    .impact-feat:hover {
        transform: translateY(-2px);
        border-color: color-mix(in srgb, var(--free) 40%, var(--line));
    }

    .impact-feat b {
        font-family: var(--font-display);
        font-size: 1.15rem;
        font-weight: 700;
        display: block;
        color: var(--ink);
        letter-spacing: -0.015em;
        margin-bottom: 2px;
    }

    .impact-feat span {
        color: var(--muted);
        font-size: 0.82rem;
        line-height: 1.4;
    }

    /* ParkSense Smooth Skip Prompt below Impact Feats */
    .park-skip-wrap {
        display: flex;
        justify-content: center;
        align-items: center;
        margin-top: 28px;
        margin-bottom: 4px;
    }

    .park-skip-pill {
        display: inline-flex;
        align-items: center;
        gap: 9px;
        padding: 9px 22px;
        border-radius: 999px;
        background: color-mix(in srgb, var(--surface) 75%, transparent);
        backdrop-filter: blur(18px);
        -webkit-backdrop-filter: blur(18px);
        border: 1px solid var(--line);
        color: var(--ink);
        font-family: var(--font-display);
        font-size: 0.82rem;
        font-weight: 600;
        letter-spacing: -0.01em;
        text-decoration: none !important;
        box-shadow: 0 8px 24px -8px var(--shadow);
        cursor: pointer;
        transition: transform 0.24s cubic-bezier(0.16, 1, 0.3, 1),
                    border-color 0.24s ease,
                    background 0.24s ease,
                    color 0.24s ease,
                    box-shadow 0.24s ease;
    }

    .park-skip-pill:hover {
        transform: translateY(-2px);
        border-color: var(--free);
        color: var(--free);
        background: color-mix(in srgb, var(--surface) 90%, transparent);
        box-shadow: 0 12px 28px -6px color-mix(in srgb, var(--free) 35%, transparent);
    }

    .park-skip-pill svg {
        transition: transform 0.25s ease;
        stroke: currentColor;
    }

    .park-skip-pill:hover svg {
        transform: translateY(3px);
    }

    #map-3d-section {
        scroll-margin-top: 84px;
    }

    /* Floating Navigation Dots on right edge with smooth scaling */
    .park-dots {
        position: fixed;
        right: 18px;
        top: 50%;
        transform: translateY(-50%);
        z-index: 999998;
        display: flex;
        flex-direction: column;
        gap: 12px;
        background: color-mix(in srgb, var(--surface) 84%, transparent);
        backdrop-filter: blur(16px);
        -webkit-backdrop-filter: blur(16px);
        padding: 12px 8px;
        border-radius: 999px;
        border: 1px solid var(--line);
        box-shadow: 0 12px 28px -10px var(--shadow);
        transition: opacity 0.3s ease, border-color 0.3s ease;
    }
    .park-dots:hover {
        border-color: color-mix(in srgb, var(--free) 40%, var(--line));
    }
    .pdot {
        width: 10px;
        height: 10px;
        border-radius: 50%;
        border: none;
        padding: 0;
        background: var(--line);
        cursor: pointer;
        transition: transform 0.3s cubic-bezier(0.2, 0.8, 0.2, 1),
                    background 0.3s ease,
                    box-shadow 0.3s ease !important;
        display: block;
    }
    .pdot:hover {
        background: var(--ink);
        transform: scale(1.3);
    }
    .pdot.on {
        background: var(--free) !important;
        transform: scale(1.6) !important;
        box-shadow: 0 0 10px var(--free) !important;
    }
    @media (max-width: 900px) {
        .park-dots {
            display: none !important;
        }
    }

    /* Section Header Title */
    .section-banner-title {
        font-family: var(--font-display);
        font-size: 1.35rem;
        font-weight: 700;
        color: var(--ink);
        letter-spacing: -0.02em;
        display: flex;
        align-items: center;
        gap: 12px;
        margin: 44px 0 20px 0;
    }
    .section-banner-title::after {
        content: '';
        flex: 1;
        height: 1px;
        background: var(--line);
    }

    /* Minimal Glowing Loading Bar below 3D Map */
    .dv-live-loader {
        width: 100%;
        max-width: 960px;
        margin: 14px auto 18px auto;
        padding: 12px 18px;
        background: color-mix(in srgb, var(--surface) 92%, transparent);
        backdrop-filter: blur(16px);
        -webkit-backdrop-filter: blur(16px);
        border: 1px solid var(--line);
        border-radius: 14px;
        box-shadow: none !important;
        animation: fadeInLoader 0.3s ease;
    }
    .dv-loader-track {
        width: 100%;
        height: 4px;
        border-radius: 999px;
        background: color-mix(in srgb, var(--line) 70%, transparent);
        overflow: hidden;
        position: relative;
    }
    .dv-loader-bar {
        position: absolute;
        top: 0;
        left: 0;
        width: 35%;
        height: 100%;
        background: linear-gradient(90deg, transparent, var(--free), var(--pr1), transparent);
        border-radius: 999px;
        animation: dvLoaderScan 1.2s cubic-bezier(0.4, 0, 0.2, 1) infinite;
    }
    .dv-loader-label {
        display: flex;
        align-items: center;
        gap: 10px;
        margin-top: 10px;
    }
    .dv-loader-pulse {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: var(--free);
        box-shadow: 0 0 10px var(--free);
        animation: dvPulseDot 1.4s infinite;
    }
    .dv-loader-text {
        font-family: var(--font-mono);
        font-size: 11.5px;
        font-weight: 600;
        color: var(--ink);
        letter-spacing: 0.02em;
    }
    @keyframes dvLoaderScan {
        0% { transform: translateX(-100%); }
        100% { transform: translateX(350%); }
    }
    @keyframes dvPulseDot {
        0%, 100% { opacity: 1; transform: scale(1); }
        50% { opacity: 0.3; transform: scale(1.3); }
    }
    @keyframes fadeInLoader {
        from { opacity: 0; transform: translateY(-4px); }
        to { opacity: 1; transform: translateY(0); }
    }

    /* Interactive Control Card (ParkSense Glass Styling) */
    div[data-testid="stVerticalBlockBorderWrapper"],
    .control-strip {
        background: color-mix(in srgb, var(--surface) 84%, transparent) !important;
        backdrop-filter: blur(18px) !important;
        -webkit-backdrop-filter: blur(18px) !important;
        border: 1px solid var(--line) !important;
        border-radius: 20px !important;
        padding: 16px 22px !important;
        margin-bottom: 20px !important;
        box-shadow: 0 12px 28px -10px var(--shadow) !important;
        color: var(--ink) !important;
    }

    /* Universal Widget Label Contrast across Light & Dark modes */
    label[data-testid="stWidgetLabel"],
    [data-testid="stWidgetLabel"] label,
    [data-testid="stWidgetLabel"] p,
    .stSelectbox label,
    .stNumberInput label {
        color: var(--ink) !important;
        font-family: var(--font-body) !important;
        font-weight: 600 !important;
        font-size: 0.88rem !important;
        margin-bottom: 6px !important;
    }

    /* Selectbox (React-Aria & BaseWeb) */
    [data-testid="stSelectbox"] div[data-rac][role="group"],
    [data-testid="stSelectbox"] .react-aria-ComboBox > div,
    [data-testid="stSelectbox"] [data-baseweb="select"],
    [data-testid="stSelectbox"] [data-baseweb="select"] > div,
    [data-testid="stSelectbox"] [data-baseweb="select"] div {
        background-color: var(--surface) !important;
        border: 1px solid var(--line) !important;
        color: var(--ink) !important;
        border-radius: 14px !important;
        min-height: 44px !important;
        transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
    }
    [data-testid="stSelectbox"] div[data-rac][role="group"]:hover,
    [data-testid="stSelectbox"] div[data-rac][role="group"]:focus-within,
    [data-testid="stSelectbox"] [data-baseweb="select"]:hover,
    [data-testid="stSelectbox"] [data-baseweb="select"]:focus-within {
        border-color: var(--free) !important;
        box-shadow: 0 0 0 2px color-mix(in srgb, var(--free) 22%, transparent) !important;
    }
    [data-testid="stSelectbox"] input,
    [data-testid="stSelectbox"] [role="combobox"] {
        background-color: transparent !important;
        color: var(--ink) !important;
        font-family: var(--font-body) !important;
        font-weight: 600 !important;
        font-size: 0.92rem !important;
    }
    [data-testid="stSelectbox"] [data-baseweb="select"] button,
    [data-testid="stSelectbox"] [data-baseweb="select"] svg {
        color: var(--ink) !important;
        fill: var(--ink) !important;
    }
    [data-testid="stTooltipIcon"] button,
    [data-testid="stTooltipHoverTarget"] button {
        background: transparent !important;
        color: var(--muted) !important;
    }
    [data-testid="stTooltipIcon"] svg,
    [data-testid="stTooltipHoverTarget"] svg {
        fill: none !important;
        stroke: var(--muted) !important;
        color: var(--muted) !important;
    }

    /* Selectbox Popover Dropdown */
    div[data-rac][role="listbox"],
    [data-testid="stSelectbox"] [role="listbox"],
    div[data-baseweb="popover"],
    ul[data-baseweb="menu"] {
        background-color: var(--surface) !important;
        border: 1px solid var(--line) !important;
        border-radius: 14px !important;
        color: var(--ink) !important;
        box-shadow: 0 16px 36px -12px var(--shadow) !important;
    }
    div[data-rac][role="option"],
    li[data-baseweb="menu-item"] {
        color: var(--ink) !important;
        background-color: transparent !important;
        font-family: var(--font-body) !important;
    }
    div[data-rac][role="option"]:hover,
    div[data-rac][role="option"][data-selected="true"],
    li[data-baseweb="menu-item"]:hover {
        background-color: color-mix(in srgb, var(--free) 16%, var(--surface)) !important;
        color: var(--free) !important;
    }

    /* Number Input (React-Aria & BaseWeb) */
    [data-testid="stNumberInput"] div[data-testid="stNumberInputContainer"],
    [data-testid="stNumberInput"] div[data-rac][role="group"],
    [data-testid="stNumberInput"] div[data-baseweb="input"],
    [data-testid="stNumberInput"] div[data-baseweb="input"] > div {
        background-color: var(--surface) !important;
        border: 1px solid var(--line) !important;
        color: var(--ink) !important;
        border-radius: 14px !important;
        min-height: 44px !important;
        font-family: var(--font-mono) !important;
        transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
    }
    [data-testid="stNumberInput"] div[data-testid="stNumberInputContainer"]:hover,
    [data-testid="stNumberInput"] div[data-testid="stNumberInputContainer"]:focus-within,
    [data-testid="stNumberInput"] div[data-baseweb="input"]:hover,
    [data-testid="stNumberInput"] div[data-baseweb="input"]:focus-within {
        border-color: var(--free) !important;
        box-shadow: 0 0 0 2px color-mix(in srgb, var(--free) 22%, transparent) !important;
    }
    [data-testid="stNumberInput"] input[data-testid="stNumberInputField"],
    [data-testid="stNumberInput"] input {
        background-color: transparent !important;
        color: var(--ink) !important;
        font-family: var(--font-mono) !important;
        font-weight: 600 !important;
        font-size: 0.95rem !important;
    }
    [data-testid="stNumberInput"] button {
        background-color: color-mix(in srgb, var(--surface) 60%, transparent) !important;
        color: var(--ink) !important;
        fill: var(--ink) !important;
        border: none !important;
        transition: background 0.2s ease, color 0.2s ease !important;
    }
    [data-testid="stNumberInput"] button:hover {
        background-color: color-mix(in srgb, var(--free) 20%, var(--surface)) !important;
        color: var(--free) !important;
    }
    [data-testid="stNumberInput"] button svg {
        fill: var(--ink) !important;
        stroke: var(--ink) !important;
    }

    /* Tabs (React-Aria & BaseWeb) - High Contrast & ParkSense Styling */
    div[data-testid="stTabs"] [role="tablist"] {
        border-bottom: 1px solid var(--line) !important;
        gap: 8px !important;
        padding-bottom: 2px !important;
    }
    div[data-testid="stTabs"] div[data-testid="stTab"],
    div[data-testid="stTabs"] button[data-baseweb="tab"],
    div[data-testid="stTabs"] [role="tab"] {
        color: var(--ink) !important;
        opacity: 0.76 !important;
        font-family: var(--font-body) !important;
        font-weight: 600 !important;
        font-size: 0.95rem !important;
        padding: 10px 18px !important;
        border-radius: 12px 12px 0 0 !important;
        background: transparent !important;
        border: none !important;
        border-bottom: 2px solid transparent !important;
        transition: all 0.22s cubic-bezier(0.2, 0.8, 0.2, 1) !important;
        cursor: pointer !important;
    }
    div[data-testid="stTabs"] div[data-testid="stTab"] p,
    div[data-testid="stTabs"] div[data-testid="stTab"] div,
    div[data-testid="stTabs"] button[data-baseweb="tab"] p,
    div[data-testid="stTabs"] [role="tab"] p {
        color: inherit !important;
        font-weight: inherit !important;
        font-size: inherit !important;
    }
    div[data-testid="stTabs"] div[data-testid="stTab"]:hover,
    div[data-testid="stTabs"] button[data-baseweb="tab"]:hover,
    div[data-testid="stTabs"] [role="tab"]:hover {
        opacity: 1 !important;
        color: var(--ink) !important;
        background: color-mix(in srgb, var(--surface) 60%, transparent) !important;
    }
    div[data-testid="stTabs"] div[data-testid="stTab"][aria-selected="true"],
    div[data-testid="stTabs"] div[data-testid="stTab"][data-selected="true"],
    div[data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"] {
        opacity: 1 !important;
        color: var(--free) !important;
        font-weight: 700 !important;
        border-bottom: 2px solid var(--free) !important;
        background: color-mix(in srgb, var(--surface) 80%, transparent) !important;
    }
    div[data-testid="stTabs"] div[data-testid="stTab"][aria-selected="true"] p,
    div[data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"] p {
        color: var(--free) !important;
        font-weight: 700 !important;
    }
    div[data-testid="stTabs"] .react-aria-SelectionIndicator,
    div[data-testid="stTabs"] [data-baseweb="tab-highlight"] {
        background-color: var(--free) !important;
        height: 2.5px !important;
        border-radius: 2px !important;
    }

    /* ========================================================
       UNIVERSAL LIGHT / DARK CONTRAST OVERRIDES (STREAMLIT + PLOTLY)
       ======================================================== */

    /* Radio buttons (e.g. 3D Map Period Selector) */
    [data-testid="stRadio"] label,
    [data-testid="stRadio"] p,
    [data-testid="stRadio"] span,
    [data-testid="stCheckbox"] label,
    [data-testid="stCheckbox"] p,
    [data-testid="stToggle"] label,
    [data-testid="stToggle"] p {
        color: var(--ink) !important;
    }
    [data-testid="stRadio"] div[role="radiogroup"] > label {
        background: color-mix(in srgb, var(--surface) 72%, transparent) !important;
        border: 1px solid var(--line) !important;
        border-radius: 999px !important;
        padding: 4px 12px !important;
        transition: border-color 0.2s ease, background 0.2s ease !important;
    }
    [data-testid="stRadio"] div[role="radiogroup"] > label:hover {
        border-color: var(--free) !important;
    }

    /* Native Captions, Markdown text, Headers, Metrics */
    [data-testid="stCaptionContainer"],
    [data-testid="stCaptionContainer"] p,
    .stCaption {
        color: var(--muted) !important;
    }
    [data-testid="stMarkdownContainer"] h1,
    [data-testid="stMarkdownContainer"] h2,
    [data-testid="stMarkdownContainer"] h3,
    [data-testid="stMarkdownContainer"] h4,
    [data-testid="stMarkdownContainer"] li {
        color: var(--ink);
    }
    [data-testid="stMetric"] {
        background: color-mix(in srgb, var(--surface) 78%, transparent) !important;
        border: 1px solid var(--line) !important;
        border-radius: 14px !important;
        padding: 12px 16px !important;
    }
    [data-testid="stMetricLabel"] *,
    [data-testid="stMetricLabel"] p {
        color: var(--muted) !important;
    }
    [data-testid="stMetricValue"] *,
    [data-testid="stMetricValue"] div {
        color: var(--ink) !important;
    }

    /* Expanders, JSON Viewers, Code & Text Inputs */
    [data-testid="stExpander"],
    [data-testid="stExpander"] details {
        background: color-mix(in srgb, var(--surface) 92%, transparent) !important;
        border: 1px solid var(--line) !important;
        border-radius: 14px !important;
        color: var(--ink) !important;
        overflow: hidden !important;
    }
    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] details > summary,
    [data-testid="stExpander"] details > summary:hover,
    [data-testid="stExpander"] details > summary:focus {
        background: color-mix(in srgb, var(--surface) 96%, transparent) !important;
        color: var(--ink) !important;
    }
    [data-testid="stExpander"] summary p,
    [data-testid="stExpander"] summary span,
    [data-testid="stExpander"] summary svg,
    [data-testid="stExpander"] [data-testid="stMarkdownContainer"],
    [data-testid="stExpander"] [data-testid="stExpanderToggleIcon"] {
        color: var(--ink) !important;
        fill: var(--ink) !important;
    }
    [data-testid="stExpander"] [data-testid="stExpanderDetails"] {
        background: var(--surface) !important;
        color: var(--ink) !important;
        border-top: 1px solid var(--line) !important;
    }
    [data-testid="stJson"],
    [data-testid="stJson"] > div,
    [data-testid="stCode"],
    [data-testid="stCode"] pre,
    [data-testid="stCode"] code {
        background: var(--surface) !important;
        color: var(--ink) !important;
        border-radius: 10px !important;
    }
    :root[data-theme="light"] [data-testid="stJson"] div,
    :root[data-theme="light"] [data-testid="stJson"] pre {
        background: transparent !important;
        background-color: transparent !important;
    }
    :root[data-theme="light"] [data-testid="stJson"] * {
        color: var(--ink) !important;
    }
    :root[data-theme="light"] [data-testid="stJson"] .string-value,
    :root[data-theme="light"] [data-testid="stJson"] [class*="string"] {
        color: var(--iot) !important;
    }
    :root[data-theme="light"] [data-testid="stJson"] .variable-value span {
        color: var(--pred) !important;
    }
    [data-testid="stTextInput"] input,
    [data-testid="stTextArea"] textarea {
        background-color: var(--surface) !important;
        color: var(--ink) !important;
        border: 1px solid var(--line) !important;
        border-radius: 12px !important;
    }
    [data-testid="stTextInput"] input::placeholder,
    [data-testid="stTextArea"] textarea::placeholder {
        color: var(--muted) !important;
        opacity: 0.85 !important;
    }

    /* Alerts & Notifications */
    [data-testid="stAlert"] {
        background: color-mix(in srgb, var(--surface) 90%, transparent) !important;
        border: 1px solid var(--line) !important;
        color: var(--ink) !important;
        border-radius: 14px !important;
    }
    [data-testid="stAlert"] p,
    [data-testid="stAlert"] div {
        color: var(--ink) !important;
    }

    /* Tables & Dataframes */
    [data-testid="stTable"] table {
        background: color-mix(in srgb, var(--surface) 88%, transparent) !important;
        color: var(--ink) !important;
        border: 1px solid var(--line) !important;
    }
    [data-testid="stTable"] th {
        background: color-mix(in srgb, var(--bg) 88%, transparent) !important;
        color: var(--muted) !important;
        border-color: var(--line) !important;
    }
    [data-testid="stTable"] td {
        color: var(--ink) !important;
        border-color: var(--line) !important;
    }
    [data-testid="stDataFrame"] {
        border: 1px solid var(--line) !important;
        border-radius: 14px !important;
        overflow: hidden !important;
        background: var(--surface) !important;
    }
    .dv-stat-table-wrap {
        background: var(--surface);
        border: 1px solid var(--line);
        border-radius: 14px;
        overflow: hidden;
        margin: 6px 0 14px 0;
    }
    table.dv-stat-table {
        width: 100%;
        border-collapse: collapse;
        font-family: var(--font-body);
        font-size: 0.92rem;
    }
    table.dv-stat-table th {
        text-align: left;
        padding: 11px 16px;
        background: color-mix(in srgb, var(--bg) 72%, var(--surface));
        color: var(--muted);
        font-weight: 700;
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        border-bottom: 1px solid var(--line);
    }
    table.dv-stat-table td {
        padding: 10px 16px;
        color: var(--ink);
        border-bottom: 1px solid color-mix(in srgb, var(--line) 65%, transparent);
    }
    table.dv-stat-table tr:last-child td {
        border-bottom: none;
    }
    table.dv-stat-table td.dv-val {
        font-family: var(--font-mono);
        font-weight: 600;
        color: var(--iot);
    }

    /* Plotly Charts: Always match current Light/Dark mode SVG text & gridlines */
    [data-testid="stPlotlyChart"] {
        background: color-mix(in srgb, var(--surface) 45%, transparent) !important;
        border: 1px solid color-mix(in srgb, var(--line) 65%, transparent) !important;
        border-radius: 16px !important;
        padding: 6px 10px 2px 6px !important;
    }
    [data-testid="stPlotlyChart"] .js-plotly-plot .plotly .gtitle,
    [data-testid="stPlotlyChart"] .js-plotly-plot .plotly .xtitle,
    [data-testid="stPlotlyChart"] .js-plotly-plot .plotly .ytitle,
    [data-testid="stPlotlyChart"] .js-plotly-plot .plotly .legendtext,
    [data-testid="stPlotlyChart"] .js-plotly-plot .plotly .cbtitle text,
    [data-testid="stPlotlyChart"] .js-plotly-plot .plotly text.annotation-text {
        fill: var(--ink) !important;
    }
    [data-testid="stPlotlyChart"] .js-plotly-plot .plotly .xtick text,
    [data-testid="stPlotlyChart"] .js-plotly-plot .plotly .ytick text,
    [data-testid="stPlotlyChart"] .js-plotly-plot .plotly .cbaxis text {
        fill: var(--muted) !important;
    }
    [data-testid="stPlotlyChart"] .js-plotly-plot .plotly .gridlayer path {
        stroke: color-mix(in srgb, var(--ink) 14%, transparent) !important;
    }
    [data-testid="stPlotlyChart"] .js-plotly-plot .plotly .zerolinelayer path,
    [data-testid="stPlotlyChart"] .js-plotly-plot .plotly .xlines-below path,
    [data-testid="stPlotlyChart"] .js-plotly-plot .plotly .ylines-below path {
        stroke: color-mix(in srgb, var(--ink) 28%, transparent) !important;
    }

    /* Hide Streamlit's native top chrome.
       DroughtVision uses its own application header. */
    [data-testid="stHeader"] {
        display: none;
    }

    [data-testid="stToolbar"] {
        display: none;
    }

    [data-testid="stDecoration"] {
        display: none;
    }

    [data-testid="stStatusWidget"] {
        display: none;
    }

    [data-testid="stAppViewContainer"] {
        background: transparent;
    }

    [data-testid="stSidebar"] {
        background: var(--surface);
        border-right: 1px solid var(--line);
    }

    [data-testid="stSidebar"] > div:first-child {
        padding-top: 1rem;
    }

    .block-container {
        max-width: 1500px;
        padding-top: 0.55rem;
        padding-bottom: 2rem;
    }

    /* ========================================================
       HEADER
       ======================================================== */

    .dv-header {
        width: 100%;
        min-height: 76px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 11px 16px;
        margin: 0 0 24px 0;
        background:
            linear-gradient(
                135deg,
                rgba(14,31,25,.985),
                rgba(7,18,14,.985)
            );
        border: 1px solid rgba(255,255,255,.075);
        border-radius: 16px;
        box-shadow: 0 10px 34px rgba(0,0,0,.20);
        box-sizing: border-box;

        /* Sticky custom application header */
        position: sticky;
        top: 0;
        z-index: 1000;

        backdrop-filter: blur(18px);
        -webkit-backdrop-filter: blur(18px);
    }

    .dv-brand {
        display: flex;
        align-items: center;
        gap: 11px;
        min-width: 230px;
    }

    .dv-logo {
        width: 42px;
        height: 42px;
        display: flex;
        align-items: center;
        justify-content: center;
        border-radius: 12px;
        background: linear-gradient(
            135deg,
            #55d98b,
            #167c4a
        );
        color: #07100d;
        font-size: 17px;
        font-weight: 900;
        letter-spacing: -.05em;
        box-shadow: 0 5px 20px rgba(85,217,139,.15);
        flex: 0 0 42px;
    }

    .dv-name {
        color: #f1f7f3;
        font-size: 1.08rem;
        font-weight: 800;
        letter-spacing: -.04em;
        line-height: 1.05;
        white-space: nowrap;
    }

    .dv-name span {
        color: var(--green);
    }

    .dv-tagline {
        color: #71847c;
        font-size: .62rem;
        margin-top: 5px;
        white-space: nowrap;
    }

    .dv-header-center {
        position: absolute;
        left: 50%;
        transform: translateX(-50%);
        text-align: center;
        pointer-events: none;
        white-space: nowrap;
    }

    .dv-live {
        color: var(--green);
        font-size: .58rem;
        font-weight: 800;
        letter-spacing: .14em;
        display: flex;
        justify-content: center;
        align-items: center;
        gap: 6px;
    }

    .dv-live-dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: var(--green);
        box-shadow: 0 0 10px rgba(85,217,139,.9);
        flex: 0 0 6px;
    }

    .dv-location {
        color: #d8e4de;
        font-size: .73rem;
        font-weight: 600;
        margin-top: 5px;
    }

    .dv-status {
        display: flex;
        align-items: center;
        gap: 9px;
        padding: 7px 11px;
        border-radius: 10px;
        background: rgba(85,217,139,.045);
        border: 1px solid rgba(85,217,139,.13);
        min-width: 106px;
        justify-content: flex-start;
    }

    .dv-status-dot {
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: var(--green);
        box-shadow: 0 0 10px rgba(85,217,139,.75);
        flex: 0 0 7px;
    }

    .dv-status-title {
        color: #cbd8d2;
        font-size: .59rem;
        font-weight: 800;
        letter-spacing: .07em;
        line-height: 1.1;
    }

    .dv-status-sub {
        color: #63756e;
        font-size: .53rem;
        margin-top: 3px;
        letter-spacing: .05em;
        line-height: 1.1;
    }

    /* ========================================================
       HERO
       ======================================================== */

    .hero {
        margin: 3px 0 22px;
        padding-top: 2px;
    }

    .eyebrow {
        color: var(--green);
        font-size: .68rem;
        font-weight: 700;
        letter-spacing: .15em;
        text-transform: uppercase;
        margin-bottom: 8px;
    }

    .hero-title {
        font-size: clamp(2rem, 4vw, 3.15rem);
        line-height: 1.03;
        letter-spacing: -.06em;
        font-weight: 800;
        margin: 0;
    }

    .hero-copy {
        color: var(--muted);
        max-width: 760px;
        font-size: .92rem;
        line-height: 1.65;
        margin-top: 12px;
    }

    /* ========================================================
       PANELS
       ======================================================== */

    .glass {
        background: color-mix(in srgb, var(--surface) 84%, transparent) !important;
        backdrop-filter: blur(18px) !important;
        -webkit-backdrop-filter: blur(18px) !important;
        border: 1px solid var(--line) !important;
        border-radius: 20px !important;
        padding: 24px !important;
        box-shadow: 0 16px 36px -12px var(--shadow) !important;
        color: var(--ink) !important;
    }

    .section-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin: 23px 0 10px;
    }

    .section-title {
        font-size: 1.05rem;
        font-weight: 700;
        letter-spacing: -.02em;
        color: var(--ink);
    }

    .section-caption {
        color: var(--muted);
        font-size: .74rem;
    }

    /* ========================================================
       METRICS
       ======================================================== */

    .metric-card {
        min-height: 122px;
        padding: 18px 20px;
        border-radius: 18px;
        border: 1px solid var(--line);
        background: color-mix(in srgb, var(--surface) 85%, transparent);
        box-shadow: 0 12px 28px -12px var(--shadow);
    }

    .metric-label {
        color: var(--muted);
        font-size: .68rem;
        font-weight: 600;
        letter-spacing: .09em;
        text-transform: uppercase;
    }

    .metric-value {
        color: var(--ink);
        font-size: 1.72rem;
        font-weight: 800;
        letter-spacing: -.045em;
        margin-top: 10px;
    }

    .metric-help {
        color: var(--muted);
        font-size: .68rem;
        margin-top: 7px;
    }

    /* ========================================================
       SIDEBAR
       ======================================================== */

    .side-brand {
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 3px 2px 16px;
        border-bottom: 1px solid var(--border);
        margin-bottom: 17px;
    }

    .side-logo {
        width: 35px;
        height: 35px;
        display: flex;
        align-items: center;
        justify-content: center;
        flex: 0 0 35px;
        border-radius: 10px;
        background: linear-gradient(
            135deg,
            #55d98b,
            #167c4a
        );
        color: #07100d;
        font-size: .67rem;
        font-weight: 900;
        letter-spacing: -.04em;
        box-shadow: 0 5px 16px rgba(85,217,139,.12);
    }

    .side-copy {
        min-width: 0;
    }

    .side-title {
        color: #f1f7f3;
        font-size: .94rem;
        font-weight: 800;
        letter-spacing: -.025em;
        line-height: 1.1;
        white-space: nowrap;
    }

    .side-subtitle {
        color: var(--muted);
        font-size: .63rem;
        margin-top: 5px;
        line-height: 1.2;
        white-space: nowrap;
    }

    .legend-row {
        display: flex;
        align-items: center;
        gap: 8px;
        margin: 7px 0;
        color: var(--ink);
        font-size: .72rem;
    }

    .legend-swatch {
        width: 11px;
        height: 11px;
        border-radius: 3px;
        flex: 0 0 auto;
    }

    /* ========================================================
       MODEL / METHOD CARDS
       ======================================================== */

    .method-card {
        padding: 13px;
        border-radius: 12px;
        background: color-mix(in srgb, var(--surface) 78%, transparent);
        border: 1px solid var(--line);
    }

    .method-title {
        font-size: .76rem;
        font-weight: 700;
        color: var(--ink);
        margin-bottom: 5px;
    }

    .method-text {
        color: var(--muted);
        font-size: .7rem;
        line-height: 1.55;
    }

    .status-pill {
        display: inline-flex;
        align-items: center;
        gap: 7px;
        padding: 6px 10px;
        border-radius: 999px;
        background: color-mix(in srgb, var(--free) 12%, transparent);
        border: 1px solid color-mix(in srgb, var(--free) 32%, transparent);
        color: var(--free);
        font-size: .68rem;
        font-weight: 700;
    }

    .footer {
        text-align: center;
        color: var(--muted);
        font-size: .68rem;
        padding-top: 13px;
    }

    /* ========================================================
       STREAMLIT CONTROLS
       ======================================================== */

    div[data-testid="stButton"] > button,
    button[data-testid="stBaseButton-secondary"],
    button[data-testid="stBaseButton-primary"] {
        min-height: 44px !important;
        height: 44px !important;
        border-radius: 14px !important;
        border: 1px solid color-mix(in srgb, var(--free) 40%, transparent) !important;
        background: linear-gradient(135deg, var(--free), var(--pr1)) !important;
        color: #FFFFFF !important;
        font-family: var(--font-display) !important;
        font-weight: 700 !important;
        font-size: 0.95rem !important;
        letter-spacing: -0.01em !important;
        box-shadow: 0 8px 22px -6px color-mix(in srgb, var(--free) 45%, transparent) !important;
        transition: transform 0.25s cubic-bezier(0.16, 1, 0.3, 1),
                    box-shadow 0.25s cubic-bezier(0.16, 1, 0.3, 1),
                    filter 0.25s ease,
                    background 0.4s ease !important;
        cursor: pointer !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
    }

    div[data-testid="stButton"] > button:hover,
    button[data-testid="stBaseButton-secondary"]:hover,
    button[data-testid="stBaseButton-primary"]:hover {
        transform: translateY(-2px) !important;
        filter: brightness(1.08) !important;
        box-shadow: 0 12px 28px -6px color-mix(in srgb, var(--free) 60%, transparent) !important;
        border-color: var(--free) !important;
        color: #FFFFFF !important;
    }

    div[data-testid="stButton"] > button:active,
    button[data-testid="stBaseButton-secondary"]:active,
    button[data-testid="stBaseButton-primary"]:active {
        transform: translateY(0) scale(0.98) !important;
        box-shadow: 0 4px 12px -4px color-mix(in srgb, var(--free) 40%, transparent) !important;
    }

    div[data-testid="stButton"] > button *,
    button[data-testid="stBaseButton-secondary"] *,
    button[data-testid="stBaseButton-primary"] * {
        color: #FFFFFF !important;
        font-family: var(--font-display) !important;
        font-weight: 700 !important;
    }

    .stAlert {
        border-radius: 12px;
    }

    @media (max-width: 800px) {
        .dv-header-center {
            display: none;
        }

        .dv-tagline {
            display: none;
        }

        .dv-header {
            padding: 10px 12px;
            min-height: 66px;
        }

        .dv-brand {
            min-width: 0;
        }

        .dv-name {
            font-size: .98rem;
        }

        .dv-status {
            min-width: 0;
            padding: 7px 9px;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# CONSTANTS
# ============================================================

_def_bs, _def_be = get_baseline_years(DEFAULT_TARGET_YEAR)
BASELINE_YEARS = list(range(_def_bs, _def_be + 1))


# ============================================================
# SESSION STATE
# ============================================================

if "gee_results" not in st.session_state:
    st.session_state.gee_results = None

if "gee_error" not in st.session_state:
    st.session_state.gee_error = None

if "offline_result" not in st.session_state:
    st.session_state.offline_result = None

# Per-district in-session memory cache:
# key = (district_name, target_year), value = result dict
# Once a district is analysed in this browser session, re-running
# it is instant — no disk read, no tile validity check, no GEE calls.
# Pre-warm session cache from disk so previously analysed districts are instant immediately.
if "district_session_cache" not in st.session_state:
    st.session_state.district_session_cache = {}
    st.session_state._latest_cached_run = None
    try:
        now = datetime.datetime.now()
        month_tag = f"{now.year}_{now.month:02d}"
        latest_mtime = -1.0
        for fpath in glob.glob(os.path.join(CACHE_DIR, f"drought_*_*_{month_tag}.json")):
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    cdata = json.load(f)
                d_name = cdata.get("district")
                if d_name == "Ahmednagar":
                    d_name = "Ahilyanagar"
                parts = os.path.basename(fpath).split("_")
                y_val = int(parts[2]) if len(parts) >= 3 else DEFAULT_TARGET_YEAR
                bname = os.path.basename(fpath)
                m_match = re.search(r"_m(\d{2})_", bname)
                if "_rolling_" in bname:
                    win_mode = "rolling_60d"
                elif "_annual_" in bname:
                    win_mode = "annual"
                elif m_match:
                    win_mode = f"month_{int(m_match.group(1)):02d}"
                else:
                    win_mode = cdata.get("analysis_window", "seasonal")
                if d_name:
                    s_key = (d_name, y_val) if win_mode == "seasonal" else (d_name, y_val, win_mode)
                    st.session_state.district_session_cache[s_key] = cdata
                    mtime = os.path.getmtime(fpath)
                    if int(y_val) == DEFAULT_TARGET_YEAR and mtime > latest_mtime:
                        latest_mtime = mtime
                        st.session_state._latest_cached_run = (d_name, y_val, win_mode)
            except Exception:
                pass
    except Exception:
        pass


# ============================================================
# CACHED FUNCTIONS
# ============================================================

def get_gee_connection():
    """Initialize GEE without permanently caching transient connection failures."""
    if st.session_state.get("_gee_connected_ok"):
        return True, "GEE initialized."
    ok, msg = initialize_gee()
    if ok:
        st.session_state._gee_connected_ok = True
    return ok, msg


def peek_cached_district(district_name, target_year, analysis_window=None):
    """Instantly fetches current-month or latest prior-month disk cache (0ms, no GEE calls)."""
    norm_d = "Ahilyanagar" if district_name == "Ahmednagar" else district_name
    win_code = analysis_window or f"month_{datetime.date.today().month:02d}"
    key = (norm_d, int(target_year)) if win_code == "seasonal" else (norm_d, int(target_year), win_code)
    if key in st.session_state.get("district_session_cache", {}):
        return st.session_state.district_session_cache[key], True
    now = datetime.datetime.now()
    month_tag = f"{now.year}_{now.month:02d}"
    win_sfx = window_cache_suffix(win_code)
    cur_file = os.path.join(CACHE_DIR, f"drought_{norm_d}_{int(target_year)}{win_sfx}_{month_tag}.json")
    if os.path.exists(cur_file):
        try:
            with open(cur_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            st.session_state.district_session_cache[key] = data
            return data, True
        except Exception:
            pass
    # Fallback to latest archived month for that year so screen never blocks blank
    prior_files = sorted(glob.glob(os.path.join(CACHE_DIR, f"drought_{norm_d}_{int(target_year)}*.json")))
    if prior_files:
        try:
            with open(prior_files[-1], "r", encoding="utf-8") as f:
                data = json.load(f)
            data["_stale_prior_month"] = True
            return data, False
        except Exception:
            pass
    return {}, False


def cached_gee_analysis(district_name, target_year, analysis_window="seasonal"):
    """
    Two-level cache:
      1. Session memory  — instant (0ms, 0 GEE calls) if already run this session with valid tiles.
      2. Disk cache      — loads stats instantly, refreshes tile tokens if expired (0 quota).
      3. Full GEE run    — only on first ever run for this district+month.
    """
    if district_name == "Ahmednagar":
        district_name = "Ahilyanagar"
    cache_key = (district_name, int(target_year)) if analysis_window == "seasonal" else (district_name, int(target_year), analysis_window)

    if cache_key in st.session_state.district_session_cache:
        cached = st.session_state.district_session_cache[cache_key]
        if is_tile_url_valid(cached.get("class_tile_url")):
            print(f"[SESSION CACHE HIT] {district_name} {target_year} — instant replay.")
            return cached
        else:
            print(f"[SESSION CACHE TILE EXPIRED] {district_name} — refreshing tile tokens...")

    result = run_pbl_phase1_drought_analysis(
        district_name=district_name,
        target_year=target_year,
        analysis_window=analysis_window,
    )

    st.session_state.district_session_cache[cache_key] = result
    return result


def ensure_and_run_gee_analysis(district_name, target_year, analysis_window="seasonal"):
    """Initializes Google Earth Engine if needed before running district analysis."""
    gee_ok, gee_message = get_gee_connection()
    if not gee_ok:
        raise RuntimeError(gee_message or "Google Earth Engine initialization failed.")
    return cached_gee_analysis(
        district_name,
        target_year,
        analysis_window=analysis_window,
    )


@st.cache_resource(show_spinner=False)
def get_inference_engine():
    if not INFERENCE_AVAILABLE:
        return None

    return DroughtInferenceEngine()


# ============================================================
# GEOJSON NORMALIZER
# ============================================================

def normalize_geojson(data):

    if data is None:
        return None

    if not isinstance(data, dict):
        return None

    if data.get("type") == "FeatureCollection":

        if data.get("features"):
            return data

        return None

    if data.get("type") == "Feature":

        return {
            "type": "FeatureCollection",
            "features": [data],
        }

    geometry_types = {
        "Point",
        "MultiPoint",
        "LineString",
        "MultiLineString",
        "Polygon",
        "MultiPolygon",
        "GeometryCollection",
    }

    if data.get("type") in geometry_types:

        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {},
                    "geometry": data,
                }
            ],
        }

    for key in (
        "geojson",
        "geometry",
        "data",
    ):

        nested = data.get(key)

        if isinstance(nested, dict):

            normalized = normalize_geojson(
                nested
            )

            if normalized:
                return normalized

    return None


# ============================================================
# FOLIUM MAP
# ============================================================

def build_map(results, unet_overlay=None):

    district = results.get("district", "Mumbai")
    config = DISTRICT_CONFIGS.get(district, {})
    center = config.get("center", [19.0760, 72.8777])
    zoom = config.get("zoom", 10)

    m = folium.Map(
        location=center,
        zoom_start=zoom,
        control_scale=True,
        tiles=None,
    )

    # --------------------------------------------------------
    # Base layers (Satellite default, Street optional)
    # --------------------------------------------------------

    folium.TileLayer(
        tiles=(
            "https://server.arcgisonline.com/"
            "ArcGIS/rest/services/World_Imagery/"
            "MapServer/tile/{z}/{y}/{x}"
        ),
        attr="Esri",
        name="Satellite",
        control=True,
        show=True,
        max_zoom=18,
    ).add_to(m)

    folium.TileLayer(
        "OpenStreetMap",
        name="Street",
        control=True,
        show=False,
        max_zoom=19,
    ).add_to(m)

    # --------------------------------------------------------
    # GEE raster overlays (Native Folium TileLayer)
    # --------------------------------------------------------
    overlays = [
        ("class_tile_url", "Drought Classification", 0.80, True),
        ("score_tile_url", "Drought Score", 0.75, False),
        ("high_risk_tile_url", "High Risk Areas", 0.85, False),
        ("veg_tile_url", "Vegetation Stress", 0.75, False),
        ("precip_tile_url", "Rainfall Deficit", 0.75, False),
        ("soil_tile_url", "Soil Moisture Deficit", 0.75, False),
        ("sar_tile_url", "Sentinel-1 SAR (Cloud-Free)", 0.75, False),
    ]

    for key, name, opacity, default_show in overlays:
        url = results.get(key)
        if url:
            folium.raster_layers.TileLayer(
                tiles=url,
                attr="Google Earth Engine",
                name=name,
                overlay=True,
                control=True,
                show=default_show,
                opacity=opacity,
                max_native_zoom=12,
                max_zoom=18,
            ).add_to(m)

    if unet_overlay and unet_overlay.get("district") == district and unet_overlay.get("bounds"):
        folium.raster_layers.ImageOverlay(
            image=unet_overlay["mask_rgb"],
            bounds=unet_overlay["bounds"],
            name="PyTorch U-Net Prediction (Live S2 Patch)",
            opacity=0.82,
            interactive=True,
            cross_origin=False,
            control=True,
            show=True,
        ).add_to(m)

    # --------------------------------------------------------
    # District boundary GeoJSON
    # --------------------------------------------------------

    geojson = normalize_geojson(results.get("district_geojson"))

    if geojson:
        folium.GeoJson(
            geojson,
            name="District Boundary",
            style_function=lambda _: {
                "fillColor": "transparent",
                "color": "#55d98b",
                "weight": 2.5,
                "fillOpacity": 0,
            },
            control=True,
            show=True,
        ).add_to(m)

    # --------------------------------------------------------
    # Native Leaflet Layer Control
    # --------------------------------------------------------
    folium.LayerControl(collapsed=False, position="topright").add_to(m)

    return m


# ============================================================
# STATE INITIALIZATION (SIDEBAR ELIMINATED)
# ============================================================

mode = "Live GEE"

# Browser page reloads always return cleanly to unselected Home Page ("main_view")
if "current_view" not in st.session_state:
    st.session_state.current_view = "main_view"
    for _qp in ("view", "district", "autorun"):
        if _qp in st.query_params:
            del st.query_params[_qp]

dist_list = [d for d in DISTRICT_CONFIGS.keys() if d != "Ahmednagar"]
default_district = dist_list[0] if dist_list else "Mumbai"

auto_run_triggered = False

if "district" not in st.session_state:
    st.session_state.district = default_district
    st.session_state.map_district = None  # None so map starts clean/unselected

if "selected_district_box" not in st.session_state:
    st.session_state.selected_district_box = st.session_state.district

if "target_year" not in st.session_state or st.session_state.target_year > DEFAULT_TARGET_YEAR:
    st.session_state.target_year = DEFAULT_TARGET_YEAR

if "analysis_window_box" not in st.session_state:
    st.session_state.analysis_window_box = window_code_to_label(f"month_{datetime.date.today().month:02d}")

district = st.session_state.district
target_year = st.session_state.target_year
_b_start, _b_end = get_baseline_years(target_year)
BASELINE_YEARS = list(range(_b_start, _b_end + 1))
_baseline_str = f"{_b_start}–{_b_end}"
active_analysis_window = window_label_to_code(st.session_state.analysis_window_box)

# Dedicated Full-Screen Taluka Assessment View (Renders shell FIRST — never blanks out waiting on GEE)
if st.session_state.get("current_view") == "taluka_view":
    peek_res, is_fresh_month = peek_cached_district(district, target_year, analysis_window=active_analysis_window)
    if is_fresh_month and peek_res:
        st.session_state.gee_results = peek_res
        st.session_state.map_district = district
    render_taluka_page(
        district,
        target_year,
        peek_res or {},
        fetch_live_cb=(None if is_fresh_month else ensure_and_run_gee_analysis),
        analysis_window=active_analysis_window,
    )
    st.stop()


# ============================================================
# PARKSENSE EXACT FIXED TOP NAVBAR
# ============================================================

st.markdown(
    """
    <div class="park-ambient-bg" id="parkAmbientBg"></div>
    <div class="park-header-curtain" id="parkHeaderCurtain"></div>
    <header class="park-fixed-header">
        <div class="park-nav-inner">
            <!-- Brand -->
            <a href="#story-section" class="park-brand" aria-label="DroughtVision AI home">
                <div class="park-brand-icon">D</div>
                <div class="park-brand-name">DroughtVision</div>
            </a>

            <!-- Navigation Links -->
            <nav class="park-nav-links">
                <a href="#story-section" class="park-nav-link">About</a>
                <a href="#map-3d-section" class="park-nav-link">3D Map</a>
                <a href="#analytics-section" class="park-nav-link" style="color:var(--free) !important; font-weight:700;">Analytics</a>
            </nav>

            <!-- Right Side: Palette Pop-out Tray + Split Button + Light/Dark Mode -->
            <div class="park-header-right">
                <div class="pal" id="palContainer">
                    <div class="palrow" id="palRow" role="group" aria-label="Colour themes">
                        <button class="sw on" data-pal="green" style="--a:#F3EEE8;--b:#2F6B5B;--i:0" title="Cream & Green" aria-label="Green palette" onclick="window.selectPalette && window.selectPalette('green', event)"></button>
                        <button class="sw" data-pal="lavender" style="--a:#D9C8F0;--b:#A57EDB;--i:1" title="Lavender" aria-label="Lavender palette" onclick="window.selectPalette && window.selectPalette('lavender', event)"></button>
                        <button class="sw" data-pal="pink" style="--a:#F9C8DA;--b:#B8124D;--i:2" title="Pink" aria-label="Pink palette" onclick="window.selectPalette && window.selectPalette('pink', event)"></button>
                        <button class="sw" data-pal="blue" style="--a:#FFFFFF;--b:#1478B5;--i:3" title="Blue" aria-label="Blue palette" onclick="window.selectPalette && window.selectPalette('blue', event)"></button>
                    </div>
                    <button class="palbtn" id="palBtn" title="Choose color theme" aria-label="Choose color theme" aria-haspopup="true" aria-expanded="false" onclick="window.togglePalTray && window.togglePalTray(event)"></button>
                </div>
                <button class="theme-btn" id="themeBtn" title="Switch between light and dark" aria-label="Switch between light and dark" onclick="window.toggleThemeMode && window.toggleThemeMode(event)">◐</button>
            </div>
        </div>
    </header>
    <div class="park-dots" id="parkDots" role="navigation" aria-label="Page section navigation">
        <button class="pdot on" data-target="story-section" title="About & Vision" aria-label="About & Vision"></button>
        <button class="pdot" data-target="map-3d-section" title="3D Relief Map" aria-label="3D Relief Map"></button>
        <button class="pdot" data-target="analytics-section" title="Telemetry & Analytics" aria-label="Telemetry & Analytics"></button>
    </div>
    <img src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'%3E%3C/svg%3E" style="display:none;" onerror="" onload="(function(){
      try {
        const w = window;
        const d = document;
        const palettes = {
          green: {
            dark: { bg: '#0F1F1B', surface: '#16302A', ink: '#F3EEE8', muted: '#A5B5AE', line: '#27443C', free: '#48D597', iot: '#5FB39A', pred: '#86C9B4', busy: '#F07A6E', pl1: '#F3EEE8', pr1: '#2F6B5B' },
            light: { bg: '#F3EEE8', surface: '#FBF8F4', ink: '#16302A', muted: '#5F716B', line: '#DCD4C8', free: '#1F8F5F', iot: '#2F6B5B', pred: '#245647', busy: '#C4453A', pl1: '#F8F4EE', pr1: '#37785F' }
          },
          lavender: {
            dark: { bg: '#17102A', surface: '#211840', ink: '#EFE7FB', muted: '#B3A6D1', line: '#35295C', free: '#B48EED', iot: '#B28EF0', pred: '#CDB1F7', busy: '#F07A6E', pl1: '#D9C8F0', pr1: '#A57EDB' },
            light: { bg: '#F3EEFB', surface: '#FBF8FF', ink: '#2A1B4A', muted: '#6B5E8A', line: '#DDD2EE', free: '#8751C9', iot: '#8057CC', pred: '#5E3AA6', busy: '#C4453A', pl1: '#E9DFF8', pr1: '#AB84DE' }
          },
          pink: {
            dark: { bg: '#240A15', surface: '#331221', ink: '#FDE9F0', muted: '#D2A3B6', line: '#5A2339', free: '#F05891', iot: '#F0679B', pred: '#F7A1BF', busy: '#F59A8E', pl1: '#F9C8DA', pr1: '#B8124D' },
            light: { bg: '#FDF1F5', surface: '#FFF9FB', ink: '#4A0F27', muted: '#8A5A6C', line: '#F1D3DE', free: '#C92065', iot: '#B8124D', pred: '#8E0E3C', busy: '#C4453A', pl1: '#FDE3EC', pr1: '#C21A55' }
          },
          blue: {
            dark: { bg: '#07202F', surface: '#0D3047', ink: '#EAF5FB', muted: '#9DBBCD', line: '#1D4A66', free: '#38BDF8', iot: '#3FA9E8', pred: '#7CC6F0', busy: '#F07A6E', pl1: '#FFFFFF', pr1: '#1478B5' },
            light: { bg: '#F5FAFD', surface: '#FFFFFF', ink: '#0B3350', muted: '#52718A', line: '#D5E4EE', free: '#0284C7', iot: '#1478B5', pred: '#0F5C8E', busy: '#C4453A', pl1: '#FFFFFF', pr1: '#1B86C6' }
          }
        };

        let curPal = 'green';
        let isDark = true;
        try {
          const lp = localStorage.getItem('dv_palette');
          const ld = localStorage.getItem('dv_dark');
          if (lp && palettes[lp]) curPal = lp;
          if (ld !== null) isDark = (ld === 'true');
        } catch(e) {}

        function applyTheme(pal, dark) {
          curPal = pal;
          isDark = dark;
          try {
            localStorage.setItem('dv_palette', curPal);
            localStorage.setItem('dv_dark', isDark);
          } catch(e) {}

          const p = palettes[curPal][isDark ? 'dark' : 'light'];
          const r = d.documentElement;
          r.dataset.pal = curPal;
          r.dataset.theme = isDark ? 'dark' : 'light';

          r.style.setProperty('--bg', p.bg);
          r.style.setProperty('--surface', p.surface);
          r.style.setProperty('--ink', p.ink);
          r.style.setProperty('--text', p.ink);
          r.style.setProperty('--muted', p.muted);
          r.style.setProperty('--sub', p.muted);
          r.style.setProperty('--line', p.line);
          r.style.setProperty('--border', p.line);
          r.style.setProperty('--free', p.free);
          r.style.setProperty('--green', p.free);
          r.style.setProperty('--iot', p.iot);
          r.style.setProperty('--pred', p.pred);
          r.style.setProperty('--busy', p.busy);
          r.style.setProperty('--pl1', p.pl1);
          r.style.setProperty('--pr1', p.pr1);

          d.querySelectorAll('.stApp').forEach(el => {
            el.style.color = p.ink;
            el.style.background = 'radial-gradient(900px 520px at 88% 4%, color-mix(in srgb, ' + p.pred + ' 20%, transparent), transparent 70%), radial-gradient(760px 520px at 4% 96%, color-mix(in srgb, ' + p.iot + ' 20%, transparent), transparent 70%), ' + p.bg;
            el.style.backgroundAttachment = 'fixed';
          });

          const palBtn = d.getElementById('palBtn');
          if (palBtn) palBtn.style.background = 'linear-gradient(135deg, ' + p.pl1 + ' 50%, ' + p.pr1 + ' 50%)';

          const brandIcon = d.querySelector('.park-brand-icon');
          if (brandIcon) brandIcon.style.background = p.pr1;

          d.querySelectorAll('.sw').forEach(b => {
            b.classList.toggle('on', b.dataset.pal === curPal);
          });

          // Sync both color palette and dark/light mode to embedded 3D map
          d.querySelectorAll('iframe').forEach(ifr => {
            try {
              ifr.contentWindow.postMessage({ type: 'droughtvision:palette', pal: curPal, dark: isDark }, '*');
            } catch(e) {}
          });
        }

        w.toggleThemeMode = function(e) {
          if (e) { e.preventDefault(); e.stopPropagation(); }
          applyTheme(curPal, !isDark);
        };

        w.selectPalette = function(pal, e) {
          if (e) { e.preventDefault(); e.stopPropagation(); }
          applyTheme(pal, isDark);
          const c = d.getElementById('palContainer');
          if (c) c.classList.remove('open');
        };

        w.togglePalTray = function(e) {
          if (e) { e.preventDefault(); e.stopPropagation(); }
          const c = d.getElementById('palContainer');
          if (c) c.classList.toggle('open');
        };

        applyTheme(curPal, isDark);
      } catch(err) { console.error('theme inline bootstrap error', err); }
    })()">
    """,
    unsafe_allow_html=True,
)

components.html(
    """
    <script>
    (function() {
      const win = (window.parent && window.parent.document) ? window.parent : window;
      const doc = win.document;

      const palettes = {
        green: {
          dark: { bg: '#0F1F1B', surface: '#16302A', ink: '#F3EEE8', muted: '#A5B5AE', line: '#27443C', free: '#48D597', iot: '#5FB39A', pred: '#86C9B4', busy: '#F07A6E', pl1: '#F3EEE8', pr1: '#2F6B5B' },
          light: { bg: '#F3EEE8', surface: '#FBF8F4', ink: '#16302A', muted: '#5F716B', line: '#DCD4C8', free: '#1F8F5F', iot: '#2F6B5B', pred: '#245647', busy: '#C4453A', pl1: '#F8F4EE', pr1: '#37785F' }
        },
        lavender: {
          dark: { bg: '#17102A', surface: '#211840', ink: '#EFE7FB', muted: '#B3A6D1', line: '#35295C', free: '#B48EED', iot: '#B28EF0', pred: '#CDB1F7', busy: '#F07A6E', pl1: '#D9C8F0', pr1: '#A57EDB' },
          light: { bg: '#F3EEFB', surface: '#FBF8FF', ink: '#2A1B4A', muted: '#6B5E8A', line: '#DDD2EE', free: '#8751C9', iot: '#8057CC', pred: '#5E3AA6', busy: '#C4453A', pl1: '#E9DFF8', pr1: '#AB84DE' }
        },
        pink: {
          dark: { bg: '#240A15', surface: '#331221', ink: '#FDE9F0', muted: '#D2A3B6', line: '#5A2339', free: '#F05891', iot: '#F0679B', pred: '#F7A1BF', busy: '#F59A8E', pl1: '#F9C8DA', pr1: '#B8124D' },
          light: { bg: '#FDF1F5', surface: '#FFF9FB', ink: '#4A0F27', muted: '#8A5A6C', line: '#F1D3DE', free: '#C92065', iot: '#B8124D', pred: '#8E0E3C', busy: '#C4453A', pl1: '#FDE3EC', pr1: '#C21A55' }
        },
        blue: {
          dark: { bg: '#07202F', surface: '#0D3047', ink: '#EAF5FB', muted: '#9DBBCD', line: '#1D4A66', free: '#38BDF8', iot: '#3FA9E8', pred: '#7CC6F0', busy: '#F07A6E', pl1: '#FFFFFF', pr1: '#1478B5' },
          light: { bg: '#F5FAFD', surface: '#FFFFFF', ink: '#0B3350', muted: '#52718A', line: '#D5E4EE', free: '#0284C7', iot: '#1478B5', pred: '#0F5C8E', busy: '#C4453A', pl1: '#FFFFFF', pr1: '#1B86C6' }
        }
      };

      let savedPal = 'green';
      let savedDark = true;
      try {
        const lp = win.localStorage.getItem('dv_palette');
        const ld = win.localStorage.getItem('dv_dark');
        if (lp && palettes[lp]) savedPal = lp;
        if (ld !== null) savedDark = (ld === 'true');
      } catch(e) {}

      let curPal = savedPal;
      let isDark = savedDark;

      function swap(fn) {
        if (doc.startViewTransition) {
          try {
            doc.startViewTransition(fn);
            return;
          } catch (err) {}
        }
        doc.documentElement.classList.add('themeanim');
        fn();
        setTimeout(function() {
          doc.documentElement.classList.remove('themeanim');
        }, 850);
      }

      function applyPalette(palName, dark) {
        curPal = palName;
        if (typeof dark === 'boolean') isDark = dark;
        try {
          win.localStorage.setItem('dv_palette', curPal);
          win.localStorage.setItem('dv_dark', isDark);
        } catch(e) {}
        const p = palettes[curPal][isDark ? 'dark' : 'light'];
        const r = doc.documentElement;

        r.dataset.pal = curPal;
        r.dataset.theme = isDark ? 'dark' : 'light';

        r.style.setProperty('--bg', p.bg);
        r.style.setProperty('--surface', p.surface);
        r.style.setProperty('--ink', p.ink);
        r.style.setProperty('--text', p.ink);
        r.style.setProperty('--muted', p.muted);
        r.style.setProperty('--sub', p.muted);
        r.style.setProperty('--line', p.line);
        r.style.setProperty('--border', p.line);
        r.style.setProperty('--free', p.free);
        r.style.setProperty('--green', p.free);
        r.style.setProperty('--iot', p.iot);
        r.style.setProperty('--pred', p.pred);
        r.style.setProperty('--busy', p.busy);
        r.style.setProperty('--pl1', p.pl1);
        r.style.setProperty('--pr1', p.pr1);

        doc.querySelectorAll('.stApp').forEach(el => {
          el.style.color = p.ink;
          el.style.background = 'radial-gradient(900px 520px at 88% 4%, color-mix(in srgb, ' + p.pred + ' 20%, transparent), transparent 70%), radial-gradient(760px 520px at 4% 96%, color-mix(in srgb, ' + p.iot + ' 20%, transparent), transparent 70%), ' + p.bg;
          el.style.backgroundAttachment = 'fixed';
        });

        const palBtn = doc.getElementById('palBtn');
        if (palBtn) {
          palBtn.style.background = 'linear-gradient(135deg, ' + p.pl1 + ' 50%, ' + p.pr1 + ' 50%)';
        }

        const brandIcon = doc.querySelector('.park-brand-icon');
        if (brandIcon) {
          brandIcon.style.background = p.pr1;
        }

        doc.querySelectorAll('.sw').forEach(b => {
          const on = (b.dataset.pal === curPal);
          b.classList.toggle('on', on);
          b.setAttribute('aria-pressed', on ? 'true' : 'false');
        });

        // Sync both color palette and dark/light mode to embedded 3D map
        doc.querySelectorAll('iframe').forEach(ifr => {
          try {
            ifr.contentWindow.postMessage({ type: 'droughtvision:palette', pal: curPal, dark: isDark }, '*');
          } catch(e) {}
        });
      }

      // Expose on main window
      win.togglePalTray = function(e) {
        if (e) { e.preventDefault(); e.stopPropagation(); }
        const c = doc.getElementById('palContainer');
        const b = doc.getElementById('palBtn');
        if (!c) return;
        const willOpen = !c.classList.contains('open');
        c.classList.toggle('open', willOpen);
        if (b) b.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
      };

      win.selectPalette = function(palName, e) {
        if (e) { e.preventDefault(); e.stopPropagation(); }
        swap(function() {
          applyPalette(palName, isDark);
        });
        setTimeout(function() {
          const c = doc.getElementById('palContainer');
          const b = doc.getElementById('palBtn');
          if (c) c.classList.remove('open');
          if (b) b.setAttribute('aria-expanded', 'false');
        }, 380);
      };

      win.toggleThemeMode = function(e) {
        if (e) { e.preventDefault(); e.stopPropagation(); }
        isDark = !isDark;
        swap(function() {
          applyPalette(curPal, isDark);
        });
      };

      // Delegated document click listener across React re-renders
      if (!win._dvPaletteDelegationAttached) {
        win._dvPaletteDelegationAttached = true;
        doc.addEventListener('click', function(e) {
          const target = e.target;

          const pBtn = target.closest('#palBtn');
          if (pBtn) {
            win.togglePalTray(e);
            return;
          }

          const swBtn = target.closest('.sw');
          if (swBtn) {
            win.selectPalette(swBtn.dataset.pal, e);
            return;
          }

          const tBtn = target.closest('#themeBtn');
          if (tBtn) {
            win.toggleThemeMode(e);
            return;
          }

          const c = doc.getElementById('palContainer');
          if (c && !c.contains(target)) {
            c.classList.remove('open');
            const b = doc.getElementById('palBtn');
            if (b) b.setAttribute('aria-expanded', 'false');
          }
        });

        win.addEventListener('keydown', function(e) {
          if (e.key === 'Escape') {
            const c = doc.getElementById('palContainer');
            if (c) c.classList.remove('open');
          }
        });
      }

      // Map district selection listener
      win.addEventListener('message', function(e) {
        if (!e.data) return;
        win.selectDistrictFromMap = function(dist) {
          try {
            const loader = doc.getElementById('dv-map-loader');
            const loaderText = doc.getElementById('loaderText');
            if (loader) {
              loader.style.display = 'block';
              if (loaderText) loaderText.innerHTML = `Connecting satellite sensors & GEE pipeline for <strong>${dist}</strong>...`;
              loader.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
            }
            const s = doc.createElement('script');
            s.textContent = `window.location.search = '?district=' + encodeURIComponent("${dist}") + '&autorun=true';`;
            doc.body.appendChild(s);
          } catch(err) {
            win.location.search = `?district=${encodeURIComponent(dist)}&autorun=true`;
          }
        };

        if (e.data.type === 'droughtvision:select_district') {
          win.selectDistrictFromMap(e.data.district);
        }
      });

      // ParkSense Skip to 3D Map
      win.skipToMap = function(e) {
        if (e) { e.preventDefault(); e.stopPropagation(); }
        const el = doc.getElementById('map-3d-section');
        if (el) {
          el.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      };

      // Step Card Navigation & Scroll Synchronization
      win.scrollToStep = function(idx, e) {
        if (e) { e.preventDefault(); e.stopPropagation(); }
        const stepsSide = doc.getElementById('storyStepsSide');
        const cards = doc.querySelectorAll('.story-step-card');
        const pills = doc.querySelectorAll('.step-pill');
        if (cards[idx] && stepsSide) {
          const h = cards[idx].offsetHeight || 285;
          stepsSide.scrollTo({ top: idx * h, behavior: 'smooth' });
        }
        pills.forEach((p, i) => p.classList.toggle('on', i === idx));
      };

      function initStepScroll() {
        const stepsSide = doc.getElementById('storyStepsSide');
        if (!stepsSide) return;
        const cards = Array.from(doc.querySelectorAll('.story-step-card'));
        const pills = Array.from(doc.querySelectorAll('.step-pill'));

        stepsSide.addEventListener('scroll', function() {
          const st = stepsSide.scrollTop;
          const h = (cards[0] ? cards[0].offsetHeight : 285);
          const activeIdx = Math.min(cards.length - 1, Math.max(0, Math.round(st / h)));
          pills.forEach((p, i) => p.classList.toggle('on', i === activeIdx));
        }, { passive: true });
      }

      // Floating Navigation Dots smooth scroll and scroll tracking
      function initParkDots() {
        const dots = doc.querySelectorAll('.pdot');
        if (!dots.length) return;

        dots.forEach(d => {
          d.addEventListener('click', function(e) {
            e.preventDefault();
            e.stopPropagation();
            const tid = this.dataset.target;
            const targetEl = doc.getElementById(tid);
            if (targetEl) {
              targetEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }
          });
        });

        const sections = ['story-section', 'map-3d-section', 'analytics-section'];

        function onPageScroll() {
          const trigger = win.innerHeight * 0.45;
          let active = 'story-section';
          sections.forEach(id => {
            const el = doc.getElementById(id);
            if (el) {
              const r = el.getBoundingClientRect();
              if (r.top <= trigger) {
                active = id;
              }
            }
          });
          dots.forEach(d => {
            d.classList.toggle('on', d.dataset.target === active);
          });
        }

        const scrollers = [
          doc.querySelector('[data-testid="stMain"]'),
          doc.querySelector('section.stMain'),
          doc.querySelector('[data-testid="stAppViewContainer"]'),
          doc.querySelector('.main'),
          win,
          doc
        ];
        scrollers.forEach(s => {
          if (s) {
            s.addEventListener('scroll', onPageScroll, { passive: true });
          }
        });

        setInterval(onPageScroll, 200);
        onPageScroll();
      }

      // Eradicate scrollbars in top document and all frames
      try {
        const killScroll = doc.createElement('style');
        killScroll.id = 'dv-kill-scroll';
        killScroll.textContent = `
          *::-webkit-scrollbar, ::-webkit-scrollbar, *::-webkit-scrollbar-thumb, *::-webkit-scrollbar-track {
            display: none !important;
            width: 0px !important;
            height: 0px !important;
            background: transparent !important;
          }
          * {
            scrollbar-width: none !important;
            -ms-overflow-style: none !important;
          }
          html, body, #root, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
            scrollbar-width: none !important;
            -ms-overflow-style: none !important;
          }
        `;
        doc.head.appendChild(killScroll);
        if (win.top && win.top.document) {
          win.top.document.head.appendChild(killScroll.cloneNode(true));
        }
      } catch(e) {}

      // Initialize interactive components
      initParkDots();
      initStepScroll();
      applyPalette(curPal, isDark);
    })();
    </script>
    """,
    height=0,
)


# ============================================================
# SECTION 1: STORY & VISION (STACKED VERTICALLY - FRAME 1)
# ============================================================

st.markdown(
    """
    <div class="story-section" id="story-section">
        <!-- Asymmetric 2-Column Story & Platform Breakdown (ParkSense Style) -->
        <div class="story-split-layout">
            <!-- Left Side: Hero Narrative & Key Focus Tags (Blended onto background) -->
            <div class="story-hero-side">
                <div class="hero-badge">Multi-Spectral Agrarian Telemetry</div>
                <h1 class="hero-main-title">Know the drought risk <em>before</em> crop canopy wilts.</h1>
                <p class="hero-lead">
                    Over 84% of Maharashtra's agricultural acreage is rainfed, critically exposed to extended monsoon breaks across the Marathwada and Vidarbha rain-shadow corridors. Shallow Vertisol black soils lose moisture rapidly during prolonged dry spells.
                </p>
                <p class="hero-lead" style="margin-top:-10px;">
                    DroughtVision AI fuses daily multi-satellite telemetry across all 34 districts to transition drought management from reactive post-calamity relief into proactive, telemetry-driven mitigation.
                </p>
                <div class="story-key-tags">
                    <span>ESA Sentinel-2 MSI</span>
                    <span>NASA SMAP (9km)</span>
                    <span>CHIRPS (0.05°)</span>
                    <span>ESA WorldCover (10m)</span>
                    <span>Manual (2016) Triggers</span>
                </div>
            </div>

            <!-- Right Side: Scrollable Step Cards on Same Page (ParkSense Minimalist Sequence) -->
            <div class="story-steps-container">
                <div class="story-steps-nav">
                    <span class="steps-nav-title">ARCHITECTURE STACK</span>
                    <div class="steps-nav-pills">
                        <button class="step-pill on" data-step="0" onclick="window.scrollToStep && window.scrollToStep(0, event)">01 Telemetry</button>
                        <button class="step-pill" data-step="1" onclick="window.scrollToStep && window.scrollToStep(1, event)">02 Warning</button>
                        <button class="step-pill" data-step="2" onclick="window.scrollToStep && window.scrollToStep(2, event)">03 AI Core</button>
                    </div>
                </div>

                <div class="story-steps-side" id="storyStepsSide">
                    <!-- Step 1: Platform Architecture -->
                    <div class="story-step-card" data-step="0">
                        <div class="step-num">01</div>
                        <div class="step-body">
                            <span class="step-badge">Platform Architecture</span>
                            <h3>Autonomous Multi-Sensor Ingestion</h3>
                            <p>
                                Continuous orbital telemetry fusing Sentinel-2 10m visible &amp; SWIR bands (5-day revisit), NASA SMAP 9km root-zone soil wetness, and CHIRPS rainfall departure grids benchmarked against a rolling multi-year historical baseline ending prior to the target year, dynamically masked with ESA WorldCover 10m LULC.
                            </p>
                            <div class="step-micro-tags">
                                <span class="step-micro-tag">Sentinel-2 MSI</span>
                                <span class="step-micro-tag">NASA SMAP</span>
                                <span class="step-micro-tag">CHIRPS 0.05°</span>
                                <span class="step-micro-tag">Rolling Baseline</span>
                            </div>
                        </div>
                    </div>

                    <!-- Step 2: Our Vision -->
                    <div class="story-step-card" data-step="1">
                        <div class="step-num">02</div>
                        <div class="step-body">
                            <span class="step-badge">Our Vision</span>
                            <h3>3 to 5 Week Early Warning Window</h3>
                            <p>
                                Shortwave-infrared (SWIR) reflectance catches cellular chlorophyll breakdown and plant moisture stress weeks before visible canopy browning, enabling proactive canal releases, water tanker positioning, and objective PMFBY crop insurance verification.
                            </p>
                            <div class="step-micro-tags">
                                <span class="step-micro-tag">Early Warning</span>
                                <span class="step-micro-tag">Objective Telemetry</span>
                                <span class="step-micro-tag">PMFBY Audit</span>
                                <span class="step-micro-tag">Pre-Emptive Aid</span>
                            </div>
                        </div>
                    </div>

                    <!-- Step 3: Our Solution -->
                    <div class="story-step-card" data-step="2">
                        <div class="step-num">03</div>
                        <div class="step-body">
                            <span class="step-badge">Our Solution</span>
                            <h3>Planetary GEE + On-Demand AI</h3>
                            <p>
                                Server-side Google Earth Engine spatial reduction for statutory Drought Severity Index (DSI) triggers, paired with lightweight edge Multispectral U-Net neural models and dynamic 3D spatial elevation with quantitative acreage breakdowns.
                            </p>
                            <div class="step-micro-tags">
                                <span class="step-micro-tag">Manual 2016 Compliant</span>
                                <span class="step-micro-tag">Earth Engine API</span>
                                <span class="step-micro-tag">Multispectral U-Net</span>
                                <span class="step-micro-tag">3D WebGL</span>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Operational Impact Feats Strip (ParkSense Style) -->
        <div class="impact-feats">
            <div class="impact-feat">
                <b>34 Administrative Units</b>
                <span>Full wall-to-wall coverage across Konkan, Pune, Nashik, Marathwada, and Vidarbha.</span>
            </div>
            <div class="impact-feat">
                <b>10-Metre Spatial Ground Truth</b>
                <span>High-resolution Sentinel-2 MSI surface reflectance isolating individual field parcels.</span>
            </div>
            <div class="impact-feat">
                <b>5-Day Orbital Cadence</b>
                <span>Frequent satellite revisit delivering real-time vegetative and moisture telemetry.</span>
            </div>
            <div class="impact-feat">
                <b>84% Rainfed Acreage Focus</b>
                <span>Targeted monitoring of drought-vulnerable black soil belts in central Maharashtra.</span>
            </div>
        </div>

        <!-- ParkSense Smooth Skip Prompt to 3D Map -->
        <div class="park-skip-wrap">
            <a href="#map-3d-section" class="park-skip-pill" onclick="window.skipToMap && window.skipToMap(event)">
                <span>Explore 3D Maharashtra Spatial Relief</span>
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M19 12l-7 7-7-7"/></svg>
            </a>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# SECTION 2: 3D INTERACTIVE MAHARASHTRA RELIEF (FRAME 2)
# ============================================================

st.markdown(
    """
    <div id="map-3d-section" class="section-banner-title">
        <span>3D Maharashtra Spatial Relief · Hover to Elevate District · Click to Deep Dive</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# Month-Aware 3D Map Period Selector (Current Month Auto-Reset vs Preserved Last Month Archive)
_now_dt = datetime.datetime.now()
_cur_m_label = _now_dt.strftime("%b %Y")
_cur_m_tag = f"{_now_dt.year}_{_now_dt.month:02d}"
_avail_months = get_available_cache_months(target_year=target_year)
_prior_months = [(t, lbl) for t, lbl in _avail_months if t < _cur_m_tag]

_map_view_options = [f"Current ({_cur_m_label})"]
if _prior_months:
    _map_view_options.append("Last Saved Archive")
for _t, _lbl in _prior_months:
    _short_lbl = _lbl[:3] + " " + _lbl[-4:] if len(_lbl) > 8 else _lbl
    _map_view_options.append(_short_lbl)

_pending_pill = st.session_state.pop("_pending_map_pill", None)
if _pending_pill and _pending_pill in _map_view_options:
    st.session_state.map_3d_period_selector = _pending_pill

_col_msel, _col_minfo = st.columns([3.2, 1.8], gap="small", vertical_alignment="center")
with _col_msel:
    _selected_map_view = st.radio(
        "3D Map Snapshot Period",
        _map_view_options,
        horizontal=True,
        label_visibility="collapsed",
        key="map_3d_period_selector",
    )

if _selected_map_view.startswith("Current"):
    _m_mode, _spec_m = "current", None
elif _selected_map_view == "Last Saved Archive":
    _m_mode, _spec_m = "previous_archive", None
else:
    _matched = [t for t, lbl in _prior_months if _selected_map_view == (lbl[:3] + " " + lbl[-4:] if len(lbl) > 8 else lbl)]
    _m_mode = "specific" if _matched else "previous_archive"
    _spec_m = _matched[0] if _matched else None

with _col_minfo:
    if _m_mode == "current":
        st.caption(f"Active: **{_now_dt.strftime('%b %Y')}**. Click any district to run analysis here.")
    else:
        st.caption(f"Archive map: **{_selected_map_view}**. Clicking runs that month here.")

# Render the interactive 3D WebGL map component (None initially so map starts completely unselected)
_map_event = render_3d_maharashtra_map(
    selected_district=st.session_state.get("map_district", None),
    target_year=target_year,
    height=660,
    session_cache=st.session_state.get("district_session_cache", {}),
    month_mode=_m_mode,
    specific_month=_spec_m,
)
if isinstance(_map_event, dict) and _map_event.get("district"):
    _click_nonce = _map_event.get("nonce")
    if _click_nonce and _click_nonce != st.session_state.get("_last_map_click_nonce"):
        st.session_state._last_map_click_nonce = _click_nonce
        _clicked_dist = "Ahilyanagar" if _map_event["district"] == "Ahmednagar" else _map_event["district"]
        if _clicked_dist in DISTRICT_CONFIGS:
            # Sync Taluka Month/Year with the selected 3D Map snapshot pill (e.g. Nov 2026 / Oct 2026)
            _sync_tag = _spec_m or (_prior_months[0][0] if (_m_mode == "previous_archive" and _prior_months) else None)
            if _m_mode != "current" and _sync_tag and "_" in _sync_tag:
                try:
                    _sy, _sm = _sync_tag.split("_")
                    st.session_state.target_year = min(int(_sy), DEFAULT_TARGET_YEAR)
                    st.session_state.analysis_window_box = window_code_to_label(f"month_{int(_sm):02d}")
                    st.session_state._prev_win_choice = st.session_state.analysis_window_box
                except Exception:
                    pass
            st.session_state.district = _clicked_dist
            st.session_state.map_district = _clicked_dist
            st.session_state.selected_district_box = _clicked_dist
            st.session_state.current_view = "main_view"
            st.session_state.auto_run = True
            st.session_state._scroll_to_analytics = True
            st.rerun()

# Minimal Glowing Loading Bar directly below the map
has_active_results = (
    st.session_state.get("gee_results") is not None
    and st.session_state.get("gee_results", {}).get("district") == district
)
should_show_loader = (auto_run_triggered or st.session_state.get("auto_run", False)) and not has_active_results

st.markdown(
    f"""
    <div id="dv-map-loader" class="dv-live-loader" style="display: {'block' if should_show_loader else 'none'};">
        <div class="dv-loader-track">
            <div class="dv-loader-bar"></div>
        </div>
        <div class="dv-loader-label">
            <span class="dv-loader-pulse"></span>
            <span id="loaderText" class="dv-loader-text">Connecting satellite sensors & GEE pipeline for <strong>{district}</strong>...</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

c_taluka_banner, _ = st.columns([2.8, 2.2])
with c_taluka_banner:
    if st.button(
        f"📊 Open Taluka-Wise Detailed Analysis for {DISTRICT_CONFIGS.get(district, {}).get('label', district)}",
        key="btn_open_taluka_below_map",
        help="Click here or click any district polygon on the 3D map to view granular sub-district metrics",
        type="primary",
        width="stretch"
    ):
        st.session_state.current_view = "taluka_view"
        st.rerun()


# ============================================================
# SECTION 3: DEEP DIVE ANALYTICS & CONTROLS (FRAME 3)
# ============================================================

st.markdown(
    """
    <div id="analytics-section" class="section-banner-title" style="margin-top: 50px;">
        <span>District Assessment & Satellite Telemetry</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# Sleek Inline Control Strip (Replacing the Left Sidebar)
# Sleek Inline Control Strip (Replacing the Left Sidebar)
with st.container(border=True):
    c_dist, c_yr, c_win, c_btn, c_tal = st.columns([1.6, 0.9, 1.3, 1.2, 1.4], gap="small", vertical_alignment="bottom")

    with c_dist:
        dist_list = [d for d in DISTRICT_CONFIGS.keys() if d != "Ahmednagar"]
        if st.session_state.get("selected_district_box") not in dist_list:
            st.session_state.selected_district_box = st.session_state.district

        def _on_district_select_change():
            val = st.session_state.get("selected_district_box")
            if val:
                st.session_state.district = val
                st.session_state.map_district = val

        chosen_district = st.selectbox(
            "Select Maharashtra District",
            dist_list,
            format_func=lambda d: DISTRICT_CONFIGS.get(d, {}).get("label", d),
            key="selected_district_box",
            on_change=_on_district_select_change,
            help="Choose any of Maharashtra's 34 administrative units"
        )
        if chosen_district != st.session_state.district:
            st.session_state.district = chosen_district
            st.session_state.map_district = chosen_district
            district = chosen_district
            st.rerun()

    with c_yr:
        chosen_year = st.number_input(
            "Target Year",
            min_value=2020,
            max_value=DEFAULT_TARGET_YEAR,
            value=min(int(st.session_state.target_year), DEFAULT_TARGET_YEAR),
            step=1,
            help=f"Observational satellite data (Sentinel-2 MSI, NASA SMAP, CHIRPS) available for 2020–{DEFAULT_TARGET_YEAR}"
        )
        if chosen_year != st.session_state.target_year:
            st.session_state.target_year = chosen_year
            target_year = chosen_year
            _valid_opts = get_window_options_for_year(chosen_year)
            if st.session_state.get("analysis_window_box") not in _valid_opts:
                st.session_state.analysis_window_box = _valid_opts[0]
            st.rerun()

    with c_win:
        _win_opts = get_window_options_for_year(target_year)
        if st.session_state.get("analysis_window_box") not in _win_opts:
            st.session_state.analysis_window_box = _win_opts[0]
        win_choice = st.selectbox(
            "Month / Period",
            _win_opts,
            key="analysis_window_box",
            help="Analyze any individual month (e.g. December, November, July), Full Year (Jan–Dec), Seasonal Kharif (Jun–Sep), or Live Rolling 60-Day"
        )
        analysis_window = window_label_to_code(win_choice)
        if "_prev_win_choice" in st.session_state and st.session_state._prev_win_choice != win_choice:
            st.session_state._prev_win_choice = win_choice
            st.rerun()
        st.session_state._prev_win_choice = win_choice

    with c_btn:
        btn_clicked = st.button("🚀 Run Analysis", width="stretch")

    with c_tal:
        if st.button("📊 Taluka View", key="btn_open_taluka_ctrl", help=f"Open granular taluka-level tabular assessment for {district}", type="secondary", width="stretch"):
            st.session_state.current_view = "taluka_view"
            st.rerun()

    run_analysis = btn_clicked or auto_run_triggered or st.session_state.get("auto_run", False)
    if st.session_state.get("auto_run", False):
        st.session_state.auto_run = False

    st.markdown(
        f"""
        <div style="
            display: inline-flex;
            align-items: center;
            gap: 12px;
            padding: 8px 18px;
            margin: 10px 0 24px 0;
            background: color-mix(in srgb, var(--surface) 80%, transparent);
            border: 1px solid var(--line);
            border-radius: 999px;
            color: var(--muted);
            font-size: 0.8rem;
            font-family: var(--font-mono);
            box-shadow: 0 4px 12px -4px var(--shadow);
        ">
            <span style="color:var(--free);">●</span>
            <span>District: <strong style="color:var(--ink);">{district}</strong></span>
            <span style="color:var(--line);">|</span>
            <span>Target Year: <strong style="color:var(--ink);">{target_year}</strong></span>
            <span style="color:var(--line);">|</span>
            <span>Window: <strong style="color:var(--ink);">{win_choice}</strong></span>
            <span style="color:var(--line);">|</span>
            <span>Baseline: <strong style="color:var(--ink);">{BASELINE_YEARS[0]}–{BASELINE_YEARS[-1]}</strong></span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    cache_key = (district, int(target_year)) if analysis_window == "seasonal" else (district, int(target_year), analysis_window)
    now = datetime.datetime.now()
    month_tag = f"{now.year}_{now.month:02d}"
    win_sfx = window_cache_suffix(analysis_window)
    disk_cache_file = os.path.join(CACHE_DIR, f"drought_{district}_{int(target_year)}{win_sfx}_{month_tag}.json")

    if run_analysis:

        st.session_state.map_district = district

        # Fast path: instant memory cache if tiles are still valid
        cached_mem = st.session_state.district_session_cache.get(cache_key)
        if cached_mem and is_tile_url_valid(cached_mem.get("class_tile_url")):
            st.session_state.gee_results = cached_mem
            st.session_state.gee_error = None
        else:
            # Check disk cache with active tile URLs before attempting GEE connection handshake
            disk_result = None
            if os.path.exists(disk_cache_file):
                try:
                    with open(disk_cache_file, "r", encoding="utf-8") as f:
                        disk_result = json.load(f)
                except Exception:
                    disk_result = None

            if disk_result and is_tile_url_valid(disk_result.get("class_tile_url")):
                st.session_state.district_session_cache[cache_key] = disk_result
                st.session_state.gee_results = disk_result
                st.session_state.gee_error = None
            else:
                # GEE connection genuinely needed (first run or expired tiles)
                with st.spinner("Connecting to Earth Engine..."):
                    gee_ok, gee_message = get_gee_connection()

                if not gee_ok:
                    st.session_state.gee_error = gee_message
                    st.error("Google Earth Engine initialization failed.")
                else:
                    with st.spinner(f"Running drought analysis for {district} ({win_choice})..."):
                        try:
                            st.session_state.gee_results = cached_gee_analysis(
                                district,
                                int(target_year),
                                analysis_window=analysis_window,
                            )
                            st.session_state.gee_error = None
                        except Exception as e:
                            st.session_state.gee_results = None
                            st.session_state.gee_error = str(e)

        # Keep 3D Map snapshot pill synced with the month that was just run
        if st.session_state.get("gee_results") and analysis_window.startswith("month_"):
            try:
                _run_m = int(analysis_window.split("_")[1])
                _run_tag = f"{int(target_year)}_{_run_m:02d}"
                _cur_tag_now = datetime.datetime.now().strftime("%Y_%m")
                if _run_tag == _cur_tag_now:
                    _target_pill = f"Current ({datetime.datetime.now().strftime('%b %Y')})"
                else:
                    _run_lbl = datetime.date(int(target_year), _run_m, 1).strftime("%b %Y")
                    _target_pill = _run_lbl
                if st.session_state.get("map_3d_period_selector") != _target_pill:
                    st.session_state._pending_map_pill = _target_pill
                    st.rerun()
            except Exception:
                pass
    else:
        # On page reload (or switching window/view), auto-hydrate from current-month cache
        cur_res = st.session_state.get("gee_results")
        needs_sync = (
            not isinstance(cur_res, dict)
            or cur_res.get("district") != district
            or int(cur_res.get("target_year", target_year)) != int(target_year)
            or cur_res.get("analysis_window", "seasonal") != analysis_window
        )
        if needs_sync:
            hydrated = st.session_state.district_session_cache.get(cache_key)
            if not hydrated and os.path.exists(disk_cache_file):
                try:
                    with open(disk_cache_file, "r", encoding="utf-8") as f:
                        hydrated = json.load(f)
                    if isinstance(hydrated, dict) and "drought_score" in hydrated:
                        st.session_state.district_session_cache[cache_key] = hydrated
                except Exception:
                    hydrated = None
            if isinstance(hydrated, dict) and "drought_score" in hydrated:
                st.session_state.gee_results = hydrated
                st.session_state.gee_error = None
            elif isinstance(cur_res, dict):
                st.session_state.gee_results = None


# ============================================================
# RESULTS
# ============================================================

results = (
    st.session_state.gee_results
    if mode == "Live GEE"
    else None
)

if results:
    _do_scroll = bool(st.session_state.pop("_scroll_to_analytics", False))
    _scroll_js = (
        "const el = doc.getElementById('analytics-section'); if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });"
        if _do_scroll
        else """
                const url = new URL(win.location.href);
                if (url.searchParams.has('autorun')) {
                    url.searchParams.delete('autorun');
                    win.history.replaceState({}, '', url.toString());
                    const el = doc.getElementById('analytics-section');
                    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
                }
        """
    )
    components.html(
        f"""
        <script>
        (function() {{
            try {{
                const win = window.parent;
                const doc = win.document;
                
                // Hide map loader cleanly
                const loader = doc.getElementById('dv-map-loader');
                if (loader) loader.style.display = 'none';

                // Scroll to results on the same page cleanly without altering URL
                {_scroll_js}
            }} catch(e) {{}}
        }})();
        </script>
        """,
        height=0,
        width=0,
    )


# ============================================================
# TABS
# ============================================================

overview_tab, map_tab, analytics_tab, compare_tab, ai_tab = (
    st.tabs(
        [
            "Overview",
            "Live Map",
            "Analytics",
            "Compare & Benchmark",
            "AI Model",
        ]
    )
)


# ============================================================
# OVERVIEW TAB
# ============================================================

with overview_tab:

    if mode == "Live GEE" and results:

        st.markdown(
            """
            <div class="section-head">

                <div class="section-title">
                    District overview
                </div>

                <div class="section-caption">
                    Latest analysis
                </div>

            </div>
            """,
            unsafe_allow_html=True,
        )

        score = float(
            results.get(
                "drought_score",
                0,
            )
        )

        risk_area = float(
            results.get(
                "high_risk_km2",
                0,
            )
        )

        persistence = float(
            results.get(
                "persistence",
                0,
            )
        )

        total_area = float(
            results.get(
                "total_area_km2",
                0,
            )
        )

        risk_pct = float(
            results.get(
                "high_risk_percent",
                0,
            )
        )

        cols = st.columns(4)

        cards = [

            (
                "OVERALL DROUGHT SCORE",
                f"{score:.4f}",
                "0 = low stress · 1 = high stress",
            ),

            (
                "HIGH RISK AREA",
                f"{risk_area:,.2f} km²",
                f"{risk_pct:.2f}% of analysed area",
            ),

            (
                "STRESS PERSISTENCE",
                f"{persistence:.2f} / 3",
                "Number of stressed seasons",
            ),

            (
                "ANALYSED AREA",
                f"{total_area:,.2f} km²",
                f"{district} district",
            ),

        ]

        for col, card in zip(
            cols,
            cards,
        ):

            label, value, help_text = card

            with col:

                st.markdown(
                    f"""
                    <div class="metric-card">

                        <div class="metric-label">
                            {label}
                        </div>

                        <div class="metric-value">
                            {value}
                        </div>

                        <div class="metric-help">
                            {help_text}
                        </div>

                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        # ----------------------------------------------------
        # Risk snapshot
        # ----------------------------------------------------

        st.markdown(
            """
            <div class="section-head">

                <div class="section-title">
                    Risk snapshot
                </div>

                <div class="section-caption">
                    Score + persistence assessment
                </div>

            </div>
            """,
            unsafe_allow_html=True,
        )

        left, right = st.columns(
            [1.35, 1]
        )

        severe_core_pct = float(results.get("severe_core_percent", 0.0) or 0.0)
        drought_affected_pct = float(results.get("drought_affected_percent", risk_pct) or risk_pct)

        # Government of Maharashtra (Manual for Drought Management, 2016):
        # A district crosses into Severe/Crisis territory when:
        #   - Score >= 0.60 (multi-indicator severe stress), OR
        #   - Severe core >= 25% (VCI<40 + elevated stress on >25% of area), OR
        #   - Drought-affected area >= 50% (class >=3 covers majority)
        # Both the score and area coverage are surfaced so the user understands the trigger.

        if score >= 0.80 or severe_core_pct >= 40.0:
            risk_label = "D4 — Exceptional Drought"
            risk_color = "#c0392b"
            trigger = "composite score" if score >= 0.80 else f"severe core {severe_core_pct:.1f}%"
            risk_desc = f"Acute multi-indicator failure. Triggered by {trigger}."

        elif severe_core_pct >= 25.0 or drought_affected_pct >= 50.0:
            risk_label = "D3 — Severe Drought (Area Trigger)"
            risk_color = "#ed5b5b"
            trigger = f"severe core {severe_core_pct:.1f}%" if severe_core_pct >= 25.0 else f"{drought_affected_pct:.1f}% area affected"
            risk_desc = f"Govt Trigger Met: {trigger}. Score {score:.4f} reflects spatial mean across district."

        elif score >= 0.60 or drought_affected_pct >= 35.0:
            risk_label = "D2 — Severe Drought (Score)"
            risk_color = "#e67e22"
            risk_desc = f"Composite stress score {score:.4f} above severe threshold."

        elif score >= 0.40 or drought_affected_pct >= 20.0:
            risk_label = "D1 — Moderate Drought"
            risk_color = "#ef8a45"
            risk_desc = f"Moderate stress. Drought score: {score:.4f}, affected: {drought_affected_pct:.1f}%."

        elif score >= 0.20 or drought_affected_pct >= 10.0:
            risk_label = "D0 — Abnormally Dry"
            risk_color = "#f5c451"
            risk_desc = "Below-normal moisture. Monitoring required."

        else:
            risk_label = "No Drought / Normal"
            risk_color = "#55d98b"
            risk_desc = "Adequate precipitation and healthy vegetative indices."

        with left:

            st.markdown(
                f"""
                <div class="glass" style="height:100%; display:flex; flex-direction:column;">

                    <div style="
                        color:var(--muted);
                        font-size:.72rem;
                        text-transform:uppercase;
                        letter-spacing:.09em;
                        font-weight:700;
                        margin-bottom:13px;
                    ">
                        Current assessment
                    </div>

                    <div style="
                        flex:1;
                        padding:18px;
                        border-radius:13px;
                        border:1px solid {risk_color}44;
                        background:{risk_color}0d;
                        display:flex;
                        flex-direction:column;
                        justify-content:center;
                    ">

                        <div style="
                            color:{risk_color};
                            font-size:1.3rem;
                            font-weight:800;
                        ">
                            {risk_label}
                        </div>

                        <div style="
                            color:var(--muted);
                            font-size:.78rem;
                            margin-top:8px;
                            line-height:1.6;
                        ">
                            {risk_desc}
                            <br>
                            District drought score:
                            <b style="color:var(--ink);">
                                {score:.4f}
                            </b>
                            &nbsp;·&nbsp;
                            Affected coverage:
                            <b style="color:var(--ink);">
                                {drought_affected_pct:.1f}% ({risk_area:,.1f} km²)
                            </b>
                        </div>

                    </div>

                </div>
                """,
                unsafe_allow_html=True,
            )

        with right:

            st.markdown(
                f"""
                <div class="glass" style="height:100%; display:flex; flex-direction:column;">

                    <div style="
                        color:var(--muted);
                        font-size:.72rem;
                        text-transform:uppercase;
                        letter-spacing:.09em;
                        font-weight:700;
                        margin-bottom:13px;
                    ">
                        Study configuration
                    </div>

                    <div style="
                        flex:1;
                        padding:14px 18px;
                        border-radius:13px;
                        border:1px solid var(--line);
                        background:color-mix(in srgb, var(--surface) 50%, transparent);
                        display:flex;
                        flex-direction:column;
                        justify-content:space-between;
                        gap:7px;
                    ">
                        <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid color-mix(in srgb, var(--line) 40%, transparent); padding-bottom:5px;">
                            <span style="color:var(--muted); font-size:.78rem; font-weight:600;">District</span>
                            <span style="color:var(--ink); font-size:.82rem; font-weight:700;">{district}</span>
                        </div>
                        <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid color-mix(in srgb, var(--line) 40%, transparent); padding-bottom:5px;">
                            <span style="color:var(--muted); font-size:.78rem; font-weight:600;">Target year</span>
                            <span style="color:var(--ink); font-size:.82rem; font-weight:700; font-family:var(--font-mono, monospace);">{target_year}</span>
                        </div>
                        <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid color-mix(in srgb, var(--line) 40%, transparent); padding-bottom:5px;">
                            <span style="color:var(--muted); font-size:.78rem; font-weight:600;">Baseline</span>
                            <span style="color:var(--ink); font-size:.82rem; font-weight:700; font-family:var(--font-mono, monospace);">{BASELINE_YEARS[0]}–{BASELINE_YEARS[-1]}</span>
                        </div>
                        <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid color-mix(in srgb, var(--line) 40%, transparent); padding-bottom:5px;">
                            <span style="color:var(--muted); font-size:.78rem; font-weight:600;">Sensor</span>
                            <span style="color:var(--free); font-size:.80rem; font-weight:600;">Sentinel-2 MSI</span>
                        </div>
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <span style="color:var(--muted); font-size:.78rem; font-weight:600;">Indices</span>
                            <span style="color:var(--ink); font-size:.80rem; font-weight:700;">NDVI + NDMI (VCI/SPI)</span>
                        </div>
                    </div>

                </div>
                """,
                unsafe_allow_html=True,
            )

        # Water Resources Department (WRD) Feeder Reservoir Live Telemetry
        try:
            from src.data.maharashtra_reservoirs import get_district_reservoir_telemetry
            wrd_res = get_district_reservoir_telemetry(district)
        except Exception:
            wrd_res = None

        if wrd_res:
            res_dam = wrd_res.get("primary_dam", "Regional Reservoir")
            res_pct = float(wrd_res.get("storage_pct", 50.0))
            res_live = float(wrd_res.get("current_live_storage_tmc", 0.0))
            res_cap = float(wrd_res.get("live_capacity_tmc", 0.0))
            res_stat = wrd_res.get("status", "Moderate")
            res_col = wrd_res.get("badge_color", "#eab308")
            res_adv = wrd_res.get("wrd_advisory", "")
            cmd_tals = ", ".join(wrd_res.get("command_talukas", [])[:6])

            st.markdown(
                f"""
                <div class="glass" style="margin-top:16px; padding:18px 22px; border-left:4px solid {res_col};">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:10px;">
                        <div style="display:flex; align-items:center; gap:10px;">
                            <span style="font-size:20px;">🌊</span>
                            <div>
                                <div style="color:var(--muted); font-size:.72rem; text-transform:uppercase; letter-spacing:.09em; font-weight:700;">
                                    WRD Maharashtra · Feeder Reservoir Telemetry
                                </div>
                                <div style="color:var(--ink); font-size:1.05rem; font-weight:800;">
                                    {res_dam}
                                </div>
                            </div>
                        </div>
                        <span style="font-size:12px; font-weight:700; padding:4px 10px; border-radius:6px; background:{res_col}18; color:{res_col}; border:1px solid {res_col};">
                            {res_stat} · {res_pct}% Live Storage
                        </span>
                    </div>
                    <div style="display:grid; grid-template-columns:1.2fr 1.8fr; gap:16px; align-items:center;">
                        <div>
                            <div style="display:flex; justify-content:space-between; font-size:12px; color:var(--muted); margin-bottom:4px;">
                                <span>Live: <strong style="color:var(--ink);">{res_live} TMC</strong> / {res_cap} TMC</span>
                                <strong style="color:{res_col};">{res_pct}%</strong>
                            </div>
                            <div style="background:rgba(148,163,184,0.2); width:100%; height:6px; border-radius:4px; overflow:hidden;">
                                <div style="background:{res_col}; width:{min(100, res_pct)}%; height:100%; border-radius:4px;"></div>
                            </div>
                            <div style="font-size:11px; color:var(--muted); margin-top:5px;">
                                Command Talukas: <span style="color:var(--ink);">{cmd_tals or 'Rainfed'}</span>
                            </div>
                        </div>
                        <div style="font-size:12px; color:var(--muted); line-height:1.5; border-left:1px solid var(--line); padding-left:14px;">
                            <strong style="color:var(--ink);">Canal Advisory:</strong> {res_adv}
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )

        # Statutory Memorandum & Taluka Drilldown Action Bar
        st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
        c_memo_main, c_taluka_main = st.columns([1.5, 1.5], gap="medium")
        with c_memo_main:
            if st.button(
                f"🏛️ Generate Statutory Drought Memorandum (PDF)",
                key="btn_open_memo_overview",
                help=f"Generate official Government Scarcity Memorandum with SDRF financial assistance estimates for {district}",
                type="primary",
                width="stretch"
            ):
                from src.data.maharashtra_talukas import compute_taluka_metrics
                from src.components.drought_memorandum import show_memorandum_dialog
                tal_m = compute_taluka_metrics(district, results)
                show_memorandum_dialog(district, target_year, results, tal_m, wrd_res or {})

        with c_taluka_main:
            if st.button(
                f"📊 Drill Down into {district} Taluka Table",
                key="btn_open_taluka_overview",
                help=f"Open granular taluka-level tabular breakdown for {district}",
                type="secondary",
                width="stretch"
            ):
                st.session_state.current_view = "taluka_view"
                st.rerun()

    elif mode == "Live GEE":

        st.markdown(
            """
            <div class="glass"
                 style="padding:34px;">

                <div class="eyebrow" style="color:var(--free);">
                    Ready for analysis
                </div>

                <h2 style="margin:0 0 10px 0; color:var(--ink);">
                    No analysis loaded yet.
                </h2>

                <p style="
                    color:var(--muted);
                    max-width:650px;
                    line-height:1.65;
                ">
                    Configure the district and target year
                    in the control strip above, then run the drought
                    analysis to generate your risk map and
                    quantitative assessment.
                </p>

            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.session_state.gee_error:

            st.error(
                "GEE Execution Error: "
                + st.session_state.gee_error
            )

    else:

        st.markdown(
            """
            <div class="glass"
                 style="padding:34px;">

                <div class="eyebrow">
                    Offline AI workspace
                </div>

                <h2 style="margin:0;">
                    Local inference mode
                </h2>

                <p style="
                    color:var(--muted);
                    max-width:650px;
                    line-height:1.65;
                ">
                    Test your multispectral drought
                    segmentation pipeline locally without
                    consuming Google Earth Engine quota.
                </p>

            </div>
            """,
            unsafe_allow_html=True,
        )


# ============================================================
# LIVE MAP TAB
# ============================================================

with map_tab:

    st.markdown(
        """
        <div class="section-head">

            <div>
                <div class="section-title">
                    Interactive drought map
                </div>

                <div class="section-caption">
                    Satellite · drought score · classification
                </div>
            </div>

        </div>
        """,
        unsafe_allow_html=True,
    )

    if results:

        _cur_d = results.get("district", district)
        _active_unet = st.session_state.get("live_unet_overlay")
        _has_unet_for_dist = bool(_active_unet and _active_unet.get("district") == _cur_d)

        c_um1, c_um2 = st.columns([2.6, 1.4], vertical_alignment="center")
        with c_um1:
            if _has_unet_for_dist:
                st.caption(f"PyTorch U-Net Sentinel-2 layer active for **{_cur_d}** ({_active_unet.get('window', '')}). Toggle it in the top-right Leaflet layer control.")
            else:
                st.caption("Compare Google Earth Engine drought tiles + Sentinel-1 SAR (cloud-free) against your trained PyTorch U-Net.")
        with c_um2:
            if st.button(
                "🧠 Overlay Live U-Net on Map" if not _has_unet_for_dist else "🔄 Refresh U-Net Overlay",
                key=f"btn_unet_map_{_cur_d}",
                width="stretch",
            ):
                if not INFERENCE_AVAILABLE:
                    st.warning("PyTorch inference engine unavailable.")
                else:
                    with st.spinner(f"Running PyTorch U-Net on live Sentinel-2 patch for {_cur_d}..."):
                        try:
                            bands, p_meta = fetch_live_sentinel2_patch(
                                district_name=_cur_d,
                                target_year=int(target_year),
                                size=256,
                                analysis_window=results.get("analysis_window", "seasonal"),
                            )
                            eng = get_inference_engine()
                            mask, mask_rgb, _, _, _ = eng.predict(bands, region_name=_cur_d)
                            st.session_state.live_unet_overlay = {
                                "district": _cur_d,
                                "mask_rgb": mask_rgb,
                                "bounds": p_meta.get("bounds"),
                                "window": p_meta.get("window", ""),
                            }
                            st.rerun()
                        except Exception as ue:
                            st.error(f"U-Net overlay failed: {ue}")

        try:

            drought_map = build_map(
                results,
                unet_overlay=st.session_state.get("live_unet_overlay"),
            )

            st_folium(
                drought_map,
                key=f"drought_folium_map_{results.get('district')}_{target_year}_{'unet' if _has_unet_for_dist else 'gee'}",
                width=None,
                height=650,
                returned_objects=[],
            )

        except Exception as e:

            st.error(
                "Map rendering failed."
            )

            st.exception(e)

    else:

        st.markdown(
            """
            <div class="glass"
                 style="
                    height:390px;
                    display:flex;
                    align-items:center;
                    justify-content:center;
                    text-align:center;
                 ">

                <div>

                    <div style="font-size:2.2rem;">
                        🗺️
                    </div>

                    <h3>
                        No map data available
                    </h3>

                    <div style="
                        color:var(--muted);
                        font-size:.8rem;
                    ">
                        Run a GEE analysis to populate
                        the live map.
                    </div>

                </div>

            </div>
            """,
            unsafe_allow_html=True,
        )


# ============================================================
# ANALYTICS TAB
# ============================================================

with analytics_tab:

    st.markdown(
        """
        <div class="section-head">

            <div>
                <div class="section-title">
                    Drought analytics
                </div>

                <div class="section-caption">
                    Quantitative output from the GEE pipeline
                </div>
            </div>

        </div>
        """,
        unsafe_allow_html=True,
    )

    if results:

        score = float(
            results.get(
                "drought_score",
                0,
            )
        )

        persistence = float(
            results.get(
                "persistence",
                0,
            )
        )

        risk_pct = float(
            results.get(
                "high_risk_percent",
                0,
            )
        )

        risk_area = float(
            results.get(
                "high_risk_km2",
                0,
            )
        )

        total_area = float(
            results.get(
                "total_area_km2",
                0,
            )
        )

        c1, c2 = st.columns(2)

        with c1:
            st.markdown(
                f"""
                <div class="stat-card" style="background:var(--surface); border:1px solid var(--line); border-radius:18px; padding:22px; box-shadow:0 10px 24px -10px var(--shadow);">
                    <div style="font-family:var(--font-mono); font-size:11px; text-transform:uppercase; letter-spacing:0.1em; color:var(--muted); margin-bottom:6px;">Composite Drought Score</div>
                    <div style="font-family:var(--font-display); font-size:2.4rem; font-weight:700; color:var(--ink); margin-bottom:12px;">{score:.4f}</div>
                    <div style="height:10px; border-radius:5px; background:color-mix(in srgb, var(--line) 60%, transparent); overflow:hidden; margin-bottom:8px;">
                        <div style="height:100%; border-radius:5px; width:{min(score*100, 100):.1f}%; background:linear-gradient(90deg, var(--free), var(--busy));"></div>
                    </div>
                    <div style="display:flex; justify-content:space-between; font-size:11px; color:var(--muted); font-family:var(--font-mono);">
                        <span>0.00 (Low Stress)</span>
                        <span>1.00 (Extreme)</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with c2:
            st.markdown(
                f"""
                <div class="stat-card" style="background:var(--surface); border:1px solid var(--line); border-radius:18px; padding:22px; box-shadow:0 10px 24px -10px var(--shadow);">
                    <div style="font-family:var(--font-mono); font-size:11px; text-transform:uppercase; letter-spacing:0.1em; color:var(--muted); margin-bottom:6px;">High-Risk Area Coverage</div>
                    <div style="font-family:var(--font-display); font-size:2.4rem; font-weight:700; color:{'var(--busy)' if risk_pct > 25 else 'var(--free)'}; margin-bottom:12px;">{risk_pct:.2f}%</div>
                    <div style="height:10px; border-radius:5px; background:color-mix(in srgb, var(--line) 60%, transparent); overflow:hidden; margin-bottom:8px;">
                        <div style="height:100%; border-radius:5px; width:{min(risk_pct, 100):.1f}%; background:{'var(--busy)' if risk_pct > 25 else 'var(--free)'};"></div>
                    </div>
                    <div style="display:flex; justify-content:space-between; font-size:11px; color:var(--muted); font-family:var(--font-mono);">
                        <span>0% Clean</span>
                        <span>{risk_area:,.1f} km² affected</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        # Minimal Benchmark-Centered Indicator Level Gauges (Rain, Soil, VCI, Groundwater, Reservoir, DSI)
        try:
            from src.components.level_gauge import build_district_gauge_specs, render_level_gauge_panel
            from src.data.maharashtra_talukas import compute_taluka_metrics as _ctm_gauge
            from src.data.maharashtra_reservoirs import get_district_reservoir_telemetry as _gdrt_gauge

            _tal_g = _ctm_gauge(district, results)
            _res_g = _gdrt_gauge(district)
            _specs_g = build_district_gauge_specs(results, _tal_g, _res_g)
            st.markdown(
                render_level_gauge_panel(
                    f"Hydrological & Satellite Index Benchmarks · {district}",
                    "Center tick marks healthy normal benchmark · Arrow pin marks current district standing",
                    _specs_g,
                ),
                unsafe_allow_html=True,
            )
        except Exception as _ge:
            st.caption(f"Indicator gauges unavailable: {_ge}")

        # Monthly Monsoon & NDVI Trajectory Chart (Target Year vs Rolling Normal)
        st.markdown(
            f'<div class="section-head" style="margin-top:14px;">'
            f'<div class="section-title">Monthly Monsoon &amp; Vegetation Trajectory</div>'
            f'<div class="section-caption">Rainfall (CHIRPS mm) &amp; Canopy NDVI vs. {_baseline_str} Historical Baseline</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        _ts_norm_d = "Ahilyanagar" if district == "Ahmednagar" else district
        _ts_cache_path = os.path.join(CACHE_DIR, f"timeseries_{_ts_norm_d}_{int(target_year)}.json")
        _ts_key = f"ts_data_{_ts_norm_d}_{int(target_year)}_{_baseline_str}"

        if _ts_key not in st.session_state and os.path.exists(_ts_cache_path):
            try:
                with open(_ts_cache_path, "r", encoding="utf-8") as _tf:
                    _loaded_ts = json.load(_tf)
                if _loaded_ts.get("baseline_window") == _baseline_str:
                    st.session_state[_ts_key] = _loaded_ts
            except Exception:
                pass

        if _ts_key not in st.session_state:
            _c_ts1, _c_ts2 = st.columns([2.5, 1.3], vertical_alignment="center")
            with _c_ts1:
                st.info(f"Load month-by-month CHIRPS precipitation & MODIS NDVI trajectory for **{_ts_norm_d} ({target_year})** vs **{_baseline_str}** baseline (cached locally after first run).")
            with _c_ts2:
                if st.button(f"📈 Load {target_year} Trajectory", key=f"btn_load_ts_{_ts_norm_d}_{target_year}", width="stretch"):
                    with st.spinner(f"Fetching monthly trajectory for {_ts_norm_d} ({target_year})..."):
                        try:
                            st.session_state[_ts_key] = fetch_monthly_trajectory(_ts_norm_d, int(target_year))
                            st.rerun()
                        except Exception as _tse:
                            st.error(f"Could not fetch monthly trajectory: {_tse}")
        else:
            try:
                import plotly.graph_objects as go

                _ts = st.session_state[_ts_key]
                _ts_base_lbl = _ts.get("baseline_window") or _baseline_str
                _months = _ts.get("months", [])
                _rain_y = list(_ts.get("target_rain_mm", []))
                _ndvi_y = list(_ts.get("target_ndvi", []))
                # Hide trailing zero placeholders in current year when satellite archives haven't ingested yet
                if int(target_year) >= datetime.date.today().year:
                    for _idx in range(len(_ndvi_y)):
                        if _idx >= 9 and (_ndvi_y[_idx] is None or _ndvi_y[_idx] == 0.0):
                            _ndvi_y[_idx] = None
                    for _idx in range(len(_rain_y) - 1, -1, -1):
                        if _idx >= 9 and (_rain_y[_idx] is None or _rain_y[_idx] == 0.0):
                            _rain_y[_idx] = None
                        else:
                            break

                _ch1, _ch2 = st.columns(2, gap="medium")
                _plot_cfg = {"displayModeBar": "hover", "displaylogo": False}

                with _ch1:
                    _fig_r = go.Figure()
                    _fig_r.add_bar(
                        x=_months,
                        y=_rain_y,
                        name=f"{target_year} Rainfall (mm)",
                        marker_color="#0284c7",
                    )
                    _fig_r.add_scatter(
                        x=_months,
                        y=_ts.get("hist_rain_mm", []),
                        name=f"{_ts_base_lbl} Normal",
                        mode="lines+markers",
                        line=dict(color="#d97706", width=2.4, dash="dash"),
                    )
                    _fig_r.update_layout(
                        title=dict(text=f"Monthly Precipitation · {_ts_norm_d}", x=0.0, xanchor="left", y=0.96, yanchor="top", font=dict(size=14)),
                        height=330,
                        margin=dict(l=46, r=16, t=44, b=56),
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="rgba(0,0,0,0)",
                        font=dict(size=11),
                        legend=dict(orientation="h", yanchor="top", y=-0.18, x=0.5, xanchor="center"),
                        yaxis=dict(title="mm", gridcolor="rgba(148,163,184,0.20)"),
                        xaxis=dict(gridcolor="rgba(148,163,184,0.14)"),
                    )
                    st.plotly_chart(_fig_r, width="stretch", config=_plot_cfg)

                with _ch2:
                    _fig_n = go.Figure()
                    _fig_n.add_scatter(
                        x=_months,
                        y=_ts.get("hist_ndvi", []),
                        name=f"{_ts_base_lbl} Normal",
                        mode="lines",
                        line=dict(color="#64748b", width=2.2, dash="dash"),
                    )
                    _fig_n.add_scatter(
                        x=_months,
                        y=_ndvi_y,
                        name=f"{target_year} NDVI",
                        mode="lines+markers",
                        connectgaps=False,
                        fill="tozeroy",
                        fillcolor="rgba(16,185,129,0.16)",
                        line=dict(color="#10b981", width=2.6),
                    )
                    _fig_n.update_layout(
                        title=dict(text=f"Monthly Vegetation NDVI · {_ts_norm_d}", x=0.0, xanchor="left", y=0.96, yanchor="top", font=dict(size=14)),
                        height=330,
                        margin=dict(l=46, r=16, t=44, b=56),
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="rgba(0,0,0,0)",
                        font=dict(size=11),
                        legend=dict(orientation="h", yanchor="top", y=-0.18, x=0.5, xanchor="center"),
                        yaxis=dict(title="NDVI", range=[0, 0.85], gridcolor="rgba(148,163,184,0.20)"),
                        xaxis=dict(gridcolor="rgba(148,163,184,0.14)"),
                    )
                    st.plotly_chart(_fig_n, width="stretch", config=_plot_cfg)
            except Exception as _pe:
                st.caption(f"Chart rendering warning: {_pe}")

        st.markdown(
            '<div class="section-head">'
            '<div class="section-title">'
            'Computed statistics'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

        stat_rows = [
            ("Drought Score", f"{score:.4f}"),
            ("Stress Persistence", f"{persistence:.2f} / 3"),
            ("High Risk Area", f"{risk_area:,.2f} km²"),
            ("High Risk Coverage", f"{risk_pct:.2f}%"),
            ("Total Analysed Area", f"{total_area:,.2f} km²"),
        ]
        rows_html = "".join(
            f"<tr><td>{k}</td><td class='dv-val'>{v}</td></tr>"
            for k, v in stat_rows
        )
        st.markdown(
            "<div class='dv-stat-table-wrap'>"
            "<table class='dv-stat-table'>"
            "<thead><tr><th>Metric</th><th>Value</th></tr></thead>"
            f"<tbody>{rows_html}</tbody>"
            "</table>"
            "</div>",
            unsafe_allow_html=True,
        )

        with st.expander(
            "View raw GEE response"
        ):

            raw_results = {
                key: value
                for key, value in results.items()
                if key != "district_geojson"
            }

            st.json(
                raw_results
            )

    else:

        st.info(
            "Run a GEE analysis first to populate analytics."
        )


# ============================================================
# COMPARE & BENCHMARK TAB
# ============================================================

with compare_tab:

    try:
        from src.components.comparison_view import render_comparison_tab
        render_comparison_tab(district, target_year, results)
    except Exception as e:
        st.error(f"Error rendering comparison view: {e}")


# ============================================================
# AI MODEL TAB
# ============================================================

with ai_tab:

    st.markdown(
        """
        <div class="section-head">

            <div>
                <div class="section-title">
                    AI drought segmentation
                </div>

                <div class="section-caption">
                    Local multispectral inference pipeline
                </div>
            </div>

        </div>
        """,
        unsafe_allow_html=True,
    )

    model_left, model_right = st.columns(
        [1.15, 1]
    )

    with model_left:

        st.markdown(
            '<div class="glass">',
            unsafe_allow_html=True,
        )

        st.markdown(
            "#### Multispectral U-Net"
        )

        st.markdown(
            """
            <div style="
                color:var(--muted);
                font-size:.8rem;
                line-height:1.65;
            ">
                Four satellite bands are processed:
                <b>Blue, Green, Red and NIR</b>.
                The model produces a six-class drought
                severity segmentation.
            </div>
            """,
            unsafe_allow_html=True,
        )

        band_cols = st.columns(4)

        bands = [
            ("Blue", "B2"),
            ("Green", "B3"),
            ("Red", "B4"),
            ("NIR", "B8"),
        ]

        for col, (name, band) in zip(
            band_cols,
            bands,
        ):

            with col:

                st.markdown(
                    f"""
                    <div class="method-card">
                        <div class="method-title">
                            {name}
                        </div>

                        <div class="method-text">
                            {band}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        st.markdown(
            "</div>",
            unsafe_allow_html=True,
        )

    with model_right:

        st.markdown(
            '<div class="glass">',
            unsafe_allow_html=True,
        )

        st.markdown(
            "#### Model status"
        )

        has_w = False
        weights_status_html = '<span style="color:#f59e0b; font-weight:700;">Fallback Rule-Based DSI Mode (PyTorch unavailable)</span>'
        exec_mode_text = "Rule-Based Spectral DSI"

        if INFERENCE_AVAILABLE:
            engine = get_inference_engine()
            has_w = bool(engine and engine.has_weights)
            if has_w:
                w_mb = round(os.path.getsize(engine.weights_path) / (1024 * 1024), 2) if engine.weights_path and os.path.exists(engine.weights_path) else 7.84
                weights_status_html = f'<span style="color:#22c55e; font-weight:700;">Trained PyTorch Weights Loaded ({w_mb} MB)</span>'
                exec_mode_text = "Active Neural Tensor Forward Pass (torch.no_grad)"
                st.markdown(
                    """
                    <div class="status-pill" style="border-color:#22c55e; color:#22c55e;">
                        <span class="dv-live-dot" style="background:#22c55e; box-shadow:0 0 10px #22c55e;"></span>
                        PYTORCH U-NET · PRETRAINED WEIGHTS ACTIVE
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                weights_status_html = '<span style="color:#eab308; font-weight:700;">Hybrid NDVI/DSI Baseline (Weights Missing)</span>'
                exec_mode_text = "Hybrid Spectral Thresholding"
                st.markdown(
                    """
                    <div class="status-pill">
                        <span class="dv-live-dot"></span>
                        INFERENCE ENGINE READY (DSI HYBRID)
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        else:

            st.warning(
                "DroughtInferenceEngine could not be imported."
            )

        st.markdown(
            f"""
            <div style="
                margin-top:16px;
                color:var(--muted, #879a93);
                font-size:.78rem;
                line-height:1.8;
            ">
                <b style="color:var(--ink, #f2f7f4);">
                    Architecture:
                </b>
                Multispectral U-Net (DoubleConv, Skip-Connections)
                <br>
                <b style="color:var(--ink, #f2f7f4);">
                    Weights State:
                </b>
                {weights_status_html}
                <br>
                <b style="color:var(--ink, #f2f7f4);">
                    Input / Output:
                </b>
                4 Multispectral Bands (B2, B3, B4, B8) → 6 Drought Classes (D0–D4)
                <br>
                <b style="color:var(--ink, #f2f7f4);">
                    Execution Mode:
                </b>
                {exec_mode_text}
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown(
            "</div>",
            unsafe_allow_html=True,
        )

    st.markdown(
        '<div class="section-head">'
        '<div class="section-title">'
        'Live Sentinel-2 U-Net Inference & Offline Demo'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    size_col, severity_col, run_col, live_col = st.columns(
        [0.9, 1.1, 1.0, 1.2],
        gap="medium",
        vertical_alignment="bottom"
    )

    with size_col:

        image_size = st.selectbox(
            "Tile size (px)",
            [
                128,
                256,
                384,
                512,
            ],
            index=1,
        )

    with severity_col:

        severity = st.slider(
            "Synthetic drought severity",
            0.0,
            1.0,
            0.5,
            0.05,
        )

    with run_col:

        run_offline = st.button(
            "🧠 Run Local AI",
            width="stretch",
        )

    with live_col:

        run_live_patch = st.button(
            f"🛰️ Run on Live Sentinel-2 ({district})",
            width="stretch",
            help="Extracts a real 4-band Sentinel-2 SR patch (B2, B3, B4, B8) from Google Earth Engine and runs your trained PyTorch U-Net.",
        )

    if run_live_patch:

        if not INFERENCE_AVAILABLE:
            st.error("Inference engine is unavailable.")
        else:
            with st.spinner(f"Extracting live Sentinel-2 4-band patch for {district} & running PyTorch U-Net..."):
                try:
                    bands, patch_meta = fetch_live_sentinel2_patch(
                        district_name=district,
                        target_year=int(target_year),
                        size=int(image_size),
                        analysis_window=analysis_window,
                    )
                    engine = get_inference_engine()
                    mask, mask_rgb, stats, ndvi, mask_rgba = engine.predict(bands, region_name=district)
                    st.session_state.offline_result = {
                        "bands": bands,
                        "mask": mask,
                        "mask_rgb": mask_rgb,
                        "stats": stats,
                        "ndvi": ndvi,
                        "mask_rgba": mask_rgba,
                        "source_label": f"Real Sentinel-2 SR ({district}, {patch_meta['window']})",
                    }
                except Exception as e:
                    st.error(f"Live Sentinel-2 U-Net inference failed: {e}")

    if run_offline:

        if not INFERENCE_AVAILABLE:

            st.error(
                "Inference engine is unavailable."
            )

        else:

            with st.spinner(
                "Generating multispectral tile..."
            ):

                try:

                    bands = (
                        generate_synthetic_multispectral_tile(
                            size=int(image_size),
                            drought_severity=float(
                                severity
                            ),
                        )
                    )

                    engine = (
                        get_inference_engine()
                    )

                    output = engine.predict(
                        bands,
                        region_name=district,
                    )

                    (
                        mask,
                        mask_rgb,
                        stats,
                        ndvi,
                        mask_rgba,
                    ) = output

                    st.session_state.offline_result = {
                        "bands": bands,
                        "mask": mask,
                        "mask_rgb": mask_rgb,
                        "stats": stats,
                        "ndvi": ndvi,
                        "mask_rgba": mask_rgba,
                        "source_label": f"Synthetic 4-Band Tile (Severity={severity:.2f})",
                    }

                except Exception as e:

                    st.error(
                        "Offline inference failed."
                    )

                    st.exception(e)

    offline = (
        st.session_state.offline_result
    )

    if offline:
        _src_lbl = offline.get("source_label", "Multispectral Tile")
        st.markdown(
            f'<div class="section-head">'
            f'<div class="section-title">'
            f'Prediction output · {_src_lbl}'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        image_col, ndvi_col, stats_col = (
            st.columns(
                [1, 1, .85]
            )
        )

        with image_col:

            st.markdown(
                "#### Drought mask"
            )

            st.image(
                offline["mask_rgb"],
                width="stretch",
            )

        with ndvi_col:

            st.markdown(
                "#### NDVI response"
            )

            st.image(
                offline["ndvi"],
                width="stretch",
            )

        with stats_col:

            st.markdown(
                "#### Class distribution"
            )

            for item in offline["stats"]:

                st.write(
                    f"**{item['name']}** — "
                    f"{item['percentage']:.2f}%"
                )

    else:

        st.markdown(
            """
            <div class="glass"
                 style="padding:25px;">

                <div style="
                    color:var(--muted);
                    font-size:.8rem;
                    line-height:1.6;
                ">
                    Generate a local synthetic tile to
                    preview the AI segmentation workflow
                    without using Earth Engine quota.
                </div>

            </div>
            """,
            unsafe_allow_html=True,
        )


# ============================================================
# FOOTER
# ============================================================

st.markdown(
    """
    <div class="footer">
        DroughtVision AI · Sentinel-2 · NDVI · NDMI ·
        Multispectral U-Net · Google Earth Engine
    </div>
    """,
    unsafe_allow_html=True,
)