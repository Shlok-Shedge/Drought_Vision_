import os
import re
import json
import glob
import datetime
import streamlit.components.v1 as components


def _parse_cache_filename(file_path):
    """
    Parses cache filenames formatted as:
      drought_{district}_{target_year}{_mMM | _annual | ''}_{saved_YYYY_MM}.json
    Returns (target_year: int | None, effective_month_tag: str | None).
    For monthly runs (_mMM), effective_month_tag is '{target_year}_{MM}' (the data month
    analyzed, not merely the calendar month when saved).
    """
    m = re.match(
        r"^drought_.+?_(\d{4})(?:_(m\d{2}|annual))?_(\d{4}_\d{2})\.json$",
        os.path.basename(file_path),
    )
    if not m:
        return None, None
    file_year = int(m.group(1))
    win_part = m.group(2)
    saved_tag = m.group(3)
    if win_part and win_part.startswith("m"):
        eff_tag = f"{file_year}_{win_part[1:]}"
    else:
        eff_tag = saved_tag
    return file_year, eff_tag


def format_month_tag(month_tag):
    try:
        dt = datetime.datetime.strptime(month_tag, "%Y_%m")
        return dt.strftime("%B %Y")
    except Exception:
        return month_tag or "Unknown"


def get_available_cache_months(target_year=2026):
    """Returns sorted list of unique (month_tag, human_label) found in disk cache for target_year."""
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    cache_dir = os.path.join(base_dir, "cache")
    if not os.path.exists(cache_dir):
        return []
    yr_int = int(target_year)
    tags = set()
    for fp in glob.glob(os.path.join(cache_dir, f"drought_*_{yr_int}*.json")):
        f_yr, eff_tag = _parse_cache_filename(fp)
        if f_yr == yr_int and eff_tag:
            tags.add(eff_tag)
    sorted_tags = sorted(tags, reverse=True)
    return [(t, format_month_tag(t)) for t in sorted_tags]


def get_all_cached_classifications(
    target_year=2026,
    session_cache=None,
    month_mode="current",
    specific_month=None,
):
    """
    Scans disk cache and in-session memory cache to build the map of classified
    districts with their drought classes, colors, and metadata.

    month_mode:
      - "current": Strict monthly reset — only loads runs from the current month (YYYY_MM).
      - "previous_archive": Loads the most recent saved prior-month snapshot per district (< current month).
      - "specific": Loads strictly the month matching `specific_month` (e.g. "2026_10").
    """
    classifications = {}
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    cache_dir = os.path.join(base_dir, "cache")

    now = datetime.datetime.now()
    current_month_tag = f"{now.year}_{now.month:02d}"
    current_period_str = now.strftime("%B %Y")

    def classify_result(data):
        score = float(data.get("drought_score", 0) or 0)
        drought_affected_pct = float(data.get("drought_affected_percent", 0) or 0)
        severe_core_pct = float(data.get("severe_core_percent", 0) or 0)

        if score >= 0.80 or severe_core_pct >= 40.0:
            return "D4", "#c0392b", 0, "Exceptional Drought"
        elif score >= 0.60 or severe_core_pct >= 25.0 or drought_affected_pct >= 50.0:
            return "D3", "#ef4444", 0, "Severe Drought"
        elif score >= 0.45 or drought_affected_pct >= 35.0:
            return "D2", "#f97316", 0, "Moderate-Severe"
        elif score >= 0.30 or drought_affected_pct >= 20.0:
            return "D1", "#eab308", 0, "Moderate Drought"
        elif score >= 0.15 or drought_affected_pct >= 10.0:
            return "D0", "#84cc16", 0, "Abnormally Dry"
        else:
            return "Normal", "#22c55e", 0, "Normal / Low Risk"

    def _build_entry(data, period_str):
        cls, color, _lift, label = classify_result(data)
        return {
            "class": cls,
            "color": color,
            "lift": 0,
            "label": label,
            "score": round(float(data.get("drought_score", 0) or 0), 4),
            "affected_pct": round(float(data.get("drought_affected_percent", 0) or 0), 1),
            "cache_period": data.get("cache_period") or period_str,
            "spatial_grid": data.get("spatial_grid"),
        }

    # 1. Scan disk cache strictly matching target_year and data-month window
    yr_int = int(target_year)
    if os.path.exists(cache_dir):
        all_year_files = sorted(glob.glob(os.path.join(cache_dir, f"drought_*_{yr_int}*.json")))
        matched = []
        for fp in all_year_files:
            f_yr, eff_tag = _parse_cache_filename(fp)
            if f_yr != yr_int or not eff_tag:
                continue
            if month_mode == "current" and eff_tag == current_month_tag:
                matched.append((eff_tag, fp))
            elif month_mode == "specific" and specific_month and eff_tag == specific_month:
                matched.append((eff_tag, fp))
            elif month_mode == "previous_archive" and eff_tag < current_month_tag:
                matched.append((eff_tag, fp))

        matched.sort(key=lambda x: x[0])
        for eff_tag, file_path in matched:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                dist = data.get("district") or os.path.basename(file_path).split("_")[1]
                classifications[dist] = _build_entry(data, format_month_tag(eff_tag))
            except Exception:
                continue

    # 2. Merge matching in-session memory cache entries for the active map period
    desired_period = (
        current_period_str
        if month_mode == "current"
        else (format_month_tag(specific_month) if month_mode == "specific" and specific_month else None)
    )
    if desired_period and session_cache and isinstance(session_cache, dict):
        for cache_k, data in session_cache.items():
            if not isinstance(cache_k, (tuple, list)) or len(cache_k) < 2:
                continue
            dist, yr = cache_k[0], cache_k[1]
            if int(yr) == yr_int and isinstance(data, dict):
                c_period = data.get("cache_period", current_period_str)
                if c_period == desired_period:
                    classifications[dist] = _build_entry(data, c_period)

    # Mirror Ahmednagar and Ahilyanagar cleanly without hardcoded fake severity overrides
    if "Ahmednagar" in classifications and "Ahilyanagar" not in classifications:
        classifications["Ahilyanagar"] = dict(classifications["Ahmednagar"])
    elif "Ahilyanagar" in classifications and "Ahmednagar" not in classifications:
        classifications["Ahmednagar"] = dict(classifications["Ahilyanagar"])

    return classifications

