"""
Dedicated Full-Screen Taluka-Level Drought Assessment Component for DroughtVision.
Renders comprehensive tabular analysis for all administrative talukas in a selected district.
"""

import streamlit as st
import pandas as pd
from typing import Dict, Any, List
from src.data.maharashtra_talukas import (
    MAHARASHTRA_TALUKA_CATALOG,
    compute_taluka_metrics
)
from src.data.maharashtra_reservoirs import get_district_reservoir_telemetry
from src.components.drought_memorandum import show_memorandum_dialog
from src.components.level_gauge import (
    build_district_gauge_specs,
    build_taluka_gauge_specs,
    render_level_gauge_panel,
)
from src.gee_pipeline import (
    DISTRICT_CONFIGS,
    DEFAULT_TARGET_YEAR,
    get_window_options_for_year,
    window_label_to_code,
    window_code_to_label,
)


def render_taluka_page(
    district_name: str,
    target_year: int,
    district_telemetry: Dict[str, Any],
    fetch_live_cb=None,
    analysis_window: str = "",
):
    """
    Renders the dedicated full-screen Taluka analysis view with modern styling,
    interactive filters, 4 KPI cards, detailed tabular form, and CSV export.
    Renders the navigation bar and header immediately before any live GEE work so the
    screen never turns blank on navigation.
    """
    # Normalize district name
    norm_name = district_name.strip()
    if norm_name == "Ahmednagar":
        norm_name = "Ahilyanagar"

    config = MAHARASHTRA_TALUKA_CATALOG.get(norm_name, {})
    division = config.get("division", DISTRICT_CONFIGS.get(norm_name, {}).get("division", "Maharashtra"))
    display_title = DISTRICT_CONFIGS.get(norm_name, {}).get("label", f"{norm_name} District")

    # Ensure CSS theme variables + saved palette/theme sync cleanly inside Taluka View
    st.markdown(
        """
        <style>
        .block-container, [data-testid="stMainBlockContainer"] {
            padding-top: 1.5rem !important;
        }
        [data-testid="stAlert"] {
            margin-bottom: 0 !important;
        }
        .dv-card-panel {
            background: color-mix(in srgb, var(--surface, #16302A) 88%, transparent) !important;
            border: 1px solid var(--line, rgba(148,163,184,0.22)) !important;
            color: var(--ink, #f1f5f9) !important;
        }
        .dv-taluka-kpi-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 16px;
            align-items: stretch;
            margin: 4px 0 18px 0;
        }
        @media (max-width: 1024px) {
            .dv-taluka-kpi-grid {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
        }
        @media (max-width: 600px) {
            .dv-taluka-kpi-grid {
                grid-template-columns: 1fr;
            }
        }
        .dv-taluka-kpi-card {
            background: color-mix(in srgb, var(--surface, #1e293b) 84%, transparent);
            backdrop-filter: blur(10px);
            border: 1px solid var(--line, rgba(148,163,184,0.22));
            border-radius: 14px;
            padding: 16px 18px;
            box-shadow: 0 8px 20px rgba(0,0,0,0.14);
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            gap: 10px;
            min-height: 122px;
            box-sizing: border-box;
        }
        .dv-taluka-kpi-label {
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.7px;
            color: var(--sub, #94a3b8);
            font-weight: 700;
            line-height: 1.3;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .dv-taluka-kpi-val {
            font-size: 26px;
            font-weight: 800;
            line-height: 1.15;
            color: var(--text, #f8fafc);
            display: flex;
            align-items: baseline;
            flex-wrap: wrap;
            gap: 6px;
        }
        .dv-taluka-kpi-foot {
            font-size: 12px;
            line-height: 1.35;
            font-weight: 500;
        }
        .dv-res-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 16px;
            align-items: stretch;
        }
        .dv-res-subcard {
            background: color-mix(in srgb, var(--bg, #0f172a) 52%, transparent);
            border: 1px solid color-mix(in srgb, var(--line, rgba(148,163,184,0.22)) 75%, transparent);
            border-radius: 10px;
            padding: 14px 16px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            box-sizing: border-box;
        }
        .dv-tal-table-wrap {
            background: color-mix(in srgb, var(--surface, #1e293b) 84%, transparent);
            backdrop-filter: blur(12px);
            border: 1px solid var(--line, rgba(148,163,184,0.22));
            border-radius: 14px;
            overflow-x: auto;
            box-shadow: 0 12px 30px rgba(0,0,0,0.16);
            margin-bottom: 24px;
        }
        .dv-tal-table {
            width: 100%;
            border-collapse: collapse;
            text-align: left;
            font-family: inherit;
            font-variant-numeric: tabular-nums;
        }
        .dv-tal-table thead tr {
            background: color-mix(in srgb, var(--bg, #0f172a) 78%, transparent);
            border-bottom: 1px solid var(--line, rgba(148,163,184,0.25));
        }
        .dv-tal-table th {
            padding: 12px 14px;
            font-size: 11px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.65px;
            color: var(--sub, #94a3b8);
            white-space: nowrap;
        }
        .dv-tal-table tbody tr {
            border-bottom: 1px solid color-mix(in srgb, var(--line, rgba(148,163,184,0.22)) 55%, transparent);
            transition: background 0.16s ease;
        }
        .dv-tal-table tbody tr:nth-child(even) {
            background: color-mix(in srgb, var(--bg, #0f172a) 22%, transparent);
        }
        .dv-tal-table tbody tr:hover {
            background: color-mix(in srgb, var(--free, #48D597) 9%, transparent) !important;
        }
        .dv-tal-table tbody tr:last-child {
            border-bottom: none;
        }
        .dv-tal-table td {
            padding: 12px 14px;
            vertical-align: middle;
        }
        .dv-pill {
            display: inline-flex;
            align-items: center;
            gap: 4px;
            padding: 3px 9px;
            border-radius: 6px;
            font-size: 11.5px;
            font-weight: 700;
            white-space: nowrap;
            line-height: 1.25;
        }
        .dv-chip {
            display: inline-flex;
            align-items: center;
            gap: 4px;
            padding: 2px 7px;
            border-radius: 5px;
            font-size: 10.5px;
            font-weight: 600;
            white-space: nowrap;
            line-height: 1.25;
        }
        </style>
        <img src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'%3E%3C/svg%3E" style="display:none;" onload="(function(){
          try {
            const palettes = {
              green: {
                dark: { bg:'#0F1F1B', surface:'#16302A', ink:'#F3EEE8', muted:'#A5B5AE', line:'#27443C', free:'#48D597', iot:'#5FB39A' },
                light:{ bg:'#F3EEE8', surface:'#FBF8F4', ink:'#16302A', muted:'#5F716B', line:'#DCD4C8', free:'#1F8F5F', iot:'#2F6B5B' }
              },
              lavender: {
                dark: { bg:'#17102A', surface:'#211840', ink:'#EFE7FB', muted:'#B3A6D1', line:'#35295C', free:'#B48EED', iot:'#B28EF0' },
                light:{ bg:'#F3EEFB', surface:'#FBF8FF', ink:'#2A1B4A', muted:'#6B5E8A', line:'#DDD2EE', free:'#8751C9', iot:'#8057CC' }
              },
              pink: {
                dark: { bg:'#240A15', surface:'#331221', ink:'#FDE9F0', muted:'#D2A3B6', line:'#5A2339', free:'#F05891', iot:'#F0679B' },
                light:{ bg:'#FDF1F5', surface:'#FFF9FB', ink:'#4A0F27', muted:'#8A5A6C', line:'#F1D3DE', free:'#C92065', iot:'#B8124D' }
              },
              blue: {
                dark: { bg:'#07202F', surface:'#0D3047', ink:'#EAF5FB', muted:'#9DBBCD', line:'#1D4A66', free:'#38BDF8', iot:'#3FA9E8' },
                light:{ bg:'#F5FAFD', surface:'#FFFFFF', ink:'#0B3350', muted:'#52718A', line:'#D5E4EE', free:'#0284C7', iot:'#1478B5' }
              }
            };
            const palName = localStorage.getItem('dv_palette') || 'green';
            const ld = localStorage.getItem('dv_dark');
            const isDark = ld !== null ? (ld === 'true') : ((localStorage.getItem('dv_theme') || 'dark') === 'dark');
            const p = (palettes[palName] || palettes.green)[isDark ? 'dark' : 'light'];
            const root = window.parent ? window.parent.document.documentElement : document.documentElement;
            root.setAttribute('data-pal', palName);
            root.setAttribute('data-theme', isDark ? 'dark' : 'light');
            root.style.setProperty('--bg', p.bg);
            root.style.setProperty('--surface', p.surface);
            root.style.setProperty('--ink', p.ink);
            root.style.setProperty('--text', p.ink);
            root.style.setProperty('--muted', p.muted);
            root.style.setProperty('--sub', p.muted);
            root.style.setProperty('--line', p.line);
            root.style.setProperty('--border', p.line);
            root.style.setProperty('--free', p.free);
            root.style.setProperty('--green', p.free);
            root.style.setProperty('--iot', p.iot);
          } catch(e) {}
        })();" />
        """,
        unsafe_allow_html=True,
    )

    active_win = analysis_window or window_label_to_code(st.session_state.get("analysis_window_box", ""))
    win_label = window_code_to_label(active_win)
    win_opts = get_window_options_for_year(target_year)

    # 1. Prominent Navigation Bar with Back Button (Always drawn immediately)
    c_back, c_title, c_selectors = st.columns([1.25, 2.85, 2.9], gap="medium", vertical_alignment="center")

    with c_back:
        if st.button("← Back to Maharashtra 3D Map", key="btn_back_to_map", help="Return to the 3D Maharashtra spatial map and main dashboard", type="primary", width="stretch"):
            st.session_state.current_view = "main_view"
            if "view" in st.query_params:
                del st.query_params["view"]
            st.rerun()

    with c_title:
        st.markdown(
            f"""
            <div style="border-left:3px solid var(--free, #48D597); padding-left:14px;">
                <h2 style="margin:0; font-size:clamp(17px, 1.45vw, 21px); font-weight:700; color:var(--ink, #f1f5f9); line-height:1.25;">
                    {display_title} · Taluka Assessment
                </h2>
                <div style="font-size:12.5px; color:var(--muted, #94a3b8); margin-top:3px; line-height:1.35;">
                    {division} Division · {win_label} {target_year} Telemetry
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

    with c_selectors:
        c_sel_dist, c_sel_mon, c_sel_yr = st.columns([1.4, 1.05, 0.85], gap="small", vertical_alignment="center")
        with c_sel_dist:
            dist_options = [d for d in DISTRICT_CONFIGS.keys() if d != "Ahmednagar"]
            current_idx = dist_options.index(norm_name) if norm_name in dist_options else 0
            new_dist = st.selectbox(
                "Switch District",
                dist_options,
                index=current_idx,
                format_func=lambda d: DISTRICT_CONFIGS.get(d, {}).get("label", d),
                label_visibility="collapsed",
                key="taluka_page_dist_select"
            )
            if new_dist != norm_name:
                st.session_state.district = new_dist
                st.session_state.map_district = new_dist
                st.rerun()

        with c_sel_mon:
            cur_mon_lbl = win_label if win_label in win_opts else win_opts[0]
            new_mon = st.selectbox(
                "Month / Period",
                win_opts,
                index=win_opts.index(cur_mon_lbl),
                format_func=lambda s: (
                    "Full Year" if s.startswith("Full Year")
                    else ("Kharif (Jun–Sep)" if s.startswith("Seasonal")
                          else ("60d Live" if s.startswith("Live") else s))
                ),
                label_visibility="collapsed",
                key="taluka_page_mon_select"
            )
            if new_mon != cur_mon_lbl:
                st.session_state.analysis_window_box = new_mon
                st.rerun()

        with c_sel_yr:
            new_yr = st.number_input(
                "Year",
                min_value=2020,
                max_value=DEFAULT_TARGET_YEAR,
                value=min(int(target_year), DEFAULT_TARGET_YEAR),
                step=1,
                label_visibility="collapsed",
                key="taluka_page_yr_select"
            )
            if new_yr != target_year:
                st.session_state.target_year = new_yr
                _valid_m = get_window_options_for_year(new_yr)
                if st.session_state.get("analysis_window_box") not in _valid_m:
                    st.session_state.analysis_window_box = _valid_m[0]
                st.rerun()

    st.markdown("<hr style='border:0; border-top:1px solid rgba(148,163,184,0.18); margin:18px 0 24px 0;'>", unsafe_allow_html=True)

    # Fetch selected month/period GEE automatically AFTER header is visible
    if fetch_live_cb is not None and (not district_telemetry or district_telemetry.get("_stale_prior_month")):
        with st.spinner(f"Fetching {win_label} {target_year} Sentinel-2, CHIRPS & SMAP telemetry for {norm_name}..."):
            try:
                live_data = fetch_live_cb(norm_name, int(target_year), analysis_window=active_win)
                if live_data:
                    district_telemetry = live_data
                    st.session_state.gee_results = live_data
                    st.session_state.map_district = norm_name
            except Exception as e:
                if district_telemetry:
                    prev_period = district_telemetry.get("cache_period", "Previous Month")
                    st.warning(f"Live Google Earth Engine unavailable ({e}). Falling back to saved {prev_period} telemetry.")
                else:
                    st.warning(f"Live Google Earth Engine unavailable ({e}). Displaying structural baseline metrics.")
                    district_telemetry = {}

    # 2. Compute Taluka Metrics
    taluka_metrics = compute_taluka_metrics(norm_name, district_telemetry)

    if not taluka_metrics:
        st.warning(f"No taluka-level catalog mapping found for '{norm_name}'.")
        return

    # 2b. Official WRD Feeder Reservoir Live Telemetry
    res_data = get_district_reservoir_telemetry(norm_name)
    primary_dam = res_data.get("primary_dam", f"Feeder Irrigation Reservoir ({norm_name})")
    storage_pct = float(res_data.get("storage_pct", 50.0))
    live_tmc = float(res_data.get("current_live_storage_tmc", 0.0))
    cap_tmc = float(res_data.get("live_capacity_tmc", 0.0))
    gross_tmc = float(res_data.get("gross_capacity_tmc", 0.0))
    dam_status = res_data.get("status", "Moderate Storage")
    res_color = res_data.get("badge_color", "#eab308")
    sec_dams = res_data.get("secondary_dams", [])
    wrd_advisory = res_data.get("wrd_advisory", "Standard seasonal monitoring active.")
    cmd_talukas = res_data.get("command_talukas", [])

    sec_pills = []
    for sd in sec_dams:
        sd_color = "#ef4444" if sd["pct"] < 35 else ("#f97316" if sd["pct"] < 50 else ("#eab308" if sd["pct"] < 70 else "#22c55e"))
        sec_pills.append(
            f'<span style="display:inline-flex; align-items:center; gap:4px; padding:3px 9px; border-radius:6px; font-size:11px; background:rgba(148,163,184,0.1); border:1px solid rgba(148,163,184,0.2); color:var(--text, #f1f5f9);">'
            f'<strong>{sd["name"].split()[0]}</strong>: <span style="color:{sd_color}; font-weight:700;">{sd["pct"]}%</span> ({sd["live_tmc"]}/{sd["cap_tmc"]} TMC)</span>'
        )
    sec_pills_html = " ".join(sec_pills) if sec_pills else '<span style="font-size:12px; color:var(--sub, #94a3b8);">No auxiliary major reservoirs mapped</span>'

    cmd_chips = []
    for ct in cmd_talukas:
        cmd_chips.append(f'<span style="padding:2px 7px; border-radius:5px; font-size:11px; font-weight:600; background:rgba(59,130,246,0.12); color:#60a5fa; border:1px solid rgba(59,130,246,0.3);">{ct}</span>')
    cmd_chips_html = " ".join(cmd_chips) if cmd_chips else '<span style="font-size:12px; color:var(--sub, #94a3b8);">Non-command / Local river weirs</span>'

    st.markdown(
        f"""
        <div style="background:color-mix(in srgb, var(--surface, #1e293b) 84%, transparent); backdrop-filter:blur(10px); border:1px solid var(--line, rgba(148,163,184,0.22)); border-radius:14px; padding:18px 22px; margin-bottom:20px; box-shadow:0 8px 24px rgba(0,0,0,0.16);">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px;">
                <div style="display:flex; align-items:center; gap:10px;">
                    <div style="background:rgba(59,130,246,0.2); color:#60a5fa; width:34px; height:34px; border-radius:8px; display:flex; align-items:center; justify-content:center; font-size:18px; flex-shrink:0;">🌊</div>
                    <div>
                        <div style="font-size:11px; text-transform:uppercase; letter-spacing:0.8px; color:var(--sub, #94a3b8); font-weight:700;">WRD Maharashtra · Major Feeder Reservoir Storage</div>
                        <div style="font-size:18px; font-weight:800; color:var(--text, #f8fafc); line-height:1.2;">{primary_dam}</div>
                    </div>
                </div>
                <div style="display:flex; align-items:center; gap:8px;">
                    <span style="font-size:12px; font-weight:700; padding:5px 12px; border-radius:8px; background:{res_color}1a; color:{res_color}; border:1px solid {res_color};">
                        {dam_status} · {storage_pct}% Live Storage
                    </span>
                </div>
            </div>
            <div class="dv-res-grid">
                <div class="dv-res-subcard">
                    <div>
                        <div style="display:flex; justify-content:space-between; font-size:13px; color:var(--text, #e2e8f0); margin-bottom:8px;">
                            <span><strong>Live Storage:</strong> {live_tmc} TMC / {cap_tmc} TMC (Gross: {gross_tmc} TMC)</span>
                            <span style="font-weight:700; color:{res_color};">{storage_pct}%</span>
                        </div>
                        <div style="background:rgba(148,163,184,0.2); width:100%; height:8px; border-radius:6px; overflow:hidden; margin-bottom:14px;">
                            <div style="background:{res_color}; width:{min(100, storage_pct)}%; height:100%; border-radius:6px;"></div>
                        </div>
                    </div>
                    <div>
                        <div style="font-size:11px; color:var(--sub, #94a3b8); margin-bottom:6px; text-transform:uppercase; letter-spacing:0.6px; font-weight:700;">Auxiliary Catchments &amp; Dams:</div>
                        <div style="display:flex; flex-wrap:wrap; gap:6px;">{sec_pills_html}</div>
                    </div>
                </div>
                <div class="dv-res-subcard" style="background:color-mix(in srgb, var(--bg, #0f172a) 68%, transparent); border-left:3px solid {res_color}; border-radius:0 10px 10px 0;">
                    <div>
                        <div style="font-size:11px; text-transform:uppercase; letter-spacing:0.7px; font-weight:700; color:{res_color}; margin-bottom:6px;">Canal Water Discharge Advisory</div>
                        <div style="font-size:12.5px; color:var(--text, #f1f5f9); line-height:1.5; margin-bottom:10px;">{wrd_advisory}</div>
                    </div>
                    <div style="font-size:11px; color:var(--sub, #94a3b8); display:flex; flex-wrap:wrap; align-items:center; gap:6px;">
                        <strong>Canal Command Talukas:</strong> {cmd_chips_html}
                    </div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    # Aggregate Statistics for KPI cards
    total_talukas = len(taluka_metrics)
    critical_talukas = [t for t in taluka_metrics if t["drought_class"] in ["D2", "D3", "D4"]]
    num_critical = len(critical_talukas)
    top_vulnerable = taluka_metrics[0] if taluka_metrics else None
    avg_affected = round(sum(t["affected_pct"] for t in taluka_metrics) / max(total_talukas, 1), 1)

    # 3. 4 High-Impact Summary KPI Cards (Uniform equal-height CSS Grid)
    crit_color = "#ef4444" if num_critical > 0 else "#22c55e"
    crit_pct_txt = round((num_critical / max(total_talukas, 1)) * 100, 1)
    top_name = top_vulnerable["taluka"] if top_vulnerable else "N/A"
    top_class = top_vulnerable["drought_class"] if top_vulnerable else "Normal"
    top_color = top_vulnerable["badge_color"] if top_vulnerable else "#22c55e"
    top_bg = top_vulnerable["badge_bg"] if top_vulnerable else "rgba(0,0,0,0.1)"
    top_risk = top_vulnerable["risk_score"] if top_vulnerable else 0
    top_aff = top_vulnerable["affected_pct"] if top_vulnerable else 0

    st.markdown(
        f"""
        <div class="dv-taluka-kpi-grid">
            <div class="dv-taluka-kpi-card">
                <div class="dv-taluka-kpi-label">Total Administrative Units</div>
                <div class="dv-taluka-kpi-val">
                    <span>{total_talukas}</span>
                    <span style="font-size:14px; font-weight:500; color:var(--sub, #94a3b8);">Talukas</span>
                </div>
                <div class="dv-taluka-kpi-foot" style="color:#22c55e; display:flex; align-items:center; gap:6px;">
                    <span style="display:inline-block; width:6px; height:6px; border-radius:50%; background:#22c55e; flex-shrink:0;"></span>
                    <span>100% Geospatially Reduced</span>
                </div>
            </div>
            <div class="dv-taluka-kpi-card">
                <div class="dv-taluka-kpi-label">Severe / Extreme (D2–D3)</div>
                <div class="dv-taluka-kpi-val" style="color:{crit_color};">
                    <span>{num_critical}</span>
                    <span style="font-size:14px; font-weight:500; color:var(--sub, #94a3b8);">/ {total_talukas} Talukas</span>
                </div>
                <div class="dv-taluka-kpi-foot" style="color:{crit_color};">
                    {crit_pct_txt}% of district talukas critical
                </div>
            </div>
            <div class="dv-taluka-kpi-card">
                <div class="dv-taluka-kpi-label">Most Critical Sub-District</div>
                <div class="dv-taluka-kpi-val" style="font-size:23px;">
                    <span>{top_name}</span>
                    <span style="font-size:12px; font-weight:700; padding:2px 8px; border-radius:6px; background:{top_bg}; color:{top_color}; border:1px solid {top_color}55;">[{top_class}]</span>
                </div>
                <div class="dv-taluka-kpi-foot" style="color:{top_color};">
                    Risk Score: {top_risk} · {top_aff}% Affected
                </div>
            </div>
            <div class="dv-taluka-kpi-card">
                <div class="dv-taluka-kpi-label">Mean District Affected Area</div>
                <div class="dv-taluka-kpi-val">
                    <span>{avg_affected}%</span>
                    <span style="font-size:14px; font-weight:500; color:var(--sub, #94a3b8);">Mean Deficit</span>
                </div>
                <div class="dv-taluka-kpi-foot" style="color:#eab308;">
                    VCI · SMAP · CHIRPS Synthesis
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 3b. District-Wide Hydrological & Satellite Index Benchmark Bars
    if district_telemetry and "drought_score" in district_telemetry:
        _dist_specs = build_district_gauge_specs(district_telemetry, taluka_metrics, res_data)
        st.markdown(
            render_level_gauge_panel(
                f"District Index Levels vs. Healthy Normal · {norm_name}",
                "Center tick = expected normal · Arrow = current district position",
                _dist_specs,
            ),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:18px;'></div>", unsafe_allow_html=True)

    # 4. Filter and Search Controls Bar
    c_search, c_filter_class, c_sort = st.columns([2.0, 2.5, 1.8], gap="medium", vertical_alignment="bottom")

    with c_search:
        search_query = st.text_input(
            "Search Taluka",
            placeholder="Type taluka name (e.g. Parner, Akole, Sangamner)...",
            key="taluka_search_input"
        ).strip().lower()

    with c_filter_class:
        class_filter = st.selectbox(
            "Filter by Severity",
            ["All Severity Classes", "D3 Extreme Drought", "D2 Severe Drought", "D1 Moderate Drought", "D0 Dry", "Normal Condition"],
            key="taluka_class_filter"
        )

    with c_sort:
        sort_by = st.selectbox(
            "Sort Order",
            ["Highest Risk Score", "Highest % Area Affected", "Taluka Name (A-Z)"],
            key="taluka_sort_order"
        )

    # Apply Filters
    filtered_talukas = list(taluka_metrics)

    if search_query:
        filtered_talukas = [t for t in filtered_talukas if search_query in t["taluka"].lower() or search_query in t["zone_desc"].lower() or search_query in t["major_crops"].lower()]

    if class_filter != "All Severity Classes":
        target_code = class_filter.split()[0] # D3, D2, D1, D0, Normal
        filtered_talukas = [t for t in filtered_talukas if t["drought_class"] == target_code]

    # Apply Sorting
    if sort_by == "Highest Risk Score":
        filtered_talukas.sort(key=lambda x: x["risk_score"], reverse=True)
    elif sort_by == "Highest % Area Affected":
        filtered_talukas.sort(key=lambda x: x["affected_pct"], reverse=True)
    elif sort_by == "Taluka Name (A-Z)":
        filtered_talukas.sort(key=lambda x: x["taluka"])

    st.markdown(
        f"""
        <div style="display:flex; justify-content:space-between; align-items:center; margin:16px 0 12px 0;">
            <div style="font-size:14px; font-weight:600; color:var(--text, #e2e8f0);">
                Displaying <span style="color:var(--free, #ef4444); font-weight:700;">{len(filtered_talukas)}</span> of {total_talukas} Talukas in {norm_name}
            </div>
            <div style="font-size:12px; color:var(--sub, #94a3b8);">
                Statutory Guidelines: Manual for Drought Management (2016)
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    # 5. Render Detailed Tabular Form (8 clean aligned columns, full details in Inspector + CSV)
    table_rows_html = []
    _sev_short = {
        "D3": "D3 · Severe",
        "D2": "D2 · Mod-Sev",
        "D1": "D1 · Moderate",
        "D0": "D0 · Dry",
        "Normal": "Normal",
    }
    _action_short = {
        "D3": "Immediate Scarcity Relief & Tankers",
        "D2": "SDRF Relief Trigger & Crop Advisory",
        "D1": "Protective Irrigation & Fodder Watch",
        "D0": "Moisture Conservation Watch",
        "Normal": "Routine Seasonal Monitoring",
    }

    for idx, t in enumerate(filtered_talukas):
        prog_pct = min(100, int(float(t["risk_score"]) * 100))
        d_cls = t["drought_class"]
        sev_txt = _sev_short.get(d_cls, d_cls)
        badge_html = (
            f'<span class="dv-pill" style="background:{t["badge_bg"]}; color:{t["badge_color"]}; border:1px solid {t["badge_color"]}88;">'
            f'{sev_txt}</span>'
        )

        # GSDA Groundwater cell (clean numeric + compact tag, never wrapping mid-pill)
        gw_status = t.get("gw_status", "Safe")
        gw_depth = t.get("gw_depth_mbgl", 3.0)
        gw_palette = {
            "Over-Exploited": ("#ef4444", "rgba(239,68,68,0.14)", "Over-Exploited"),
            "Critical": ("#f97316", "rgba(249,115,22,0.14)", "Critical"),
            "Semi-Critical": ("#eab308", "rgba(234,179,8,0.14)", "Semi-Crit"),
            "Safe": ("#22c55e", "rgba(34,197,94,0.14)", "Safe"),
        }
        gw_col, gw_bg, gw_lbl = gw_palette.get(gw_status, ("#22c55e", "rgba(34,197,94,0.14)", "Safe"))
        gw_badge = (
            f'<span class="dv-pill" style="background:{gw_bg}; color:{gw_col}; border:1px solid {gw_col}66;">'
            f'{gw_depth}m · {gw_lbl}</span>'
        )

        # Canal Command Area & Buffer Runway chips
        is_cmd = t.get("is_command_area", False)
        cmd_lbl = "Canal Command" if is_cmd else "Rainfed / Wells"
        buf_lbl = t.get("buffer_label", "45d · Watch")
        buf_col = t.get("buffer_color", "#eab308")
        if is_cmd:
            cmd_chip = f'<span class="dv-chip" style="background:rgba(59,130,246,0.14); color:var(--iot, #2563eb); border:1px solid rgba(59,130,246,0.38);">🌊 {cmd_lbl}</span>'
        else:
            cmd_chip = f'<span class="dv-chip" style="background:rgba(148,163,184,0.12); color:var(--sub, #64748b); border:1px solid rgba(148,163,184,0.22);">🌧️ {cmd_lbl}</span>'
        buf_chip = f'<span class="dv-chip" style="background:{buf_col}18; color:{buf_col}; border:1px solid {buf_col}55;">⏳ {buf_lbl}</span>'

        score_bar_html = (
            f'<div style="display:flex; align-items:center; gap:9px; white-space:nowrap;">'
            f'<span style="font-weight:700; font-size:13px; color:var(--text, #f1f5f9); min-width:36px;">{t["risk_score"]:.2f}</span>'
            f'<div style="background:rgba(148,163,184,0.2); width:64px; height:6px; border-radius:4px; overflow:hidden; flex-shrink:0;">'
            f'<div style="background:{t["badge_color"]}; width:{prog_pct}%; height:100%; border-radius:4px;"></div>'
            f'</div></div>'
        )

        # Compact SMAP + CHIRPS stacked cleanly
        sm_txt = str(t.get("soil_moisture_deficit", "0.0% Normal")).replace(" Deficit", " SM").replace(" Surplus", " SM").replace(" Normal", " SM")
        spi_txt = str(t.get("rainfall_spi", "0.0 SPI"))

        # Concise Crops + Action summary with full advisory hover tooltip
        crops_list = [c.strip() for c in str(t.get("major_crops", "")).split(",") if c.strip()]
        crops_compact = ", ".join(crops_list[:2]) + (f" +{len(crops_list) - 2}" if len(crops_list) > 2 else "")
        action_txt = _action_short.get(d_cls, "Contingency Monitoring Active")
        adv_tooltip = str(t.get("advisory", "")).replace('"', "&quot;")

        row_html = (
            f'<tr>'
            f'<td style="text-align:center; font-weight:600; font-size:12.5px; color:var(--sub, #94a3b8); width:40px;">{idx + 1}</td>'
            f'<td style="min-width:210px;">'
            f'<div style="font-weight:700; font-size:14px; color:var(--text, #f8fafc); line-height:1.25;">{t["taluka"]}</div>'
            f'<div style="font-size:11.5px; color:var(--sub, #94a3b8); margin-top:2px;">{t["zone_desc"]} · {t["soil_type"]}</div>'
            f'<div style="margin-top:6px; display:flex; flex-wrap:wrap; gap:5px;">{cmd_chip}{buf_chip}</div>'
            f'</td>'
            f'<td style="text-align:center;">{badge_html}</td>'
            f'<td>{score_bar_html}</td>'
            f'<td style="text-align:right; font-weight:800; font-size:14px; color:{t["badge_color"]}; white-space:nowrap;">{t["affected_pct"]}%</td>'
            f'<td style="text-align:center;">{gw_badge}</td>'
            f'<td style="white-space:nowrap;">'
            f'<div style="font-size:12.5px; font-weight:600; color:var(--text, #e2e8f0);">{sm_txt}</div>'
            f'<div style="font-size:11.5px; color:var(--sub, #94a3b8); margin-top:2px;">{spi_txt}</div>'
            f'</td>'
            f'<td title="{adv_tooltip}" style="min-width:190px; max-width:250px;">'
            f'<div style="font-size:12.5px; font-weight:600; color:var(--text, #e2e8f0); line-height:1.3;">{crops_compact}</div>'
            f'<div style="font-size:11px; color:{t["badge_color"]}; font-weight:600; margin-top:3px; line-height:1.3;">{action_txt}</div>'
            f'</td>'
            f'</tr>'
        )
        table_rows_html.append(row_html)

    _empty_row = '<tr><td colspan="8" style="text-align:center;padding:30px;color:var(--sub, #64748b);">No talukas matched your search filter.</td></tr>'
    table_full_html = (
        '<div class="dv-tal-table-wrap">'
        '<table class="dv-tal-table">'
        '<thead><tr>'
        '<th style="text-align:center; width:40px;">#</th>'
        '<th>Taluka &amp; Water Buffer</th>'
        '<th style="text-align:center;">Severity</th>'
        '<th>Risk Score</th>'
        '<th style="text-align:right;">Affected</th>'
        '<th style="text-align:center;">Groundwater</th>'
        '<th>Soil / Rain</th>'
        '<th>Key Crops &amp; Action</th>'
        '</tr></thead>'
        f'<tbody>{"".join(table_rows_html) if table_rows_html else _empty_row}</tbody>'
        '</table></div>'
    )

    st.markdown(table_full_html, unsafe_allow_html=True)

    # 6. Taluka Granular Deep-Dive Inspector Card
    st.markdown(
        """
        <div style="font-size:16px; font-weight:700; color:var(--text, #f1f5f9); margin-bottom:12px; display:flex; align-items:center; gap:8px;">
            <span>🔍 Sub-District Contingency Action Plan Inspector</span>
        </div>
        """,
        unsafe_allow_html=True
    )

    t_names = [t["taluka"] for t in filtered_talukas] if filtered_talukas else [t["taluka"] for t in taluka_metrics]
    selected_inspect_taluka = st.selectbox(
        "Select Taluka for In-Depth Ground Action Plan",
        t_names,
        key="taluka_inspect_select"
    )

    t_data = next((t for t in taluka_metrics if t["taluka"] == selected_inspect_taluka), taluka_metrics[0])

    with st.container(border=True):
        ci1, ci2 = st.columns([1.5, 2.5], gap="large")

        with ci1:
            st.markdown(
                f"""
                <div style="padding:0;">
                    <div style="display:flex; align-items:center; gap:8px; margin-bottom:6px;">
                        <span style="font-size:22px; font-weight:800; color:var(--text, #f8fafc);">{t_data['taluka']}</span>
                        <span style="padding:3px 8px; border-radius:6px; font-size:12px; font-weight:700; background:{t_data['badge_bg']}; color:{t_data['badge_color']}; border:1px solid {t_data['badge_color']};">
                            {t_data['drought_class']} · {t_data['drought_label']}
                        </span>
                    </div>
                    <div style="font-size:13px; color:var(--sub, #94a3b8); margin-bottom:14px;">
                        <strong>Agro-Climatic Zone:</strong> {t_data['zone_desc']}
                    </div>
                    <div style="font-size:13px; color:var(--text, #e2e8f0); line-height:1.7;">
                        • <strong>Soil Classification:</strong> {t_data['soil_type']}<br>
                        • <strong>WRD Feeder Dam:</strong> {t_data.get('feeder_dam', primary_dam)} ({storage_pct}% Live Storage · {dam_status})<br>
                        • <strong>Canal Irrigation Scheme:</strong> {t_data.get('command_label', 'Rainfed / Wells')} · {t_data['irrig_pct']} Total Coverage<br>
                        • <strong>Irrigation Buffer Runway:</strong> <span style="color:{t_data.get('buffer_color', '#eab308')}; font-weight:700;">{t_data.get('buffer_label', 'N/A')}</span><br>
                        • <strong>Groundwater Observation Well (GSDA):</strong> {t_data.get('gw_depth_mbgl', 'N/A')} mbgl ({t_data.get('gw_status', 'Safe')}) · Decadal Fluctuation: {t_data.get('gw_fluctuation', '0.0m')}<br>
                        • <strong>Soil Moisture Anomaly (NASA SMAP):</strong> {t_data['soil_moisture_deficit']}<br>
                        • <strong>Rainfall Standardized Precipitation (CHIRPS):</strong> {t_data['rainfall_spi']}<br>
                        • <strong>Dominant Agricultural Staples:</strong> {t_data['major_crops']}
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )

        with ci2:
            st.markdown(
                f"""
                <div style="background:color-mix(in srgb, var(--bg, #0f172a) 68%, transparent); border-left:4px solid {t_data['badge_color']}; padding:14px 18px; border-radius:0 10px 10px 0;">
                    <div style="font-size:12px; font-weight:700; text-transform:uppercase; letter-spacing:0.8px; color:{t_data['badge_color']}; margin-bottom:6px;">
                        Statutory District Disaster Management Advisory (DDMA)
                    </div>
                    <div style="font-size:13px; color:var(--text, #f1f5f9); line-height:1.6; margin-bottom:12px;">
                        {t_data['advisory']}
                    </div>
                    <div style="font-size:12px; color:var(--sub, #94a3b8); border-top:1px solid rgba(148,163,184,0.15); padding-top:8px;">
                        <strong>Farmer Direct Helpline:</strong> Kisan Call Centre 1800-180-1551 · Taluka Agriculture Officer (TAO) Alert Active
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )

        _tal_specs = build_taluka_gauge_specs(t_data)
        st.markdown(
            render_level_gauge_panel(
                f"{t_data['taluka']} Taluka · Parameter Levels vs. Normal Benchmark",
                "Each arrow locates this taluka relative to its healthy baseline at center",
                _tal_specs,
            ),
            unsafe_allow_html=True,
        )

    # 6b. Taluka vs District Benchmark Divergence Analysis
    from src.components.comparison_view import render_taluka_vs_district_benchmark
    render_taluka_vs_district_benchmark(norm_name, selected_inspect_taluka, target_year, district_telemetry)

    # 7. Official CSV / Excel Export Action
    st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)
    df_export = pd.DataFrame([
        {
            "District": t["district"],
            "Taluka": t["taluka"],
            "Agro-Zone": t["zone_desc"],
            "Drought Class": t["drought_class"],
            "Severity Label": t["drought_label"],
            "Drought Risk Score": t["risk_score"],
            "% Area Affected": t["affected_pct"],
            "Groundwater Depth (mbgl)": t.get("gw_depth_mbgl"),
            "Aquifer Stress Status (GSDA)": t.get("gw_status"),
            "Decadal Fluctuation": t.get("gw_fluctuation"),
            "Primary Feeder Reservoir": t.get("feeder_dam", primary_dam),
            "Reservoir Storage %": storage_pct,
            "Reservoir Status": dam_status,
            "Irrigation Scheme": t.get("command_label", "Rainfed / Wells"),
            "Irrigation Buffer (Days)": t.get("buffer_days", 45),
            "Soil Moisture Deficit": t["soil_moisture_deficit"],
            "CHIRPS Rainfall SPI": t["rainfall_spi"],
            "Soil Type": t["soil_type"],
            "Irrigation %": t["irrig_pct"],
            "Major Crops": t["major_crops"],
            "Statutory Relief Action": t["advisory"]
        }
        for t in filtered_talukas
    ])

    csv_data = df_export.to_csv(index=False).encode('utf-8-sig')

    c_csv_btn, c_memo_btn, c_exp_info = st.columns([1.5, 1.8, 2.2], vertical_alignment="center", gap="medium")
    with c_csv_btn:
        st.download_button(
            label=f"📥 Download Taluka CSV Table",
            data=csv_data,
            file_name=f"drought_taluka_assessment_{norm_name}_{target_year}.csv",
            mime="text/csv",
            width="stretch"
        )
    with c_memo_btn:
        if st.button(
            "🏛️ Statutory Drought Memorandum (PDF)",
            key="btn_open_memorandum_taluka",
            help="Generate official Government Scarcity Memorandum with SDRF financial assistance estimates & printable dossier",
            type="primary",
            width="stretch"
        ):
            show_memorandum_dialog(norm_name, target_year, district_telemetry, taluka_metrics, res_data)
    with c_exp_info:
        st.markdown(
            f"<span style='font-size:12px; color:var(--sub, #94a3b8);'>Formatted for SDMA Relief Memorandums. Satellite telemetry (Sentinel-2/SAR, MODIS, CHIRPS 30-yr SPI, SMAP) reduced at district scale &amp; downscaled using agro-climatic zones alongside static WRD/GSDA institutional priors.</span>",
            unsafe_allow_html=True
        )
