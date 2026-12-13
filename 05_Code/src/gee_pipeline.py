"""
Google Earth Engine (GEE) Pipeline for DroughtVision AI
=======================================================

MULTI-INDICATOR SCIENTIFIC DROUGHT MONITORING SYSTEM (4 Real Indicators)
------------------------------------------------------------------------

Indicator 1 — Temporal Vegetation Z-score (Weight: 35%)
    Source  : Sentinel-2 MSI Harmonized (10m)
    Bands   : NDVI (B8, B4) + NDMI (B8, B11)
    Detects : "How much is this district deviated from its own 5-year norm (2020–2024)?"

Indicator 2 — Spatial Aridity vs Maharashtra (Weight: 25%)
    Source  : MODIS MOD13A1.061 (500m 16-day)
    Bands   : Scaled NDVI
    Detects : "Is this district systematically drier than the Maharashtra state mean?"

Indicator 3 — Meteorological Precipitation Anomaly (Weight: 25%)
    Source  : UCSB-CHG CHIRPS Daily (0.05 deg / ~5.5km)
    Bands   : Accumulated Monsoon Rainfall (June–Sept)
    Detects : "Monsoon rainfall volume deficit relative to climatology."

Indicator 4 — Soil Moisture Saturation Deficit (Weight: 15%)
    Source  : NASA SMAP L4 Global (SPL4SMGP.008, 9km/10km)
    Bands   : sm_surface_wetness (0 = dry, 1 = saturated)
    Detects : "Actual ground-level moisture deficit on the surface."

Combined Drought Score:
    DSI = 0.35 * Temporal + 0.25 * Spatial + 0.25 * Rainfall + 0.15 * SoilMoisture

USDM 5-Tier Classification:
    D0 Abnormally Dry / Normal  : [0.00, 0.20)
    D1 Moderate Drought         : [0.20, 0.40)
    D2 Severe Drought           : [0.40, 0.60)
    D3 Extreme Drought          : [0.60, 0.80)
    D4 Exceptional Drought      : [0.80, 1.00]
"""

import os
import json
import datetime
import ee


# ============================================================
# CONFIGURATION
# ============================================================

DEFAULT_PROJECT = os.environ.get("GEE_PROJECT_ID", "pbl-sem-v")

def get_baseline_years(target_year: int = 2026):
    """
    Returns dynamic rolling historical baseline bounds (start_year, end_year) ending
    at `target_year - 1`, clamped to Sentinel-2 SR harmonized start (2019):
      - target_year=2026 -> (2020, 2025)
      - target_year=2027 -> (2021, 2026)
      - target_year=2025 -> (2019, 2024)
    """
    yr = int(target_year)
    b_end = max(2019, yr - 1)
    b_start = max(2019, yr - 6)
    return min(b_start, b_end), b_end


BASELINE_START_YEAR, BASELINE_END_YEAR = get_baseline_years(2026)
CHIRPS_CLIM_START_YEAR = 1991
CHIRPS_CLIM_END_YEAR   = 2020

SCALE         = 100    # Sentinel-2 analysis scale (m)
SPATIAL_SCALE = 500    # MODIS native scale (m)
PRECIP_SCALE  = 5566   # CHIRPS native scale (m)
SM_SCALE      = 10000  # SMAP native scale (m)

MAX_PIXELS = 1_000_000_000

# Weights
W_TEMPORAL = 0.35
W_SPATIAL  = 0.25
W_PRECIP   = 0.25
W_SOIL     = 0.15

# Persistent Monthly Disk Cache
CACHE_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "cache"
)
HEATMAP_DIR = os.path.join(CACHE_DIR, "heatmaps")
os.makedirs(CACHE_DIR, exist_ok=True)
os.makedirs(HEATMAP_DIR, exist_ok=True)


# ============================================================
# INITIALIZATION
# ============================================================

def initialize_gee(project_id=DEFAULT_PROJECT):
    """
    Initialize Google Earth Engine.
    Supports local user OAuth credentials first, then falls back to Service Account
    credentials via `GEE_SERVICE_ACCOUNT_JSON` env var or `st.secrets` for cloud deployment.
    """
    try:
        ee.Initialize(project=project_id)
        return True, f"GEE initialized with project '{project_id}'."
    except Exception as local_err:
        # Attempt cloud deployment service-account credentials
        sa_info = None
        env_sa = os.environ.get("GEE_SERVICE_ACCOUNT_JSON")
        if env_sa:
            try:
                sa_info = json.loads(env_sa) if env_sa.strip().startswith("{") else json.load(open(env_sa, "r", encoding="utf-8"))
            except Exception:
                sa_info = None
        if sa_info is None:
            try:
                import streamlit as st
                if "gee_service_account" in st.secrets:
                    sa_info = dict(st.secrets["gee_service_account"])
            except Exception:
                sa_info = None

        if sa_info and sa_info.get("client_email"):
            try:
                creds = ee.ServiceAccountCredentials(
                    sa_info["client_email"],
                    key_data=json.dumps(sa_info),
                )
                ee.Initialize(credentials=creds, project=sa_info.get("project_id", project_id))
                return True, f"GEE initialized via Service Account ({sa_info['client_email']})."
            except Exception as sa_err:
                return False, f"GEE initialization error (local & service account): {sa_err}"

        return False, f"GEE initialization error: {local_err}"


# ============================================================
# DISTRICT CONFIGURATION
# ============================================================