_FRONTEND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "map_3d_frontend")
_MAP_3D_COMPONENT = (
    components.declare_component("maharashtra_3d_map", path=_FRONTEND_DIR)
    if os.path.exists(os.path.join(_FRONTEND_DIR, "index.html"))
    else None
)


def render_3d_maharashtra_map(
    selected_district=None,
    target_year=2026,
    height=680,
    session_cache=None,
    month_mode="current",
    specific_month=None,
    key="maharashtra_3d_map_widget",
    **kwargs,
):
    """
    Renders the interactive 3D Isometric Maharashtra Relief Map with 2 swipeable slides:
    - Slide 1: Interactive Exploration Map with hover elevation (+Z lift) and clean terrain.
    - Slide 2: 3D Drought Severity Map with stood-up isometric district extrusions and severity colors.
    Uses bidirectional declare_component so district clicks rerun smoothly with zero page reload.
    """
    if session_cache is None and "session_cache" in kwargs:
        session_cache = kwargs["session_cache"]

    init_dist_str = selected_district if selected_district else ""
    classifications = get_all_cached_classifications(
        target_year=target_year,
        session_cache=session_cache,
        month_mode=month_mode,
        specific_month=specific_month,
    )

    now = datetime.datetime.now()
    if month_mode == "current":
        period_label = f"Live GEE · {now.strftime('%b %Y')} ({len([k for k in classifications if k != 'Ahmednagar'])}/36 Run)"
    elif month_mode == "specific" and specific_month:
        period_label = f"Saved Snapshot · {format_month_tag(specific_month)}"
    else:
        period_label = f"Last Saved Map · Prior Months ({len([k for k in classifications if k != 'Ahmednagar'])}/36)"

    if _MAP_3D_COMPONENT is not None:
        return _MAP_3D_COMPONENT(
            selected_district=init_dist_str,
            target_year=int(target_year),
            classifications=classifications,
            period_label=period_label,
            height=int(height),
            key=key,
            default=None,
        )

    component_dir = os.path.dirname(os.path.abspath(__file__))
    html_file = os.path.join(component_dir, "map_3d_template.html")
    paths_file = os.path.join(
        os.path.dirname(os.path.dirname(component_dir)),
        "assets",
        "districts_projected.json"
    )

    if not os.path.exists(html_file):
        raise FileNotFoundError(f"3D template not found at {html_file}")

    with open(html_file, "r", encoding="utf-8") as f:
        html_content = f.read()

    paths_str = "{}"
    if os.path.exists(paths_file):
        with open(paths_file, "r", encoding="utf-8") as f:
            paths_str = f.read()

    classifications_json = json.dumps(classifications)

    # Inject pre-projected paths, classification data, and initial state cleanly before </head>
    injected_block = f"""
  <script id="embedded-paths" type="application/json">
  {paths_str}
  </script>
  <script>
    window.DISTRICT_DATA = {paths_str};
    window.INITIAL_SELECTED_DISTRICT = "{init_dist_str}";
    window.INITIAL_TARGET_YEAR = {target_year};
    window.DISTRICT_CLASSIFICATIONS = {classifications_json};
    window.MAP_PERIOD_LABEL = "{period_label}";
  </script>
</head>
"""
    final_html = html_content.replace("</head>", injected_block)

    # Render Streamlit component with zero scrolling
    return components.html(final_html, height=height, scrolling=False)

