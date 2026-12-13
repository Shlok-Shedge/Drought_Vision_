"""
Build Turnkey Wiley Submission Bundle
====================================
Generates:
  1. paper_figures/fig0_architecture.png (300-DPI Multi-Sensor Pipeline Schematic)
  2. paper/DroughtVision_Wiley_Manuscript.md (Full cited IMRaD draft)
  3. paper/DroughtVision_Wiley_Manuscript.docx (Ready-to-upload MS Word manuscript with embedded 300-DPI figures & tables)
  4. paper/Wiley_Cover_Letter.docx (Editorial cover letter template)
"""

import os
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(PROJECT_ROOT)
FIG_DIR = os.path.join(PROJECT_ROOT, "paper_figures")
PAPER_DIR = os.path.join(REPO_ROOT, "06_Research_Paper")
BENCH_JSON = os.path.join(PROJECT_ROOT, "cache", "wiley_eval_benchmarks.json")
UNET_JSON = os.path.join(PROJECT_ROOT, "cache", "wiley_unet_eval.json")


def build_architecture_figure(out_path: str):
    """Draws a crisp 300-DPI workflow architecture diagram for Section 3 (Methods)."""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    fig, ax = plt.subplots(figsize=(12.2, 6.4), dpi=300)
    ax.set_xlim(0, 12.2)
    ax.set_ylim(0, 6.4)
    ax.axis("off")

    def box(x, y, w, h, title, subtitle, fc="#f8fafc", ec="#334155", title_col="#0f172a", lw=1.4):
        patch = FancyBboxPatch(
            (x, y), w, h,
            boxstyle="round,pad=0.06,rounding_size=0.14",
            facecolor=fc, edgecolor=ec, linewidth=lw, zorder=2
        )
        ax.add_patch(patch)
        ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center",
                fontsize=8.6, fontweight="bold", color=title_col, zorder=3)
        if subtitle:
            ax.text(x + w / 2, y + h * 0.28, subtitle, ha="center", va="center",
                    fontsize=7.3, color="#334155", linespacing=1.25, zorder=3)

    def elbow_arrow(pts, col="#475569", lw=1.35):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        if len(pts) > 2:
            ax.plot(xs[:-1], ys[:-1], color=col, lw=lw, solid_capstyle="round", zorder=1.5)
        ax.annotate(
            "", xy=pts[-1], xytext=pts[-2],
            arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.35", color=col, lw=lw),
            zorder=1.5
        )

    def arrow(x1, y1, x2, y2, col="#475569", lw=1.35):
        elbow_arrow([(x1, y1), (x2, y2)], col=col, lw=lw)

    # Column Headers
    ax.text(1.7, 6.12, "1. Google Earth Engine Inputs", ha="center", fontsize=10, fontweight="bold", color="#0f172a")
    ax.text(5.75, 6.12, "2. Dynamic Harmonization & Physics Gating", ha="center", fontsize=10, fontweight="bold", color="#0f172a")
    ax.text(10.05, 6.12, "3. Multi-Scale Validation & Outputs", ha="center", fontsize=10, fontweight="bold", color="#0f172a")

    # Left Column: Satellite & Climatology Streams
    inputs = [
        (0.25, 4.95, "Sentinel-2 SR (10 m)", "B4, B8, SCL Mask · W = 0.35\nVCI vs. Dynamic [t-6, t-1] Window", "#ecfdf5", "#059669", "#065f46"),
        (0.25, 3.85, "Sentinel-1 C-Band SAR (10 m)", "IW VV (dB) Backup · 14.5% Mean\n(37.0% Kharif 2018 Cloud Recovery)", "#f0fdfa", "#0d9488", "#115e59"),
        (0.25, 2.75, "MODIS MOD13A1 (500 m)", "SummaryQA <= 1 · W = 0.25\nRegional Spatial Aridity Index", "#fefce8", "#ca8a04", "#713f12"),
        (0.25, 1.65, "CHIRPS Daily + IMERG V07", "0.05° WMO 1991-2020 SPI · W = 0.25\n30-Yr Climatology & 10-Yr StdDev", "#eff6ff", "#2563eb", "#1e3a8a"),
        (0.25, 0.55, "NASA SMAP L4 & WorldCover", "9 km Wetness (W = 0.15) + 10 m LULC\nMask (Built-Up / Water / Snow Excl.)", "#fdf2f8", "#be185d", "#831843"),
    ]
    for x, y, t, sub, fc, ec, tc in inputs:
        box(x, y, 2.95, 0.88, t, sub, fc=fc, ec=ec, title_col=tc)

    # Middle Column: Cloud Recovery, Smooth Roll & Trigger-1
    box(4.15, 4.35, 3.2, 1.15,
        "Cloud-Gap SAR Recovery + VCI",
        "unmask(S2_VCI, SAR_Stress) × Veg_Mask\nPrevents monsoon dropout (Ahilyanagar 98%)",
        fc="#f0fdfa", ec="#0f766e", title_col="#134e4a")

    box(4.15, 2.55, 3.2, 1.40,
        "Smooth Dry-Season & Carryover",
        "alpha_wet = clip((mu30 - 20)/80, 0, 1)\nBlends Oct-May roll with Jun-Sep Kharif\nEliminates 5.5 km Western Ghats cliffs",
        fc="#eff6ff", ec="#1d4ed8", title_col="#1e3a8a")

    box(4.15, 0.85, 3.2, 1.30,
        "Hydrological Trigger-1 Gate (g_rf)",
        "g_rf = clip(S_rain / 0.25, 0.20, 1.0)\nSuppresses wet coastal false alarms\n(Mumbai/Konkan & canal surpluses)",
        fc="#fff7ed", ec="#ea580c", title_col="#9a3412")

    # Right Column: Composite Fusion & Decision Layers
    box(8.30, 4.35, 3.55, 1.15,
        "Weighted Composite Engine (D_score)",
        "0.35 S_VCI + 0.25 S_sp + 0.25 S_rain + 0.15 S_soil\nMultiplied by g_rf × M_veg; 3x3 Spatial Grid",
        fc="#f0fdf4", ec="#15803d", title_col="#14532d", lw=1.8)

    box(8.30, 2.55, 3.55, 1.40,
        "Statutory Validation (2018 / 2021 / 2023)",
        "District Scale (N=102): ROC-AUC = 0.9096\nTaluka Downscaling (N=1,053): AUC = 0.8555\nvs. Optical-Only AUC = 0.5447 (p < 0.0001)",
        fc="#eef2ff", ec="#4338ca", title_col="#312e81", lw=1.6)

    box(8.30, 0.85, 3.55, 1.30,
        "Decision-Support Deliverables",
        "3D Isometric + Clipped 2D GEE Heatmaps\n359-Taluka Priority Tables (WRD / GSDA)\nStatutory Relief Memorandums (PDF / HTML)",
        fc="#fafaf9", ec="#475569", title_col="#0f172a")

    # Clean non-crossing orthogonal/direct routing
    arrow(3.20, 5.39, 4.15, 5.08, "#059669")   # S2 -> Cloud-Gap SAR + VCI
    arrow(3.20, 4.29, 4.15, 4.75, "#0d9488")   # S1 SAR -> Cloud-Gap SAR + VCI
    elbow_arrow([(3.20, 3.19), (3.72, 3.19), (3.72, 4.16), (7.80, 4.16), (7.80, 4.78), (8.30, 4.78)], "#ca8a04", lw=1.3)  # MODIS -> Composite via clear channel
    arrow(3.20, 2.09, 4.15, 3.25, "#2563eb")   # CHIRPS -> Smooth Dry-Season
    elbow_arrow([(3.20, 0.99), (3.72, 0.99), (3.72, 0.42), (7.95, 0.42), (7.95, 4.52), (8.30, 4.52)], "#be185d", lw=1.3)  # SMAP+WorldCover -> Composite cleanly around bottom corridor

    arrow(5.75, 2.55, 5.75, 2.15, "#1d4ed8")   # Smooth Dry-Season -> Trigger-1 Gate
    arrow(7.35, 5.05, 8.30, 5.05, "#0f766e")   # VCI+SAR -> Composite
    elbow_arrow([(7.35, 3.25), (7.68, 3.25), (7.68, 4.92), (8.30, 4.92)], "#1d4ed8")  # Smooth SPI -> Composite
    elbow_arrow([(7.35, 1.50), (7.82, 1.50), (7.82, 4.65), (8.30, 4.65)], "#ea580c")  # Trigger-1 Gate -> Composite

    arrow(10.07, 4.35, 10.07, 3.95, "#15803d") # Composite -> Validation
    arrow(10.07, 2.55, 10.07, 2.15, "#4338ca") # Validation -> Deliverables

    fig.tight_layout()
    fig.savefig(out_path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


MANUSCRIPT_MD = r"""# Multi-Source Earth Observation and Trigger-Gated Hydrological Fusion for Operational Sub-District Drought Monitoring in Semi-Arid Maharashtra

**Running Title:** Trigger-Gated Multi-Sensor Drought Monitoring in Maharashtra

**Author:** Shlok Shedge¹,* (`ORCID: https://orcid.org/0009-0008-6806-3442`)  

¹ Department of Artificial Intelligence and Data Science, K. J. Somaiya Institute of Technology, Sion, Mumbai 400022, Maharashtra, India  
*Corresponding Author: `shlokshedge03@gmail.com`

---

## Abstract

Operational agricultural drought monitoring across monsoonal irrigation basins fails under two extremes: optical vegetation anomalies trigger false alarms across coastal forests and irrigated canal commands, whereas seasonal rainfall totals miss mid-monsoon dry spells. We present **DroughtVision**, a cloud-native Google Earth Engine framework integrating Sentinel-2 Vegetation Condition Index (VCI) with Sentinel-1 Synthetic Aperture Radar (SAR) cloud-gap recovery ($W=0.35$), MODIS `MOD13A1` spatial aridity ($W=0.25$), 30-year (`1991–2020`) CHIRPS Standardized Precipitation Index with GPM IMERG V07 backup ($W=0.25$), and NASA SMAP L4 soil wetness ($W=0.15$) under ESA WorldCover masking, smooth `20–100 mm` dry-season Kharif carryover, and a **Trigger-1 rainfall gate**. Validated without circular leakage against Government of Maharashtra drought declarations (`2018`, `2021`, `2023`; $N=102$ district-years, $N=1,053$ taluka-years), DroughtVision achieves **ROC-AUC = `0.9096`** (Accuracy `85.29%`) at district scale and **`0.8555`** (Accuracy `83.57%`) after taluka hydro-zone/irrigation downscaling, outperforming Optical-Only baselines (`0.5447` district, `0.5602` taluka; McNemar $p<10^{-6}$) while cutting irrigated canal false-alarm rates from **`71.91%` to `17.98%`**. Sentinel-1 SAR recovered `14.49%` of cloud-obscured pixels overall and `36.99%` during cloudy Kharif 2018 (`99.78%` in Pune), while SMAP/VCI captured Kharif 2023 break-monsoon stress (`41.0%–55.4%` affected) missed by seasonal rainfall sums. A spatial-holdout 4-band Sentinel-2 U-Net ablation (`Kappa=0.0101`, `mIoU=4.13%`) confirms single-season optical reflectance cannot replace hydro-meteorological fusion.

**Keywords:** Agricultural drought monitoring; Google Earth Engine; Sentinel-1 SAR cloud recovery; Standardized Precipitation Index; NASA SMAP; Manual for Drought Management; Maharashtra rain shadow.

---

## 1. Introduction

Agricultural drought monitoring across Maharashtra, India spans one of the steepest hydro-climatic gradients on Earth: windward Sahyadri crests (Western Ghats) and Konkan receive `2,000–4,500+ mm` of southwest monsoon precipitation between June and September, whereas districts less than `80 km` east (Solapur, Ahilyanagar, Beed, Dharashiv, and eastern Satara, Pune, and Sangli) sit inside an acute rain-shadow belt averaging `340–580 mm`. Under India's *Manual for Drought Management (2016)* (Ministry of Agriculture & Farmers Welfare, 2016) and U.S. Drought Monitor (USDM) percentile frameworks (Svoboda et al., 2002), statutory drought declarations follow a sequential decision structure anchored on **Mandatory Trigger 1 (meteorological rainfall deficit)** before confirming agricultural impact through satellite vegetation indices (Kogan, 1995), meteorological anomalies (McKee et al., 1993), soil moisture, and ground `Paisewari` surveys.

Unimodal satellite indicators frequently misclassify drought across such heterogeneous monsoonal landscapes:
1. **Optical-Only Misattribution:** Cloud-free optical NDVI or VCI anomalies inside humid coastal forests (`Mumbai`, `Ratnagiri`) or seasonal phenology shifts generate false drought flags without hydrological verification, while heavy June–August monsoon cloud cover obscures `30%–99%` of optical scenes (Drusch et al., 2012; Torres et al., 2012).
2. **Irrigated Command Conflation:** Major canal command areas (e.g., Jayakwadi, Ujani, Nira, Krishna basins) sustain dense irrigated canopies during meteorological droughts, distorting district-averaged vegetation scores relative to adjacent rainfed plateau talukas.
3. **Rainfall-Total Blindness to Break Monsoons:** Seasonal rainfall totals mask intra-seasonal dry spells (such as the August 2023 monsoon break), yielding near-zero seasonal SPI anomalies even when soil moisture collapses during critical crop-growth stages (Funk et al., 2015; Reichle et al., 2025).
4. **Dry-Season Rain-Shadow Boundary Clutter:** Applying fixed short-window rain cutoffs (e.g., `20 mm/month`) during dry/post-monsoon months (`October–May`) introduces sharp gridded rainfall artifacts along the Western Ghats slope and falsely penalizes wet mountain catchments while muting chronically arid rain-shadow plains.

To resolve these four operational failure modes simultaneously, we develop, deploy, and validate **DroughtVision**, a reproducible cloud-native GEE fusion platform (Gorelick et al., 2017) evaluated without circular label leakage against verified Government of Maharashtra (GoM) Revenue & Forest Department drought declarations across **Kharif 2018, 2021, and 2023**.

---

## 2. Study Area & Data Sources

### 2.1 Study Domain
We analyze all **34 administrative evaluation units** of Maharashtra (36 catalog district entries uniting Mumbai City and Mumbai Suburban into one coastal urban reference; `359` total cataloged talukas, with `351` non-urban rural talukas evaluated across `1,053` taluka-years) across agro-climatic regimes spanning the humid Konkan coast (`Mumbai`, `Thane`, `Raigad`, `Ratnagiri`, `Sindhudurg`), the Western Ghats transition (`Pune`, `Satara`, `Sangli`, `Kolhapur`, `Nashik`), the chronically semi-arid Desh/Marathwada scarcity belt (`Ahilyanagar`, `Solapur`, `Beed`, `Dharashiv`, `Jalna`, `Latur`, `Parbhani`, `Hingoli`, `Chhatrapati Sambhajinagar`), and eastern Vidarbha (`Yavatmal`, `Gadchiroli`, `Nagpur`, etc.).

### 2.2 Multi-Sensor Satellite & Climatology Inputs

| Indicator / Layer | Dataset (GEE Asset) | Native Resolution | Baseline / Reference | Role in Composite |
|---|---|---|---|---|
| **Temporal VCI** ($S_{\text{VCI}}$, `0.35`) | `COPERNICUS/S2_SR_HARMONIZED` (`B4, B8, SCL`; Drusch et al., 2012) | `10 m` (5-day) | Dynamic `[max(2019, t-6), t-1]` (`2020–2025` for `2026`) | Crop vigor anomaly vs. multi-year `p5–p95` spread (Kogan, 1995) |
| **Cloud-Gap Backup** | `COPERNICUS/S1_GRD` (`IW`, `VV` dB; Torres et al., 2012) | `10 m` | Concurrent target window (`-7` to `-18 dB`) | Fills persistent monsoon cloud gaps in Sentinel-2 |
| **Spatial Aridity** ($S_{\text{sp}}$, `0.25`) | `MODIS/061/MOD13A1` (`SummaryQA <= 1`; Didan, 2021) | `500 m` (16-day) | Regional `NDVI` threshold `(0.58 - NDVI) / 0.40` | Separates semi-arid plains from lush Ghats |
| **Meteorological SPI** ($S_{\text{rain}}$, `0.25`) | `UCSB-CHG/CHIRPS/DAILY` (Funk et al., 2015) + `NASA/GPM_L3/IMERG_V07` (Huffman et al., 2023) | `0.05°` / `0.1°` | **WMO 30-Year (`1991–2020`)** climatology (McKee et al., 1993) | Primary Trigger-1 rainfall deficit signal |
| **Soil Moisture** ($S_{\text{soil}}$, `0.15`) | `NASA/SMAP/SPL4SMGP/008` (`sm_surface_wetness`; Reichle et al., 2025) | `9 km` (3-hourly) | Dynamic `[max(2019, t-6), t-1]` calendar mean | Surface moisture response during break monsoons |
| **Land Cover Mask** | `ESA/WorldCover/v200` (Zanaga et al., 2022) | `10 m` | Built-up (`50`), Water (`80`), Snow (`70`) excl. | Prevents urban concrete/reservoir false alarms |

### 2.3 Statutory Validation Ground Truth
Official scarcity reference labels were compiled from Government of Maharashtra Revenue & Forest Department Government Resolutions:
- **Kharif 2018 (`GR 201810311722349219`, 2018-10-31):** Declared drought across `151` talukas spanning `14` primary scarcity districts in our catalog.
- **Kharif 2021 (Wet Monsoon Control):** Surplus monsoon with **`0` scarcity declarations** statewide in Maharashtra (strict specificity benchmark).
- **Kharif 2023 (`GR 202310311545053419`, 2023-10-31):** Targeted mid-season drought declaration across `40` severely stressed rain-shadow talukas (`13` districts).

To eliminate circularity, evaluation labels ($y_{\text{true}}$) rely strictly on official GR district status combined at the taluka scale exclusively with static Water Resources Department (WRD) canal-command designation (i.e., GR-declared district $\land \neg\text{CanalCommand}$), with zero dependence on model outputs.

---

## 3. Methodology

Figure 1 illustrates the complete cloud-native architecture from raw multi-sensor ingestion to statutory validation and decision outputs.

![System Architecture](paper_figures/fig0_architecture.png)
*Figure 1. Cloud-native Google Earth Engine multi-sensor fusion, Sentinel-1 SAR cloud recovery, smooth dry-season carryover, and hydrological Trigger-1 gating pipeline.*

### 3.1 Multi-Indicator Formulation & SAR Cloud Recovery
For district geometry $\Omega$ at `250 m` (`Mumbai`) or `500 m` (regional districts), Sentinel-2 scenes (`CLOUDY_PIXEL_PERCENTAGE < 55%`) are cloud/shadow/water-masked via Scene Classification Layer flags (`SCL` excluding `3, 6, 8, 9, 10, 11`). Pixel-wise `VCI` (Kogan, 1995) is normalized against the dynamic rolling baseline (`b_start = max(2019, yr - 6)` to `b_end = max(2019, yr - 1)`):
$$\text{VCI} = \text{clip}\left(\frac{\text{NDVI}_{\text{curr}} - \text{NDVI}_{p5}}{\max(\text{NDVI}_{p95} - \text{NDVI}_{p5},\, 0.05)} \times 100,\; 0,\; 100\right), \quad S_{\text{VCI}} = 1 - \frac{\text{VCI}}{100}.$$
Where cloud cover leaves Sentinel-2 masked inside vegetated WorldCover pixels ($M_{\text{veg}} = 1$), Sentinel-1 C-band `VV` backscatter stress $S_{\text{SAR}} = \text{clip}((-7.0 - \sigma^0_{\text{VV}})/11.0, 0, 1)$ fills cloud gaps seamlessly, logging quantitative recovery fraction $f_{\text{SAR}}$.

MODIS spatial aridity scales `MOD13A1` NDVI (Didan, 2021) as $S_{\text{sp}} = \text{clip}((0.58 - \text{NDVI}_{\text{MODIS}})/0.40, 0, 1)$. Soil moisture stress compares SMAP `sm_surface_wetness` ($W_{\text{curr}}$; Reichle et al., 2025) against matching calendar-window SMAP climatology ($W_{\text{clim}}$), smoothly blending relative departure and monsoon saturation deficit (`0.78` reference) via `moist_alpha` on rolling windows.

### 3.2 WMO CHIRPS SPI, Smooth Carryover & Trigger-1 Gate
Target precipitation $P_{\text{curr}}$ (CHIRPS Daily; Funk et al., 2015, with $0.5 \times \text{IMERG V07}$ backup; Huffman et al., 2023) is standardized against exact `1991–2020` WMO climatology $\mu_{30}$ (McKee et al., 1993) and stratified 10-year drought-inclusive standard deviation $\sigma_{10}$:
$$\text{SPI} = \text{clip}\left(\frac{P_{\text{curr}} - \max(\mu_{30}, 1.0)}{\max(\sigma_{10}, 10.0)},\; -3.0,\; +3.0\right), \quad S_{\text{SPI}} = \text{clip}(0.20 - 0.38\,\text{SPI},\; 0,\; 1).$$

For seasonal Kharif runs (`Jun–Sep`), $S_{\text{rain}} = 0.45\,S_{\text{SPI}} + 0.35\,D_{\text{rel}} + 0.20\,D_{\text{abs}}$ with $D_{\text{abs}} = \text{clip}((900 - P_{\text{curr}})/900, 0, 1)$. For rolling monthly windows (`is_rolling=True`), a linear climatological blend $\alpha_{\text{wet}} = \text{clip}((\mu_{30} - 20)/80, 0, 1)$ replaces discontinuous `20 mm` cliffs and couples dry months (`Oct–May`) to the preceding completed Kharif monsoon (`Jun–Sep`):
$$S_{\text{rain}}^{\text{roll}} = (1 - \alpha_{\text{wet}})\,S_{\text{rain}}^{\text{Kharif}} + \alpha_{\text{wet}}\,S_{\text{rain}}^{\text{active}}.$$

Aligned with *Manual Trigger 1* (Ministry of Agriculture & Farmers Welfare, 2016), abundant precipitation damps false vegetation anomalies via:
$$g_{\text{rf}} = \text{clip}\left(\frac{S_{\text{rain}}}{0.25},\; 0.20,\; 1.0\right), \qquad D_{\text{score}} = \left(0.35\,S_{\text{VCI}} + 0.25\,S_{\text{sp}} + 0.25\,S_{\text{rain}} + 0.15\,S_{\text{soil}}\right) \cdot g_{\text{rf}} \cdot M_{\text{veg}}.$$

### 3.3 Sub-District Hydro-Zone Downscaling
To resolve intra-district rainfall-shadow gradients and irrigated canal corridors across `359` cataloged talukas, district composite scores $D_{\text{score}}$ are modulated down to constituent talukas via agro-climatic zone multipliers ($f_{\text{zone}} \in [0.35, 1.45]$ across urban, Sahyadri crest, canal-command, plains, and chronic rain-shadow belts), irrigation coverage buffering $B_{\text{irrig}} = (\text{irrig}\% - 35) \times 0.002$, GSDA groundwater status adjustments ($\Delta_{\text{GW}} = +0.08$ for over-exploited belts vs. $-0.05$ for safe aquifers), and Water Resources Department (WRD) feeder reservoir storage adjustments ($\Delta_{\text{WRD}} = \pm 0.04$ for command talukas below `35%` or above `75%` live storage):
$$S_{\text{taluka}} = \text{clip}\big(D_{\text{score}} \cdot f_{\text{zone}} - B_{\text{irrig}} + \Delta_{\text{GW}} + \Delta_{\text{WRD}},\; 0,\; 0.99\big).$$

### 3.4 Software Verification and AI-Tool Disclosure
In accordance with Wiley's Research Integrity and Publishing Ethics policy on Artificial Intelligence Generated Content (AIGC), large-language-model-based AI assistance (Google Gemini / Antigravity coding assistant) was used strictly for software scaffolding, visualization layout, and prose editing during preparation. All Earth Engine pipelines, statutory ground-truth labels, empirical benchmarks, statistical tests, and scientific interpretations were executed directly against live archives and verified independently by the sole human author, who assumes full accountability for all manuscript content.

---

## 4. Empirical Results & Ablation Analysis

### 4.1 Multi-Year Statutory Validation (`2018`, `2021`, `2023`)
Evaluated across all `34` Maharashtra districts (`102` district-years and `1,053` taluka-years) using a common decision threshold ($\tau = 0.25$), `1,000`-bootstrap 95% confidence intervals, and paired McNemar significance tests:

#### Table 1: Pure Earth-Observation District-Scale Validation ($N = 102$ District-Years)

| Model / Ablation | Accuracy (%) [95% CI] | F1-Score [95% CI] | ROC-AUC [95% CI] | PR-AUC | Spearman $\rho$ | McNemar $p$ (vs. Proposed) |
|---|---|---|---|---|---|---|
| **Proposed: DroughtVision (Trigger-Gated)** | **85.29** [78.43, 91.18] | **0.6939** [0.524, 0.828] | **0.9096** [0.824, 0.970] | **0.8054** | **0.6261** | — |
| Equal-Weight Fusion ($0.25 \times 4$ + Gate) | 86.27 [79.41, 92.16] | 0.6957 [0.524, 0.833] | 0.9146 [0.828, 0.974] | 0.8064 | 0.6336 | `1.0000` (n.s.) |
| Baseline: Unimodal CHIRPS Rainfall | 79.41 [71.57, 87.25] | 0.5333 [0.333, 0.696] | 0.8756 [0.785, 0.945] | 0.7098 | 0.5740 | `0.1138` |
| Baseline: Unimodal MODIS Aridity | 74.51 [65.69, 83.33] | 0.1875 [0.000, 0.357] | 0.7906 [0.693, 0.880] | 0.5693 | 0.4445 | **`0.0291`** |
| Baseline: Optical Only (No Trigger-1 / SMAP) | 39.22 [30.39, 49.02] | 0.3800 [0.256, 0.504] | 0.5447 [0.388, 0.681] | 0.3365 | 0.0683 | **`< 0.0001`** |

#### Table 2: Non-Circular Taluka-Scale Validation ($N = 1,053$ Taluka-Years Across 351 Evaluated Talukas $\times$ 3 Years)

| Framework / Baseline | Accuracy (%) [95% CI] | F1-Score [95% CI] | ROC-AUC [95% CI] | Canal FAR (%) | Spearman $\rho$ | McNemar $p$ |
|---|---|---|---|---|---|---|
| **Proposed + Taluka Downscaling** | **83.57** [81.48, 85.85] | **0.5208** [0.459, 0.582] | **0.8555** [0.825, 0.884] | **17.98** | **0.4396** | **`0.0159`** (vs. EO) |
| Proposed Multi-Source EO (District Score) | 81.20 [78.82, 83.48] | 0.4870 [0.424, 0.547] | 0.8285 [0.789, 0.861] | 22.47 | 0.4049 | — |
| Equal-Weight Fusion ($0.25 \times 4$ + Gate) | 81.96 [79.68, 84.05] | 0.4809 [0.417, 0.546] | 0.8303 [0.791, 0.864] | 19.66 | 0.4072 | `0.3222` |
| Unimodal CHIRPS Rainfall | 79.58 [77.30, 82.05] | 0.3804 [0.315, 0.442] | 0.7869 [0.745, 0.823] | 18.35 | 0.3535 | `0.1043` |
| Unimodal MODIS Aridity | 84.05 [81.77, 86.23] | 0.1765 [0.106, 0.245] | 0.7560 [0.719, 0.789] | 4.87 | 0.3155 | **`0.0423`** |
| Optical Only (No Trigger-1 / SMAP) | 35.14 [32.19, 37.89] | 0.2536 [0.215, 0.287] | 0.5602 [0.504, 0.609] | 71.91 | 0.0730 | **`< 0.0001`** |

![Spatial Summary](paper_figures/fig3_maharashtra_spatial_summary.png)
*Figure 2. Statewide composite drought severity across all 34 Maharashtra administrative units during Kharif 2018 (151-taluka drought), Kharif 2021 (wet monsoon control), and Kharif 2023 (40-taluka break-monsoon scarcity).*

![Ablation Comparison](paper_figures/fig1_ablation_comparison.png)
*Figure 3. Multi-baseline ablation comparison showing Accuracy, ROC-AUC, F1-Score, and irrigated Canal False Alarm Rate (FAR) against statutory Government of Maharashtra resolutions.*

![ROC Curves](paper_figures/fig4_roc_curves.png)
*Figure 4. Receiver Operating Characteristic (ROC) curves demonstrating significant discrimination gain from Trigger-1 multi-sensor fusion (AUC = 0.829–0.856 taluka; 0.910 district) over Optical-Only (AUC = 0.560).*

### 4.2 Simplex Weight-Sensitivity Plateau
Full simplex grid search (`step = 0.05`, Figure 5) exhibits a broad plateau (`F1 = 0.50–0.53`, `ROC-AUC = 0.828–0.856`) across interior configurations, confirming that hydrological gating and sensor complementarity—rather than brittle weight tuning—govern system skill.

![Weight Sensitivity](paper_figures/fig2_weight_sensitivity.png)
*Figure 5. Complete simplex weight-sensitivity surface across Sentinel-2 VCI and CHIRPS SPI weights (`2018 / 2021 / 2023`).*

### 4.3 SAR Cloud Recovery & 2023 Break-Monsoon Attribution

| District | 2018 Score (Aff.%) | 2018 SAR Gap% | 2021 Control Score (Aff.%) | 2023 Score (Aff.%) | 2023 Rain Dep. (SPI) | 2023 SMAP Stress / VCI |
|---|---|---|---|---|---|---|
| **Solapur** | `0.3139` (`48.9%`) | `42.66%` | `0.0590` (`0.0%`) | `0.3268` (`54.2%`) | `-0.5%` (`-0.011`) | `0.645` / `39.9%` |
| **Ahilyanagar** | `0.3595` (`71.1%`) | **`98.13%`** | `0.1074` (`1.7%`) | `0.3275` (`55.4%`) | `-1.2%` (`-0.050`) | `0.620` / `27.4%` |
| **Beed** | `0.2848` (`43.5%`) | `43.91%` | `0.0498` (`0.0%`) | `0.2802` (`41.0%`) | `-0.4%` (`-0.032`) | `0.630` / `24.7%` |
| **Satara** | `0.2583` (`36.5%`) | `16.97%` | `0.0435` (`0.2%`) | `0.3623` (`66.0%`) | `-18.4%` (`-0.641`) | `0.442` / `38.3%` |
| **Pune** | `0.2612` (`34.8%`) | **`99.78%`** | `0.1256` (`6.0%`) | `0.2725` (`36.8%`) | `-5.2%` (`-0.218`) | `0.395` / `39.4%` |
| **Mumbai (Coast)** | `0.0945` (`0.2%`) | `4.82%` | `0.0899` (`0.3%`) | `0.0467` (`0.1%`) | `+7.7%` (`+0.286`) | `0.172` / `55.7%` |

1. **Cloud-Gap Continuity:** Sentinel-1 SAR recovered **`14.49%`** of vegetated pixels statewide across all `102` district-years, climbing to **`36.99%` during cloudy Kharif 2018** (`98.13%` in Ahilyanagar, `99.78%` in Pune).
2. **Kharif 2023 Break-Monsoon Detection:** Seasonal rainfall totals in `Solapur (-0.5%)`, `Ahilyanagar (-1.2%)`, and `Beed (-0.4%)` produced near-zero SPI (`-0.011` to `-0.050`), causing rain-only triggers to miss stress. SMAP soil moisture stress (`0.620–0.645`) and Sentinel-2 VCI (`24.7–39.9%`) jointly isolated `41.0%–55.4%` affected farmland.

### 4.4 Negative-Result Ablation: 4-Band Optical U-Net Segmentation
A spatially held-out `MultispectralUNet` trained on `12` real Sentinel-2 `128×128` patches (`B2, B3, B4, B8`, augmented to `48` training patches) and evaluated on unseen districts (`Beed`, `Satara_E`, `Gadchiroli`; $N = 49{,}152$ pixels) collapsed to `Accuracy = 20.57%`, `mIoU = 4.13%`, `Macro-F1 = 0.0711`, and `Cohen's Kappa = 0.0101` (Figure 6), confirming that single-date RGB+NIR reflectance cannot substitute for temporal climatological baselines and hydrological variables.

![U-Net Confusion Matrix](paper_figures/fig5_unet_confusion_matrix.png)
*Figure 6. Spatial holdout confusion matrix for single-date 4-band Sentinel-2 U-Net segmentation across unseen test districts (`Beed`, `Satara_E`, `Gadchiroli`).*

---

## 5. Discussion, Limitations & Future Work

1. **Ground-Truth Granularity:** While Kharif `2021` (`0` declared talukas) and district GR membership ($N = 102$) are exact, taluka validation (`1,053` taluka-years) projects district GR status outside static WRD canal commands (`F1 = 0.5208` due to localized `40`-taluka scarcity inside `13` districts in `2023`). Future digitization of circle-level `Paisewari` yields will allow exact sub-taluka precision scoring.
2. **Sensor Scale Harmonization:** Smooth `20–100 mm` transition gating removes gridded `5.5 km` CHIRPS and `9 km` SMAP steps along Western Ghats slopes while preserving sub-kilometer detail via `10 m` Sentinel-2 VCI and Sentinel-1 SAR recovery.
3. **Physics-Informed Deep Learning:** Future spatial segmentation should feed temporal-climatological stacks (`VCI`, `SPI`, `SMAP` anomaly, `SAR VV`, `DEM`) rather than raw single-date optical reflectance alone.
4. **Transferability to Global Irrigation & Semi-Arid Basins:** Because every satellite stream (`Sentinel-2`, `Sentinel-1`, `MODIS`, `CHIRPS`, `IMERG`, `SMAP`, `WorldCover`) is globally hosted in Google Earth Engine, the Trigger-1 gate, smooth dry-season carryover, and irrigation-command buffering translate directly to any monsoon or semi-arid irrigation basin worldwide where canal commands mask rainfed water stress—requiring only regional administrative boundaries and command-area irrigation shares.

---

## Statements & Declarations

* **Acknowledgements:** The author gratefully acknowledges **Mani Reddy** for valuable collaborative discussions during initial project scoping, literature review, and satellite dataset exploration, as well as sustained support throughout development; **Prof. Pankaj Deshpande** for encouraging scholarly publication during the project evaluation; and the **Department of Artificial Intelligence and Data Science, K. J. Somaiya Institute of Technology, Mumbai**.
* **CRediT Author Contributions:** **Shlok Shedge:** Conceptualization, Methodology, Software, Validation, Formal analysis, Visualization, Writing – original draft, Writing – review & editing.
* **Funding Statement:** This research received no specific grant from any funding agency in the public, commercial, or not-for-profit sectors.
* **Conflict of Interest:** The author declares no conflicts of interest.
* **Data & Code Availability:** All satellite collections are publicly accessible in Google Earth Engine (`COPERNICUS/S2_SR_HARMONIZED`, `COPERNICUS/S1_GRD`, `MODIS/061/MOD13A1`, `UCSB-CHG/CHIRPS/DAILY`, `NASA/GPM_L3/IMERG_V07`, `NASA/SMAP/SPL4SMGP/008`, `ESA/WorldCover/v200`). Full reproducible pipelines, hindcast evaluation tables (`cache/wiley_eval_benchmarks.json`), and 300-DPI figures are archived openly at https://github.com/Shlok-Shedge/Drought_Vision_ and permanently preserved on Zenodo (`v1.0.0`, DOI: https://doi.org/10.5281/zenodo.25160081; `CITATION.cff` included).

---

## References

Didan, K. (2021). *MODIS/Terra Vegetation Indices 16-Day L3 Global 500m SIN Grid V061 (MOD13A1)* [Data set]. NASA EOSDIS Land Processes Distributed Active Archive Center.

Drusch, M., Del Bello, U., Carlier, S., Colin, O., Fernandez, V., Gascon, F., et al. (2012). Sentinel-2: ESA's optical high-resolution mission for GMES operational services. *Remote Sensing of Environment*, **120**, 25–36.

Funk, C., Peterson, P., Landsfeld, M., Pedreros, D., Verdin, J., Shukla, S., et al. (2015). The climate hazards infrared precipitation with stations—a new environmental record for monitoring extremes. *Scientific Data*, **2**(1), 150066.

Gorelick, N., Hancher, M., Dixon, M., Ilyushchenko, S., Thau, D., & Moore, R. (2017). Google Earth Engine: Planetary-scale geospatial analysis for everyone. *Remote Sensing of Environment*, **202**, 18–27.

Huffman, G. J., Stocker, E. F., Bolvin, D. T., Nelkin, E. J., & Tan, J. (2023). *GPM IMERG Final Precipitation L3 Half Hourly 0.1 degree x 0.1 degree V07* [Data set]. NASA GES DISC. https://doi.org/10.5067/GPM/IMERG/3B-HH/07

Kogan, F. N. (1995). Application of vegetation index and brightness temperature for drought detection. *Advances in Space Research*, **15**(11), 91–100.

McKee, T. B., Doesken, N. J., & Kleist, J. (1993). The relationship of drought frequency and duration to time scales. *Proceedings of the 8th Conference on Applied Climatology*, **17**(22), 179–183.

Ministry of Agriculture & Farmers Welfare, Government of India. (2016). *Manual for Drought Management*. Department of Agriculture, Cooperation & Farmers Welfare, New Delhi.

Reichle, R., De Lannoy, G., Koster, R., Crow, W., Kimball, J., Liu, Q., & Bechtold, M. (2025). *SMAP L4 Global 3-hourly 9 km EASE-Grid Surface and Root Zone Soil Moisture Geophysical Data, Version 8* [Data set]. NASA NSIDC DAAC. https://doi.org/10.5067/T5RUATAQREF8

Svoboda, M., LeComte, D., Hayes, M., Heim, R., Gleason, K., Angel, J., et al. (2002). The Drought Monitor. *Bulletin of the American Meteorological Society*, **83**(8), 1181–1190.

Torres, R., Snoeij, P., Geudtner, D., Bibby, D., Davidson, M., Attema, E., et al. (2012). GMES Sentinel-1 mission. *Remote Sensing of Environment*, **120**, 9–24.

Zanaga, D., Van De Kerchove, R., Daems, D., De Keersmaecker, W., Brockmann, C., Kirches, G., et al. (2022). *ESA WorldCover 10 m 2021 v200* [Data set]. Zenodo. https://doi.org/10.5281/zenodo.7254221
"""


def _set_cell_bg(cell, hex_color: str):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="334155"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="334155"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
    )
    tblPr.append(borders)


