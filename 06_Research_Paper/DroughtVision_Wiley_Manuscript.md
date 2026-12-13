# Multi-Source Earth Observation and Trigger-Gated Hydrological Fusion for Operational Sub-District Drought Monitoring in Semi-Arid Maharashtra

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