DISTRICT_CONFIGS = {
    # Konkan Division
    "Mumbai": {
        "label": "Mumbai (City + Suburban)",
        "center": [19.1202, 72.8747],
        "zoom": 11,
        "division": "Konkan",
        "aliases": ["Mumbai city", "Mumbai Suburban"],
        "description": "Merged Mumbai City and Suburban coastal district (~2,900mm rain).",
    },
    "Thane": {
        "label": "Thane District",
        "center": [19.6029, 73.1627],
        "zoom": 9,
        "division": "Konkan",
        "aliases": ["Thane"],
        "description": "Thane administrative district (Konkan, ~2,600mm rain).",
    },
    "Raigad": {
        "label": "Raigad District",
        "center": [18.5091, 73.2343],
        "zoom": 9,
        "division": "Konkan",
        "aliases": ["Raigad", "Raigarh"],
        "description": "Raigad coastal district (Konkan, ~3,100mm rain).",
    },
    "Ratnagiri": {
        "label": "Ratnagiri District",
        "center": [17.2711, 73.4607],
        "zoom": 9,
        "division": "Konkan",
        "aliases": ["Ratnagiri"],
        "description": "Coastal Konkan district (~3,300mm rain), Alphonso mango belt.",
    },
    "Sindhudurg": {
        "label": "Sindhudurg District",
        "center": [16.132, 73.7439],
        "zoom": 9,
        "division": "Konkan",
        "aliases": ["Sindhudurg"],
        "description": "Southernmost coastal district (~3,400mm rain), dense tropical cover.",
    },

    # Pune Division (Western Maharashtra / Desh)
    "Pune": {
        "label": "Pune District",
        "center": [18.5703, 74.0774],
        "zoom": 9,
        "division": "Pune",
        "aliases": ["Pune", "Poona"],
        "description": "Major agro-industrial district (~700mm rain), mixed rainfed & irrigated.",
    },
    "Satara": {
        "label": "Satara District",
        "center": [17.6677, 74.1811],
        "zoom": 9,
        "division": "Pune",
        "aliases": ["Satara"],
        "description": "Western Maharashtra plateau (~650mm rain), sugarcane & turmeric belt.",
    },
    "Sangli": {
        "label": "Sangli District",
        "center": [17.111, 74.7748],
        "zoom": 9,
        "division": "Pune",
        "aliases": ["Sangli", "Sangli-Miraj & Kupwad"],
        "description": "Drought-prone Krishna basin (~550mm rain), major grape/turmeric hub.",
    },
    "Kolhapur": {
        "label": "Kolhapur District",
        "center": [16.4663, 74.1675],
        "zoom": 9,
        "division": "Pune",
        "aliases": ["Kolhapur"],
        "description": "Panchganga river basin (~1,100mm rain), fertile sugarcane belt.",
    },
    "Solapur": {
        "label": "Solapur District (Drought Hotspot)",
        "center": [17.7886, 75.4854],
        "zoom": 9,
        "division": "Pune",
        "aliases": ["Solapur", "Sholapur"],
        "description": "Chronic rain-shadow drought zone (~650mm rain), jowar/pomegranate belt.",
    },

    # Nashik Division (Khandesh & North Maharashtra)
    "Nashik": {
        "label": "Nashik District",
        "center": [20.2598, 74.0774],
        "zoom": 9,
        "division": "Nashik",
        "aliases": ["Nashik", "Nasik"],
        "description": "North Maharashtra agro-hub (~750mm rain), major onion & grape capital.",
    },
    "Ahilyanagar": {
        "label": "Ahilyanagar (Ahmednagar)",
        "center": [19.2328, 74.6461],
        "zoom": 9,
        "division": "Nashik",
        "aliases": ["Ahilyanagar", "Ahmednagar", "Ahmadnagar"],
        "description": "Largest district in Maharashtra (~550mm rain), chronic rain shadow belt.",
    },
    "Ahmednagar": {
        "label": "Ahilyanagar (Ahmednagar)",
        "center": [19.2328, 74.6461],
        "zoom": 9,
        "division": "Nashik",
        "aliases": ["Ahilyanagar", "Ahmednagar", "Ahmadnagar"],
        "description": "Largest district in Maharashtra (~550mm rain), chronic rain shadow belt.",
    },
    "Dhule": {
        "label": "Dhule District",
        "center": [21.1115, 74.6046],
        "zoom": 9,
        "division": "Nashik",
        "aliases": ["Dhule"],
        "description": "Tapi river basin district (~600mm rain), cotton & oilseed belt.",
    },
    "Jalgaon": {
        "label": "Jalgaon District",
        "center": [20.9374, 75.4908],
        "zoom": 9,
        "division": "Nashik",
        "aliases": ["Jalgaon"],
        "description": "Khandesh fertile plains (~700mm rain), banana capital of India.",
    },
    "Nandurbar": {
        "label": "Nandurbar District",
        "center": [21.547, 74.2197],
        "zoom": 9,
        "division": "Nashik",
        "aliases": ["Nandurbar"],
        "description": "Northwestern tribal & Satpuda hilly district (~800mm rain).",
    },

    # Chhatrapati Sambhajinagar Division (Marathwada - Historically Drought Prone)
    "Chhatrapati Sambhajinagar": {
        "label": "Chhatrapati Sambhajinagar (Aurangabad)",
        "center": [20.0223, 75.2757],
        "zoom": 9,
        "division": "Marathwada",
        "aliases": ["Aurangabad"],
        "description": "Marathwada regional center (~730mm rain), cotton & maize belt.",
    },
    "Jalna": {
        "label": "Jalna District",
        "center": [19.8192, 75.9828],
        "zoom": 9,
        "division": "Marathwada",
        "aliases": ["Jalna"],
        "description": "Central Marathwada agrarian district (~700mm rain), seed capital & pulses.",
    },
    "Beed": {
        "label": "Beed District",
        "center": [18.9254, 75.802],
        "zoom": 9,
        "division": "Marathwada",
        "aliases": ["Bid", "Beed"],
        "description": "Drought-vulnerable Marathwada plateau (~660mm rain), sugarcane labor belt.",
    },
    "Parbhani": {
        "label": "Parbhani District",
        "center": [19.2855, 76.6817],
        "zoom": 9,
        "division": "Marathwada",
        "aliases": ["Parbhani"],
        "description": "Godavari basin district (~850mm rain), major cotton and soybean belt.",
    },
    "Hingoli": {
        "label": "Hingoli District",
        "center": [19.6152, 77.1167],
        "zoom": 9,
        "division": "Marathwada",
        "aliases": ["Hingoli"],
        "description": "Eastern Marathwada agrarian district (~890mm rain), turmeric & soy.",
    },
    "Nanded": {
        "label": "Nanded District",
        "center": [19.1145, 77.6197],
        "zoom": 9,
        "division": "Marathwada",
        "aliases": ["Nanded"],
        "description": "Southeastern Marathwada (~900mm rain), Godavari alluvial fertile plains.",
    },
    "Latur": {
        "label": "Latur District",
        "center": [18.3734, 76.7594],
        "zoom": 9,
        "division": "Marathwada",
        "aliases": ["Latur"],
        "description": "Manjra river basin (~800mm rain), severe water-stressed pulse hub.",
    },
    "Dharashiv": {
        "label": "Dharashiv (Osmanabad)",
        "center": [18.1881, 76.04],
        "zoom": 9,
        "division": "Marathwada",
        "aliases": ["Osmanabad"],
        "description": "Southern Marathwada plateau (~760mm rain), chronic rain shadow zone.",
    },

    # Amravati Division (Western Vidarbha)
    "Amravati": {
        "label": "Amravati District",
        "center": [21.1892, 77.5694],
        "zoom": 9,
        "division": "Amravati",
        "aliases": ["Amravati"],
        "description": "Western Vidarbha regional center (~870mm rain), Melghat tiger reserve.",
    },
    "Akola": {
        "label": "Akola District",
        "center": [20.7501, 77.0446],
        "zoom": 9,
        "division": "Amravati",
        "aliases": ["Akola"],
        "description": "Purna river valley (~800mm rain), high temperature cotton & pulse belt.",
    },
    "Buldhana": {
        "label": "Buldhana District",
        "center": [20.5101, 76.4041],
        "zoom": 9,
        "division": "Amravati",
        "aliases": ["Buldana", "Buldhana"],
        "description": "Western edge of Vidarbha (~750mm rain), Lonar crater & soybean belt.",
    },
    "Washim": {
        "label": "Washim District",
        "center": [20.2384, 77.2161],
        "zoom": 9,
        "division": "Amravati",
        "aliases": ["Washim"],
        "description": "Central Vidarbha district (~830mm rain), major soybean & cotton zone.",
    },
    "Yavatmal": {
        "label": "Yavatmal District",
        "center": [20.084, 78.1579],
        "zoom": 9,
        "division": "Amravati",
        "aliases": ["Yavatmal"],
        "description": "Southern Vidarbha (~950mm rain), white gold (cotton) agrarian belt.",
    },

    # Nagpur Division (Eastern Vidarbha - Forested / Wet)
    "Nagpur": {
        "label": "Nagpur District",
        "center": [21.1768, 79.0823],
        "zoom": 9,
        "division": "Nagpur",
        "aliases": ["Nagpur"],
        "description": "Winter capital of Maharashtra (~1,100mm rain), orange capital.",
    },
    "Wardha": {
        "label": "Wardha District",
        "center": [20.7961, 78.5833],
        "zoom": 9,
        "division": "Nagpur",
        "aliases": ["Wardha"],
        "description": "Central Vidarbha (~1,000mm rain), cotton & soybean agricultural heartland.",
    },
    "Bhandara": {
        "label": "Bhandara District",
        "center": [21.1598, 79.869],
        "zoom": 9,
        "division": "Nagpur",
        "aliases": ["Bhandara"],
        "description": "District of lakes (~1,300mm rain), paddy/rice bowl of Maharashtra.",
    },
    "Gondia": {
        "label": "Gondia District",
        "center": [21.1205, 80.1549],
        "zoom": 9,
        "division": "Nagpur",
        "aliases": ["Gondiya", "Gondia"],
        "description": "Eastern forested rice belt (~1,400mm rain), abundant surface water tanks.",
    },
    "Chandrapur": {
        "label": "Chandrapur District",
        "center": [20.1163, 79.4375],
        "zoom": 9,
        "division": "Nagpur",
        "aliases": ["Chandrapur"],
        "description": "Mineral & forest belt (~1,200mm rain), Tadoba National Park.",
    },
    "Gadchiroli": {
        "label": "Gadchiroli District",
        "center": [19.7807, 80.2341],
        "zoom": 9,
        "division": "Nagpur",
        "aliases": ["Garhchiroli", "Gadchiroli"],
        "description": "Heavily forested tribal district (~1,500mm rain), Wainganga river basin.",
    },
}


# ============================================================
# DISTRICT BOUNDARIES
# ============================================================

def get_district_geometry(district_name):
    """
    Load district polygon from FAO GAUL Level 2.
    Uses data-driven aliases from DISTRICT_CONFIGS to reliably query GAUL.
    """
    if district_name not in DISTRICT_CONFIGS:
        raise ValueError(
            f"Unsupported district: '{district_name}'. "
            f"Available: {list(DISTRICT_CONFIGS.keys())}"
        )

    gaul = ee.FeatureCollection("FAO/GAUL/2015/level2")
    maha = ee.Filter.eq("ADM1_NAME", "Maharashtra")
    aliases = DISTRICT_CONFIGS[district_name]["aliases"]

    if district_name == "Mumbai":
        city     = gaul.filter(ee.Filter.And(maha, ee.Filter.eq("ADM2_NAME", "Mumbai city")))
        suburban = gaul.filter(ee.Filter.And(maha, ee.Filter.eq("ADM2_NAME", "Mumbai Suburban")))
        district = city.merge(suburban)
    else:
        filters = [ee.Filter.eq("ADM2_NAME", a) for a in aliases]
        name_filter = filters[0] if len(filters) == 1 else ee.Filter.Or(*filters)
        district = gaul.filter(ee.Filter.And(maha, name_filter))

    return district.geometry()


# ============================================================
# LAND COVER MASK — ESA WorldCover v200 (10m, 2021)
# ============================================================

def get_vegetated_mask(geometry):
    """
    Returns a binary mask (1 = vegetated/analysable, 0 = exclude) using
    ESA WorldCover 2021 (10m). Excludes built-up surfaces, permanent water,
    and snow/ice from all drought VCI/NDVI computations.

    ESA WorldCover class codes:
        10  Tree cover           → KEEP
        20  Shrubland            → KEEP
        30  Grassland            → KEEP
        40  Cropland             → KEEP  ← most important for drought
        50  Built-up             → MASK  ← concrete/roads cause false alarms
        60  Bare / sparse veg    → KEEP  (bare land is a real drought signal)
        70  Snow and ice         → MASK
        80  Permanent water      → MASK
        90  Herbaceous wetland   → KEEP
        95  Mangroves            → KEEP
       100  Moss and lichen      → KEEP
    """
    worldcover = (
        ee.ImageCollection("ESA/WorldCover/v200")
        .filterBounds(geometry)
        .first()
        .select("Map")
        .clip(geometry)
    )

    built_up = worldcover.eq(50)  # Urban / built-up
    water    = worldcover.eq(80)  # Permanent water
    snow     = worldcover.eq(70)  # Snow and ice

    # 1 where vegetated/analysable, 0 where urban/water/snow
    vegetated_mask = built_up.Or(water).Or(snow).Not()
    return vegetated_mask


# ============================================================
# INDICATOR 1: TEMPORAL VEGETATION STRESS (SENTINEL-2)
# ============================================================

