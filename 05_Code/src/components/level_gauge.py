"""
Minimal, benchmark-centered horizontal level gauge component for DroughtVision.
Places a clean Red -> Amber -> Yellow (Target) -> Green spectrum bar beside each
hydrological/satellite index with a center benchmark tick ("what it should be")
and a crisp pin-arrow indicating where the district or taluka currently stands.
"""

from typing import Dict, Any, List


def _clamp_pct(val: float) -> float:
    return max(2.0, min(98.0, float(val)))


def _piecewise_center_pos(value: float, low_crit: float, mid_target: float, high_opt: float) -> float:
    """
    Maps a value onto [0, 100] such that `mid_target` ALWAYS lands at exactly 50%.
    Supports both ascending (higher=better, e.g. rainfall) and descending (lower=better, e.g. depth) scales.
    """
    if abs(high_opt - low_crit) < 1e-9:
        return 50.0
    ascending = high_opt > low_crit
    if ascending:
        if value <= mid_target:
            denom = max(mid_target - low_crit, 1e-6)
            return _clamp_pct(50.0 * (value - low_crit) / denom)
        else:
            denom = max(high_opt - mid_target, 1e-6)
            return _clamp_pct(50.0 + 50.0 * (value - mid_target) / denom)
    else:
        # Descending: low_crit > mid_target > high_opt (e.g., 18m critical -> 7.5m target -> 1.5m shallow/safe)
        if value >= mid_target:
            denom = max(low_crit - mid_target, 1e-6)
            return _clamp_pct(50.0 * (low_crit - value) / denom)
        else:
            denom = max(mid_target - high_opt, 1e-6)
            return _clamp_pct(50.0 + 50.0 * (mid_target - value) / denom)


def _status_from_pct(pct: float):
    if pct < 22.0:
        return "Critical", "#ef4444"
    elif pct < 42.0:
        return "Below Norm", "#f97316"
    elif pct <= 62.0:
        return "Near Target", "#eab308"
    elif pct <= 80.0:
        return "Healthy", "#84cc16"
    else:
        return "Optimal", "#22c55e"


def render_level_gauge_panel(title: str, subtitle: str, specs: List[Dict[str, Any]]) -> str:
    """
    Builds clean, self-contained HTML rendering a compact card where every index has:
      - Left: Index title, source subtitle, current value & status pill
      - Right: Minimal Red-to-Green bar with center 'Should Be' tick and top arrow pin
    """
    rows_html = []
    for item in specs:
        pct = float(item["pct"])
        status_txt, status_col = _status_from_pct(pct)
        rows_html.append(
            f"""
            <div style="display:grid; grid-template-columns:minmax(190px, 1.05fr) minmax(240px, 1.65fr); gap:18px; align-items:center; padding:11px 0; border-bottom:1px solid color-mix(in srgb, var(--line, #27443C) 55%, transparent);">
                <div>
                    <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                        <span style="font-size:13px; font-weight:700; color:var(--ink, #f3eee8);">{item['label']}</span>
                        <span style="font-size:10px; font-weight:700; padding:1px 7px; border-radius:999px; background:{status_col}1a; color:{status_col}; border:1px solid {status_col}55;">{status_txt}</span>
                    </div>
                    <div style="display:flex; align-items:baseline; gap:8px; margin-top:3px;">
                        <span style="font-family:var(--font-mono, monospace); font-size:14px; font-weight:700; color:var(--ink, #f3eee8);">{item['value_text']}</span>
                        <span style="font-size:11px; color:var(--muted, #a5b5ae);">{item['source']}</span>
                    </div>
                </div>
                <div style="padding-top:16px;">
                    <div style="position:relative; height:10px; border-radius:999px; background:linear-gradient(90deg, #dc2626 0%, #f97316 26%, #eab308 50%, #84cc16 74%, #16a34a 100%); box-shadow:inset 0 1px 2px rgba(0,0,0,0.35), 0 0 0 2px color-mix(in srgb, var(--surface, #16302A) 85%, rgba(255,255,255,0.2));">
                        <!-- Pin arrow indicator where district/taluka stands -->
                        <div style="position:absolute; left:{pct:.1f}%; top:-18px; transform:translateX(-50%); display:flex; flex-direction:column; align-items:center; pointer-events:none; z-index:3;">
                            <div style="width:9px; height:9px; border-radius:50%; background:var(--ink, #f8fafc); border:2px solid {status_col}; box-shadow:0 1px 4px rgba(0,0,0,0.45);"></div>
                            <div style="width:0; height:0; border-left:4px solid transparent; border-right:4px solid transparent; border-top:6px solid var(--ink, #f8fafc); margin-top:1px;"></div>
                        </div>
                        <!-- Center 'should be' benchmark tick -->
                        <div title="Ideal / Normal Benchmark: {item['mid_label']}" style="position:absolute; left:50%; top:-2px; width:2px; height:14px; background:rgba(255,255,255,0.85); transform:translateX(-50%); border-radius:1px; z-index:2;"></div>
                    </div>
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-top:5px; font-family:var(--font-mono, monospace); font-size:10px; color:var(--muted, #94a3b8);">
                        <span>{item['left_label']}</span>
                        <span style="color:var(--ink, #e2e8f0); font-weight:600;">Norm: {item['mid_label']}</span>
                        <span>{item['right_label']}</span>
                    </div>
                </div>
            </div>
            """
        )

    return (
        f"""
        <div style="background:color-mix(in srgb, var(--surface, #16302A) 88%, transparent); border:1px solid var(--line, rgba(148,163,184,0.22)); border-radius:16px; padding:18px 22px; margin:14px 0 20px 0; box-shadow:0 10px 26px -12px var(--shadow, rgba(0,0,0,0.35));">
            <div style="display:flex; justify-content:space-between; align-items:baseline; flex-wrap:wrap; gap:8px; margin-bottom:6px;">
                <div style="font-size:14px; font-weight:700; color:var(--ink, #f3eee8);">{title}</div>
                <div style="font-size:11px; color:var(--muted, #a5b5ae);">{subtitle}</div>
            </div>
            <div>
                {''.join(rows_html)}
            </div>
        </div>
        """
    )


