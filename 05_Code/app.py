# ============================================================
# DROUGHTVISION AI - STREAMLIT DASHBOARD
# ============================================================

import numpy as np
import streamlit as st
import folium

from streamlit_folium import st_folium

from src.gee_pipeline import (
    initialize_gee,
    run_pbl_phase1_drought_analysis,
    DISTRICT_CONFIGS,
)

from src.utils import (
    DSI_CLASSES,
    generate_synthetic_multispectral_tile,
)


# ============================================================
# OPTIONAL INFERENCE ENGINE
# ============================================================

try:
    from src.inference import DroughtInferenceEngine
    INFERENCE_AVAILABLE = True
except Exception:
    DroughtInferenceEngine = None
    INFERENCE_AVAILABLE = False


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="DroughtVision AI",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
# CONSTANTS
# ============================================================

BASELINE_YEARS = list(range(2020, 2025))

CLASS_LEGEND = [
    ("Class 1 - No/Low Drought", "#1a9850"),
    ("Class 2 - Mild Drought", "#91cf60"),
    ("Class 3 - Moderate Drought", "#fee08b"),
    ("Class 4 - High Drought Risk", "#fc8d59"),
    ("Class 5 - Severe Drought Risk", "#d73027"),
]


# ============================================================
# CUSTOM CSS
# ============================================================

st.markdown(
    """
    <style>

    .main-title {
        font-size: 2.5rem;
        font-weight: 800;
        margin-bottom: 0.2rem;
    }

    .subtitle {
        color: #6b7280;
        font-size: 1.05rem;
        margin-bottom: 1.5rem;
    }

    .section-title {
        font-size: 1.4rem;
        font-weight: 700;
        margin-top: 1rem;
        margin-bottom: 0.7rem;
    }

    .info-box {
        padding: 1rem;
        border-radius: 10px;
        background-color: #f5f7fa;
        border: 1px solid #e5e7eb;
        margin-bottom: 1rem;
    }

    .legend-item {
        display: flex;
        align-items: center;
        margin-bottom: 6px;
        font-size: 0.9rem;
    }

    .legend-color {
        width: 18px;
        height: 18px;
        border-radius: 3px;
        margin-right: 8px;
        border: 1px solid #777;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# HEADER
# ============================================================

st.markdown(
    '<div class="main-title">🌾 DroughtVision AI</div>',
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="subtitle">
        AI-powered drought assessment and spatial risk visualization
        using satellite data, Google Earth Engine and machine learning.
    </div>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# SESSION STATE
# ============================================================

if "gee_results" not in st.session_state:
    st.session_state.gee_results = None

if "gee_error" not in st.session_state:
    st.session_state.gee_error = None


# ============================================================
# GOOGLE EARTH ENGINE INITIALIZATION
# ============================================================

@st.cache_resource(show_spinner=False)
def get_gee_connection():

    try:
        initialize_gee()
        return True, None

    except Exception as e:
        return False, str(e)


# ============================================================
# GEE ANALYSIS
# ============================================================

@st.cache_data(
    show_spinner=False,
    ttl=3600,
)
def cached_gee_analysis(
    district_name,
    target_year,
):

    return run_pbl_phase1_drought_analysis(
        district_name=district_name,
        target_year=target_year,
    )


# ============================================================
# OFFLINE INFERENCE ENGINE
# ============================================================

@st.cache_resource(show_spinner=False)
def get_inference_engine():

    if not INFERENCE_AVAILABLE:
        return None

    try:
        return DroughtInferenceEngine()

    except Exception:
        return None


# ============================================================
# GEOJSON NORMALIZER
# ============================================================

def normalize_geojson(data):

    """
    Convert possible Earth Engine GeoJSON structures
    into a valid GeoJSON FeatureCollection for Folium.
    """

    if data is None:
        return None

    if not isinstance(data, dict):
        return None

    # --------------------------------------------------------
    # FeatureCollection
    # --------------------------------------------------------

    if data.get("type") == "FeatureCollection":

        features = data.get("features", [])

        if features:
            return data

        return None

    # --------------------------------------------------------
    # Single Feature
    # --------------------------------------------------------

    if data.get("type") == "Feature":

        return {
            "type": "FeatureCollection",
            "features": [data],
        }

    # --------------------------------------------------------
    # Raw geometry
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # Nested GeoJSON
    # --------------------------------------------------------

    for key in [
        "geojson",
        "geometry",
        "data",
    ]:

        nested = data.get(key)

        if isinstance(nested, dict):

            normalized = normalize_geojson(nested)

            if normalized is not None:
                return normalized

    # --------------------------------------------------------
    # Features list
    # --------------------------------------------------------

    if isinstance(data.get("features"), list):

        return {
            "type": "FeatureCollection",
            "features": data["features"],
        }

    return None


# ============================================================
# LEGEND
# ============================================================

def render_legend():

    st.markdown("### Drought Classification")

    for label, color in CLASS_LEGEND:

        st.markdown(
            f"""
            <div class="legend-item">
                <div
                    class="legend-color"
                    style="background-color:{color};"
                ></div>
                <span>{label}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )


# ============================================================
# BUILD FOLIUM MAP
# ============================================================

def build_map(results):

    district_name = results.get(
        "district",
        "Mumbai",
    )

    config = DISTRICT_CONFIGS.get(
        district_name,
        {},
    )

    center = config.get(
        "center",
        [19.0760, 72.8777],
    )

    zoom = config.get(
        "zoom",
        9,
    )

    # --------------------------------------------------------
    # Create map
    # --------------------------------------------------------

    m = folium.Map(
        location=center,
        zoom_start=zoom,
        control_scale=True,
        tiles=None,
    )

    # --------------------------------------------------------
    # OpenStreetMap
    # --------------------------------------------------------

    folium.TileLayer(
        tiles="OpenStreetMap",
        name="OpenStreetMap",
        control=True,
    ).add_to(m)

    # --------------------------------------------------------
    # Satellite
    # --------------------------------------------------------

    folium.TileLayer(
        tiles=(
            "https://server.arcgisonline.com/"
            "ArcGIS/rest/services/World_Imagery/"
            "MapServer/tile/{z}/{y}/{x}"
        ),
        attr="Esri World Imagery",
        name="Satellite",
        control=True,
    ).add_to(m)

    # --------------------------------------------------------
    # Drought Score
    # --------------------------------------------------------

    score_tile_url = results.get(
        "score_tile_url"
    )

    if score_tile_url:

        folium.TileLayer(
            tiles=score_tile_url,
            attr="Google Earth Engine",
            name="Drought Score",
            overlay=True,
            control=True,
            opacity=0.75,
        ).add_to(m)

    # --------------------------------------------------------
    # Drought Classification
    # --------------------------------------------------------

    class_tile_url = results.get(
        "class_tile_url"
    )

    if class_tile_url:

        folium.TileLayer(
            tiles=class_tile_url,
            attr="Google Earth Engine",
            name="Drought Classification",
            overlay=True,
            control=True,
            opacity=0.75,
        ).add_to(m)

    # --------------------------------------------------------
    # High Risk Areas
    # --------------------------------------------------------

    high_risk_tile_url = results.get(
        "high_risk_tile_url"
    )

    if high_risk_tile_url:

        folium.TileLayer(
            tiles=high_risk_tile_url,
            attr="Google Earth Engine",
            name="High Risk Areas",
            overlay=True,
            control=True,
            opacity=0.8,
        ).add_to(m)

    # --------------------------------------------------------
    # District Boundary
    # --------------------------------------------------------

    district_geojson = normalize_geojson(
        results.get("district_geojson")
    )

    if district_geojson:

        folium.GeoJson(
            district_geojson,
            name="District Boundary",
            style_function=lambda feature: {
                "fillColor": "transparent",
                "color": "#000000",
                "weight": 2,
                "fillOpacity": 0,
            },
        ).add_to(m)

    # --------------------------------------------------------
    # Layer Control
    # --------------------------------------------------------

    folium.LayerControl(
        collapsed=False,
    ).add_to(m)

    return m


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:

    st.header("⚙️ Analysis Settings")

    # --------------------------------------------------------
    # Analysis Mode
    # --------------------------------------------------------

    mode = st.radio(
        "Analysis Mode",
        [
            "Google Earth Engine",
            "Offline / Synthetic",
        ],
        index=0,
    )

    st.divider()

    # --------------------------------------------------------
    # District
    # --------------------------------------------------------

    available_districts = list(
        DISTRICT_CONFIGS.keys()
    )

    if not available_districts:

        available_districts = [
            "Mumbai",
            "Thane",
            "Raigad",
        ]

    district = st.selectbox(
        "Select District",
        available_districts,
    )

    # --------------------------------------------------------
    # Target Year
    # --------------------------------------------------------

    target_year = st.number_input(
        "Target Year",
        min_value=2020,
        max_value=2030,
        value=2025,
        step=1,
    )

    st.divider()

    # --------------------------------------------------------
    # Baseline
    # --------------------------------------------------------

    st.caption("Historical Baseline")

    st.write(
        f"{BASELINE_YEARS[0]} – "
        f"{BASELINE_YEARS[-1]}"
    )

    st.divider()

    render_legend()


# ============================================================
# GOOGLE EARTH ENGINE MODE
# ============================================================