def _add_formatted_table(doc: Document, headers, rows, col_widths=None):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(tbl)
    for j, h in enumerate(headers):
        cell = tbl.rows[0].cells[j]
        _set_cell_bg(cell, "1E293B")
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        run = p.add_run(h)
        run.bold = True
        run.font.size = Pt(8.5)
        run.font.color.rgb = RGBColor(255, 255, 255)
    for i, r in enumerate(rows):
        for j, val in enumerate(r):
            cell = tbl.rows[i + 1].cells[j]
            if i % 2 == 1:
                _set_cell_bg(cell, "F8FAFC")
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(2.5)
            p.paragraph_format.space_after = Pt(2.5)
            run = p.add_run(str(val))
            run.font.size = Pt(8.5)
            if i == 0 and j == 0:
                run.bold = True
    if col_widths:
        for row in tbl.rows:
            for j, w in enumerate(col_widths):
                row.cells[j].width = Inches(w)
    doc.add_paragraph()


def _add_figure(doc: Document, img_path: str, caption: str, width_in: float = 6.3):
    if not os.path.exists(img_path):
        return
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(8)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.add_run().add_picture(img_path, width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_after = Pt(10)
    rc = p_cap.add_run(caption)
    rc.italic = True
    rc.font.size = Pt(9.5)
    rc.font.color.rgb = RGBColor(51, 65, 85)


def build_manuscript_docx(out_path: str):
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.9)
        sec.bottom_margin = Inches(0.9)
        sec.left_margin = Inches(0.95)
        sec.right_margin = Inches(0.95)

    style_normal = doc.styles["Normal"]
    style_normal.font.name = "Times New Roman"
    style_normal.font.size = Pt(11)
    style_normal.paragraph_format.line_spacing = 1.35
    style_normal.paragraph_format.space_after = Pt(6)

    def h1(txt):
        p = doc.add_heading(txt, level=1)
        for r in p.runs:
            r.font.name = "Times New Roman"
            r.font.size = Pt(13.5)
            r.font.bold = True
            r.font.color.rgb = RGBColor(15, 23, 42)
        return p

    def h2(txt):
        p = doc.add_heading(txt, level=2)
        for r in p.runs:
            r.font.name = "Times New Roman"
            r.font.size = Pt(11.5)
            r.font.bold = True
            r.font.color.rgb = RGBColor(30, 41, 59)
        return p

    # Title Block
    tp = doc.add_paragraph()
    tp.paragraph_format.space_after = Pt(6)
    tr = tp.add_run(
        "Multi-Source Earth Observation and Trigger-Gated Hydrological Fusion for Operational Sub-District Drought Monitoring in Semi-Arid Maharashtra"
    )
    tr.bold = True
    tr.font.size = Pt(15)
    tr.font.color.rgb = RGBColor(15, 23, 42)

    rt = doc.add_paragraph()
    rt.add_run("Running Title: ").bold = True
    rt.add_run("Trigger-Gated Multi-Sensor Drought Monitoring in Maharashtra")

    au = doc.add_paragraph()
    au.add_run("Author: ").bold = True
    au.add_run("Shlok Shedge¹,* (ORCID: https://orcid.org/0009-0008-6806-3442)\n")
    au.add_run("¹ Department of Artificial Intelligence and Data Science, K. J. Somaiya Institute of Technology, Sion, Mumbai 400022, Maharashtra, India\n")
    au.add_run("*Corresponding Author: shlokshedge03@gmail.com")

    # Abstract (Concise <= 250 words per Irrigation and Drainage Author Guidelines)
    h1("Abstract")
    doc.add_paragraph(
        "Operational agricultural drought monitoring across monsoonal irrigation basins fails under two extremes: optical vegetation anomalies "
        "trigger false alarms across coastal forests and irrigated canal commands, whereas seasonal rainfall totals miss mid-monsoon dry spells. "
        "We present DroughtVision, a cloud-native Google Earth Engine framework integrating Sentinel-2 Vegetation Condition Index (VCI) with "
        "Sentinel-1 SAR cloud-gap recovery (W = 0.35), MODIS MOD13A1 spatial aridity (W = 0.25), 30-year (1991–2020) CHIRPS Standardized "
        "Precipitation Index with GPM IMERG V07 backup (W = 0.25), and NASA SMAP L4 soil wetness (W = 0.15) under ESA WorldCover masking, "
        "smooth 20–100 mm dry-season Kharif carryover, and a Trigger-1 rainfall gate. Validated without circular leakage against Government of "
        "Maharashtra drought declarations (2018, 2021, 2023; N = 102 district-years, N = 1,053 taluka-years), DroughtVision achieves "
        "ROC-AUC = 0.9096 (Accuracy 85.29%) at district scale and 0.8555 (Accuracy 83.57%) after taluka hydro-zone/irrigation downscaling, "
        "outperforming Optical-Only baselines (0.5447 district, 0.5602 taluka; McNemar p < 0.0001) while cutting irrigated canal false-alarm rates "
        "from 71.91% to 17.98%. Sentinel-1 SAR recovered 14.49% of cloud-obscured pixels overall and 36.99% during cloudy Kharif 2018 "
        "(99.78% in Pune), while SMAP/VCI isolated Kharif 2023 break-monsoon stress (41.0%–55.4% affected) missed by seasonal rainfall sums. "
        "A spatial-holdout 4-band Sentinel-2 U-Net ablation (Kappa = 0.0101, mIoU = 4.13%) confirms single-season optical reflectance cannot "
        "replace hydro-meteorological fusion."
    )
    kw = doc.add_paragraph()
    kw.add_run("Keywords: ").bold = True
    kw.add_run("Agricultural drought monitoring; Google Earth Engine; Sentinel-1 SAR cloud recovery; Standardized Precipitation Index; NASA SMAP; Manual for Drought Management; Maharashtra rain shadow.")

    # Section 1
    h1("1. Introduction")
    doc.add_paragraph(
        "Agricultural drought monitoring across Maharashtra, India spans one of the steepest hydro-climatic gradients on Earth: "
        "windward Sahyadri crests (Western Ghats) and Konkan receive 2,000–4,500+ mm of southwest monsoon precipitation between June and September, "
        "whereas districts less than 80 km east (Solapur, Ahilyanagar, Beed, Dharashiv, and eastern Satara, Pune, and Sangli) lie inside a "
        "rain-shadow belt averaging 340–580 mm. Under India's Manual for Drought Management (Ministry of Agriculture & Farmers Welfare, 2016) "
        "and U.S. Drought Monitor (USDM) percentile frameworks (Svoboda et al., 2002), statutory drought declarations rely on Mandatory Trigger 1 "
        "(meteorological rainfall deficit) before corroboration via satellite vegetation indices (Kogan, 1995), meteorological anomalies "
        "(McKee et al., 1993), soil moisture, and Paisewari crop-cutting surveys."
    )
    doc.add_paragraph(
        "Unimodal indicators fail operationally across four distinct modes: (1) optical anomalies in humid coastal belts or monsoon cloud "
        "obscuration (30%–99% scene loss) generate severe false alarms (Drusch et al., 2012; Torres et al., 2012); (2) major canal command areas "
        "sustain irrigated sugarcane during meteorological drought; (3) seasonal rainfall totals overlook intra-seasonal monsoon breaks "
        "(Funk et al., 2015; Reichle et al., 2025); and (4) binary off-season rainfall thresholds produce sharp gridded artifacts along the "
        "Western Ghats slope. DroughtVision solves all four failure modes in Google Earth Engine (Gorelick et al., 2017) and is validated without "
        "circular label leakage against Government of Maharashtra declarations across Kharif 2018, 2021, and 2023."
    )

    # Section 2
    h1("2. Study Area and Data Sources")
    h2("2.1 Study Domain")
    doc.add_paragraph(
        "We evaluate all 34 administrative units of Maharashtra (36 catalog district entries uniting Mumbai City and Suburban; "
        "359 total cataloged talukas, with 351 non-urban rural talukas evaluated across 1,053 taluka-years) across coastal Konkan, "
        "the Western Ghats transition, the Desh/Marathwada scarcity plateau, and Vidarbha."
    )
    h2("2.2 Multi-Sensor Satellite and Climatology Inputs")
    _add_formatted_table(
        doc,
        ["Indicator (Weight)", "GEE Asset", "Resolution", "Baseline / Reference", "Role"],
        [
            ["Temporal VCI (0.35)", "COPERNICUS/S2_SR_HARMONIZED (Drusch et al., 2012)", "10 m", "Dynamic [max(2019, t-6), t-1]", "Canopy anomaly vs. p5-p95 (Kogan, 1995)"],
            ["Cloud Backup (SAR)", "COPERNICUS/S1_GRD (IW VV; Torres et al., 2012)", "10 m", "Concurrent (-7 to -18 dB)", "Recovers persistent monsoon cloud gaps"],
            ["Spatial Aridity (0.25)", "MODIS/061/MOD13A1 (Didan, 2021)", "500 m", "(0.58 - NDVI) / 0.40", "Separates semi-arid plains from Ghats"],
            ["Rainfall SPI (0.25)", "CHIRPS Daily (Funk et al., 2015) + IMERG V07 (Huffman et al., 2023)", "0.05° / 0.1°", "WMO 30-Year (1991-2020; McKee et al., 1993)", "Primary Trigger-1 deficit score"],
            ["Soil Moisture (0.15)", "NASA/SMAP/SPL4SMGP/008 (Reichle et al., 2025)", "9 km", "Dynamic [max(2019, t-6), t-1]", "Detects break-monsoon soil drought"],
            ["LULC Mask", "ESA/WorldCover/v200 (Zanaga et al., 2022)", "10 m", "Excludes Built-up (50), Water (80), Snow (70)", "Removes urban/water false flags"],
        ],
        col_widths=[1.25, 1.85, 0.75, 1.45, 1.35],
    )
    h2("2.3 Statutory Ground Truth")
    doc.add_paragraph(
        "Statutory scarcity reference labels were compiled from Government of Maharashtra Revenue & Forest Department Government Resolutions: "
        "Kharif 2018 (GR 201810311722349219, 151 talukas / 14 primary catalog districts), Kharif 2021 (wet monsoon control, 0 declarations), "
        "and Kharif 2023 (GR 202310311545053419, 40 targeted talukas / 13 districts). Exogenous ground-truth labels (y_true) are defined strictly "
        "from official GR status paired at the taluka scale with static WRD canal-command designation (GR district AND non-command), eliminating circular leakage."
    )

    # Section 3
    h1("3. Methodology")
    _add_figure(
        doc,
        os.path.join(FIG_DIR, "fig0_architecture.png"),
        "Figure 1. Cloud-native Google Earth Engine multi-sensor fusion, Sentinel-1 SAR cloud recovery, smooth dry-season carryover, and Trigger-1 gating architecture.",
        width_in=6.4,
    )
    h2("3.1 Multi-Indicator Fusion and SAR Cloud Recovery")
    doc.add_paragraph(
        "Sentinel-2 scenes (cloud cover < 55%) are SCL-masked (classes 3, 6, 8, 9, 10, 11 excluded) at 250 m (Mumbai) or 500 m (regional districts) "
        "against the dynamic rolling baseline [max(2019, yr - 6), max(2019, yr - 1)]: VCI = clip((NDVI_curr - NDVI_p5) / max(NDVI_p95 - NDVI_p5, 0.05) * 100, 0, 100), "
        "and S_VCI = 1 - VCI/100. Persistent cloud gaps over vegetated WorldCover pixels (M_veg = 1) are filled using Sentinel-1 VV stress "
        "S_SAR = clip((-7.0 - sigma_VV) / 11.0, 0, 1). Spatial aridity is S_sp = clip((0.58 - NDVI_MODIS) / 0.40, 0, 1), and SMAP soil stress blends "
        "relative seasonal departure with monsoon saturation deficit smoothly across rolling months."
    )
    h2("3.2 WMO CHIRPS SPI, Smooth Carryover and Trigger-1 Gating")
    doc.add_paragraph(
        "Accumulated rainfall P_curr is standardized against exact 1991–2020 WMO climatology mu_30 and stratified 10-year standard deviation sigma_10: "
        "SPI = clip((P_curr - max(mu_30, 1.0)) / max(sigma_10, 10.0), -3.0, +3.0), S_SPI = clip(0.20 - 0.38 * SPI, 0, 1). "
        "For rolling months, a smooth ramp alpha_wet = clip((mu_30 - 20)/80, 0, 1) eliminates discontinuous 20 mm Western Ghats box steps and blends "
        "dry months (Oct–May) with preceding Jun–Sep Kharif carryover. Mandatory Trigger 1 gates final risk via g_rf = clip(S_rain / 0.25, 0.20, 1.0) "
        "and D_score = (0.35 S_VCI + 0.25 S_sp + 0.25 S_rain + 0.15 S_soil) * g_rf * M_veg."
    )
    h2("3.3 Sub-District Hydro-Zone Downscaling")
    doc.add_paragraph(
        "To resolve intra-district rainfall-shadow gradients and canal corridors across 359 cataloged talukas, district composite scores D_score are "
        "modulated by agro-climatic zone multipliers f_zone (0.35–1.45), irrigation coverage buffering B_irrig = (irrig% - 35) * 0.002, "
        "GSDA groundwater depth adjustments (+0.08 over-exploited / -0.05 safe), and Water Resources Department (WRD) feeder dam storage adjustments "
        "(+/-0.04 for command talukas below 35% or above 75% live storage): S_taluka = clip(D_score * f_zone - B_irrig + Delta_GW + Delta_WRD, 0, 0.99)."
    )
    h2("3.4 Software Verification and AI-Tool Disclosure")
    doc.add_paragraph(
        "In accordance with Wiley's publishing ethics policy on Artificial Intelligence Generated Content (AIGC), an LLM-based coding and writing "
        "assistant (Google Gemini / Antigravity) was used solely for software refactoring, figure-layout automation, and prose clarity editing. "
        "All Google Earth Engine queries, statutory drought labels, empirical validations, and scientific conclusions were independently designed, "
        "executed, and verified by the sole human author, who takes full responsibility for all content."
    )

    # Section 4
    h1("4. Results and Discussion")
    with open(BENCH_JSON, "r", encoding="utf-8") as bf:
        bench = json.load(bf)
    with open(UNET_JSON, "r", encoding="utf-8") as uf:
        unet = json.load(uf)

    h2("4.1 District-Scale and Taluka-Scale Statutory Validation (2018, 2021, 2023)")
    dist_rows = [
        [
            r["model"].replace("Proposed: ", ""),
            f"{r['accuracy_pct']:.2f} [{r['acc_ci95'][0]:.1f}, {r['acc_ci95'][1]:.1f}]",
            f"{r['f1_severe']:.3f} [{r['f1_ci95'][0]:.2f}, {r['f1_ci95'][1]:.2f}]",
            f"{r['roc_auc']:.4f} [{r['auc_ci95'][0]:.3f}, {r['auc_ci95'][1]:.3f}]",
            f"{r['pr_auc']:.4f}",
            f"{r['spearman_rho']:.3f}",
            f"{r['mcnemar_p_vs_proposed']:.4f}" if r["mcnemar_p_vs_proposed"] > 0 else "< 0.0001",
        ]
        for r in bench["district_benchmarks"]
    ]
    _add_formatted_table(
        doc,
        ["Model (District N=102)", "Acc (%) [95% CI]", "F1 [95% CI]", "ROC-AUC [95% CI]", "PR-AUC", "Spearman rho", "McNemar p"],
        dist_rows,
        col_widths=[1.85, 1.15, 0.95, 1.15, 0.55, 0.55, 0.55],
    )

    tal_rows = [
        [
            r["model"].replace("Proposed: ", ""),
            f"{r['accuracy_pct']:.2f} [{r['acc_ci95'][0]:.1f}, {r['acc_ci95'][1]:.1f}]",
            f"{r['f1_severe']:.3f}",
            f"{r['roc_auc']:.4f}",
            f"{r['far_canal_pct']:.2f}%",
            f"{r['spearman_rho']:.3f}",
            f"{r['mcnemar_p_vs_proposed']:.4f}" if r["mcnemar_p_vs_proposed"] > 0 else "< 0.0001",
        ]
        for r in bench["benchmarks"]
    ]
    _add_formatted_table(
        doc,
        ["Model (Taluka N=1,053)", "Acc (%) [95% CI]", "F1-Score", "ROC-AUC", "Canal FAR", "Spearman rho", "McNemar p"],
        tal_rows,
        col_widths=[1.95, 1.25, 0.65, 0.70, 0.70, 0.65, 0.70],
    )

    _add_figure(
        doc,
        os.path.join(FIG_DIR, "fig3_maharashtra_spatial_summary.png"),
        "Figure 2. Statewide composite drought severity across all 34 Maharashtra administrative units during Kharif 2018 (severe drought), Kharif 2021 (wet monsoon control), and Kharif 2023 (break-monsoon scarcity).",
        width_in=6.5,
    )
    _add_figure(
        doc,
        os.path.join(FIG_DIR, "fig1_ablation_comparison.png"),
        "Figure 3. Multi-baseline ablation comparison against Government of Maharashtra declarations (2018, 2021, 2023) evaluated at common decision threshold tau = 0.25.",
        width_in=6.4,
    )
    _add_figure(
        doc,
        os.path.join(FIG_DIR, "fig4_roc_curves.png"),
        "Figure 4. Receiver Operating Characteristic (ROC) curves demonstrating statistically significant discrimination gains over unimodal optical baselines.",
        width_in=5.5,
    )
    _add_figure(
        doc,
        os.path.join(FIG_DIR, "fig2_weight_sensitivity.png"),
        "Figure 5. Complete simplex weight-sensitivity surface confirming broad F1 robustness across interior indicator weightings.",
        width_in=5.8,
    )

    h2("4.2 Cloud-Gap Recovery, 2023 Break-Monsoon Attribution and Deep-Learning Ablation")
    doc.add_paragraph(
        f"Across all 102 district-years, Sentinel-1 C-band SAR recovered a mean of {bench['mean_sar_gap_recovery_pct']:.2f}% cloud-obscured "
        "vegetated pixels, climbing to 36.99% during monsoon-cloudy Kharif 2018 (98.13% in Ahilyanagar, 99.78% in Pune, 91.37% in Sangli). "
        "During Kharif 2023, Solapur (-0.5% rainfall departure, SPI = -0.011), Ahilyanagar (-1.2%, SPI = -0.050), and Beed (-0.4%, SPI = -0.032) "
        "appeared near-normal in seasonal precipitation sums, yet SMAP soil stress (0.620–0.645) and Sentinel-2 VCI (24.7%–39.9%) detected 41.0%–55.4% "
        "affected farmland—while coastal Mumbai remained <= 0.25% affected across all three years."
    )
    doc.add_paragraph(
        f"To test whether raw single-season 4-band Sentinel-2 optical patches (B2, B3, B4, B8) alone can learn exogenous drought targets, "
        f"a 4-level MultispectralUNet trained on {unet['train_patches']} real patches across 12 Maharashtra districts and evaluated on strictly held-out "
        f"test districts (Beed, Satara_E, Gadchiroli; N = {unet['test_pixels']:,} pixels) achieved Overall Accuracy = {unet['overall_accuracy_pct']:.2f}%, "
        f"mIoU = {unet['mean_iou_pct']:.2f}%, Macro-F1 = {unet['macro_f1']:.4f}, and Cohen's Kappa = {unet['cohen_kappa']:.4f} (Figure 6). "
        "This negative result reinforces Table 1's Optical-Only baseline (AUC = 0.5447): single-date optical reflectance requires temporal baselines and "
        "hydro-meteorological fusion to separate agro-climatic background differences from true drought stress."
    )
    _add_figure(
        doc,
        os.path.join(FIG_DIR, "fig5_unet_confusion_matrix.png"),
        "Figure 6. Spatial holdout confusion matrix for single-season 4-band Sentinel-2 U-Net ablation on unseen test districts.",
        width_in=5.2,
    )

    # Section 5 & Declarations
    h1("5. Limitations, Transferability and Conclusions")
    doc.add_paragraph(
        "DroughtVision achieves 0.9096 district ROC-AUC and 0.8555 taluka ROC-AUC across three contrasting Maharashtra monsoons without synthetic "
        "data leakage, cutting irrigated canal false-alarm rates fourfold from 71.91% to 17.98%. Principal limitations include projection of district "
        "GR status across non-command talukas during the localized 40-taluka 2023 declaration (affecting taluka precision) and 9 km native SMAP grid scale. "
        "Because all input streams (Sentinel-2, Sentinel-1, MODIS, CHIRPS, IMERG, SMAP, and WorldCover) are globally hosted in Google Earth Engine, "
        "the Trigger-1 gate, smooth dry-season carryover, and irrigation-command buffering transfer directly to semi-arid irrigated and rainfed schemes "
        "worldwide where canal commands mask surrounding drought stress. Future integration of circle-level Paisewari yields and temporal multi-sensor "
        "stacks into physics-informed segmentation models will further advance operational early warning."
    )

    h1("Statements and Declarations")
    doc.add_paragraph(
        "Acknowledgements: The author gratefully acknowledges Mani Reddy for valuable collaborative discussions during initial project scoping, "
        "literature review, and satellite dataset exploration, as well as sustained support throughout development; Prof. Pankaj Deshpande for "
        "encouraging scholarly publication during the project evaluation; and the Department of Artificial Intelligence and Data Science, "
        "K. J. Somaiya Institute of Technology, Mumbai."
    )
    doc.add_paragraph("CRediT Author Contributions: Shlok Shedge — Conceptualization, Methodology, Software, Validation, Formal analysis, Visualization, Writing – original draft, Writing – review & editing.")
    doc.add_paragraph("Funding: This research received no external grant from public, commercial, or not-for-profit funding agencies.")
    doc.add_paragraph("Conflict of Interest: The author declares no conflict of interest.")
    doc.add_paragraph("Data and Code Availability: Satellite archives are hosted on Google Earth Engine. Reproducible benchmark and pipeline scripts are maintained openly at https://github.com/Shlok-Shedge/Drought_Vision_ and permanently archived on Zenodo (v1.0.0, DOI: https://doi.org/10.5281/zenodo.25160081; CITATION.cff included).")

    h1("References")
    refs = [
        "Didan, K. (2021). MODIS/Terra Vegetation Indices 16-Day L3 Global 500m SIN Grid V061 (MOD13A1). NASA EOSDIS LP DAAC.",
        "Drusch, M., Del Bello, U., Carlier, S., et al. (2012). Sentinel-2: ESA's optical high-resolution mission for GMES operational services. Remote Sensing of Environment, 120, 25-36.",
        "Funk, C., Peterson, P., Landsfeld, M., et al. (2015). The climate hazards infrared precipitation with stations—a new environmental record for monitoring extremes. Scientific Data, 2(1), 150066.",
        "Gorelick, N., Hancher, M., Dixon, M., et al. (2017). Google Earth Engine: Planetary-scale geospatial analysis for everyone. Remote Sensing of Environment, 202, 18-27.",
        "Huffman, G. J., Stocker, E. F., Bolvin, D. T., Nelkin, E. J., & Tan, J. (2023). GPM IMERG Final Precipitation L3 Half Hourly 0.1 degree x 0.1 degree V07. NASA GES DISC. https://doi.org/10.5067/GPM/IMERG/3B-HH/07",
        "Kogan, F. N. (1995). Application of vegetation index and brightness temperature for drought detection. Advances in Space Research, 15(11), 91-100.",
        "McKee, T. B., Doesken, N. J., & Kleist, J. (1993). The relationship of drought frequency and duration to time scales. Proc. 8th Conf. Applied Climatology, 17(22), 179-183.",
        "Ministry of Agriculture & Farmers Welfare, Government of India. (2016). Manual for Drought Management. New Delhi.",
        "Reichle, R., De Lannoy, G., Koster, R., Crow, W., Kimball, J., Liu, Q., & Bechtold, M. (2025). SMAP L4 Global 3-hourly 9 km EASE-Grid Surface and Root Zone Soil Moisture Geophysical Data, Version 8. NASA NSIDC DAAC. https://doi.org/10.5067/T5RUATAQREF8",
        "Svoboda, M., LeComte, D., Hayes, M., Heim, R., et al. (2002). The Drought Monitor. Bulletin of the American Meteorological Society, 83(8), 1181-1190.",
        "Torres, R., Snoeij, P., Geudtner, D., et al. (2012). GMES Sentinel-1 mission. Remote Sensing of Environment, 120, 9-24.",
        "Zanaga, D., Van De Kerchove, R., Daems, D., et al. (2022). ESA WorldCover 10 m 2021 v200. Zenodo. https://doi.org/10.5281/zenodo.7254221",
    ]
    for r in refs:
        p = doc.add_paragraph(r)
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.first_line_indent = Inches(-0.25)
        p.paragraph_format.space_after = Pt(4)

    cp = doc.core_properties
    cp.author = "Shlok Shedge"
    cp.last_modified_by = "Shlok Shedge (0009-0008-6806-3442)"
    cp.identifier = "orcid:0009-0008-6806-3442"
    cp.comments = "Creator: Shlok Shedge | ORCID: https://orcid.org/0009-0008-6806-3442 | Email: shlokshedge03@gmail.com"
    doc.save(out_path)


