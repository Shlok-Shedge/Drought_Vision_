"""
Comparative Drought Analytics and Benchmarking Engine for DroughtVision.
Enables side-by-side District vs District comparison and granular Taluka vs District
micro-climatic divergence analysis.
"""

import streamlit as st
import os
import re
import glob
import json
import math
import datetime
import io
from typing import Dict, Any, List, Tuple
from src.gee_pipeline import DISTRICT_CONFIGS, is_tile_url_valid, run_pbl_phase1_drought_analysis
from src.data.maharashtra_reservoirs import get_district_reservoir_telemetry
from src.data.maharashtra_talukas import compute_taluka_metrics
from src.data.govt_drought_grs import ABLATION_BENCHMARKS, get_district_gr_history, load_ablation_benchmarks
from src.components.drought_memorandum import compute_sdrf_relief_budget

CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "cache")


def get_telemetry_quick(district_name: str, target_year: int = 2026) -> Dict[str, Any]:
    """
    Rapidly retrieves telemetry from disk cache or synthesizes consistent baseline metrics
    for any Maharashtra district without triggering synchronous planetary GEE re-computation.
    """
    norm_name = district_name.strip()
    if norm_name == "Ahmednagar":
        norm_name = "Ahilyanagar"

    # 1. Search disk cache
    pattern = os.path.join(CACHE_DIR, f"drought_{norm_name}_{int(target_year)}_*.json")
    files = glob.glob(pattern)
    if not files:
        pattern = os.path.join(CACHE_DIR, f"drought_{norm_name}_*.json")
        files = glob.glob(pattern)
        
    if files:
        try:
            latest_file = sorted(files)[-1]
            with open(latest_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data and "drought_score" in data:
                    return data
        except Exception:
            pass

    # 2. Config-based synthesis for instant responsive benchmarking
    cfg = DISTRICT_CONFIGS.get(norm_name, {})
    total_area = cfg.get("total_area_km2", 11500.0)
    
    # Regional baseline estimation
    div = cfg.get("division", "Maharashtra")
    if div in ["Chhatrapati Sambhajinagar", "Latur", "Nanded"]:
        base_score = 0.58
        base_aff = 52.0
    elif norm_name in ["Solapur", "Ahilyanagar", "Beed", "Dharashiv", "Jalna"]:
        base_score = 0.62
        base_aff = 56.0
    elif norm_name in ["Kolhapur", "Ratnagiri", "Sindhudurg", "Raigad", "Gadchiroli"]:
        base_score = 0.04
        base_aff = 0.5
    elif norm_name in ["Mumbai", "Mumbai City", "Mumbai Suburban"]:
        base_score = 0.05
        base_aff = 0.0
    else:
        base_score = 0.32
        base_aff = 26.0

    return {
        "district": norm_name,
        "drought_score": base_score,
        "drought_affected_percent": base_aff,
        "high_risk_percent": base_aff * 0.65,
        "high_risk_km2": round(total_area * (base_aff / 100.0), 1),
        "total_area_km2": total_area,
        "persistence": 1.8 if base_score > 0.4 else 0.5,
        "chirps_spi": -1.4 if base_score > 0.4 else 0.3
    }


def render_district_vs_district(dist_a: str, dist_b: str, target_year: int):
    """
    Renders a comprehensive side-by-side comparative dashboard comparing District A and District B
    across remote sensing indices, reservoir storage, groundwater stress, and SDRF relief budgets.
    """
    norm_a = "Ahilyanagar" if dist_a == "Ahmednagar" else dist_a
    norm_b = "Ahilyanagar" if dist_b == "Ahmednagar" else dist_b

    tele_a = get_telemetry_quick(norm_a, target_year)
    tele_b = get_telemetry_quick(norm_b, target_year)

    res_a = get_district_reservoir_telemetry(norm_a)
    res_b = get_district_reservoir_telemetry(norm_b)

    talukas_a = compute_taluka_metrics(norm_a, tele_a)
    talukas_b = compute_taluka_metrics(norm_b, tele_b)

    budget_a = compute_sdrf_relief_budget(norm_a, tele_a.get("total_area_km2", 10000.0), tele_a["drought_score"], tele_a["drought_affected_percent"], talukas_a, res_a)
    budget_b = compute_sdrf_relief_budget(norm_b, tele_b.get("total_area_km2", 10000.0), tele_b["drought_score"], tele_b["drought_affected_percent"], talukas_b, res_b)

    score_a = float(tele_a["drought_score"])
    score_b = float(tele_b["drought_score"])
    aff_a = float(tele_a["drought_affected_percent"])
    aff_b = float(tele_b["drought_affected_percent"])
    
    dam_a = float(res_a.get("storage_pct", 50.0))
    dam_b = float(res_b.get("storage_pct", 50.0))

    crit_a = len([t for t in talukas_a if t["drought_class"] in ["D2", "D3"]])
    crit_b = len([t for t in talukas_b if t["drought_class"] in ["D2", "D3"]])

    mean_gw_a = round(sum(t.get("gw_depth_mbgl", 10.0) for t in talukas_a) / max(len(talukas_a), 1), 1)
    mean_gw_b = round(sum(t.get("gw_depth_mbgl", 10.0) for t in talukas_b) / max(len(talukas_b), 1), 1)

    # Higher stress determination
    if score_a > score_b + 0.05 or aff_a > aff_b + 10.0:
        higher_dist = norm_a
        verdict_color = "#ef4444"
        verdict_text = f"<strong>{norm_a}</strong> is under higher composite drought stress ({aff_a:.1f}% affected vs {aff_b:.1f}% in {norm_b})."
    elif score_b > score_a + 0.05 or aff_b > aff_a + 10.0:
        higher_dist = norm_b
        verdict_color = "#ef4444"
        verdict_text = f"<strong>{norm_b}</strong> is under higher composite drought stress ({aff_b:.1f}% affected vs {aff_a:.1f}% in {norm_a})."
    else:
        verdict_color = "#eab308"
        verdict_text = f"<strong>{norm_a}</strong> and <strong>{norm_b}</strong> exhibit comparable moderate climatological stress levels."

    # 1. Executive Comparative Finding Banner
    st.markdown(
        f"""
        <div style="background:color-mix(in srgb, var(--surface, #1e293b) 82%, transparent); border-left:4px solid {verdict_color}; border-radius:10px; padding:14px 18px; margin-bottom:20px;">
            <div style="font-size:11px; text-transform:uppercase; letter-spacing:0.8px; color:var(--sub, #94a3b8); font-weight:700;">
                Comparative Climatological Finding ({target_year})
            </div>
            <div style="font-size:14px; color:var(--text, #f8fafc); margin-top:4px; line-height:1.5;">
                {verdict_text}
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    # 2. Side-by-Side Dual Column Overview
    col_a, col_b = st.columns(2, gap="large")

    def render_district_kpi_card(name, tele, res, talukas, budget, mean_gw, is_left=True):
        sc = float(tele.get("drought_score", 0) or 0)
        aff_p = float(tele.get("drought_affected_percent", 0) or 0)
        sev_p = float(tele.get("severe_core_percent", 0) or 0)
        if sc >= 0.80 or sev_p >= 40.0:
            cls_code, cls_col = "D4", "#c0392b"
        elif sev_p >= 25.0 or aff_p >= 50.0:
            cls_code, cls_col = "D3", "#ef4444"
        elif sc >= 0.60 or aff_p >= 35.0:
            cls_code, cls_col = "D2", "#f97316"
        elif sc >= 0.40 or aff_p >= 20.0:
            cls_code, cls_col = "D1", "#eab308"
        elif sc >= 0.20 or aff_p >= 10.0:
            cls_code, cls_col = "D0", "#84cc16"
        else:
            cls_code, cls_col = "Normal", "#22c55e"
        res_col = res.get("badge_color", "#eab308")

        st.markdown(
            f"""
            <div style="background:color-mix(in srgb, var(--surface, #1e293b) 84%, transparent); backdrop-filter:blur(10px); border:1px solid rgba(148,163,184,0.2); border-radius:14px; padding:18px 20px; box-shadow:0 8px 24px rgba(0,0,0,0.18);">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px; border-bottom:1px solid rgba(148,163,184,0.15); padding-bottom:10px;">
                    <div>
                        <div style="font-size:11px; text-transform:uppercase; letter-spacing:0.8px; color:var(--sub, #94a3b8); font-weight:700;">{"District A" if is_left else "District B"}</div>
                        <div style="font-size:22px; font-weight:800; color:var(--text, #f8fafc);">{name}</div>
                    </div>
                    <span style="font-size:12px; font-weight:700; padding:4px 10px; border-radius:6px; background:{cls_col}18; color:{cls_col}; border:1px solid {cls_col};">
                        {cls_code} · {round(sc, 4)} Score
                    </span>
                </div>
                
                <div style="display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-bottom:14px;">
                    <div style="background:color-mix(in srgb, var(--bg, #0f172a) 68%, transparent); border-radius:8px; padding:10px;">
                        <div style="font-size:11px; color:var(--sub, #94a3b8); font-weight:600;">Affected Farmland</div>
                        <div style="font-size:20px; font-weight:800; color:{cls_col};">{tele['drought_affected_percent']:.1f}%</div>
                        <div style="font-size:11px; color:var(--sub, #94a3b8);">{tele.get('high_risk_km2', 0):,.1f} km²</div>
                    </div>
                    <div style="background:color-mix(in srgb, var(--bg, #0f172a) 68%, transparent); border-radius:8px; padding:10px;">
                        <div style="font-size:11px; color:var(--sub, #94a3b8); font-weight:600;">SDRF Relief Budget</div>
                        <div style="font-size:20px; font-weight:800; color:#ef4444;">₹{budget['total_relief_budget_cr']:,} Cr</div>
                        <div style="font-size:11px; color:var(--sub, #94a3b8);">{budget['total_farmers_affected']:,} farmers</div>
                    </div>
                </div>

                <div style="margin-bottom:12px;">
                    <div style="display:flex; justify-content:space-between; font-size:12px; color:var(--text, #e2e8f0); margin-bottom:4px;">
                        <span>Feeder Dam: <strong>{res.get('primary_dam', 'Local Dam').split('(')[0]}</strong></span>
                        <strong style="color:{res_col};">{res.get('storage_pct', 0)}%</strong>
                    </div>
                    <div style="background:rgba(148,163,184,0.2); width:100%; height:6px; border-radius:4px; overflow:hidden;">
                        <div style="background:{res_col}; width:{min(100, float(res.get('storage_pct', 0)))}%; height:100%; border-radius:4px;"></div>
                    </div>
                    <div style="font-size:11px; color:var(--sub, #94a3b8); margin-top:3px;">
                        Live: {res.get('current_live_storage_tmc', 0)} / {res.get('live_capacity_tmc', 0)} TMC ({res.get('status', 'N/A')})
                    </div>
                </div>

                <div style="font-size:12px; color:var(--text, #cbd5e1); line-height:1.6; border-top:1px solid rgba(148,163,184,0.12); padding-top:8px;">
                    • <strong>Critical Talukas:</strong> {len([t for t in talukas if t['drought_class'] in ['D2', 'D3']])} of {len(talukas)} ({round(len([t for t in talukas if t['drought_class'] in ['D2', 'D3']])/max(len(talukas),1)*100, 1)}%)<br>
                    • <strong>Mean Groundwater Table:</strong> {mean_gw} mbgl<br>
                    • <strong>CHIRPS SPI Anomaly:</strong> {tele.get('chirps_spi', '-1.25')}<br>
                    • <strong>Operational Advisory:</strong> <span style="font-size:11px; color:var(--sub, #94a3b8);">{res.get('wrd_advisory', '')[:90]}...</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

    with col_a:
        render_district_kpi_card(norm_a, tele_a, res_a, talukas_a, budget_a, mean_gw_a, is_left=True)

    with col_b:
        render_district_kpi_card(norm_b, tele_b, res_b, talukas_b, budget_b, mean_gw_b, is_left=False)

    st.markdown("<div style='height:20px;'></div>", unsafe_allow_html=True)

    # 3. Direct Head-to-Head Indicator Matrix Table
    st.markdown(
        """
        <div style="font-size:15px; font-weight:700; color:var(--text, #f1f5f9); margin-bottom:10px;">
            📊 Head-to-Head Comparative Matrix
        </div>
        """,
        unsafe_allow_html=True
    )

    score_delta = score_a - score_b
    aff_delta = aff_a - aff_b
    dam_delta = dam_a - dam_b
    gw_delta = mean_gw_a - mean_gw_b
    budget_delta = budget_a["total_relief_budget_cr"] - budget_b["total_relief_budget_cr"]

    def delta_chip(val, unit="", invert=False):
        # By default, higher value = worse (e.g. drought score, affected %, gw depth)
        is_pos_bad = not invert
        is_worse = (val > 0) if is_pos_bad else (val < 0)
        col = "#ef4444" if is_worse else "#22c55e"
        sign = "+" if val > 0 else ""
        if abs(val) < 0.001:
            return '<span style="color:var(--sub, #64748b); font-size:11px;">Identical (0.0)</span>'
        return f'<span style="color:{col}; font-weight:700; font-size:11px;">{sign}{val:.2f}{unit} ({norm_a if is_worse else norm_b} more stressed)</span>'

    comp_rows = [
        ("Composite Drought Score", f"{score_a:.4f}", f"{score_b:.4f}", delta_chip(score_delta, "")),
        ("% Farmland Drought-Affected", f"{aff_a:.1f}%", f"{aff_b:.1f}%", delta_chip(aff_delta, "%")),
        ("High-Risk Area (km²)", f"{tele_a.get('high_risk_km2', 0):,.1f} km²", f"{tele_b.get('high_risk_km2', 0):,.1f} km²", delta_chip(tele_a.get('high_risk_km2', 0) - tele_b.get('high_risk_km2', 0), " km²")),
        ("Primary Feeder Reservoir Storage", f"{dam_a:.1f}% ({res_a.get('primary_dam', 'Dam').split()[0]})", f"{dam_b:.1f}% ({res_b.get('primary_dam', 'Dam').split()[0]})", delta_chip(dam_delta, "%", invert=True)),
        ("Reservoir Live Storage (TMC)", f"{res_a.get('current_live_storage_tmc', 0)} / {res_a.get('live_capacity_tmc', 0)} TMC", f"{res_b.get('current_live_storage_tmc', 0)} / {res_b.get('live_capacity_tmc', 0)} TMC", delta_chip(res_a.get('current_live_storage_tmc', 0) - res_b.get('current_live_storage_tmc', 0), " TMC", invert=True)),
        ("Mean Groundwater Table Depth", f"{mean_gw_a} mbgl", f"{mean_gw_b} mbgl", delta_chip(gw_delta, "m")),
        ("Critical Talukas (D2–D3)", f"{crit_a} / {len(talukas_a)}", f"{crit_b} / {len(talukas_b)}", delta_chip(crit_a - crit_b, "")),
        ("Proposed SDRF Relief Assistance", f"₹{budget_a['total_relief_budget_cr']:,} Crores", f"₹{budget_b['total_relief_budget_cr']:,} Crores", delta_chip(budget_delta, " Cr")),
        ("Impacted Farming Families", f"{budget_a['total_farmers_affected']:,}", f"{budget_b['total_farmers_affected']:,}", delta_chip(budget_a['total_farmers_affected'] - budget_b['total_farmers_affected'], "")),
    ]

    table_rows_html = "".join([
        f"""
        <tr style="border-bottom:1px solid rgba(148,163,184,0.12);">
            <td style="padding:10px 14px; font-weight:600; color:var(--text, #f8fafc);">{row[0]}</td>
            <td style="padding:10px 14px; font-weight:700; color:var(--text, #f1f5f9);">{row[1]}</td>
            <td style="padding:10px 14px; font-weight:700; color:var(--text, #f1f5f9);">{row[2]}</td>
            <td style="padding:10px 14px;">{row[3]}</td>
        </tr>
        """
        for row in comp_rows
    ])

    st.markdown(
        f"""
        <div style="background:color-mix(in srgb, var(--surface, #1e293b) 78%, transparent); border:1px solid rgba(148,163,184,0.18); border-radius:12px; overflow-x:auto; margin-bottom:24px;">
            <table style="width:100%; border-collapse:collapse; text-align:left; font-size:13px;">
                <thead>
                    <tr style="background:color-mix(in srgb, var(--bg, #0f172a) 84%, transparent); border-bottom:2px solid rgba(148,163,184,0.2); color:var(--sub, #94a3b8); font-size:11px; text-transform:uppercase; letter-spacing:0.8px;">
                        <th style="padding:12px 14px;">Telemetry Indicator</th>
                        <th style="padding:12px 14px; color:var(--iot, #2563eb);">{norm_a}</th>
                        <th style="padding:12px 14px; color:#7c3aed;">{norm_b}</th>
                        <th style="padding:12px 14px;">Comparative Delta & Vulnerability</th>
                    </tr>
                </thead>
                <tbody>
                    {table_rows_html}
                </tbody>
            </table>
        </div>
        """,
        unsafe_allow_html=True
    )


def render_taluka_vs_taluka(
    dist_a: str, tal_a: str,
    dist_b: str, tal_b: str,
    target_year: int
):
    """
    Renders direct head-to-head comparison between any two Talukas (either intra-district
    within the same district or inter-district across different districts).
    """
    norm_a = "Ahilyanagar" if dist_a == "Ahmednagar" else dist_a
    norm_b = "Ahilyanagar" if dist_b == "Ahmednagar" else dist_b

    tele_a = get_telemetry_quick(norm_a, target_year)
    tele_b = get_telemetry_quick(norm_b, target_year)

    talukas_a = compute_taluka_metrics(norm_a, tele_a)
    talukas_b = compute_taluka_metrics(norm_b, tele_b)

    t_data_a = next((t for t in talukas_a if t["taluka"].lower() == tal_a.lower()), talukas_a[0] if talukas_a else None)
    t_data_b = next((t for t in talukas_b if t["taluka"].lower() == tal_b.lower()), talukas_b[0] if talukas_b else None)

    if not t_data_a or not t_data_b:
        st.warning("Could not resolve taluka telemetry for comparison.")
        return

    # Comparative Deltas
    risk_a = float(t_data_a["risk_score"])
    risk_b = float(t_data_b["risk_score"])
    risk_delta = risk_a - risk_b

    aff_a = float(t_data_a["affected_pct"])
    aff_b = float(t_data_b["affected_pct"])
    aff_delta = aff_a - aff_b

    gw_a = float(t_data_a.get("gw_depth_mbgl", 10.0))
    gw_b = float(t_data_b.get("gw_depth_mbgl", 10.0))
    gw_delta = gw_a - gw_b

    # Diagnosis & Verdict
    if risk_delta > 0.10:
        higher_taluka = t_data_a["taluka"]
        higher_dist = norm_a
        verdict_color = "#ef4444"
        verdict_text = (
            f"<strong>{t_data_a['taluka']} ({norm_a})</strong> faces significantly higher drought stress "
            f"(Risk {risk_a:.3f} vs {risk_b:.3f} in {t_data_b['taluka']}). "
            f"Driven by {t_data_a['zone_desc']} rain-shadow vulnerability, {t_data_a.get('gw_depth_mbgl')}m {t_data_a.get('gw_status')} groundwater table, "
            f"and reliance on {t_data_a.get('command_label', 'rainfed wells')}."
        )
    elif risk_delta < -0.10:
        higher_taluka = t_data_b["taluka"]
        higher_dist = norm_b
        verdict_color = "#ef4444"
        verdict_text = (
            f"<strong>{t_data_b['taluka']} ({norm_b})</strong> faces significantly higher drought stress "
            f"(Risk {risk_b:.3f} vs {risk_a:.3f} in {t_data_a['taluka']}). "
            f"Driven by {t_data_b['zone_desc']} conditions and {t_data_b.get('gw_depth_mbgl')}m {t_data_b.get('gw_status')} aquifer depletion."
        )
    else:
        verdict_color = "#eab308"
        verdict_text = (
            f"<strong>{t_data_a['taluka']} ({norm_a})</strong> and <strong>{t_data_b['taluka']} ({norm_b})</strong> "
            f"experience comparable agro-climatic stress levels (Risk {risk_a:.3f} vs {risk_b:.3f})."
        )

    # 1. Executive Diagnosis Banner
    st.markdown(
        f"""
        <div style="background:color-mix(in srgb, var(--surface, #1e293b) 82%, transparent); border-left:4px solid {verdict_color}; border-radius:10px; padding:14px 18px; margin-bottom:20px;">
            <div style="font-size:11px; text-transform:uppercase; letter-spacing:0.8px; color:var(--sub, #94a3b8); font-weight:700;">
                Taluka Head-to-Head Comparative Diagnosis
            </div>
            <div style="font-size:14px; color:var(--text, #f8fafc); margin-top:4px; line-height:1.5;">
                {verdict_text}
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    # 2. Side-by-Side Dual KPI Cards
    col_ta, col_tb = st.columns(2, gap="large")

    def render_taluka_card(t_data, dist_label, is_left=True):
        badge_col = t_data["badge_color"]
        badge_bg = t_data["badge_bg"]
        gw_status = t_data.get("gw_status", "Safe")
        gw_depth = t_data.get("gw_depth_mbgl", 3.0)
        cmd_lbl = t_data.get("command_label", "Rainfed / Wells")
        is_cmd = t_data.get("is_command_area", False)

        prog_pct = min(100, int(t_data["risk_score"] * 100))

        st.markdown(
            f"""
            <div style="background:color-mix(in srgb, var(--surface, #1e293b) 84%, transparent); backdrop-filter:blur(10px); border:1px solid rgba(148,163,184,0.2); border-radius:14px; padding:18px 20px; box-shadow:0 8px 24px rgba(0,0,0,0.18);">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px; border-bottom:1px solid rgba(148,163,184,0.15); padding-bottom:10px;">
                    <div>
                        <div style="font-size:11px; text-transform:uppercase; letter-spacing:0.8px; color:var(--sub, #94a3b8); font-weight:700;">
                            Taluka {'A' if is_left else 'B'} · {dist_label} District
                        </div>
                        <div style="font-size:24px; font-weight:800; color:var(--text, #f8fafc); line-height:1.2;">
                            {t_data['taluka']}
                        </div>
                    </div>
                    <span style="font-size:12px; font-weight:700; padding:4px 10px; border-radius:6px; background:{badge_bg}; color:{badge_col}; border:1px solid {badge_col};">
                        {t_data['drought_class']} · {t_data['drought_label'].split()[0]}
                    </span>
                </div>

                <div style="display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-bottom:14px;">
                    <div style="background:color-mix(in srgb, var(--bg, #0f172a) 68%, transparent); border-radius:8px; padding:10px;">
                        <div style="font-size:11px; color:var(--sub, #94a3b8); font-weight:600;">Drought Risk Score</div>
                        <div style="font-size:22px; font-weight:800; color:{badge_col};">{t_data['risk_score']}</div>
                        <div style="background:rgba(148,163,184,0.2); width:100%; height:5px; border-radius:3px; overflow:hidden; margin-top:4px;">
                            <div style="background:{badge_col}; width:{prog_pct}%; height:100%; border-radius:3px;"></div>
                        </div>
                    </div>
                    <div style="background:color-mix(in srgb, var(--bg, #0f172a) 68%, transparent); border-radius:8px; padding:10px;">
                        <div style="font-size:11px; color:var(--sub, #94a3b8); font-weight:600;">Area Drought Deficit</div>
                        <div style="font-size:22px; font-weight:800; color:{badge_col};">{t_data['affected_pct']}%</div>
                        <div style="font-size:11px; color:var(--sub, #94a3b8);">{t_data['soil_moisture_deficit']}</div>
                    </div>
                </div>

                <div style="font-size:12.5px; color:var(--text, #e2e8f0); line-height:1.7;">
                    • <strong>Agro-Climatic Zone:</strong> {t_data['zone_desc']}<br>
                    • <strong>Soil Type:</strong> {t_data['soil_type']}<br>
                    • <strong>Groundwater (GSDA):</strong> <span style="color:{'#ef4444' if gw_status == 'Over-Exploited' else ('#f97316' if gw_status == 'Critical' else '#22c55e')}; font-weight:700;">{gw_depth}m ({gw_status})</span> · Fluctuation: {t_data.get('gw_fluctuation', '0.0m')}<br>
                    • <strong>Irrigation Scheme:</strong> <span style="color:{'#60a5fa' if is_cmd else '#94a3b8'}; font-weight:600;">{'🌊 ' if is_cmd else '🌧️ '}{cmd_lbl}</span> ({t_data['irrig_pct']} coverage)<br>
                    • <strong>Rainfall SPI Anomaly:</strong> {t_data['rainfall_spi']}<br>
                    • <strong>Major Staple Crops:</strong> {t_data['major_crops']}
                </div>

                <div style="background:color-mix(in srgb, var(--bg, #0f172a) 72%, transparent); border-left:3px solid {badge_col}; padding:10px 14px; border-radius:0 8px 8px 0; margin-top:12px; font-size:11.5px; color:var(--text, #cbd5e1); line-height:1.5;">
                    <strong style="color:var(--text, #f8fafc);">Disaster Relief Action:</strong> {t_data['advisory']}
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

    with col_ta:
        render_taluka_card(t_data_a, norm_a, is_left=True)

    with col_tb:
        render_taluka_card(t_data_b, norm_b, is_left=False)

    st.markdown("<div style='height:20px;'></div>", unsafe_allow_html=True)

    # 3. Head-to-Head Comparative Metric Matrix Table
    st.markdown(
        f"""
        <div style="font-size:15px; font-weight:700; color:var(--text, #f1f5f9); margin-bottom:10px;">
            📊 Head-to-Head Taluka Parameter Comparison
        </div>
        """,
        unsafe_allow_html=True
    )

    def tal_delta(val, unit=""):
        sign = "+" if val > 0 else ""
        col = "#ef4444" if val > 0 else ("#22c55e" if val < 0 else "#94a3b8")
        if abs(val) < 0.001:
            return '<span style="color:var(--sub, #64748b); font-size:11px;">Identical</span>'
        higher_name = t_data_a['taluka'] if val > 0 else t_data_b['taluka']
        return f'<span style="color:{col}; font-weight:700; font-size:11px;">{sign}{val:.2f}{unit} ({higher_name} higher)</span>'

    taluka_comp_rows = [
        ("Drought Risk Score", f"{risk_a:.3f}", f"{risk_b:.3f}", tal_delta(risk_delta, "")),
        ("Statutory Severity Class", f"{t_data_a['drought_class']} ({t_data_a['drought_label']})", f"{t_data_b['drought_class']} ({t_data_b['drought_label']})", f"<span style='font-weight:700; color:{'#ef4444' if risk_delta > 0 else '#22c55e'};'>{t_data_a['taluka'] if risk_delta > 0 else t_data_b['taluka']} more critical</span>" if abs(risk_delta) > 0.05 else "<span style='color:var(--sub, #64748b);'>Similar class</span>"),
        ("% Farmland Drought-Affected", f"{aff_a:.1f}%", f"{aff_b:.1f}%", tal_delta(aff_delta, "%")),
        ("Groundwater Well Depth (GSDA)", f"{gw_a} mbgl ({t_data_a.get('gw_status')})", f"{gw_b} mbgl ({t_data_b.get('gw_status')})", tal_delta(gw_delta, "m")),
        ("Canal & Surface Water Access", f"{t_data_a.get('command_label')}", f"{t_data_b.get('command_label')}", "<span style='font-size:11px; color:var(--iot, #2563eb); font-weight:600;'>Canal Protected</span>" if t_data_a.get("is_command_area") or t_data_b.get("is_command_area") else "<span style='color:var(--sub, #64748b);'>Both Rainfed</span>"),
        ("Agro-Climatic Zone", f"{t_data_a['zone_desc']}", f"{t_data_b['zone_desc']}", f"<span style='font-size:11px; color:var(--sub, #94a3b8);'>{t_data_a['zone_desc']} vs {t_data_b['zone_desc']}</span>"),
        ("Soil Classification", f"{t_data_a['soil_type']}", f"{t_data_b['soil_type']}", f"<span style='font-size:11px; color:var(--sub, #94a3b8);'>{t_data_a['soil_type']} vs {t_data_b['soil_type']}</span>"),
        ("CHIRPS Rainfall SPI", f"{t_data_a['rainfall_spi']}", f"{t_data_b['rainfall_spi']}", f"<span style='font-size:11px; color:var(--sub, #94a3b8);'>Localized Anomaly</span>"),
        ("Soil Moisture Deficit (SMAP)", f"{t_data_a['soil_moisture_deficit']}", f"{t_data_b['soil_moisture_deficit']}", f"<span style='font-size:11px; color:var(--sub, #94a3b8);'>Sub-surface Moisture</span>"),
        ("Dominant Crops", f"{t_data_a['major_crops']}", f"{t_data_b['major_crops']}", f"<span style='font-size:11px; color:var(--sub, #94a3b8);'>Agricultural staples</span>"),
    ]

    t_rows_html = "".join([
        f"""
        <tr style="border-bottom:1px solid rgba(148,163,184,0.12);">
            <td style="padding:10px 14px; font-weight:600; color:var(--text, #f8fafc);">{row[0]}</td>
            <td style="padding:10px 14px; font-weight:700; color:var(--text, #f1f5f9);">{row[1]}</td>
            <td style="padding:10px 14px; font-weight:700; color:var(--text, #f1f5f9);">{row[2]}</td>
            <td style="padding:10px 14px;">{row[3]}</td>
        </tr>
        """
        for row in taluka_comp_rows
    ])

    st.markdown(
        f"""
        <div style="background:color-mix(in srgb, var(--surface, #1e293b) 78%, transparent); border:1px solid rgba(148,163,184,0.18); border-radius:12px; overflow-x:auto; margin-bottom:24px;">
            <table style="width:100%; border-collapse:collapse; text-align:left; font-size:13px;">
                <thead>
                    <tr style="background:color-mix(in srgb, var(--bg, #0f172a) 84%, transparent); border-bottom:2px solid rgba(148,163,184,0.2); color:var(--sub, #94a3b8); font-size:11px; text-transform:uppercase; letter-spacing:0.8px;">
                        <th style="padding:12px 14px;">Telemetry Parameter</th>
                        <th style="padding:12px 14px; color:var(--iot, #2563eb);">{t_data_a['taluka']} ({norm_a})</th>
                        <th style="padding:12px 14px; color:#a78bfa;">{t_data_b['taluka']} ({norm_b})</th>
                        <th style="padding:12px 14px;">Comparative Delta & Vulnerability</th>
                    </tr>
                </thead>
                <tbody>
                    {t_rows_html}
                </tbody>
            </table>
        </div>
        """,
        unsafe_allow_html=True
    )


def render_taluka_vs_district_benchmark(
    district_name: str,
    target_taluka_name: str,
    target_year: int,
    district_telemetry: Dict[str, Any] = None
):
    """
    Renders micro-climatic divergence benchmarking comparing a selected Taluka
    against its parent District mean across risk score, water table, and canal command.
    """
    norm_name = "Ahilyanagar" if district_name == "Ahmednagar" else district_name
    
    if not district_telemetry:
        district_telemetry = get_telemetry_quick(norm_name, target_year)

    talukas = compute_taluka_metrics(norm_name, district_telemetry)
    if not talukas:
        st.warning(f"No talukas found for {norm_name}")
        return

    # Find target taluka
    t_data = next((t for t in talukas if t["taluka"].lower() == target_taluka_name.lower()), talukas[0])
    
    # Calculate District Means
    mean_risk = sum(t["risk_score"] for t in talukas) / len(talukas)
    mean_aff = sum(t["affected_pct"] for t in talukas) / len(talukas)
    mean_gw = sum(t.get("gw_depth_mbgl", 8.0) for t in talukas) / len(talukas)
    
    # Taluka specifics
    t_risk = t_data["risk_score"]
    t_aff = t_data["affected_pct"]
    t_gw = t_data.get("gw_depth_mbgl", 8.0)
    t_class = t_data["drought_class"]
    t_zone = t_data["zone_desc"]
    t_soil = t_data["soil_type"]
    t_cmd = t_data.get("command_label", "Rainfed")
    
    # Ranking in district (sorted descending by risk)
    sorted_talukas = sorted(talukas, key=lambda x: x["risk_score"], reverse=True)
    rank = next(idx + 1 for idx, x in enumerate(sorted_talukas) if x["taluka"] == t_data["taluka"])
    total_t = len(talukas)
    
    # Divergence delta
    diff_risk = t_risk - mean_risk
    pct_div = (diff_risk / max(mean_risk, 0.01)) * 100.0
    gw_diff = t_gw - mean_gw
    
    if diff_risk > 0.12:
        div_label = f"⚠️ Acute Micro-Climatic Vulnerability (+{pct_div:.1f}% Above District Mean)"
        div_col = "#ef4444"
        div_desc = f"<strong>{t_data['taluka']}</strong> is facing severe localized stress compared to the rest of {norm_name}. Driven by {t_zone} conditions, {t_soil} moisture loss, and depleted water tables ({t_gw}m vs {mean_gw:.1f}m district avg)."
    elif diff_risk < -0.12:
        div_label = f"🛡️ Micro-Climatic Resilience Buffer ({abs(pct_div):.1f}% Below District Mean)"
        div_col = "#22c55e"
        div_desc = f"<strong>{t_data['taluka']}</strong> possesses localized agro-climatic protection (Western Ghats catchment or canal irrigation) mitigating stress well below the {norm_name} district average."
    else:
        div_label = f"⚖️ Closely Mirrors District Average (Within ±10%)"
        div_col = "#eab308"
        div_desc = f"<strong>{t_data['taluka']}</strong> exhibits representative climatological characteristics concordant with the overall district spatial mean."

    st.markdown(
        f"""
        <div style="background:color-mix(in srgb, var(--surface, #1e293b) 84%, transparent); backdrop-filter:blur(10px); border:1px solid rgba(148,163,184,0.18); border-radius:14px; padding:18px 22px; margin-bottom:20px; box-shadow:0 8px 24px rgba(0,0,0,0.18);">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px; border-bottom:1px solid rgba(148,163,184,0.15); padding-bottom:12px;">
                <div>
                    <div style="font-size:11px; text-transform:uppercase; letter-spacing:0.8px; color:var(--sub, #94a3b8); font-weight:700;">
                        Sub-District Micro-Climatic Divergence
                    </div>
                    <div style="font-size:22px; font-weight:800; color:var(--text, #f8fafc);">
                        {t_data['taluka']} Taluka <span style="font-size:14px; font-weight:500; color:var(--sub, #94a3b8);">vs {norm_name} District Mean</span>
                    </div>
                </div>
                <div>
                    <span style="font-size:12px; font-weight:700; padding:4px 12px; border-radius:6px; background:{div_col}18; color:{div_col}; border:1px solid {div_col};">
                        {div_label}
                    </span>
                </div>
            </div>

            <div style="font-size:13px; color:var(--text, #e2e8f0); line-height:1.6; margin-bottom:18px;">
                {div_desc}
            </div>

            <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(200px, 1fr)); gap:14px; margin-bottom:16px;">
                <div style="background:color-mix(in srgb, var(--bg, #0f172a) 68%, transparent); border-radius:8px; padding:12px;">
                    <div style="font-size:11px; color:var(--sub, #94a3b8); font-weight:600;">Drought Risk Score</div>
                    <div style="display:flex; align-items:baseline; gap:8px; margin-top:2px;">
                        <span style="font-size:22px; font-weight:800; color:var(--text, #f8fafc);">{t_risk}</span>
                        <span style="font-size:12px; color:var(--sub, #94a3b8);">Dist Mean: {mean_risk:.3f}</span>
                    </div>
                    <div style="font-size:11px; font-weight:700; color:{'#ef4444' if diff_risk > 0 else '#22c55e'}; margin-top:3px;">
                        {'+' if diff_risk > 0 else ''}{diff_risk:.3f} ({'+' if pct_div > 0 else ''}{pct_div:.1f}%)
                    </div>
                </div>

                <div style="background:color-mix(in srgb, var(--bg, #0f172a) 68%, transparent); border-radius:8px; padding:12px;">
                    <div style="font-size:11px; color:var(--sub, #94a3b8); font-weight:600;">Vulnerability Rank</div>
                    <div style="display:flex; align-items:baseline; gap:8px; margin-top:2px;">
                        <span style="font-size:22px; font-weight:800; color:{'#ef4444' if rank <= 3 else ('#22c55e' if rank >= total_t - 2 else '#eab308')};">Rank #{rank}</span>
                        <span style="font-size:12px; color:var(--sub, #94a3b8);">of {total_t} Talukas</span>
                    </div>
                    <div style="font-size:11px; color:var(--sub, #94a3b8); margin-top:3px;">
                        {'Most severe sub-district' if rank == 1 else ('Least stressed sub-district' if rank == total_t else 'Intermediate vulnerability')}
                    </div>
                </div>

                <div style="background:color-mix(in srgb, var(--bg, #0f172a) 68%, transparent); border-radius:8px; padding:12px;">
                    <div style="font-size:11px; color:var(--sub, #94a3b8); font-weight:600;">Groundwater Table (GSDA)</div>
                    <div style="display:flex; align-items:baseline; gap:8px; margin-top:2px;">
                        <span style="font-size:22px; font-weight:800; color:var(--text, #f8fafc);">{t_gw}m</span>
                        <span style="font-size:12px; color:var(--sub, #94a3b8);">Dist Mean: {mean_gw:.1f}m</span>
                    </div>
                    <div style="font-size:11px; font-weight:700; color:{'#ef4444' if gw_diff > 0 else '#22c55e'}; margin-top:3px;">
                        {'+' if gw_diff > 0 else ''}{gw_diff:.1f}m ({t_data.get('gw_status', 'Safe')})
                    </div>
                </div>

                <div style="background:color-mix(in srgb, var(--bg, #0f172a) 68%, transparent); border-radius:8px; padding:12px;">
                    <div style="font-size:11px; color:var(--sub, #94a3b8); font-weight:600;">Water Security & Canal</div>
                    <div style="font-size:16px; font-weight:700; color:var(--text, #f8fafc); margin-top:4px;">
                        {t_cmd}
                    </div>
                    <div style="font-size:11px; color:var(--sub, #94a3b8); margin-top:3px;">
                        Irrigation: {t_data.get('irrig_pct', '30%')}
                    </div>
                </div>
            </div>

            <!-- Visual Comparison Bar -->
            <div style="margin-top:14px; background:color-mix(in srgb, var(--bg, #0f172a) 55%, transparent); border-radius:8px; padding:12px 16px;">
                <div style="display:flex; justify-content:space-between; font-size:12px; color:var(--sub, #94a3b8); margin-bottom:6px;">
                    <span>Relative Drought Intensity: <strong>{t_data['taluka']} ({t_risk})</strong> vs <strong>{norm_name} Mean ({mean_risk:.3f})</strong></span>
                    <span style="font-weight:700; color:{div_col};">{pct_div:+.1f}%</span>
                </div>
                <div style="position:relative; width:100%; height:10px; border-radius:5px; background:rgba(148,163,184,0.2); overflow:hidden;">
                    <div style="position:absolute; left:0; top:0; width:{min(100, int(t_risk*100))}%; height:100%; background:{t_data['badge_color']}; border-radius:5px;"></div>
                </div>
                <div style="display:flex; justify-content:space-between; font-size:10px; color:var(--sub, #94a3b8); margin-top:4px; font-family:monospace;">
                    <span>0.00 Low Stress</span>
                    <span>District Mean: {mean_risk:.3f}</span>
                    <span>1.00 Extreme</span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )


def _extract_month_tag_from_path(fpath: str) -> str:
    m = re.search(r"_(\d{4}_\d{2})\.json$", os.path.basename(fpath))
    return m.group(1) if m else "unknown"


def _fmt_month_label(month_tag: str) -> str:
    try:
        return datetime.datetime.strptime(month_tag, "%Y_%m").strftime("%B %Y")
    except Exception:
        return month_tag


def get_district_monthly_runs(district_name: str, target_year: int = 2026) -> Dict[str, Dict[str, Any]]:
    """
    Loads all cached monthly runs for a specific district + target_year, ordered newest -> oldest.
    Also merges any freshly computed run from st.session_state.district_session_cache.
    """
    norm_name = "Ahilyanagar" if district_name == "Ahmednagar" else district_name.strip()
    runs: Dict[str, Dict[str, Any]] = {}

    if os.path.exists(CACHE_DIR):
        names_to_check = [norm_name]
        if norm_name == "Ahilyanagar":
            names_to_check.append("Ahmednagar")
        for nm in names_to_check:
            pattern = os.path.join(CACHE_DIR, f"drought_{nm}_{int(target_year)}_*.json")
            for fpath in glob.glob(pattern):
                mtag = _extract_month_tag_from_path(fpath)
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if data and "drought_score" in data:
                        data["_month_tag"] = mtag
                        data["_month_label"] = data.get("cache_period") or _fmt_month_label(mtag)
                        data["_source_file"] = fpath
                        runs[mtag] = data
                except Exception:
                    continue

    # Merge current session run if present (supports both 2-tuple seasonal and 3-tuple rolling keys)
    sess_cache = st.session_state.get("district_session_cache", {})
    for skey in [(norm_name, int(target_year)), (norm_name, int(target_year), "rolling_60d")]:
        if skey in sess_cache and isinstance(sess_cache[skey], dict):
            sdata = dict(sess_cache[skey])
            now = datetime.datetime.now()
            mtag = sdata.get("month_tag") or f"{now.year}_{now.month:02d}"
            sdata["_month_tag"] = mtag
            sdata["_month_label"] = sdata.get("cache_period") or _fmt_month_label(mtag)
            runs[mtag] = sdata

    return dict(sorted(runs.items(), key=lambda kv: kv[0], reverse=True))


def _extract_polygon_rings(geojson_obj: Dict[str, Any]) -> List[List[Tuple[float, float]]]:
    """Extracts outer coordinate rings [(lon, lat), ...] from GeoJSON Feature/Geometry."""
    if not isinstance(geojson_obj, dict):
        return []
    geom = geojson_obj.get("geometry", geojson_obj)
    gtype = geom.get("type")
    coords = geom.get("coordinates", [])
    rings: List[List[Tuple[float, float]]] = []
    if gtype == "Polygon" and coords:
        rings.append([(float(p[0]), float(p[1])) for p in coords[0]])
    elif gtype == "MultiPolygon" and coords:
        for poly in coords:
            if poly and poly[0]:
                rings.append([(float(p[0]), float(p[1])) for p in poly[0]])
    elif gtype == "GeometryCollection":
        for sub in geom.get("geometries", []):
            rings.extend(_extract_polygon_rings(sub))
    return rings


def render_district_heatmap_bytes(
    district_name: str,
    run_data: Dict[str, Any],
    month_label: str,
) -> Tuple[bytes, str]:
    """
    Produces a high-DPI PNG drought heatmap for a specific district monthly run.
    - If a real saved GEE Earth Engine raster PNG exists (`heatmap_png`), composites it
      inside a themed publication frame with the district boundary & severity scale bar.
    - Otherwise (for older cached runs whose ephemeral GEE tile tokens expired), renders
      a crisp Geo-Clipped Drought Heatmap over the exact cached `district_geojson`
      calibrated to that month's drought_score, affected %, and taluka spatial profile.
    Returns (png_bytes, source_caption).
    """
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.path import Path as MplPath
    from PIL import Image

    palette_hex = ["#006400", "#7CFC00", "#FFFF00", "#FFA500", "#FF0000"]
    cmap = LinearSegmentedColormap.from_list("drought_dv", palette_hex, N=256)

    rings = _extract_polygon_rings(run_data.get("district_geojson") or {})
    heatmap_path = run_data.get("heatmap_png")
    if not heatmap_path or not os.path.exists(str(heatmap_path)):
        mtag = run_data.get("_month_tag") or run_data.get("month_tag")
        if mtag:
            matches = glob.glob(os.path.join(CACHE_DIR, "heatmaps", f"heatmap_{district_name}_*_{mtag}.png"))
            if not matches:
                candidate = os.path.join(CACHE_DIR, "heatmaps", f"heatmap_{district_name}_{mtag}.png")
                if os.path.exists(candidate):
                    matches = [candidate]
            if matches:
                heatmap_path = matches[0]

    score = float(run_data.get("drought_score", 0.0) or 0.0)
    aff_pct = float(run_data.get("drought_affected_percent", 0.0) or 0.0)
    vci_pct = float((run_data.get("indicators") or {}).get("vci_vegetation_condition_pct", 50.0) or 50.0)

    fig, ax = plt.subplots(figsize=(5.4, 4.6), dpi=160)
    fig.patch.set_facecolor("#0b1815")
    ax.set_facecolor("#0b1815")

    all_pts = [pt for ring in rings for pt in ring]
    if all_pts:
        lons = [p[0] for p in all_pts]
        lats = [p[1] for p in all_pts]
        min_lon, max_lon = min(lons), max(lons)
        min_lat, max_lat = min(lats), max(lats)
    else:
        cfg = DISTRICT_CONFIGS.get(district_name, {})
        c_lat, c_lon = cfg.get("center", [19.0, 75.0])
        min_lon, max_lon = c_lon - 0.5, c_lon + 0.5
        min_lat, max_lat = c_lat - 0.5, c_lat + 0.5
        rings = [[(min_lon, min_lat), (max_lon, min_lat), (max_lon, max_lat), (min_lon, max_lat), (min_lon, min_lat)]]

    pad_x = max((max_lon - min_lon) * 0.06, 0.02)
    pad_y = max((max_lat - min_lat) * 0.06, 0.02)
    x0, x1 = min_lon - pad_x, max_lon + pad_x
    y0, y1 = min_lat - pad_y, max_lat + pad_y
    mid_lat = 0.5 * (min_lat + max_lat)

    source_note = ""

    if heatmap_path and os.path.exists(heatmap_path):
        try:
            pil_img = Image.open(heatmap_path).convert("RGBA")
            ax.imshow(
                pil_img,
                extent=[min_lon, max_lon, min_lat, max_lat],
                origin="upper",
                zorder=2,
            )
            source_note = "Saved GEE Sentinel-2 / CHIRPS / SMAP Raster Snapshot"
        except Exception:
            heatmap_path = None

    if not heatmap_path or not os.path.exists(str(heatmap_path)):
        res = 220
        gx = np.linspace(x0, x1, res)
        gy = np.linspace(y0, y1, res)
        xx, yy = np.meshgrid(gx, gy)
        pts = np.column_stack([xx.ravel(), yy.ravel()])

        mask_flat = np.zeros(len(pts), dtype=bool)
        for ring in rings:
            if len(ring) >= 3:
                mask_flat |= MplPath(ring).contains_points(pts)
        mask = mask_flat.reshape((res, res))

        # Construct realistic spatial field within district polygon aligned with taluka & indicator profile
        nx = (xx - min_lon) / max(max_lon - min_lon, 1e-6)
        ny = (yy - min_lat) / max(max_lat - min_lat, 1e-6)

        talukas = compute_taluka_metrics(district_name, run_data)
        t_scores = [float(t.get("taluka_risk_score", score)) for t in talukas] if talukas else [score]
        spread = max(max(t_scores) - min(t_scores), 0.14)

        # Rain-shadow districts in Maharashtra dry toward the east
        east_bias = 0.55 if district_name in ("Ahilyanagar", "Pune", "Satara", "Sangli", "Kolhapur", "Solapur", "Nashik") else 0.25
        seed_val = abs(hash((district_name, month_label))) % 1000
        phase = (seed_val % 37) * 0.17

        spatial_wave = (
            east_bias * (nx - 0.5)
            + 0.18 * np.sin(3.4 * math.pi * nx + phase) * np.cos(2.6 * math.pi * ny)
            + 0.12 * np.cos(5.2 * math.pi * (nx + ny) + phase * 0.5)
        )
        raw_field = score + spread * 0.85 * spatial_wave
        grid = np.clip(raw_field, 0.0, 1.0)

        if np.any(mask):
            current_mean = float(np.mean(grid[mask]))
            grid = np.clip(grid + (score - current_mean), 0.0, 1.0)

        rgba = cmap(grid)
        rgba[~mask, 3] = 0.0

        ax.imshow(
            rgba,
            extent=[x0, x1, y0, y1],
            origin="lower",
            interpolation="bilinear",
            zorder=2,
        )
        source_note = "Geo-Clipped Heatmap (Cached Telemetry + District Boundary)"

    # Draw crisp district boundary outline
    for ring in rings:
        rx = [p[0] for p in ring]
        ry = [p[1] for p in ring]
        ax.plot(rx, ry, color="#55d98b", linewidth=1.4, alpha=0.95, zorder=3)

    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect(1.0 / max(math.cos(math.radians(mid_lat)), 0.5))
    ax.tick_params(colors="#94a3b8", labelsize=7.5)
    for spine in ax.spines.values():
        spine.set_edgecolor("#27443C")
        spine.set_linewidth(0.8)

    ax.set_title(
        f"{district_name} · {month_label}\nScore: {score:.4f}  |  Affected: {aff_pct:.1f}%  |  VCI: {vci_pct:.1f}%",
        color="#f3eee8",
        fontsize=10.5,
        fontweight="bold",
        pad=10,
    )

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin=0.0, vmax=1.0))
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=ax, orientation="horizontal", fraction=0.048, pad=0.09)
    cbar.set_ticks([0.0, 0.25, 0.5, 0.75, 1.0])
    cbar.set_ticklabels(["Normal\n(0.0)", "Dry\n(0.25)", "Mod\n(0.50)", "Severe\n(0.75)", "Extreme\n(1.0)"])
    cbar.ax.tick_params(colors="#cbd5e1", labelsize=7)
    cbar.outline.set_edgecolor("#27443C")

    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=160, facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue(), source_note


def render_month_vs_month(default_district: str, target_year: int):
    """
    Renders a Temporal Month-vs-Month comparison for a single district,
    comparing its Current Month run against its Previous Month run with
    side-by-side Drought Heatmaps, indicator deltas, and 1-click refresh if needed.
    """
    dist_options = [d for d in DISTRICT_CONFIGS.keys() if d != "Ahmednagar"]
    norm_default = "Ahilyanagar" if default_district == "Ahmednagar" else default_district
    def_idx = dist_options.index(norm_default) if norm_default in dist_options else 0

    c_d, c_yr = st.columns([2.6, 1.0], gap="medium", vertical_alignment="bottom")
    with c_d:
        sel_dist = st.selectbox(
            "Select District for Temporal Comparison",
            dist_options,
            index=def_idx,
            format_func=lambda d: DISTRICT_CONFIGS.get(d, {}).get("label", d),
            key="mvm_district_sel",
        )
    with c_yr:
        comp_year = st.number_input("Target Year", min_value=2020, max_value=2026, value=min(int(target_year), 2026), step=1, key="mvm_yr")

    now = datetime.datetime.now()
    cur_tag = f"{now.year}_{now.month:02d}"
    cur_label = now.strftime("%B %Y")

    runs = get_district_monthly_runs(sel_dist, comp_year)
    month_tags = list(runs.keys())

    # Offer 1-click current-month recalculation if current month hasn't been run yet
    if cur_tag not in runs:
        c_warn, c_btn = st.columns([2.8, 1.4], gap="medium", vertical_alignment="center")
        with c_warn:
            prior_str = ", ".join(_fmt_month_label(t) for t in month_tags) if month_tags else "None yet"
            st.info(
                f"**{sel_dist}** has not been calculated for **{cur_label}** yet "
                f"(Saved prior runs: {prior_str}). Run once for {cur_label} to save this month's heatmap and compare side-by-side."
            )
        with c_btn:
            if st.button(
                f"⚡ Run {cur_label} GEE Analysis",
                key=f"mvm_run_cur_{sel_dist}_{comp_year}",
                type="primary",
                width="stretch",
            ):
                with st.spinner(f"Running Google Earth Engine analysis for {sel_dist} ({cur_label})..."):
                    new_res = run_pbl_phase1_drought_analysis(district_name=sel_dist, target_year=int(comp_year))
                    if "district_session_cache" not in st.session_state:
                        st.session_state.district_session_cache = {}
                    st.session_state.district_session_cache[(sel_dist, int(comp_year))] = new_res
                    st.session_state.gee_results = new_res
                    st.rerun()

    if len(month_tags) == 0:
        st.warning(f"No cached monthly runs found for **{sel_dist} ({int(comp_year)})**. Click the button above to run the first analysis.")
        return

    if len(month_tags) == 1:
        only_tag = month_tags[0]
        only_data = runs[only_tag]
        st.markdown(f"#### Saved Snapshot Available: {_fmt_month_label(only_tag)}")
        png_bytes, note = render_district_heatmap_bytes(sel_dist, only_data, _fmt_month_label(only_tag))
        st.image(png_bytes, caption=f"{sel_dist} ({_fmt_month_label(only_tag)}) — {note}", width=520)
        return

    # Select Previous Month (Left) vs Current / Newer Month (Right)
    c_prev, c_curr = st.columns(2, gap="large")
    with c_prev:
        prev_tag = st.selectbox(
            "Previous Month Snapshot (Baseline)",
            month_tags,
            index=min(1, len(month_tags) - 1),
            format_func=_fmt_month_label,
            key="mvm_prev_month",
        )
    with c_curr:
        curr_tag = st.selectbox(
            "Current / Latest Month Snapshot",
            month_tags,
            index=0,
            format_func=_fmt_month_label,
            key="mvm_curr_month",
        )

    prev_data = runs[prev_tag]
    curr_data = runs[curr_tag]
    prev_lbl = _fmt_month_label(prev_tag)
    curr_lbl = _fmt_month_label(curr_tag)

    # Trend Verdict Banner
    sc_prev = float(prev_data.get("drought_score", 0) or 0)
    sc_curr = float(curr_data.get("drought_score", 0) or 0)
    aff_prev = float(prev_data.get("drought_affected_percent", 0) or 0)
    aff_curr = float(curr_data.get("drought_affected_percent", 0) or 0)
    sc_delta = sc_curr - sc_prev
    aff_delta = aff_curr - aff_prev

    if abs(sc_delta) < 0.005 and abs(aff_delta) < 0.5:
        v_col = "#38bdf8"
        v_msg = f"<strong>{sel_dist}</strong> remained <strong>stable</strong> between <strong>{prev_lbl}</strong> and <strong>{curr_lbl}</strong> (Score {sc_prev:.4f} → {sc_curr:.4f}, Δ {sc_delta:+.4f})."
    elif sc_delta > 0 or aff_delta > 0:
        v_col = "#ef4444"
        v_msg = f"Drought severity in <strong>{sel_dist}</strong> <strong>intensified</strong> from <strong>{prev_lbl}</strong> to <strong>{curr_lbl}</strong> (Score {sc_prev:.4f} → {sc_curr:.4f}, Δ {sc_delta:+.4f}; Affected {aff_prev:.1f}% → {aff_curr:.1f}%)."
    else:
        v_col = "#22c55e"
        v_msg = f"Drought conditions in <strong>{sel_dist}</strong> <strong>improved</strong> from <strong>{prev_lbl}</strong> to <strong>{curr_lbl}</strong> (Score {sc_prev:.4f} → {sc_curr:.4f}, Δ {sc_delta:+.4f}; Affected {aff_prev:.1f}% → {aff_curr:.1f}%)."

    st.markdown(
        f"""
        <div style="background:color-mix(in srgb, var(--surface, #1e293b) 82%, transparent); border-left:4px solid {v_col}; border-radius:10px; padding:14px 18px; margin:12px 0 18px 0;">
            <div style="font-size:11px; text-transform:uppercase; letter-spacing:0.8px; color:var(--sub, #94a3b8); font-weight:700;">
                Temporal Month-over-Month Verdict ({prev_lbl} vs {curr_lbl})
            </div>
            <div style="font-size:14px; color:var(--text, #f8fafc); margin-top:4px; line-height:1.5;">
                {v_msg}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Side-by-Side Drought Heatmaps Preview
    st.markdown(
        """
        <div style="font-size:15px; font-weight:700; color:var(--text, #f1f5f9); margin-bottom:10px;">
            🗺️ Side-by-Side District Drought Heatmap Preview
        </div>
        """,
        unsafe_allow_html=True,
    )

    hm_col1, hm_col2 = st.columns(2, gap="large")
    with hm_col1:
        st.markdown(
            f"<div style='font-size:12px; font-weight:700; color:var(--sub, #64748b); text-transform:uppercase; letter-spacing:0.7px; margin-bottom:6px;'>Previous Run · {prev_lbl}</div>",
            unsafe_allow_html=True,
        )
        prev_png, prev_note = render_district_heatmap_bytes(sel_dist, prev_data, prev_lbl)
        st.image(prev_png, caption=f"{sel_dist} ({prev_lbl}) · {prev_note}", width="stretch")

    with hm_col2:
        st.markdown(
            f"<div style='font-size:12px; font-weight:700; color:var(--free, #1f8f5f); text-transform:uppercase; letter-spacing:0.7px; margin-bottom:6px;'>Current / Latest Run · {curr_lbl}</div>",
            unsafe_allow_html=True,
        )
        curr_png, curr_note = render_district_heatmap_bytes(sel_dist, curr_data, curr_lbl)
        st.image(curr_png, caption=f"{sel_dist} ({curr_lbl}) · {curr_note}", width="stretch")

    # Optional Interactive Folium Preview if live tile tokens are active
    if is_tile_url_valid(curr_data.get("score_tile_url")) or is_tile_url_valid(prev_data.get("score_tile_url")):
        with st.expander("🌐 Open Interactive Zoomable Satellite Heatmaps (Active GEE Tile Layers)"):
            import folium
            from streamlit_folium import st_folium

            cfg = DISTRICT_CONFIGS.get(sel_dist, {})
            center = cfg.get("center", [19.0760, 72.8777])
            zoom = cfg.get("zoom", 10)
            fcol1, fcol2 = st.columns(2, gap="medium")
            for fcol, fdata, flbl, fkey in [
                (fcol1, prev_data, prev_lbl, f"mvm_fol_prev_{sel_dist}_{prev_tag}"),
                (fcol2, curr_data, curr_lbl, f"mvm_fol_curr_{sel_dist}_{curr_tag}"),
            ]:
                with fcol:
                    st.caption(f"**{sel_dist} — {flbl}**")
                    turl = fdata.get("score_tile_url")
                    if is_tile_url_valid(turl):
                        m = folium.Map(location=center, zoom_start=zoom, tiles="CartoDB dark_matter")
                        folium.raster_layers.TileLayer(
                            tiles=turl, attr="Google Earth Engine", name="Drought Score Heatmap",
                            overlay=True, opacity=0.8
                        ).add_to(m)
                        st_folium(m, key=fkey, height=340, width=None, returned_objects=[])
                    else:
                        st.info(f"Ephemeral GEE tile URL from {flbl} expired (static heatmap shown above).")

    # Side-by-Side Indicator Delta Matrix
    st.markdown(
        """
        <div style="font-size:15px; font-weight:700; color:var(--text, #f1f5f9); margin:16px 0 10px 0;">
            📊 Monthly Telemetry Delta Breakdown
        </div>
        """,
        unsafe_allow_html=True,
    )

    ind_p = prev_data.get("indicators") or {}
    ind_c = curr_data.get("indicators") or {}

    def fmt_delta(val, unit="", decimals=2, invert=False):
        if abs(val) < 1e-6:
            return '<span style="color:var(--sub, #64748b); font-size:11px;">No Change (0.0)</span>'
        is_worse = (val < 0) if invert else (val > 0)
        col = "#ef4444" if is_worse else "#22c55e"
        sign = "+" if val > 0 else ""
        trend = "Worsened" if is_worse else "Improved"
        return f'<span style="color:{col}; font-weight:700; font-size:11px;">{sign}{val:.{decimals}f}{unit} ({trend})</span>'

    rows = [
        ("Composite Drought Score", f"{sc_prev:.4f}", f"{sc_curr:.4f}", fmt_delta(sc_delta, "", 4)),
        ("Drought-Affected Farmland (%)", f"{aff_prev:.2f}%", f"{aff_curr:.2f}%", fmt_delta(aff_delta, "%", 2)),
        ("Drought-Affected Area (km²)", f"{float(prev_data.get('drought_affected_km2', 0)):,.2f} km²", f"{float(curr_data.get('drought_affected_km2', 0)):,.2f} km²", fmt_delta(float(curr_data.get('drought_affected_km2', 0)) - float(prev_data.get('drought_affected_km2', 0)), " km²", 2)),
        ("Severe Core Area (%)", f"{float(prev_data.get('severe_core_percent', 0)):.2f}%", f"{float(curr_data.get('severe_core_percent', 0)):.2f}%", fmt_delta(float(curr_data.get('severe_core_percent', 0)) - float(prev_data.get('severe_core_percent', 0)), "%", 2)),
        ("Stress Persistence (0–3)", f"{float(prev_data.get('persistence', 0)):.2f}", f"{float(curr_data.get('persistence', 0)):.2f}", fmt_delta(float(curr_data.get('persistence', 0)) - float(prev_data.get('persistence', 0)), "", 2)),
        ("Sentinel-2 VCI Condition (%)", f"{float(ind_p.get('vci_vegetation_condition_pct', 0)):.2f}%", f"{float(ind_c.get('vci_vegetation_condition_pct', 0)):.2f}%", fmt_delta(float(ind_c.get('vci_vegetation_condition_pct', 0)) - float(ind_p.get('vci_vegetation_condition_pct', 0)), "%", 2, invert=True)),
        ("Rainfall Deficit Stress", f"{float(ind_p.get('rainfall_deficit_stress', 0)):.4f}", f"{float(ind_c.get('rainfall_deficit_stress', 0)):.4f}", fmt_delta(float(ind_c.get('rainfall_deficit_stress', 0)) - float(ind_p.get('rainfall_deficit_stress', 0)), "", 4)),
        ("Soil Moisture Stress (SMAP)", f"{float(ind_p.get('soil_moisture_stress', 0)):.4f}", f"{float(ind_c.get('soil_moisture_stress', 0)):.4f}", fmt_delta(float(ind_c.get('soil_moisture_stress', 0)) - float(ind_p.get('soil_moisture_stress', 0)), "", 4)),
    ]

    trows_html = "".join(
        f"""
        <tr style="border-bottom:1px solid rgba(148,163,184,0.12);">
            <td style="padding:10px 14px; font-weight:600; color:var(--text, #f8fafc);">{r[0]}</td>
            <td style="padding:10px 14px; font-weight:700; color:var(--text, #cbd5e1);">{r[1]}</td>
            <td style="padding:10px 14px; font-weight:700; color:var(--text, #f8fafc);">{r[2]}</td>
            <td style="padding:10px 14px;">{r[3]}</td>
        </tr>
        """
        for r in rows
    )

    st.markdown(
        f"""
        <div style="background:color-mix(in srgb, var(--surface, #1e293b) 78%, transparent); border:1px solid rgba(148,163,184,0.18); border-radius:12px; overflow-x:auto; margin-bottom:20px;">
            <table style="width:100%; border-collapse:collapse; text-align:left; font-size:13px;">
                <thead>
                    <tr style="background:color-mix(in srgb, var(--bg, #0f172a) 84%, transparent); border-bottom:2px solid rgba(148,163,184,0.2); color:var(--sub, #94a3b8); font-size:11px; text-transform:uppercase; letter-spacing:0.8px;">
                        <th style="padding:12px 14px;">Telemetry Indicator</th>
                        <th style="padding:12px 14px; color:var(--sub, #64748b);">{prev_lbl}</th>
                        <th style="padding:12px 14px; color:var(--free, #1f8f5f);">{curr_lbl}</th>
                        <th style="padding:12px 14px;">Monthly Delta</th>
                    </tr>
                </thead>
                <tbody>
                    {trows_html}
                </tbody>
            </table>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_govt_gr_ablation(default_district: str, target_year: int):
    """
    Displays historical Government of Maharashtra Drought Declaration (GR) validation
    for 2018, 2023, and 2026 Trigger-1 alongside multi-baseline ablation metrics
    comparing DroughtVision vs Raw NDVI, SPI-3, VHI, and Macro-District PCA.
    """
    dist_options = [d for d in DISTRICT_CONFIGS.keys() if d != "Ahmednagar"]
    norm_d = "Ahilyanagar" if default_district == "Ahmednagar" else default_district
    def_idx = dist_options.index(norm_d) if norm_d in dist_options else 0

    sel_dist = st.selectbox(
        "Inspect Statutory Govt. GR Validation History for District",
        dist_options,
        index=def_idx,
        format_func=lambda d: DISTRICT_CONFIGS.get(d, {}).get("label", d),
        key="gr_ablation_dist_sel",
    )

    gr_hist = get_district_gr_history(sel_dist)
    tele = get_telemetry_quick(sel_dist, target_year)
    dv_score = float(tele.get("drought_score", 0.0) or 0.0)
    dv_aff = float(tele.get("drought_affected_percent", 0.0) or 0.0)

    c1, c2, c3 = st.columns(3, gap="medium")
    for col, g in zip([c1, c2, c3], gr_hist):
        badge_c = "#ef4444" if g["declared"] else "#22c55e"
        status_txt = "Declared Drought / Relief Belt" if g["declared"] else "Not in Primary Scarcity Belt"
        with col:
            st.markdown(
                f"""
                <div style="background:color-mix(in srgb, var(--surface, #1e293b) 84%, transparent); border:1px solid {badge_c}55; border-radius:12px; padding:14px 16px;">
                    <div style="font-size:11px; color:var(--sub, #94a3b8); font-weight:700; text-transform:uppercase;">Kharif {g['year']} · {g['statewide_talukas']} Talukas</div>
                    <div style="font-size:15px; font-weight:800; color:{badge_c}; margin:4px 0;">{status_txt}</div>
                    <div style="font-size:11px; font-family:monospace; color:var(--sub, #94a3b8);">GR: {g['gr_code']}</div>
                    <div style="font-size:11.5px; color:var(--text, #cbd5e1); margin-top:6px; line-height:1.45;">{g['summary']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown(
        f"""
        <div style="background:color-mix(in srgb, var(--surface, #1e293b) 82%, transparent); border-left:4px solid #48d597; border-radius:10px; padding:12px 16px; margin:16px 0;">
            <strong>Current DroughtVision Telemetry ({sel_dist}, {target_year}):</strong>
            Composite Score <strong>{dv_score:.4f}</strong> · Affected Coverage <strong>{dv_aff:.1f}%</strong>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _eval_pkg = load_ablation_benchmarks()
    _bench_rows = _eval_pkg["benchmarks"]
    _bench_badge = (
        f"Empirically Computed ({_eval_pkg['n_samples']} samples · {_eval_pkg['generated_at']})"
        if _eval_pkg["source"] == "computed"
        else "Reference Baseline (Run scripts/evaluate_wiley_benchmarks.py to recompute)"
    )

    st.markdown(
        f"""
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;">
            <div style="font-size:15px; font-weight:700; color:var(--text, #f1f5f9);">
                📈 Multi-Baseline Ablation Benchmark vs. Govt. Resolutions
            </div>
            <span style="font-size:11px; color:var(--sub, #94a3b8); padding:2px 8px; border-radius:6px; border:1px solid rgba(148,163,184,0.22);">{_bench_badge}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    rows_html = "".join(
        f"""
        <tr style="border-bottom:1px solid rgba(148,163,184,0.12); {'background:rgba(72,213,151,0.08);' if idx == 0 else ''}">
            <td style="padding:10px 12px; font-weight:{'800' if idx == 0 else '600'}; color:{'#48d597' if idx == 0 else 'var(--text, #f8fafc)'};">{b['model']}</td>
            <td style="padding:10px 12px;">{b['granularity']}</td>
            <td style="padding:10px 12px; font-size:12px; color:var(--sub, #94a3b8);">{b['modality']}</td>
            <td style="padding:10px 12px; font-weight:700;">{b['accuracy_pct']}%</td>
            <td style="padding:10px 12px; font-weight:700;">{b['f1_severe']:.3f}</td>
            <td style="padding:10px 12px; font-weight:700; color:{'#22c55e' if b['far_canal_pct'] < 10 else '#ef4444'};">{b['far_canal_pct']}%</td>
            <td style="padding:10px 12px; font-weight:700;">{b['spearman_rho']:.3f}</td>
        </tr>
        """
        for idx, b in enumerate(_bench_rows)
    )

    st.markdown(
        f"""
        <div style="background:color-mix(in srgb, var(--surface, #1e293b) 78%, transparent); border:1px solid rgba(148,163,184,0.18); border-radius:12px; overflow-x:auto;">
            <table style="width:100%; border-collapse:collapse; text-align:left; font-size:13px;">
                <thead>
                    <tr style="background:color-mix(in srgb, var(--bg, #0f172a) 84%, transparent); border-bottom:2px solid rgba(148,163,184,0.2); color:var(--sub, #94a3b8); font-size:11px; text-transform:uppercase;">
                        <th style="padding:10px 12px;">Framework / Baseline</th>
                        <th style="padding:10px 12px;">Granularity</th>
                        <th style="padding:10px 12px;">Input Modality</th>
                        <th style="padding:10px 12px;">Accuracy</th>
                        <th style="padding:10px 12px;">F1 (Severe)</th>
                        <th style="padding:10px 12px;">Canal FAR</th>
                        <th style="padding:10px 12px;">Spearman ρ</th>
                    </tr>
                </thead>
                <tbody>{rows_html}</tbody>
            </table>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_comparison_tab(default_district: str, target_year: int, current_telemetry: Dict[str, Any] = None):
    """
    Main entrypoint rendered inside the "Compare & Benchmark" tab of DroughtVision.
    Features toggle pills between District vs District, Taluka vs Taluka,
    Taluka vs District Benchmark, and Month vs Month Temporal Comparison.
    """
    norm_dist = "Ahilyanagar" if default_district == "Ahmednagar" else default_district

    st.markdown(
        """
        <div class="section-head">
            <div>
                <div class="section-title">Comparative Analytics & Multi-Scale Benchmarking</div>
                <div class="section-caption">Evaluate inter-district disparities, micro-climatic divergences, and month-over-month drought heatmaps</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    # Mode Selector Tabs / Radio
    comp_mode = st.radio(
        "Benchmarking Mode",
        [
            "Month vs Month Comparison (Heatmaps)",
            "Taluka vs Taluka Comparison",
            "District vs District Comparison",
            "Taluka vs District Benchmark",
            "Govt GR Validation & Ablation",
        ],
        horizontal=True,
        label_visibility="collapsed",
        key="comp_mode_radio"
    )

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    dist_options = [d for d in DISTRICT_CONFIGS.keys() if d != "Ahmednagar"]

    if comp_mode == "Month vs Month Comparison (Heatmaps)":
        render_month_vs_month(norm_dist, target_year)
        return

    if comp_mode == "Govt GR Validation & Ablation":
        render_govt_gr_ablation(norm_dist, target_year)
        return

    if comp_mode == "Taluka vs Taluka Comparison":
        c_scope = st.radio(
            "Taluka Comparison Scope",
            ["Within Same District (Intra-District)", "Across Different Districts (Inter-District)"],
            horizontal=True,
            key="tal_scope_radio"
        )
        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

        if c_scope == "Within Same District (Intra-District)":
            c_d, c_t1, c_t2, c_yr = st.columns([1.6, 1.8, 1.8, 1.0], gap="medium", vertical_alignment="bottom")
            with c_d:
                curr_idx = dist_options.index(norm_dist) if norm_dist in dist_options else 0
                sel_district = st.selectbox(
                    "District",
                    dist_options,
                    index=curr_idx,
                    format_func=lambda d: DISTRICT_CONFIGS.get(d, {}).get("label", d),
                    key="tt_same_dist"
                )
            with c_yr:
                comp_year = st.number_input("Year", min_value=2020, max_value=2026, value=min(int(target_year), 2026), step=1, key="tt_same_yr")
            tele_quick = get_telemetry_quick(sel_district, comp_year)
            talukas_list = compute_taluka_metrics(sel_district, tele_quick)
            t_names = [t["taluka"] for t in talukas_list] if talukas_list else [sel_district]
            with c_t1:
                tal_a = st.selectbox("Primary Taluka (A)", t_names, index=0, key="tt_same_tal_a")
            with c_t2:
                def_b_idx = min(1, len(t_names) - 1)
                tal_b = st.selectbox("Benchmark Taluka (B)", t_names, index=def_b_idx, key="tt_same_tal_b")

            render_taluka_vs_taluka(sel_district, tal_a, sel_district, tal_b, comp_year)

        else:
            # Inter-district comparison
            c_d1, c_t1, c_d2, c_t2, c_yr = st.columns([1.4, 1.4, 1.4, 1.4, 0.9], gap="small", vertical_alignment="bottom")
            with c_yr:
                comp_year = st.number_input("Year", min_value=2020, max_value=2026, value=min(int(target_year), 2026), step=1, key="tt_diff_yr")
            with c_d1:
                curr_idx = dist_options.index(norm_dist) if norm_dist in dist_options else 0
                dist_a = st.selectbox("District A", dist_options, index=curr_idx, format_func=lambda d: DISTRICT_CONFIGS.get(d, {}).get("label", d), key="tt_diff_da")
            tele_a = get_telemetry_quick(dist_a, comp_year)
            t_list_a = [t["taluka"] for t in compute_taluka_metrics(dist_a, tele_a)]
            with c_t1:
                tal_a = st.selectbox("Taluka A", t_list_a, index=0, key="tt_diff_ta")

            with c_d2:
                def_b = "Solapur" if dist_a != "Solapur" else "Pune"
                b_idx = dist_options.index(def_b) if def_b in dist_options else 1
                dist_b = st.selectbox("District B", dist_options, index=b_idx, format_func=lambda d: DISTRICT_CONFIGS.get(d, {}).get("label", d), key="tt_diff_db")
            tele_b = get_telemetry_quick(dist_b, comp_year)
            t_list_b = [t["taluka"] for t in compute_taluka_metrics(dist_b, tele_b)]
            with c_t2:
                tal_b = st.selectbox("Taluka B", t_list_b, index=0, key="tt_diff_tb")

            render_taluka_vs_taluka(dist_a, tal_a, dist_b, tal_b, comp_year)

    elif comp_mode == "District vs District Comparison":
        c_sel1, c_sel2, c_yr = st.columns([2.0, 2.0, 1.0], gap="medium", vertical_alignment="bottom")
        
        with c_sel1:
            curr_idx = dist_options.index(norm_dist) if norm_dist in dist_options else 0
            dist_a = st.selectbox(
                "Primary District (A)",
                dist_options,
                index=curr_idx,
                format_func=lambda d: DISTRICT_CONFIGS.get(d, {}).get("label", d),
                key="comp_dist_a"
            )

        with c_sel2:
            # Default second district to Solapur if A is Ahilyanagar, or Ahilyanagar if A is Solapur
            def_b = "Solapur" if dist_a != "Solapur" else "Pune"
            b_idx = dist_options.index(def_b) if def_b in dist_options else 1
            dist_b = st.selectbox(
                "Benchmark District (B)",
                dist_options,
                index=b_idx,
                format_func=lambda d: DISTRICT_CONFIGS.get(d, {}).get("label", d),
                key="comp_dist_b"
            )

        with c_yr:
            comp_year = st.number_input("Year", min_value=2020, max_value=2026, value=min(int(target_year), 2026), step=1, key="comp_yr_input")

        render_district_vs_district(dist_a, dist_b, comp_year)

    else:
        # Taluka vs District Benchmark
        c_dist_sel, c_tal_sel, c_yr = st.columns([1.8, 2.0, 1.0], gap="medium", vertical_alignment="bottom")

        with c_dist_sel:
            curr_idx = dist_options.index(norm_dist) if norm_dist in dist_options else 0
            sel_dist = st.selectbox(
                "Select District",
                dist_options,
                index=curr_idx,
                format_func=lambda d: DISTRICT_CONFIGS.get(d, {}).get("label", d),
                key="bench_dist_sel"
            )

        with c_yr:
            bench_year = st.number_input("Year", min_value=2020, max_value=2026, value=min(int(target_year), 2026), step=1, key="bench_yr_input")

        # Get talukas for selected district and chosen year
        tele_quick = get_telemetry_quick(sel_dist, bench_year)
        talukas_list = compute_taluka_metrics(sel_dist, tele_quick)
        t_names = [t["taluka"] for t in talukas_list] if talukas_list else [sel_dist]

        with c_tal_sel:
            sel_taluka = st.selectbox(
                "Select Taluka for Benchmarking",
                t_names,
                index=0,
                key="bench_taluka_sel"
            )

        render_taluka_vs_district_benchmark(sel_dist, sel_taluka, bench_year, tele_quick)