if mode == "Google Earth Engine":

    st.markdown(
        '<div class="section-title">'
        '🛰️ Google Earth Engine Analysis'
        '</div>',
        unsafe_allow_html=True,
    )

    st.info(
        """
        This mode uses Google Earth Engine to calculate
        seasonal drought stress, drought score, persistence,
        drought classification and high-risk area.
        """
    )

    # --------------------------------------------------------
    # Run Button
    # --------------------------------------------------------

    run_analysis = st.button(
        "🚀 Run Drought Analysis",
        type="primary",
        use_container_width=True,
    )

    # ========================================================
    # RUN ANALYSIS
    # ========================================================

    if run_analysis:

        # ----------------------------------------------------
        # Connect to GEE
        # ----------------------------------------------------

        with st.spinner(
            "Connecting to Google Earth Engine..."
        ):

            gee_ok, gee_error = (
                get_gee_connection()
            )

        if not gee_ok:

            st.session_state.gee_error = (
                gee_error
            )

            st.error(
                "❌ Google Earth Engine initialization failed."
            )

            st.code(
                gee_error
            )

        else:

            st.session_state.gee_error = None

            # ------------------------------------------------
            # Run analysis
            # ------------------------------------------------

            with st.spinner(
                f"Running drought analysis for "
                f"{district}..."
            ):

                try:

                    results = cached_gee_analysis(
                        district_name=district,
                        target_year=int(target_year),
                    )

                    st.session_state.gee_results = (
                        results
                    )

                except Exception as e:

                    st.session_state.gee_results = None

                    st.error(
                        "❌ Drought analysis failed."
                    )

                    st.exception(e)

    # ========================================================
    # RESULTS
    # ========================================================

    results = st.session_state.gee_results

    if results is not None:

        st.success(
            f"Analysis completed for "
            f"{results.get('district', district)}."
        )

        st.divider()

        # ====================================================
        # KPI SECTION
        # ====================================================

        k1, k2, k3, k4 = st.columns(4)

        # ----------------------------------------------------
        # KPI 1 - Drought Score
        # ----------------------------------------------------

        drought_score = results.get(
            "drought_score",
            0,
        )

        k1.metric(
            "Overall Drought Score",
            f"{float(drought_score):.4f}",
            help=(
                "District mean of "
                "0.5 × Pre + 0.2 × Monsoon + "
                "0.3 × Post seasonal stress."
            ),
        )

        # ----------------------------------------------------
        # KPI 2 - High Risk Area
        # ----------------------------------------------------

        high_risk_km2 = results.get(
            "high_risk_km2",
            0,
        )

        high_risk_percent = results.get(
            "high_risk_percent",
            0,
        )

        k2.metric(
            "High Risk Area",
            f"{float(high_risk_km2):,.2f} km²",
            f"{float(high_risk_percent):.2f}% of analysed area",
            delta_color="inverse",
            help=(
                "Area classified as high/severe "
                "drought risk."
            ),
        )

        # ----------------------------------------------------
        # KPI 3 - Persistence
        # ----------------------------------------------------

        persistence = results.get(
            "persistence",
            0,
        )

        k3.metric(
            "Stress Persistence",
            f"{float(persistence):.2f} / 3",
            help=(
                "Average number of seasons "
                "with drought stress."
            ),
        )

        # ----------------------------------------------------
        # KPI 4 - TOTAL AREA
        #
        # IMPORTANT:
        # DO NOT USE data_coverage_percent
        # ----------------------------------------------------

        total_area = results.get(
            "total_area_km2",
            0,
        )

        k4.metric(
            "Total District Area",
            f"{float(total_area):,.2f} km²",
            help=(
                "Total analysed district area."
            ),
        )

        st.divider()

        # ====================================================
        # MAP
        # ====================================================

        st.markdown(
            '<div class="section-title">'
            '🗺️ Drought Risk Map'
            '</div>',
            unsafe_allow_html=True,
        )

        try:

            drought_map = build_map(
                results
            )

            st_folium(
                drought_map,
                width=None,
                height=600,
                returned_objects=[],
            )

        except Exception as e:

            st.error(
                "❌ Map rendering failed."
            )

            st.exception(e)

        st.divider()

        # ====================================================
        # ANALYSIS SUMMARY
        # ====================================================

        st.markdown(
            '<div class="section-title">'
            '📊 Analysis Summary'
            '</div>',
            unsafe_allow_html=True,
        )

        summary_col1, summary_col2 = (
            st.columns(2)
        )

        # ----------------------------------------------------
        # Study Information
        # ----------------------------------------------------

        with summary_col1:

            st.markdown(
                "### Study Information"
            )

            st.write(
                f"**District:** "
                f"{results.get('district', district)}"
            )

            st.write(
                f"**Target Year:** "
                f"{target_year}"
            )

            st.write(
                f"**Historical Baseline:** "
                f"{BASELINE_YEARS[0]}–"
                f"{BASELINE_YEARS[-1]}"
            )

        # ----------------------------------------------------
        # Risk Statistics
        # ----------------------------------------------------

        with summary_col2:

            st.markdown(
                "### Risk Statistics"
            )

            st.write(
                f"**Drought Score:** "
                f"{float(results.get('drought_score', 0)):.4f}"
            )

            st.write(
                f"**Stress Persistence:** "
                f"{float(results.get('persistence', 0)):.2f} / 3"
            )

            st.write(
                f"**High Risk Area:** "
                f"{float(results.get('high_risk_km2', 0)):.2f} km²"
            )

            st.write(
                f"**High Risk Percentage:** "
                f"{float(results.get('high_risk_percent', 0)):.2f}%"
            )

            st.write(
                f"**Total District Area:** "
                f"{float(results.get('total_area_km2', 0)):.2f} km²"
            )

        # ====================================================
        # RAW RESULTS
        # ====================================================

        with st.expander(
            "🔍 View Raw Analysis Results"
        ):

            safe_results = {
                key: value
                for key, value in results.items()
                if key != "district_geojson"
            }

            st.json(
                safe_results
            )