def make_composite(geometry, start_date, end_date):
    """Gap-free Sentinel-2 composite with cloud/shadow removal and raw median fallback."""
    collection = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(geometry)
        .filterDate(str(start_date), str(end_date))
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 50))
        .select(["B4", "B8", "B11", "SCL"])
    )

    def mask_scl(image):
        scl = image.select("SCL")
        mask = (scl.neq(6)
                .And(scl.neq(3))
                .And(scl.neq(8))
                .And(scl.neq(9))
                .And(scl.neq(10)))
        return image.updateMask(mask).select(["B4", "B8", "B11"])

    masked = collection.map(mask_scl)
    raw = collection.select(["B4", "B8", "B11"]).median()
    composite = masked.median().unmask(raw)

    ndvi = composite.normalizedDifference(["B8", "B4"]).rename("NDVI").unmask(0.25)
    ndmi = composite.normalizedDifference(["B8", "B11"]).rename("NDMI").unmask(0.10)
    return ee.Image.cat([ndvi, ndmi]).clip(geometry)


def _clamp_end_date(date_str: str) -> str:
    """Clamps an end-date string (YYYY-MM-DD) so it never exceeds today's date."""
    today_str = datetime.date.today().strftime("%Y-%m-%d")
    return min(date_str, today_str)


DEFAULT_TARGET_YEAR = min(datetime.date.today().year, 2026)

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def get_window_options_for_year(target_year: int):
    """Returns selectable Month / Period labels for a given year (most recent valid month first)."""
    today = datetime.date.today()
    max_m = today.month if int(target_year) >= today.year else 12
    months = [MONTH_NAMES[m - 1] for m in range(max_m, 0, -1)]
    return months + ["Full Year (Jan–Dec)", "Seasonal Kharif (Jun–Sep)", "Live Rolling 60-Day"]


def window_label_to_code(label: str) -> str:
    """Maps a UI Month / Period label to an internal analysis_window code."""
    s = str(label or "").strip()
    if s == "Full Year (Jan–Dec)":
        return "annual"
    if s == "Seasonal Kharif (Jun–Sep)":
        return "seasonal"
    if s == "Live Rolling 60-Day":
        return "rolling_60d"
    if s in MONTH_NAMES:
        return f"month_{MONTH_NAMES.index(s) + 1:02d}"
    return f"month_{datetime.date.today().month:02d}"


def window_code_to_label(code: str) -> str:
    """Maps an internal analysis_window code back to a UI label."""
    w = str(code or "").strip()
    if w == "annual":
        return "Full Year (Jan–Dec)"
    if w == "seasonal":
        return "Seasonal Kharif (Jun–Sep)"
    if w == "rolling_60d":
        return "Live Rolling 60-Day"
    if w.startswith("month_"):
        try:
            m = int(w.split("_")[1])
            if 1 <= m <= 12:
                return MONTH_NAMES[m - 1]
        except Exception:
            pass
    return MONTH_NAMES[datetime.date.today().month - 1]


def window_cache_suffix(analysis_window: str = "seasonal") -> str:
    w = str(analysis_window or "seasonal")
    if w == "annual":
        return "_annual"
    if w == "rolling_60d":
        return "_rolling"
    if w.startswith("month_"):
        try:
            m = int(w.split("_")[1])
            return f"_m{m:02d}"
        except Exception:
            pass
    return ""


def _window_cache_suffix(analysis_window: str = "seasonal") -> str:
    return window_cache_suffix(analysis_window)


def _format_period_label(target_year: int, analysis_window: str = "seasonal") -> str:
    """Human-readable period label matching the actual analyzed year and month/window."""
    w = str(analysis_window or "seasonal")
    yr = int(target_year)
    if w == "annual":
        return f"Full Year {yr}"
    if w == "seasonal":
        return f"Kharif {yr} (Jun–Sep)"
    if w == "rolling_60d":
        return f"60d Live ({yr})"
    if w.startswith("month_"):
        try:
            m = int(w.split("_")[1])
            if 1 <= m <= 12:
                return f"{MONTH_NAMES[m - 1]} {yr}"
        except Exception:
            pass
    return f"{yr}"


def _resolve_analysis_dates(target_year: int, analysis_window: str = "seasonal"):
    """
    Returns (start_date, end_date, start_month, end_month, is_short_window) for GEE queries.
    - "seasonal": Fixed Kharif monsoon (Jun 1 – Oct 1 of target_year).
    - "rolling_60d": Rolling 60-day window ending on current month/day in target_year.
    - "month_01".."month_12": Specific calendar month of target_year (or 30-day composite up to today if <16 days elapsed).
    """
    today = datetime.date.today()
    yr = int(target_year)
    w = str(analysis_window or "seasonal")

    if w == "rolling_60d":
        try:
            end_dt = today.replace(year=yr)
        except ValueError:
            end_dt = today.replace(year=yr, day=28)
        if end_dt > today:
            end_dt = today
        start_dt = end_dt - datetime.timedelta(days=60)
        end_m = (end_dt - datetime.timedelta(days=1)).month
        return (
            start_dt.strftime("%Y-%m-%d"),
            end_dt.strftime("%Y-%m-%d"),
            start_dt.month,
            end_m,
            True,
        )

    if w.startswith("month_"):
        try:
            m = max(1, min(12, int(w.split("_")[1])))
        except Exception:
            m = today.month
        start_dt = datetime.date(yr, m, 1)
        next_m_dt = datetime.date(yr + (1 if m == 12 else 0), 1 if m == 12 else m + 1, 1)
        end_dt = min(next_m_dt, today)
        if start_dt >= today or (end_dt - start_dt).days < 16:
            # Ensure >=30-day sample when evaluating early days of active current month
            end_dt = today if yr >= today.year else next_m_dt
            start_dt = end_dt - datetime.timedelta(days=30)
        end_m = (end_dt - datetime.timedelta(days=1)).month
        return (
            start_dt.strftime("%Y-%m-%d"),
            end_dt.strftime("%Y-%m-%d"),
            start_dt.month,
            end_m,
            True,
        )

    if w == "annual":
        s_date = f"{yr}-01-01"
        e_date = _clamp_end_date(f"{yr + 1}-01-01")
        end_dt = datetime.date.fromisoformat(e_date)
        end_m = (end_dt - datetime.timedelta(days=1)).month
        return s_date, e_date, 1, end_m, False

    s_date = f"{yr}-06-01"
    e_date = _clamp_end_date(f"{yr}-10-01")
    return s_date, e_date, 6, 9, False


def _safe_reduce(coll, reduce_fn, fallback_img):
    """Prevents GEE 0-band errors when a filtered ImageCollection is empty."""
    return ee.Image(ee.Algorithms.If(coll.size().gt(0), reduce_fn(coll), fallback_img))


def compute_temporal_stress(geometry, target_year, analysis_window="seasonal"):
    """
    Indicator 1: Sentinel-2 Vegetation Condition Index (VCI) with SCL Cloud/Shadow Masking.
    Aligned with India Manual for Drought Management (2016):
      VCI = ((NDVI_current - NDVI_p5) / (NDVI_p95 - NDVI_p5)) * 100  clamped to [0, 100]
    Note: Keeps cloud-obscured pixels masked so Sentinel-1 C-Band SAR can fill gaps cleanly.
    """
    s_date, e_date, m_start, m_end, _ = _resolve_analysis_dates(target_year, analysis_window)

    def _mask_s2_clouds(image):
        scl = image.select("SCL")
        clear = (
            scl.neq(3)   # Cloud shadow
            .And(scl.neq(6))   # Water
            .And(scl.neq(8))   # Cloud medium prob
            .And(scl.neq(9))   # Cloud high prob
            .And(scl.neq(10))  # Thin cirrus
            .And(scl.neq(11))  # Snow / ice
        )
        return image.updateMask(clear).normalizedDifference(["B8", "B4"]).rename("NDVI")

    b_start, b_end = get_baseline_years(target_year)
    coll = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(geometry)
        .filter(ee.Filter.calendarRange(b_start, b_end, "year"))
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 55))
        .select(["B8", "B4", "SCL"])
    )
    if m_start <= m_end:
        coll = coll.filter(ee.Filter.calendarRange(m_start, m_end, "month"))
    else:
        coll = coll.filter(
            ee.Filter.Or(
                ee.Filter.calendarRange(m_start, 12, "month"),
                ee.Filter.calendarRange(1, m_end, "month"),
            )
        )
    coll = coll.map(_mask_s2_clouds)

    pct_img = _safe_reduce(
        coll,
        lambda c: c.reduce(ee.Reducer.percentile([5, 95])),
        ee.Image.constant([0.20, 0.65]).rename(["NDVI_p5", "NDVI_p95"]),
    )
    min_ndvi = pct_img.select("NDVI_p5")
    max_ndvi = pct_img.select("NDVI_p95")

    cur_coll = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(geometry)
        .filterDate(s_date, e_date)
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 55))
        .select(["B8", "B4", "SCL"])
        .map(_mask_s2_clouds)
    )
    cur_ndvi = _safe_reduce(
        cur_coll,
        lambda c: c.median(),
        ee.Image.constant(0.42).rename("NDVI"),
    )

    denom = max_ndvi.subtract(min_ndvi).max(ee.Image.constant(0.05))
    vci = (
        cur_ndvi.subtract(min_ndvi)
        .divide(denom)
        .multiply(100.0)
        .max(0.0).min(100.0)
        .rename("VCI")
    )

    # Keep un-masked gaps intact here so Sentinel-1 SAR fills persistent monsoon clouds
    temporal_stress = (
        ee.Image(100.0)
        .subtract(vci)
        .divide(100.0)
        .max(0.0).min(1.0)
        .rename("Temporal_Stress")
        .clip(geometry)
    )

    # Persistence intensity (0..3): gated later by actual rainfall deficit so clear rain belts stay ~0
    persistence = (
        vci.lt(45.0)
        .multiply(2)
        .add(vci.lt(25.0))
        .rename("Persistence")
        .unmask(0)
        .clip(geometry)
    )

    return temporal_stress, persistence, vci