def build_district_gauge_specs(
    results: Dict[str, Any],
    taluka_metrics: List[Dict[str, Any]],
    reservoir_info: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Builds minimal benchmark-centered gauge specs for a district detail view."""
    ind = results.get("indicators") or {}

    rain_mm = float(ind.get("monsoon_precipitation_mm", 750.0) or 0.0)
    hist_rain_mm = ind.get("hist_baseline_precip_mm")
    rain_dep = ind.get("rainfall_departure_pct")
    rain_stress = float(ind.get("rainfall_deficit_stress", 0.25) or 0.0)
    sm_wet = float(ind.get("soil_wetness_fraction", 0.74) or 0.74)
    vci_pct = float(ind.get("vci_vegetation_condition_pct", 50.0) or 0.0)
    d_score = float(results.get("drought_score", 0.0) or 0.0)
    dam_pct = float((reservoir_info or {}).get("storage_pct", 55.0) or 55.0)

    if taluka_metrics:
        mean_gw = sum(float(t.get("gw_depth_mbgl", 7.5)) for t in taluka_metrics) / len(taluka_metrics)
    else:
        mean_gw = 7.5

    # Determine if short-window (rolling 60d or single month) vs full seasonal/annual mm
    is_rolling = results.get("analysis_window", "seasonal") not in ("seasonal", "annual")
    if hist_rain_mm is not None and float(hist_rain_mm) > 25.0:
        h_mm = float(hist_rain_mm)
        rain_pct = _piecewise_center_pos(rain_mm, h_mm * 0.45, h_mm, h_mm * 1.55)
        dep_tag = f" ({rain_dep:+.1f}%)" if rain_dep is not None else ""
        rain_val = f"{rain_mm:,.1f} mm{dep_tag}"
        rain_left, rain_mid, rain_right = f"{h_mm*0.45:,.0f} mm", f"{h_mm:,.0f} mm", f"{h_mm*1.55:,.0f}+ mm"
    elif is_rolling:
        rain_pct = _piecewise_center_pos(rain_stress, 0.75, 0.25, 0.0)
        rain_val = f"{rain_mm:.0f} mm (Stress {rain_stress:.2f})"
        rain_left, rain_mid, rain_right = "High Deficit", "0.25 Stress", "Surplus"
    else:
        rain_pct = _piecewise_center_pos(rain_mm, 300.0, 950.0, 2000.0)
        rain_val = f"{rain_mm:,.1f} mm"
        rain_left, rain_mid, rain_right = "300 mm", "950 mm", "2,000+ mm"

    return [
        {
            "label": "Precipitation / Rain",
            "source": "CHIRPS",
            "value_text": rain_val,
            "pct": rain_pct,
            "left_label": rain_left,
            "mid_label": rain_mid,
            "right_label": rain_right,
        },
        {
            "label": "Soil Moisture",
            "source": "NASA SMAP L4",
            "value_text": f"{sm_wet:.3f} wetness",
            "pct": _piecewise_center_pos(sm_wet, 0.55, 0.74, 0.90),
            "left_label": "0.55 Dry",
            "mid_label": "0.74 Normal",
            "right_label": "0.90 Wet",
        },
        {
            "label": "Vegetation Condition (VCI)",
            "source": "Sentinel-2 10m",
            "value_text": f"{vci_pct:.1f}%",
            "pct": _piecewise_center_pos(vci_pct, 15.0, 50.0, 85.0),
            "left_label": "15% Poor",
            "mid_label": "50% Normal",
            "right_label": "85% Lush",
        },
        {
            "label": "Groundwater Table",
            "source": "GSDA Wells (Mean)",
            "value_text": f"{mean_gw:.1f} mbgl",
            "pct": _piecewise_center_pos(mean_gw, 18.0, 7.5, 1.5),
            "left_label": "18m Deep",
            "mid_label": "7.5m Safe",
            "right_label": "1.5m Shallow",
        },
        {
            "label": "Reservoir Live Storage",
            "source": "WRD Telemetry",
            "value_text": f"{dam_pct:.1f}%",
            "pct": _piecewise_center_pos(dam_pct, 15.0, 55.0, 95.0),
            "left_label": "15% Critical",
            "mid_label": "55% Normal",
            "right_label": "95% Full",
        },
        {
            "label": "Composite Drought Balance",
            "source": "Multi-Indicator DSI",
            "value_text": f"{d_score:.4f} DSI",
            "pct": _piecewise_center_pos(d_score, 0.70, 0.30, 0.0),
            "left_label": "0.70 Severe",
            "mid_label": "0.30 Trigger",
            "right_label": "0.00 Normal",
        },
    ]


def build_taluka_gauge_specs(t_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Builds minimal benchmark-centered gauge specs for a single taluka inspector card."""
    spi_num = float(t_data.get("spi_num", 0.0) or 0.0)
    sm_def = float(t_data.get("sm_num", 0.0) or 0.0)  # positive = deficit %, negative = surplus %
    gw_depth = float(t_data.get("gw_depth_mbgl", 7.5) or 7.5)
    dam_pct = float(t_data.get("dam_storage_pct", 55.0) or 55.0)
    risk_score = float(t_data.get("risk_score", 0.0) or 0.0)
    buf_days = float(t_data.get("buffer_days", 45) or 45)

    return [
        {
            "label": "Rainfall Anomaly (SPI)",
            "source": "CHIRPS",
            "value_text": t_data.get("rainfall_spi", f"{spi_num:+.2f} SPI"),
            "pct": _piecewise_center_pos(spi_num, -2.0, 0.0, 1.5),
            "left_label": "-2.0 Deficit",
            "mid_label": "0.0 SPI",
            "right_label": "+1.5 Surplus",
        },
        {
            "label": "Soil Moisture Balance",
            "source": "NASA SMAP",
            "value_text": t_data.get("soil_moisture_deficit", f"{sm_def:.1f}%"),
            "pct": _piecewise_center_pos(sm_def, 25.0, 0.0, -20.0),
            "left_label": "-25% Deficit",
            "mid_label": "0% Normal",
            "right_label": "+20% Surplus",
        },
        {
            "label": "Groundwater Table",
            "source": "GSDA Observation",
            "value_text": f"{gw_depth:.1f} mbgl ({t_data.get('gw_status', 'Safe')})",
            "pct": _piecewise_center_pos(gw_depth, 18.0, 7.5, 1.5),
            "left_label": "18m Critical",
            "mid_label": "7.5m Safe",
            "right_label": "1.5m Shallow",
        },
        {
            "label": "Feeder Dam Storage",
            "source": "WRD Canal",
            "value_text": f"{dam_pct:.1f}%",
            "pct": _piecewise_center_pos(dam_pct, 15.0, 55.0, 95.0),
            "left_label": "15% Low",
            "mid_label": "55% Normal",
            "right_label": "95% Full",
        },
        {
            "label": "Irrigation Buffer Runway",
            "source": "Soil + GW + Canal Reserve",
            "value_text": f"{int(buf_days)} days remaining",
            "pct": _piecewise_center_pos(buf_days, 10.0, 45.0, 110.0),
            "left_label": "10d Critical",
            "mid_label": "45d Safe",
            "right_label": "110+d Buffered",
        },
        {
            "label": "Taluka Risk Index",
            "source": "Local Composite",
            "value_text": f"{risk_score:.3f} ({t_data.get('drought_class', 'Normal')})",
            "pct": _piecewise_center_pos(risk_score, 0.70, 0.30, 0.0),
            "left_label": "0.70 Severe",
            "mid_label": "0.30 Trigger",
            "right_label": "0.00 Normal",
        },
    ]