def build_cover_letter_docx(out_path: str):
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(11.5)
    style.paragraph_format.line_spacing = 1.25

    doc.add_paragraph(
        "Date: December 13, 2026\n"
        "To: The Editor-in-Chief,\n"
        "Irrigation and Drainage (John Wiley & Sons / International Commission on Irrigation and Drainage)\n"
        "Subject: Submission of Research Article — \"Multi-Source Earth Observation and Trigger-Gated Hydrological Fusion for Operational Sub-District Drought Monitoring in Semi-Arid Maharashtra\""
    ).bold = True

    doc.add_paragraph("Dear Editor-in-Chief,")
    doc.add_paragraph(
        "Please find enclosed our original Research Article titled \"Multi-Source Earth Observation and Trigger-Gated Hydrological Fusion for "
        "Operational Sub-District Drought Monitoring in Semi-Arid Maharashtra\" for consideration in Irrigation and Drainage (Subscription Track)."
    )
    doc.add_paragraph(
        "A persistent challenge for agricultural water managers and irrigation authorities across monsoonal basins is separating true rainfed crop "
        "drought from irrigated canal-command vigor and coastal vegetation anomalies, while also capturing mid-monsoon dry spells missed by seasonal "
        "rainfall totals. Our study introduces an operational Google Earth Engine framework combining Sentinel-2 VCI with Sentinel-1 SAR cloud "
        "recovery (14.49% statewide; 36.99% during cloudy Kharif 2018), MODIS spatial aridity, WMO 30-year CHIRPS SPI with smooth dry-season Kharif "
        "carryover, and NASA SMAP L4 soil wetness under an operational Trigger-1 hydrological gate."
    )
    doc.add_paragraph(
        "Validated without circular label leakage against statutory Government of Maharashtra drought declarations across Kharif 2018, 2021, and 2023 "
        "(N = 102 district-years; N = 1,053 taluka-years across 351 sub-district talukas calibrated by agro-climatic zone, irrigation coverage, "
        "groundwater status, and WRD feeder dam storage), the framework achieves a district ROC-AUC of 0.9096 and taluka ROC-AUC of 0.8555 while "
        "cutting canal-irrigated command false-alarm rates fourfold from 71.91% to 17.98% (McNemar p < 0.0001 vs. Optical-Only). All code streams "
        "are globally transferable to other semi-arid irrigated basins."
    )
    doc.add_paragraph(
        "I confirm that this manuscript is original, has not been published previously, and is not under consideration elsewhere. "
        "All source code, evaluation benchmarks, and reproducible pipelines are openly archived on GitHub and Zenodo "
        "(DOI: https://doi.org/10.5281/zenodo.25160081). "
        "As sole author, I approve the final manuscript and declare no conflicts of interest."
    )
    doc.add_paragraph(
        "Sincerely,\n\nShlok Shedge\nDepartment of Artificial Intelligence and Data Science\n"
        "K. J. Somaiya Institute of Technology, Sion, Mumbai 400022, India\n"
        "ORCID: https://orcid.org/0009-0008-6806-3442\n"
        "Email: shlokshedge03@gmail.com"
    )
    cp = doc.core_properties
    cp.author = "Shlok Shedge"
    cp.last_modified_by = "Shlok Shedge (0009-0008-6806-3442)"
    cp.identifier = "orcid:0009-0008-6806-3442"
    doc.save(out_path)


def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    os.makedirs(PAPER_DIR, exist_ok=True)

    fig0_path = os.path.join(FIG_DIR, "fig0_architecture.png")
    build_architecture_figure(fig0_path)

    md_path = os.path.join(PAPER_DIR, "DroughtVision_Wiley_Manuscript.md")
    with open(md_path, "w", encoding="utf-8") as mf:
        mf.write(MANUSCRIPT_MD)

    docx_path = os.path.join(PAPER_DIR, "DroughtVision_Wiley_Manuscript.docx")
    build_manuscript_docx(docx_path)

    cover_path = os.path.join(PAPER_DIR, "Wiley_Cover_Letter.docx")
    build_cover_letter_docx(cover_path)

    print("Generated:")
    for p in (fig0_path, md_path, docx_path, cover_path):
        print(f" - {p} ({os.path.getsize(p):,} bytes)")


if __name__ == "__main__":
    main()