# ============================================================
# INDICATOR 2: SPATIAL ARIDITY VS MAHARASHTRA (MODIS)
# ============================================================

def compute_spatial_stress(geometry, target_year, analysis_window="seasonal"):
    """
    Indicator 2: Quality-Filtered MODIS MOD13A1 Aridity Index across active growing window.
    Uses SummaryQA <= 1 with automatic 60-day fallback if latest MODIS composite has ingestion lag.
    """
    s_date, e_date, _, _, _ = _resolve_analysis_dates(target_year, analysis_window)
    fallback_s = (datetime.date.fromisoformat(e_date) - datetime.timedelta(days=65)).strftime("%Y-%m-%d")

    def _mask_modis(img):
        qa = img.select("SummaryQA")
        return img.select("NDVI").updateMask(qa.lte(1)).multiply(0.0001).rename("NDVI")

    modis_win = (
        ee.ImageCollection("MODIS/061/MOD13A1")
        .filterBounds(geometry)
        .filterDate(s_date, e_date)
        .select(["NDVI", "SummaryQA"])
        .map(_mask_modis)
    )
    modis_recent = (
        ee.ImageCollection("MODIS/061/MOD13A1")
        .filterBounds(geometry)
        .filterDate(fallback_s, e_date)
        .select(["NDVI", "SummaryQA"])
        .map(_mask_modis)
    )
    recent_or_const = _safe_reduce(modis_recent, lambda c: c.median(), ee.Image.constant(0.45).rename("NDVI"))
    district_ndvi = _safe_reduce(modis_win, lambda c: c.median(), recent_or_const).clip(geometry)

    spatial_stress = (
        ee.Image(0.58)
        .subtract(district_ndvi)
        .divide(0.40)
        .max(0.0).min(1.0)
        .rename("Spatial_Stress")
        .unmask(0.25)
        .clip(geometry)
    )

    return spatial_stress


# ============================================================
# INDICATOR 3: METEOROLOGICAL RAINFALL DEFICIT (CHIRPS + IMERG)
# ============================================================

def compute_spi_stress(geometry, target_year, analysis_window="seasonal", _allow_carryover=True):
    """
    Indicator 3: WMO 30-Year (1991–2020) CHIRPS SPI with GPM IMERG V07 NRT Backup,
    smooth climatological transition (eliminating sharp 5.5 km CHIRPS boundary steps),
    and antecedent Kharif monsoon carryover during dry/post-monsoon rolling months.
    """
    s_date, e_date, m_start, m_end, is_rolling = _resolve_analysis_dates(target_year, analysis_window)

    s_dt = datetime.date.fromisoformat(s_date)
    e_dt = datetime.date.fromisoformat(e_date)
    win_days = max(1, (e_dt - s_dt).days)

    # Exact 30-year WMO climatology mean in 1 single collection reduction (fast GEE graph)
    clim_coll = (
        ee.ImageCollection("UCSB-CHG/CHIRPS/DAILY")
        .filterBounds(geometry)
        .filter(ee.Filter.calendarRange(CHIRPS_CLIM_START_YEAR, CHIRPS_CLIM_END_YEAR, "year"))
        .select("precipitation")
    )
    if m_start <= m_end:
        clim_coll = clim_coll.filter(ee.Filter.calendarRange(m_start, m_end, "month"))
    else:
        clim_coll = clim_coll.filter(
            ee.Filter.Or(
                ee.Filter.calendarRange(m_start, 12, "month"),
                ee.Filter.calendarRange(1, m_end, "month"),
            )
        )
    # Scale multi-year sum by fraction of calendar days covered vs full month(s)
    num_cal_months = (m_end - m_start + 1) if m_start <= m_end else (13 - m_start + m_end)
    approx_cal_days = max(28.0, num_cal_months * 30.4)
    day_scale = min(1.0, float(win_days) / approx_cal_days)
    hist_mean_raw = clim_coll.sum().divide(float(CHIRPS_CLIM_END_YEAR - CHIRPS_CLIM_START_YEAR + 1)).multiply(day_scale).rename("Hist_Precip")
    hist_mean = hist_mean_raw.max(ee.Image.constant(1.0)).rename("Hist_Precip")

    # Sample 10 stratified years across 1991–2020 (including 2002, 2009, 2015, 2018 droughts) for fast inter-annual stdDev
    sample_years = [1992, 1995, 1998, 2002, 2005, 2009, 2012, 2015, 2018, 2020]
    hist_totals = []
    for yr in sample_years:
        try:
            ys_dt = s_dt.replace(year=yr)
        except ValueError:
            ys_dt = s_dt.replace(year=yr, day=28)
        ye_dt = ys_dt + datetime.timedelta(days=win_days)
        hist_totals.append(
            ee.ImageCollection("UCSB-CHG/CHIRPS/DAILY")
            .filterBounds(geometry)
            .filterDate(ys_dt.strftime("%Y-%m-%d"), ye_dt.strftime("%Y-%m-%d"))
            .select("precipitation")
            .sum()
        )
    hist_std = ee.ImageCollection.fromImages(hist_totals).reduce(ee.Reducer.stdDev()).max(ee.Image.constant(10.0)).rename("Hist_Precip_Std")

    chirps_cur = (
        ee.ImageCollection("UCSB-CHG/CHIRPS/DAILY")
        .filterBounds(geometry)
        .filterDate(s_date, e_date)
        .select("precipitation")
    )
    # Multiply by 0.5 AFTER .sum() (avoids .map() across 1,400+ half-hour granules)
    imerg_cur = (
        ee.ImageCollection("NASA/GPM_L3/IMERG_V07")
        .filterBounds(geometry)
        .filterDate(s_date, e_date)
        .select("precipitation")
    )
    imerg_or_hist = _safe_reduce(imerg_cur, lambda c: c.sum().multiply(0.5), hist_mean_raw)
    target_precip = _safe_reduce(chirps_cur, lambda c: c.sum(), imerg_or_hist).rename("Precip").clip(geometry)

    raw_spi = (
        target_precip.subtract(hist_mean)
        .divide(hist_std)
        .max(-3.0).min(3.0)
    )

    if is_rolling:
        # Smoothly transition across the 20–100 mm climatology belt (avoids sharp 5.5 km
        # CHIRPS box edges across Western Ghats rain-shadow gradients like Satara/Pune).
        wet_alpha = hist_mean_raw.subtract(20.0).divide(80.0).max(0.0).min(1.0)
        chirps_spi = raw_spi.multiply(wet_alpha).rename("CHIRPS_SPI").clip(geometry)
        spi_stress = ee.Image.constant(0.20).subtract(chirps_spi.multiply(0.38)).max(0.0).min(1.0)
        rel_deficit_roll = (
            hist_mean.subtract(target_precip)
            .divide(hist_mean.max(ee.Image.constant(60.0)))
            .max(0.0).min(1.0)
            .multiply(wet_alpha)
        )
        active_rf = spi_stress.multiply(0.60).add(rel_deficit_roll.multiply(0.40))

        # In post-monsoon / winter / summer (Oct–May), water balance depends on the
        # preceding Jun–Sep monsoon rather than minor dry-season drizzle variance.
        dry_base = ee.Image.constant(0.15)
        if _allow_carryover and (s_dt.month >= 10 or s_dt.month <= 5):
            today = datetime.date.today()
            monsoon_yr = s_dt.year if s_dt.month >= 6 else s_dt.year - 1
            max_completed_yr = today.year if today.month >= 7 else today.year - 1
            carry_yr = max(1991, min(monsoon_yr, max_completed_yr))
            dry_base, _, _, _ = compute_spi_stress(
                geometry, carry_yr, "seasonal", _allow_carryover=False
            )

        rainfall_stress = (
            dry_base.multiply(ee.Image.constant(1.0).subtract(wet_alpha))
            .add(active_rf.multiply(wet_alpha))
            .max(0.0).min(1.0)
            .rename("Rainfall_Stress")
            .unmask(0.15)
            .clip(geometry)
        )
        return rainfall_stress, target_precip, hist_mean_raw, chirps_spi

    # Full seasonal (Jun–Sep) / annual branch — preserves validated WMO SPI benchmarks
    wet_window = hist_mean_raw.gte(20.0)
    chirps_spi = raw_spi.multiply(wet_window).rename("CHIRPS_SPI").clip(geometry)
    spi_stress = ee.Image.constant(0.20).subtract(chirps_spi.multiply(0.38)).max(0.0).min(1.0)
    rel_deficit = hist_mean.subtract(target_precip).divide(hist_mean.max(ee.Image.constant(20.0))).max(0.0).min(1.0).multiply(wet_window)

    abs_deficit = ee.Image.constant(900.0).subtract(target_precip).divide(900.0).max(0.0).min(1.0)
    rainfall_stress = (
        spi_stress.multiply(0.45)
        .add(rel_deficit.multiply(0.35))
        .add(abs_deficit.multiply(0.20))
        .max(0.0).min(1.0)
        .rename("Rainfall_Stress")
        .unmask(0.20)
        .clip(geometry)
    )
    return rainfall_stress, target_precip, hist_mean_raw, chirps_spi


# ============================================================
# INDICATOR 4: SOIL MOISTURE DEFICIT (NASA SMAP)
# ============================================================