# ============================================================
# OFFLINE / SYNTHETIC MODE
# ============================================================

else:

    st.markdown(
        '<div class="section-title">'
        '💻 Offline / Synthetic Analysis'
        '</div>',
        unsafe_allow_html=True,
    )

    st.info(
        """
        Offline mode generates synthetic multispectral
        data so the processing workflow can be tested
        without Google Earth Engine.
        """
    )

    # --------------------------------------------------------
    # Check inference availability
    # --------------------------------------------------------

    if not INFERENCE_AVAILABLE:

        st.warning(
            """
            `src.inference.DroughtInferenceEngine`
            could not be imported.

            Offline inference is unavailable.
            """
        )

    else:

        # ----------------------------------------------------
        # Image size / seed
        # ----------------------------------------------------

        col1, col2 = st.columns(2)

        with col1:

            image_size = st.slider(
                "Synthetic Image Size",
                min_value=128,
                max_value=512,
                value=256,
                step=64,
            )

        with col2:

            seed = st.number_input(
                "Random Seed",
                min_value=0,
                max_value=99999,
                value=42,
                step=1,
            )

        # ----------------------------------------------------
        # Offline button
        # ----------------------------------------------------

        run_offline = st.button(
            "🧪 Run Offline Inference",
            type="primary",
            use_container_width=True,
        )

        if run_offline:

            with st.spinner(
                "Generating synthetic multispectral data..."
            ):

                try:

                    np.random.seed(
                        int(seed)
                    )

                    synthetic_data = (
                        generate_synthetic_multispectral_tile(
                            size=image_size
                        )
                    )

                    st.success(
                        "Synthetic multispectral tile generated."
                    )

                    # ----------------------------------------
                    # Data information
                    # ----------------------------------------

                    st.markdown(
                        "### Synthetic Multispectral Data"
                    )

                    synthetic_array = np.asarray(
                        synthetic_data
                    )

                    st.write(
                        f"Data shape: "
                        f"`{synthetic_array.shape}`"
                    )

                    # ----------------------------------------
                    # Inference
                    # ----------------------------------------

                    engine = (
                        get_inference_engine()
                    )

                    if engine is None:

                        st.warning(
                            "Inference engine could not be initialized."
                        )

                    else:

                        try:

                            prediction = (
                                engine.predict(
                                    synthetic_data
                                )
                            )

                            st.markdown(
                                "### 🧠 Model Prediction"
                            )

                            if isinstance(
                                prediction,
                                dict,
                            ):

                                st.json(
                                    prediction
                                )

                            else:

                                prediction_array = (
                                    np.asarray(
                                        prediction
                                    )
                                )

                                st.write(
                                    "Prediction shape: "
                                    f"`{prediction_array.shape}`"
                                )

                                st.write(
                                    prediction_array
                                )

                        except Exception as inference_error:

                            st.warning(
                                "Synthetic data was generated, "
                                "but model inference failed."
                            )

                            st.exception(
                                inference_error
                            )

                except Exception as e:

                    st.error(
                        "❌ Offline processing failed."
                    )

                    st.exception(e)


# ============================================================
# FOOTER
# ============================================================

st.divider()

st.caption(
    "DroughtVision AI • Satellite-based drought assessment "
    "and spatial risk analysis"
)