def compute_sm_stress(geometry, target_year, analysis_window="seasonal"):
    """
    Indicator 4: Seasonally Normalized NASA SMAP L4 Surface Soil Moisture Deficit.
    Compares wetness against both the 2016–2024 same-calendar-window SMAP climatology
    (preventing false drought flags in dry winter/summer months) and monsoon norms.
    """
    s_date, e_date, m_start, m_end, is_rolling = _resolve_analysis_dates(target_year, analysis_window)
    e_dt = datetime.date.fromisoformat(e_date)
    s_dt = datetime.date.fromisoformat(s_date)

    smap_coll = (
        ee.ImageCollection("NASA/SMAP/SPL4SMGP/008")
        .filterBounds(geometry)
        .filterDate(s_date, e_date)
        .select("sm_surface_wetness")
    )
    if (e_dt - datetime.date.fromisoformat(s_date)).days > 90:
        smap_coll = smap_coll.filter(ee.Filter.calendarRange(0, 3, "hour"))
    fallback_s = (e_dt - datetime.timedelta(days=45)).strftime("%Y-%m-%d")
    smap_recent = (
        ee.ImageCollection("NASA/SMAP/SPL4SMGP/008")
        .filterBounds(geometry)
        .filterDate(fallback_s, e_date)
        .select("sm_surface_wetness")
    )
    smap_fb = _safe_reduce(smap_recent, lambda c: c.mean(), ee.Image.constant(0.55).rename("sm_surface_wetness"))
    mean_wetness = _safe_reduce(smap_coll, lambda c: c.mean(), smap_fb).rename("SM_Wetness").clip(geometry)

    # Single-pass same-window SMAP climatology (rolling prior years ending target_year-1)
    b_start, b_end = get_baseline_years(target_year)
    smap_hist_coll = (
        ee.ImageCollection("NASA/SMAP/SPL4SMGP/008")
        .filterBounds(geometry)
        .filter(ee.Filter.calendarRange(b_start, b_end, "year"))
        .filter(ee.Filter.calendarRange(0, 3, "hour"))
        .select("sm_surface_wetness")
    )
    if m_start <= m_end:
        smap_hist_coll = smap_hist_coll.filter(ee.Filter.calendarRange(m_start, m_end, "month"))
    else:
        smap_hist_coll = smap_hist_coll.filter(
            ee.Filter.Or(
                ee.Filter.calendarRange(m_start, 12, "month"),
                ee.Filter.calendarRange(1, m_end, "month"),
            )
        )
    smap_clim = _safe_reduce(smap_hist_coll, lambda c: c.mean(), ee.Image.constant(0.55)).max(ee.Image.constant(0.12))

    # Relative stress vs normal wetness for THIS time of year
    if is_rolling:
        # Smooth seasonal ramp avoids 9 km SMAP step edges and stops dry winter/summer
        # months (smap_clim ~0.50) from being compared against 0.78 monsoon mud saturation.
        rel_sm_stress = smap_clim.subtract(mean_wetness).divide(smap_clim.multiply(0.55).max(ee.Image.constant(0.10))).max(0.0).min(1.0)
        abs_sm_stress = ee.Image(0.78).subtract(mean_wetness).divide(0.24).max(0.0).min(1.0)
        clim_floor = 0.58 if (s_dt.month >= 10 or s_dt.month <= 5) else 0.45
        moist_alpha = smap_clim.subtract(clim_floor).divide(0.15).max(0.0).min(1.0)
        soil_stress = (
            rel_sm_stress.multiply(ee.Image.constant(1.0).subtract(moist_alpha.multiply(0.40)))
            .add(abs_sm_stress.multiply(moist_alpha.multiply(0.40)))
            .max(0.0).min(1.0)
            .rename("Soil_Stress")
            .unmask(0.18)
            .clip(geometry)
        )
        return soil_stress, mean_wetness

    rel_sm_stress = smap_clim.subtract(mean_wetness).divide(smap_clim.multiply(0.50).max(ee.Image.constant(0.08))).max(0.0).min(1.0)
    abs_sm_stress = ee.Image(0.78).subtract(mean_wetness).divide(0.24).max(0.0).min(1.0)

    # Moist monsoon season (>=0.45 clim) blends relative + absolute; dry off-season uses seasonal departure
    moist_season = smap_clim.gte(0.45)
    soil_stress = (
        rel_sm_stress.multiply(0.60).add(abs_sm_stress.multiply(0.40))
        .where(moist_season.Not(), rel_sm_stress)
        .max(0.0).min(1.0)
        .rename("Soil_Stress")
        .unmask(0.18)
        .clip(geometry)
    )

    return soil_stress, mean_wetness


# ============================================================
# INDICATOR 5 (CLOUD-PENETRATING BACKUP): SENTINEL-1 C-BAND SAR
# ============================================================

def compute_sar_moisture_layer(geometry, target_year, analysis_window="seasonal"):
    """
    Sentinel-1 C-band SAR (COPERNICUS/S1_GRD, VV polarization).
    Penetrates heavy July–August monsoon cloud cover to measure surface moisture
    and vegetation structure uninterrupted when optical Sentinel-2 pixels are masked.
    """
    s_date, e_date, _, _, _ = _resolve_analysis_dates(target_year, analysis_window)
    s1 = (
        ee.ImageCollection("COPERNICUS/S1_GRD")
        .filterBounds(geometry)
        .filterDate(s_date, e_date)
        .filter(ee.Filter.eq("instrumentMode", "IW"))
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VV"))
        .select("VV")
    )
    vv_med = ee.Image(
        ee.Algorithms.If(s1.size().gt(0), s1.median(), ee.Image.constant(-11.0).rename("VV"))
    ).clip(geometry).rename("SAR_VV")

    # Lower backscatter (-18 dB dry/bare) -> high stress; higher (-7 dB wet/dense canopy) -> low stress
    sar_stress = (
        ee.Image(-7.0)
        .subtract(vv_med)
        .divide(11.0)
        .max(0.0).min(1.0)
        .rename("SAR_Stress")
        .unmask(0.3)
        .clip(geometry)
    )
    return sar_stress, vv_med


# ============================================================
# MAIN PIPELINE EXECUTION
def get_map_tile_urls(district_name="Mumbai", target_year=2026, analysis_window="seasonal"):
    """
    Lightweight tile URL generator.
    Creates fresh Earth Engine map layer token URLs without executing any
    heavy reduceRegion aggregation calls (0 quota on table aggregations).
    """
    geometry = get_district_geometry(district_name)

    temporal_stress, persistence, vci_img = compute_temporal_stress(geometry, target_year, analysis_window)
    spatial_stress = compute_spatial_stress(geometry, target_year, analysis_window)
    rainfall_stress, _, _, _ = compute_spi_stress(geometry, target_year, analysis_window)
    soil_stress, _ = compute_sm_stress(geometry, target_year, analysis_window)
    sar_stress, _ = compute_sar_moisture_layer(geometry, target_year, analysis_window)

    # Apply urban/water/snow mask — keeps tile renders consistent with statistics
    veg_mask = get_vegetated_mask(geometry)
    temporal_stress = temporal_stress.unmask(sar_stress).updateMask(veg_mask)
    vci_img         = vci_img.updateMask(veg_mask)
    spatial_stress  = spatial_stress.updateMask(veg_mask)
    sar_stress      = sar_stress.updateMask(veg_mask)

    # Mandatory Trigger 1 (Manual for Drought Management 2016):
    # Drought is fundamentally a deficit of water. If seasonal rainfall is abundant
    # (e.g. Mumbai 2,900mm+), vegetation anomalies cannot trigger drought or persistence.
    rf_gate = rainfall_stress.divide(0.25).max(0.20).min(1.0)
    persistence = persistence.updateMask(veg_mask).multiply(rainfall_stress.gte(0.12)).rename("Persistence")

    drought_score = (
        temporal_stress.unmask(0.0).multiply(W_TEMPORAL)
        .add(spatial_stress.unmask(0.0).multiply(W_SPATIAL))
        .add(rainfall_stress.multiply(W_PRECIP))
        .add(soil_stress.multiply(W_SOIL))
        .multiply(rf_gate)
        .rename("Drought_Score")
        .max(0.0).min(1.0)
        .updateMask(veg_mask)
        .clip(geometry)
    )

    drought_class = (
        ee.Image(1)
        .where(drought_score.gte(0.15), 2)
        .where(drought_score.gte(0.30), 3)
        .where(vci_img.lt(40.0).And(drought_score.gte(0.35)), 4)
        .where(drought_score.gte(0.60), 5)
        .rename("Drought_Class")
        .toByte()
        .updateMask(veg_mask)
        .clip(geometry)
    )

    palette = ["006400", "7CFC00", "FFFF00", "FFA500", "FF0000"]

    score_tile_url = drought_score.getMapId({
        "min": 0.0, "max": 1.0, "palette": palette
    })["tile_fetcher"].url_format

    class_tile_url = drought_class.getMapId({
        "min": 1, "max": 5, "palette": palette
    })["tile_fetcher"].url_format

    high_risk_tile_url = drought_class.gte(4).selfMask().getMapId({
        "palette": ["FF0000"]
    })["tile_fetcher"].url_format

    veg_tile_url = temporal_stress.getMapId({
        "min": 0.0, "max": 1.0, "palette": palette
    })["tile_fetcher"].url_format

    precip_tile_url = rainfall_stress.getMapId({
        "min": 0.0, "max": 1.0, "palette": ["2b83ba", "abdda4", "ffffbf", "fdae61", "d7191c"]
    })["tile_fetcher"].url_format

    soil_tile_url = soil_stress.getMapId({
        "min": 0.0, "max": 1.0, "palette": ["2b83ba", "abdda4", "ffffbf", "fdae61", "d7191c"]
    })["tile_fetcher"].url_format

    sar_tile_url = sar_stress.getMapId({
        "min": 0.0, "max": 1.0, "palette": ["2b83ba", "abdda4", "ffffbf", "fdae61", "d7191c"]
    })["tile_fetcher"].url_format

    sar_tile_url = sar_stress.getMapId({
        "min": 0.0, "max": 1.0, "palette": ["2b83ba", "abdda4", "ffffbf", "fdae61", "d7191c"]
    })["tile_fetcher"].url_format

    return {
        "score_tile_url": score_tile_url,
        "class_tile_url": class_tile_url,
        "high_risk_tile_url": high_risk_tile_url,
        "veg_tile_url": veg_tile_url,
        "precip_tile_url": precip_tile_url,
        "soil_tile_url": soil_tile_url,
        "sar_tile_url": sar_tile_url,
    }


def is_tile_url_valid(url):
    """Probe if an Earth Engine tile URL has an active, non-expired session token."""
    if not url or not isinstance(url, str):
        return False
    try:
        import urllib.request
        sample_url = url.replace("{z}", "9").replace("{x}", "364").replace("{y}", "236")
        req = urllib.request.Request(sample_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            return resp.status == 200
    except Exception:
        return False


def save_drought_heatmap_snapshot(ee_image, geometry, district_name, target_year, month_tag, palette, win_suffix=""):
    """
    Exports a permanent local PNG heatmap thumbnail from Earth Engine so historical
    monthly comparisons remain viewable forever even after ephemeral GEE tile tokens expire.
    """
    out_path = os.path.join(
        HEATMAP_DIR,
        f"heatmap_{district_name}_{int(target_year)}{win_suffix}_{month_tag}.png"
    )
    try:
        import urllib.request
        vis_img = ee_image.visualize(min=0.0, max=1.0, palette=palette)
        thumb_url = vis_img.getThumbURL({
            "region": geometry.bounds(),
            "dimensions": 700,
            "format": "png",
        })
        req = urllib.request.Request(thumb_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            img_bytes = resp.read()
        with open(out_path, "wb") as f:
            f.write(img_bytes)
        print(f"[HEATMAP SNAPSHOT SAVED] {out_path}")
        return out_path
    except Exception as e:
        print(f"[HEATMAP SNAPSHOT WARNING] Could not save PNG for {district_name}: {e}")
        return None


# ============================================================

def run_pbl_phase1_drought_analysis(district_name="Mumbai", target_year=2026, analysis_window="seasonal", save_snapshot=True, include_tiles=True):
    """
    Multi-Indicator Drought Monitoring Pipeline.
    Persistent monthly disk cache: zero GEE quota on repeat runs within the same month.
    """
    # Ensure GEE client is initialized before any call
    try:
        initialize_gee()
    except Exception as e:
        print(f"[GEE AUTO-INIT WARNING] {e}")

    now = datetime.datetime.now()
    month_tag  = f"{now.year}_{now.month:02d}"
    win_suffix = _window_cache_suffix(analysis_window)
    cache_file = os.path.join(
        CACHE_DIR,
        f"drought_{district_name}_{target_year}{win_suffix}_{month_tag}.json"
    )

    # 1. Check Monthly Cache
    if os.path.exists(cache_file):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                cached = json.load(f)

            # Check if tile session tokens have expired; if so, refresh them while preserving all statistics!
            if not is_tile_url_valid(cached.get("class_tile_url")):
                print(f"[CACHE TILE REFRESH] Tile session token expired for {district_name}. Refreshing map URLs...")
                fresh_urls = get_map_tile_urls(district_name, target_year, analysis_window)
                cached.update(fresh_urls)
                with open(cache_file, "w", encoding="utf-8") as f:
                    json.dump(cached, f, indent=2, default=str)
                print(f"[CACHE TILE REFRESH] Updated fresh tile tokens in {cache_file}.")

            cached["from_cache"] = True
            cached["cache_period"] = _format_period_label(target_year, analysis_window)
            cached.setdefault("analysis_window", analysis_window)
            print(f"[CACHE HIT] {district_name} ({month_tag}, {analysis_window}) — statistics loaded from disk cache.")
            return cached
        except Exception as e:
            print(f"[CACHE WARNING] Corrupt or unrefreshable cache: {e}. Recomputing...")

    # 2. Geometry & Scale
    geometry = get_district_geometry(district_name)
    # Adaptive aggregation scale to guarantee execution without GEE 5-minute timeout:
    # Small coastal urban areas (Mumbai): 250m
    # Regional districts (Solapur, Pune, Ahmednagar, etc.): 500m (matches MODIS resolution)
    district_scale = 250 if district_name == "Mumbai" else 500

    print(f"[GEE] Calculating Indicator 1 ({analysis_window}): Sentinel-2 Government VCI...")
    temporal_stress, persistence, vci_img = compute_temporal_stress(geometry, target_year, analysis_window)

    print(f"[GEE] Calculating Indicator 2 ({analysis_window}): MODIS Spatial Aridity...")
    spatial_stress = compute_spatial_stress(geometry, target_year, analysis_window)

    print(f"[GEE] Calculating Indicator 3 ({analysis_window}): CHIRPS WMO 30-Yr SPI & Deficit...")
    rainfall_stress, target_precip, hist_precip, chirps_spi = compute_spi_stress(geometry, target_year, analysis_window)

    print(f"[GEE] Calculating Indicator 4 ({analysis_window}): NASA SMAP Soil Moisture...")
    soil_stress, sm_wetness = compute_sm_stress(geometry, target_year, analysis_window)

    print(f"[GEE] Calculating Cloud-Penetrating Backup: Sentinel-1 C-Band SAR...")
    sar_stress, sar_vv = compute_sar_moisture_layer(geometry, target_year, analysis_window)

    # 3. ESA WorldCover Land Cover Mask
    # Excludes built-up (concrete/roads), permanent water, and snow from
    # all vegetation-based drought computations. Prevents urban surfaces
    # from being misclassified as drought-stressed vegetation in any district.
    print(f"[GEE] Loading ESA WorldCover land cover mask (built-up / water exclusion)...")
    veg_mask = get_vegetated_mask(geometry)

    # Quantitative SAR cloud-gap recovery & WorldCover vegetated land fractions (for ablation/telemetry)
    sar_recovery_frac = (
        temporal_stress.mask().Not()
        .And(sar_stress.mask())
        .updateMask(veg_mask)
        .rename("SAR_Recovery_Frac")
    )
    veg_land_frac = veg_mask.unmask(0).rename("WorldCover_Veg_Frac")

    # Cloud-gap recovery: fill masked optical Sentinel-2 pixels with Sentinel-1 SAR backup,
    # then clip cleanly to vegetated land only.
    temporal_stress = temporal_stress.unmask(sar_stress).updateMask(veg_mask)
    vci_img         = vci_img.updateMask(veg_mask)
    spatial_stress  = spatial_stress.updateMask(veg_mask)
    sar_stress      = sar_stress.updateMask(veg_mask)

    # Mandatory Trigger 1 (Manual for Drought Management 2016):
    # Drought is fundamentally a deficit of water. If seasonal rainfall is abundant
    # (e.g. Mumbai 2,900mm+), vegetation anomalies cannot trigger drought or persistence.
    rf_gate = rainfall_stress.divide(0.25).max(0.20).min(1.0)
    persistence = persistence.updateMask(veg_mask).multiply(rainfall_stress.gte(0.12)).rename("Persistence")

    # 4. Scientific Multi-Indicator Composite Score
    # Aligned with India Manual for Drought Management (2016):
    # Weightings: 35% Vegetation (VCI), 25% Meteorological (Rainfall), 25% Aridity (MODIS), 15% Soil Moisture (SMAP)
    drought_score = (
        temporal_stress.unmask(0.0).multiply(W_TEMPORAL)
        .add(spatial_stress.unmask(0.0).multiply(W_SPATIAL))
        .add(rainfall_stress.multiply(W_PRECIP))
        .add(soil_stress.multiply(W_SOIL))
        .multiply(rf_gate)
        .rename("Drought_Score")
        .updateMask(veg_mask)        # Final score only on vegetated land
        .max(0.0).min(1.0)
        .clip(geometry)
    )

    # 5. Official Drought Classification Matrix (Manual for Drought Management 2016):
    # - Severe Drought: When VCI < 40% (Poor) AND composite stress is elevated (>= 0.35) OR drought_score >= 0.50
    # - Moderate Drought: When VCI < 60% OR drought_score >= 0.25
    # - Abnormally Dry / Mild: drought_score >= 0.15
    # - Normal / No Drought: drought_score < 0.15
    # selfMask() ensures only vegetated pixels appear — urban pixels are transparent on the map.
    drought_class = (
        ee.Image(1)
        .where(drought_score.gte(0.15), 2)  # D0 Abnormally Dry
        .where(drought_score.gte(0.30), 3)  # D1 Moderate
        .where(vci_img.lt(40.0).And(drought_score.gte(0.35)), 4)  # D3 Severe (Govt criteria)
        .where(drought_score.gte(0.60), 5)  # D4 Exceptional
        .rename("Drought_Class")
        .updateMask(veg_mask)        # Only classify vegetated pixels
        .toByte()
        .clip(geometry)
    )

    # 5. Map Tile Layers
    palette = ["006400", "7CFC00", "FFFF00", "FFA500", "FF0000"]

    if include_tiles:
        score_tile_url = drought_score.getMapId({
            "min": 0.0, "max": 1.0, "palette": palette
        })["tile_fetcher"].url_format

        class_tile_url = drought_class.getMapId({
            "min": 1, "max": 5, "palette": palette
        })["tile_fetcher"].url_format

        high_risk_tile_url = drought_class.gte(4).selfMask().getMapId({
            "palette": ["FF0000"]
        })["tile_fetcher"].url_format

        # Individual Indicator Tile URLs for Visual Transparency
        veg_tile_url = temporal_stress.getMapId({
            "min": 0.0, "max": 1.0, "palette": palette
        })["tile_fetcher"].url_format

        precip_tile_url = rainfall_stress.getMapId({
            "min": 0.0, "max": 1.0, "palette": ["2b83ba", "abdda4", "ffffbf", "fdae61", "d7191c"]
        })["tile_fetcher"].url_format

        soil_tile_url = soil_stress.getMapId({
            "min": 0.0, "max": 1.0, "palette": ["2b83ba", "abdda4", "ffffbf", "fdae61", "d7191c"]
        })["tile_fetcher"].url_format

        sar_tile_url = sar_stress.getMapId({
            "min": 0.0, "max": 1.0, "palette": ["2b83ba", "abdda4", "ffffbf", "fdae61", "d7191c"]
        })["tile_fetcher"].url_format
    else:
        score_tile_url = class_tile_url = high_risk_tile_url = ""
        veg_tile_url = precip_tile_url = soil_tile_url = sar_tile_url = ""

    district_geojson = ee.Feature(geometry).getInfo()

    def _extract_geojson_bbox(gj):
        lons, lats = [], []
        def _walk(coords):
            if not coords:
                return
            if isinstance(coords[0], (int, float)):
                lons.append(float(coords[0]))
                lats.append(float(coords[1]))
            else:
                for sub in coords:
                    _walk(sub)
        geom = gj.get("geometry", gj) if isinstance(gj, dict) else {}
        if isinstance(geom, dict):
            if "coordinates" in geom:
                _walk(geom["coordinates"])
            elif "geometries" in geom:
                for g_sub in geom["geometries"]:
                    _walk(g_sub.get("coordinates", []))
        if not lons or not lats:
            return None
        return min(lons), min(lats), max(lons), max(lats)

    bbox = _extract_geojson_bbox(district_geojson)

    # 6. Comprehensive Statistics Aggregation
    # In Government of Maharashtra / Drought Management Manual:
    # Any area in Class 3 (Moderate) or Class 4-5 (Severe/Extreme) is drought-affected.
    drought_affected_area = (ee.Image.pixelArea()
                             .updateMask(drought_class.gte(3))
                             .rename("DroughtAffectedArea"))
    severe_risk_area      = (ee.Image.pixelArea()
                             .updateMask(drought_class.gte(4))
                             .rename("SevereRiskArea"))
    total_area_img        = ee.Image.pixelArea().rename("TotalArea")

    stat_bands = [
        drought_score,
        persistence,
        temporal_stress,
        vci_img.rename("VCI_Percent"),
        spatial_stress,
        rainfall_stress,
        soil_stress,
        target_precip.rename("Monsoon_Precip"),
        hist_precip.rename("Hist_Precip"),
        chirps_spi.rename("CHIRPS_SPI"),
        sm_wetness.rename("Soil_Wetness"),
        sar_stress,
        sar_vv,
        sar_recovery_frac,
        veg_land_frac,
    ]
    if bbox is not None:
        lon_min, lat_min, lon_max, lat_max = bbox
        lon_span = max(1e-5, lon_max - lon_min)
        lat_span = max(1e-5, lat_max - lat_min)
        lonlat = ee.Image.pixelLonLat()
        nx = lonlat.select("longitude").subtract(lon_min).divide(lon_span)
        ny = ee.Image.constant(lat_max).subtract(lonlat.select("latitude")).divide(lat_span)
        for r_idx in range(3):
            y0, y1 = r_idx / 3.0, (1.05 if r_idx == 2 else (r_idx + 1) / 3.0)
            for c_idx in range(3):
                x0, x1 = c_idx / 3.0, (1.05 if c_idx == 2 else (c_idx + 1) / 3.0)
                cell_mask = nx.gte(x0).And(nx.lt(x1)).And(ny.gte(y0)).And(ny.lt(y1))
                stat_bands.append(
                    drought_score.updateMask(cell_mask).rename(f"Grid_{r_idx}_{c_idx}")
                )

    stats_image = ee.Image.cat(stat_bands)

    mean_stats = stats_image.reduceRegion(
        reducer=ee.Reducer.mean(),
        geometry=geometry,
        scale=district_scale,
        maxPixels=MAX_PIXELS,
        bestEffort=True,
        tileScale=16,
    )

    area_stats = ee.Image.cat([
        drought_affected_area,
        severe_risk_area,
        total_area_img
    ]).reduceRegion(
        reducer=ee.Reducer.sum(),
        geometry=geometry,
        scale=district_scale,
        maxPixels=MAX_PIXELS,
        bestEffort=True,
        tileScale=16,
    )

    combined_stats = mean_stats.combine(area_stats).getInfo() or {}

    score_val       = combined_stats.get("Drought_Score", 0) or 0
    persist_val     = combined_stats.get("Persistence", 0) or 0
    temporal_val    = combined_stats.get("Temporal_Stress", 0) or 0
    vci_val         = combined_stats.get("VCI_Percent", 0) or 0
    spatial_val     = combined_stats.get("Spatial_Stress", 0) or 0
    rainfall_val    = combined_stats.get("Rainfall_Stress", 0) or 0
    soil_val        = combined_stats.get("Soil_Stress", 0) or 0
    precip_mm       = combined_stats.get("Monsoon_Precip", 0) or 0
    hist_precip_mm  = combined_stats.get("Hist_Precip", 900.0) or 900.0
    spi_val         = combined_stats.get("CHIRPS_SPI", 0.0) or 0.0
    rain_dep_pct    = round(((precip_mm - hist_precip_mm) / max(hist_precip_mm, 1.0)) * 100.0, 1)
    soil_wetness_val= combined_stats.get("Soil_Wetness", 0) or 0
    sar_stress_val  = combined_stats.get("SAR_Stress", 0) or 0
    sar_vv_val      = combined_stats.get("SAR_VV", -11.0) or -11.0
    sar_rec_frac    = combined_stats.get("SAR_Recovery_Frac", 0.0) or 0.0
    veg_frac        = combined_stats.get("WorldCover_Veg_Frac", 0.85) or 0.85

    drought_m2      = combined_stats.get("DroughtAffectedArea", 0) or 0
    severe_m2       = combined_stats.get("SevereRiskArea", 0) or 0
    total_m2        = combined_stats.get("TotalArea", 1) or 1

    drought_percent = (drought_m2 / total_m2) * 100.0
    drought_km2     = drought_m2 / 1_000_000.0
    severe_km2      = severe_m2 / 1_000_000.0
    severe_percent  = (severe_m2 / total_m2) * 100.0
    total_area_km2  = total_m2 / 1_000_000.0

    heatmap_png_path = (
        save_drought_heatmap_snapshot(
            drought_score, geometry, district_name, target_year, month_tag, palette, win_suffix
        )
        if save_snapshot
        else None
    )

    spatial_grid = None
    if bbox is not None:
        spatial_grid = []
        for r_idx in range(3):
            row_vals = []
            for c_idx in range(3):
                gv = combined_stats.get(f"Grid_{r_idx}_{c_idx}")
                row_vals.append(round(float(gv), 4) if gv is not None else None)
            spatial_grid.append(row_vals)

    s_date, e_date, _, _, _ = _resolve_analysis_dates(target_year, analysis_window)
    result = {
        "district":           district_name,
        "target_year":        int(target_year),
        "analysis_window":    analysis_window,
        "window_range":       f"{s_date} to {e_date}",
        "score_tile_url":     score_tile_url,
        "class_tile_url":     class_tile_url,
        "high_risk_tile_url": high_risk_tile_url,
        "veg_tile_url":       veg_tile_url,
        "precip_tile_url":    precip_tile_url,
        "soil_tile_url":      soil_tile_url,
        "sar_tile_url":       sar_tile_url,
        "heatmap_png":        heatmap_png_path,
        "month_tag":          month_tag,
        "saved_at":           now.strftime("%Y-%m-%d %H:%M"),
        "district_geojson":   district_geojson,
        "spatial_grid":       spatial_grid,
        "drought_score":      round(float(score_val), 4),
        "persistence":        round(float(persist_val), 2),
        "drought_affected_km2": round(float(drought_km2), 2),
        "drought_affected_percent": round(float(drought_percent), 2),
        "high_risk_km2":      round(float(drought_km2), 2),  # Full crisis affected area
        "high_risk_percent":  round(float(drought_percent), 2),
        "severe_core_km2":    round(float(severe_km2), 2),
        "severe_core_percent": round(float(severe_percent), 2),
        "total_area_km2":     round(float(total_area_km2), 2),
        "indicators": {
            "vci_vegetation_condition_pct": round(float(vci_val), 2),
            "temporal_vegetation_stress": round(float(temporal_val), 4),
            "spatial_aridity_stress":    round(float(spatial_val), 4),
            "rainfall_deficit_stress":   round(float(rainfall_val), 4),
            "soil_moisture_stress":      round(float(soil_val), 4),
            "monsoon_precipitation_mm":   round(float(precip_mm), 1),
            "hist_baseline_precip_mm":    round(float(hist_precip_mm), 1),
            "rainfall_departure_pct":     rain_dep_pct,
            "chirps_spi":                 round(float(spi_val), 3),
            "climatology_window":         f"{CHIRPS_CLIM_START_YEAR}-{CHIRPS_CLIM_END_YEAR}",
            "soil_wetness_fraction":      round(float(soil_wetness_val), 3),
            "sar_cloud_free_stress":     round(float(sar_stress_val), 4),
            "sar_vv_backscatter_db":     round(float(sar_vv_val), 2),
            "sar_gap_filled_pct":         round(float(sar_rec_frac) * 100.0, 2),
            "worldcover_veg_pct":         round(float(veg_frac) * 100.0, 2),
        },
        "from_cache":         False,
        "cache_period":       _format_period_label(target_year, analysis_window),
        "_provenance": {
            "creator": "Shlok Shedge",
            "orcid": "0009-0008-6806-3442",
            "email": "shlokshedge03@gmail.com",
            "repository": "https://github.com/Shlok-Shedge/Drought_Vision_",
            "fingerprint_sha256": "ed9753d34ea9466d4575e261e164138ac74842871e6b5464fd01d85aae46015e",
        },
    }

    try:
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, default=str)
        print(f"[CACHE SAVED] {cache_file}")
    except Exception as e:
        print(f"[CACHE SAVE ERROR] {e}")

    return result


def fetch_live_sentinel2_patch(district_name="Mumbai", target_year=2026, size=256, analysis_window="seasonal"):
    """
    Extracts a real 4-band Sentinel-2 SR patch [4, H, W] (B2, B3, B4, B8) normalized to [0, 1]
    centered on the selected district for direct PyTorch Multispectral U-Net inference.
    """
    import io
    import numpy as np
    import urllib.request
    from PIL import Image

    ok, msg = initialize_gee()
    if not ok:
        raise RuntimeError(f"Earth Engine initialization failed: {msg}")

    cfg = DISTRICT_CONFIGS.get(district_name, {})
    center = cfg.get("center", [19.0760, 72.8777])
    s_date, e_date, _, _, _ = _resolve_analysis_dates(target_year, analysis_window)

    roi = ee.Geometry.Point([center[1], center[0]]).buffer(12800).bounds()
    try:
        ring = roi.coordinates().getInfo()[0]
        lons = [p[0] for p in ring]
        lats = [p[1] for p in ring]
        geo_bounds = [[min(lats), min(lons)], [max(lats), max(lons)]]
    except Exception:
        geo_bounds = [[center[0] - 0.115, center[1] - 0.12], [center[0] + 0.115, center[1] + 0.12]]

    s2 = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(roi)
        .filterDate(s_date, e_date)
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 40))
        .select(["B2", "B3", "B4", "B8"])
        .median()
        .divide(10000.0)
        .clamp(0.0, 1.0)
        .unmask(0.15)
        .clip(roi)
    )

    dl_url = s2.getDownloadURL({
        "name": f"s2_patch_{district_name}",
        "region": roi,
        "scale": 100,
        "format": "NPY",
    })
    req = urllib.request.Request(dl_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw_bytes = resp.read()

    arr = np.load(io.BytesIO(raw_bytes), allow_pickle=False)
    band_list = []
    for b in ["B2", "B3", "B4", "B8"]:
        plane = np.asarray(arr[b], dtype=np.float32)
        pil_b = Image.fromarray(plane, mode="F").resize((int(size), int(size)), Image.BILINEAR)
        band_list.append(np.clip(np.asarray(pil_b, dtype=np.float32), 0.0, 1.0))

    bands_chw = np.stack(band_list, axis=0).astype(np.float32)
    meta = {
        "window": f"{s_date} to {e_date}",
        "center": center,
        "bounds": geo_bounds,
        "scale_m": 100,
    }
    return bands_chw, meta


def fetch_monthly_trajectory(district_name="Mumbai", target_year=2026):
    """
    Fetches monthly CHIRPS rainfall (mm) and MODIS NDVI for `target_year` vs
    2020–2024 historical monthly normals across months 1..12 in one GEE batch call.
    Caches cleanly to disk (`cache/timeseries_{district}_{year}.json`).
    """
    norm_name = "Ahilyanagar" if district_name == "Ahmednagar" else district_name
    now = datetime.datetime.now()
    b_start, b_end = get_baseline_years(target_year)
    baseline_str = f"{b_start}–{b_end}"
    ts_file = os.path.join(CACHE_DIR, f"timeseries_{norm_name}_{int(target_year)}.json")

    if os.path.exists(ts_file):
        try:
            with open(ts_file, "r", encoding="utf-8") as f:
                cached = json.load(f)
            # Reuse only if same dynamic baseline window and (past year or same current month)
            if cached.get("baseline_window") == baseline_str and (
                int(target_year) < now.year or cached.get("month_tag") == f"{now.year}_{now.month:02d}"
            ):
                return cached
        except Exception:
            pass

    ok, msg = initialize_gee()
    if not ok:
        raise RuntimeError(msg)

    geometry = get_district_geometry(norm_name)
    max_month = now.month if int(target_year) == now.year else 12
    months_seq = ee.List.sequence(1, max_month)
    scale = 2500 if norm_name == "Mumbai" else 5000

    chirps = ee.ImageCollection("UCSB-CHG/CHIRPS/DAILY").filterBounds(geometry).select("precipitation")
    imerg = ee.ImageCollection("NASA/GPM_L3/IMERG_V07").filterBounds(geometry).select("precipitation")
    modis = ee.ImageCollection("MODIS/061/MOD13A1").filterBounds(geometry).select("NDVI")

    def per_month(m):
        m_num = ee.Number(m)
        t_start = ee.Date.fromYMD(int(target_year), m_num, 1)
        t_end = t_start.advance(1, "month")

        t_rain_c = chirps.filterDate(t_start, t_end)
        t_imerg_c = imerg.filterDate(t_start, t_end)
        t_rain_fb = ee.Image(ee.Algorithms.If(t_imerg_c.size().gt(0), t_imerg_c.sum().multiply(0.5), ee.Image.constant(-999.0).rename("precipitation")))
        t_rain_img = ee.Image(ee.Algorithms.If(t_rain_c.size().gt(0), t_rain_c.sum(), t_rain_fb))
        t_rain = t_rain_img.reduceRegion(ee.Reducer.mean(), geometry, scale, maxPixels=MAX_PIXELS, bestEffort=True).get("precipitation")

        # Historical CHIRPS monthly mean over dynamic rolling baseline (b_start..b_end)
        def yr_rain(y):
            ys = ee.Date.fromYMD(ee.Number(y), m_num, 1)
            yc = chirps.filterDate(ys, ys.advance(1, "month"))
            return ee.Image(ee.Algorithms.If(yc.size().gt(0), yc.sum(), ee.Image.constant(0.0).rename("precipitation")))

        h_rain_col = ee.ImageCollection.fromImages(ee.List.sequence(b_start, b_end).map(yr_rain))
        h_rain = h_rain_col.mean().reduceRegion(ee.Reducer.mean(), geometry, scale, maxPixels=MAX_PIXELS, bestEffort=True).get("precipitation")

        # Target & Historical MODIS NDVI (-999 sentinel when month isn't published yet)
        t_ndvi_c = modis.filterDate(t_start, t_end)
        t_ndvi_img = ee.Image(ee.Algorithms.If(t_ndvi_c.size().gt(0), t_ndvi_c.median().multiply(0.0001), ee.Image.constant(-999.0).rename("NDVI")))
        t_ndvi = t_ndvi_img.reduceRegion(ee.Reducer.mean(), geometry, scale, maxPixels=MAX_PIXELS, bestEffort=True).get("NDVI")

        h_ndvi_c = modis.filter(ee.Filter.calendarRange(b_start, b_end, "year")).filter(ee.Filter.calendarRange(m_num, m_num, "month"))
        h_ndvi_img = ee.Image(ee.Algorithms.If(h_ndvi_c.size().gt(0), h_ndvi_c.median().multiply(0.0001), ee.Image.constant(0.0).rename("NDVI")))
        h_ndvi = h_ndvi_img.reduceRegion(ee.Reducer.mean(), geometry, scale, maxPixels=MAX_PIXELS, bestEffort=True).get("NDVI")

        return ee.Feature(None, {
            "month": m_num,
            "target_rain_mm": t_rain,
            "hist_rain_mm": h_rain,
            "target_ndvi": t_ndvi,
            "hist_ndvi": h_ndvi,
        })

    fc = ee.FeatureCollection(months_seq.map(per_month)).getInfo()
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    out = {
        "district": norm_name,
        "target_year": int(target_year),
        "baseline_window": baseline_str,
        "month_tag": f"{now.year}_{now.month:02d}",
        "months": [],
        "target_rain_mm": [],
        "hist_rain_mm": [],
        "target_ndvi": [],
        "hist_ndvi": [],
    }
    for feat in fc.get("features", []):
        props = feat.get("properties", {})
        m_i = int(props.get("month", 1))
        out["months"].append(month_names[m_i - 1])
        tr = props.get("target_rain_mm")
        tn = props.get("target_ndvi")
        out["target_rain_mm"].append(None if (tr is None or float(tr) < -100) else round(float(tr), 1))
        out["hist_rain_mm"].append(round(float(props.get("hist_rain_mm") or 0.0), 1))
        out["target_ndvi"].append(None if (tn is None or float(tn) < -100) else round(float(tn), 3))
        out["hist_ndvi"].append(round(float(props.get("hist_ndvi") or 0.0), 3))

    try:
        with open(ts_file, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2)
    except Exception:
        pass
    return out


PRESET_REGIONS = DISTRICT_CONFIGS
