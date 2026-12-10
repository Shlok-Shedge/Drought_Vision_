"""Generate 01_One_Page_Document (DOCX + PDF) and 07_Poster (PDF + PNG) matching KJSIT Somaiya PBL format."""

import base64
import json
import os
import subprocess
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parent
LOGOS_DIR = ROOT / "assets" / "somaiya_logos"
FIGS_DIR = ROOT / "paper_figures"
EDGE_EXE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

TEAM = [
    ("Shlok Shedge", "64", "shlok.shedge@somaiya.edu"),
    ("Mani Reddy", "51", "mani.reddy@somaiya.edu"),
    ("Drumil Rughani", "52", "drumil.r@somaiya.edu"),
]
GUIDE_NAME = "Prof. Ganesh Wadmare"
GROUP_NO = "16"
DEPT = "Department of Artificial Intelligence and Data Science"
COLLEGE = "K. J. Somaiya Institute of Technology"
ACADEMIC_YEAR = "2026–27"


def b64_img(path: Path) -> str:
    data = path.read_bytes()
    return f"data:image/png;base64,{base64.b64encode(data).decode('ascii')}"


def load_metrics() -> dict:
    bench = json.loads((ROOT / "cache" / "wiley_eval_benchmarks.json").read_text(encoding="utf-8"))
    unet = json.loads((ROOT / "cache" / "wiley_unet_eval.json").read_text(encoding="utf-8"))
    return {"bench": bench, "unet": unet}


def set_cell_shading(cell, hex_color: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def set_cell_margins(cell, top=55, bottom=55, left=85, right=85) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for k, v in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{k}")
        node.set(qn("w:w"), str(v))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_page_border(section, hex_color="9B1C1C") -> None:
    sectPr = section._sectPr
    pgBorders = OxmlElement("w:pgBorders")
    pgBorders.set(qn("w:offsetFrom"), "page")
    for edge in ("top", "left", "bottom", "right"):
        b = OxmlElement(f"w:{edge}")
        b.set(qn("w:val"), "single")
        b.set(qn("w:sz"), "8")
        b.set(qn("w:space"), "16")
        b.set(qn("w:color"), hex_color)
        pgBorders.append(b)
    sectPr.append(pgBorders)


def render_pdf_via_edge(html_path: Path, pdf_path: Path) -> None:
    cmd = [
        EDGE_EXE,
        "--headless",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        html_path.resolve().as_uri(),
    ]
    subprocess.run(cmd, check=True)


def render_png_via_edge(html_path: Path, png_path: Path, width_px: int, height_px: int) -> None:
    cmd = [
        EDGE_EXE,
        "--headless",
        "--disable-gpu",
        "--hide-scrollbars",
        f"--window-size={width_px},{height_px}",
        f"--screenshot={png_path}",
        html_path.resolve().as_uri(),
    ]
    subprocess.run(cmd, check=True)


def by_model(rows: list[dict], prefix: str) -> dict:
    for r in rows:
        if r["model"].startswith(prefix):
            return r
    raise KeyError(prefix)


def build_poster(metrics: dict) -> tuple[Path, Path]:
    out_dir = REPO_ROOT / "07_Poster"
    out_dir.mkdir(parents=True, exist_ok=True)
    bench = metrics["bench"]
    d_rows = bench["district_benchmarks"]
    t_rows = bench["benchmarks"]
    u_met = metrics["unet"]

    # Verified numeric formatting
    prop_d = by_model(d_rows, "Proposed: DroughtVision")
    eq_d = by_model(d_rows, "Ablation: Equal-Weight")
    ch_d = by_model(d_rows, "Baseline: Unimodal CHIRPS")
    md_d = by_model(d_rows, "Baseline: Unimodal MODIS")
    opt_d = by_model(d_rows, "Baseline: Optical Only")
    sar_pct = bench["mean_sar_gap_recovery_pct"]

    prop_t = by_model(t_rows, "Proposed + Taluka")
    eo_t = by_model(t_rows, "Proposed: DroughtVision")
    opt_t = by_model(t_rows, "Baseline: Optical Only")

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>DroughtVision AI - PBL Poster (Group 16)</title>
<style>
  @page {{ size: 395mm 559mm; margin: 0; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 395mm; height: 559mm;
    font-family: 'Segoe UI', 'Calibri', Arial, sans-serif;
    background: #ffffff;
    color: #1f2937;
    padding: 8mm 10mm 7mm 10mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  /* Top Somaiya Banner matching ThermoScope Poster */
  .header-row {{
    display: grid;
    grid-template-columns: 32mm 1fr 34mm;
    align-items: center;
    padding-bottom: 3.5mm;
    border-bottom: 1.2mm solid #9b1c1c;
    gap: 4mm;
  }}
  .header-left img {{ height: 24mm; width: auto; display: block; }}
  .header-right {{ text-align: right; }}
  .header-right img {{ height: 22mm; width: auto; display: inline-block; }}
  .header-center {{ text-align: center; }}
  .header-center .inst {{
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 20pt;
    font-weight: 800;
    color: #9b1c1c;
    letter-spacing: 0.6pt;
    text-transform: uppercase;
  }}
  .header-center .affil {{
    font-size: 9.5pt;
    color: #4b5563;
    margin-top: 0.8mm;
  }}
  .header-center .dept {{
    font-size: 13pt;
    font-weight: 700;
    color: #1f2937;
    margin-top: 1mm;
  }}

  /* Title Band */
  .title-band {{
    text-align: center;
    padding: 3.2mm 4mm 2.8mm 4mm;
    background: linear-gradient(180deg, #fff5f5 0%, #ffffff 100%);
    border-bottom: 0.5mm solid #e5e7eb;
    margin-top: 1.5mm;
  }}
  .title-band h1 {{
    font-size: 21pt;
    font-weight: 800;
    color: #7f1d1d;
    letter-spacing: 0.4pt;
    line-height: 1.15;
  }}
  .title-band .subtitle {{
    font-size: 11.2pt;
    font-style: italic;
    color: #374151;
    margin-top: 1.2mm;
  }}
  .title-band .meta {{
    font-size: 10.5pt;
    font-weight: 600;
    color: #111827;
    margin-top: 1.8mm;
  }}
  .title-band .meta span {{ color: #9b1c1c; font-weight: 700; }}

  /* Two-Column Grid matching ThermoScope Poster */
  .main-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 5.5mm;
    flex: 1;
    margin-top: 3mm;
  }}
  .col {{
    display: flex;
    flex-direction: column;
    gap: 3.2mm;
  }}

  /* Section Card with Crimson Header */
  .card {{
    border: 0.45mm solid #d1d5db;
    border-radius: 2mm;
    overflow: hidden;
    background: #ffffff;
  }}
  .card-hdr {{
    background: #9b1c1c;
    color: #ffffff;
    font-size: 11.5pt;
    font-weight: 700;
    padding: 1.5mm 3.5mm;
    letter-spacing: 0.3pt;
    text-transform: uppercase;
  }}
  .card-body {{
    padding: 3mm 3.6mm;
    font-size: 10.2pt;
    line-height: 1.42;
  }}
  p {{ margin-bottom: 1.8mm; text-align: justify; }}
  ul {{ padding-left: 4.8mm; margin: 1.2mm 0; }}
  li {{ margin-bottom: 1.3mm; }}

  /* 4 Red KPI Tiles (ThermoScope style) */
  .kpi-row {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 2.2mm;
    margin-top: 2mm;
  }}
  .kpi-box {{
    background: #fdf2f2;
    border: 0.45mm solid #fca5a5;
    border-radius: 1.8mm;
    padding: 1.8mm 1.5mm;
    text-align: center;
  }}
  .kpi-val {{
    font-size: 14.5pt;
    font-weight: 800;
    color: #9b1c1c;
    line-height: 1.1;
  }}
  .kpi-lbl {{
    font-size: 7.5pt;
    color: #374151;
    font-weight: 600;
    margin-top: 0.8mm;
    line-height: 1.15;
  }}

  /* Green Takeaway Callout Box */
  .green-callout {{
    background: #ecfdf5;
    border-left: 1.4mm solid #059669;
    border-top: 0.35mm solid #a7f3d0;
    border-right: 0.35mm solid #a7f3d0;
    border-bottom: 0.35mm solid #a7f3d0;
    padding: 2.5mm 3mm;
    font-size: 9.6pt;
    color: #064e3b;
    border-radius: 1.2mm;
    margin-top: 2.2mm;
  }}
  .green-callout strong {{ color: #047857; }}

  /* Figures */
  .fig-box {{
    text-align: center;
    margin-top: 1.8mm;
  }}
  .fig-box img {{
    max-width: 100%;
    height: auto;
    border: 0.3mm solid #e5e7eb;
    border-radius: 1mm;
  }}
  .fig-cap {{
    font-size: 8.3pt;
    color: #4b5563;
    font-style: italic;
    margin-top: 0.9mm;
    text-align: center;
  }}
  .fig-pair {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 2.6mm;
    margin-bottom: 2mm;
  }}

  /* Comparison Table */
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 8.7pt;
    margin-top: 2mm;
  }}
  th {{
    background: #9b1c1c;
    color: #ffffff;
    font-weight: 700;
    padding: 1.5mm 1.8mm;
    text-align: left;
    border: 0.3mm solid #7f1d1d;
  }}
  td {{
    padding: 1.3mm 1.8mm;
    border: 0.3mm solid #d1d5db;
  }}
  tr:nth-child(even) td {{ background: #f9fafb; }}
  tr.highlight td {{ background: #fef2f2; font-weight: 700; color: #7f1d1d; }}

  /* Formula bar */
  .eq-box {{
    background: #f8fafc;
    border: 0.35mm solid #cbd5e1;
    border-radius: 1.2mm;
    padding: 1.4mm 2.5mm;
    font-family: 'Cambria Math', Georgia, serif;
    font-size: 8.8pt;
    text-align: center;
    margin: 1.5mm 0;
    color: #0f172a;
  }}

  .ref-list {{
    font-size: 8.5pt;
    line-height: 1.38;
    color: #374151;
    padding-left: 4.5mm;
  }}
  .ref-list li {{ margin-bottom: 1mm; }}

  .footer-bar {{
    border-top: 0.6mm solid #9b1c1c;
    padding-top: 1.5mm;
    margin-top: 2mm;
    display: flex;
    justify-content: space-between;
    font-size: 8pt;
    color: #4b5563;
    font-weight: 600;
  }}
</style>
</head>
<body>

  <!-- Header -->
  <div class="header-row">
    <div class="header-left"><img src="{b64_img(LOGOS_DIR / 'somaiya_vidyavihar_crest.png')}" alt="Somaiya Vidyavihar"/></div>
    <div class="header-center">
      <div class="inst">K. J. Somaiya Institute of Technology</div>
      <div class="affil">An Autonomous Institute Permanently Affiliated to University of Mumbai &bull; Sion, Mumbai 400022</div>
      <div class="dept">{DEPT}</div>
    </div>
    <div class="header-right"><img src="{b64_img(LOGOS_DIR / 'somaiya_trust_clean.png')}" alt="Somaiya Trust"/></div>
  </div>

  <!-- Title Bar -->
  <div class="title-band">
    <h1>DROUGHTVISION AI — MULTI-SENSOR SATELLITE DROUGHT INTELLIGENCE</h1>
    <div class="subtitle">Cloud-Resilient Optical&ndash;SAR&ndash;Soil&ndash;Precipitation Fusion &amp; Taluka-Scale Downscaling Across Maharashtra</div>
    <div class="meta">
      <span>Authors:</span> Shlok Shedge (Roll No. 64) &nbsp;|&nbsp; Mani Reddy (Roll No. 51) &nbsp;|&nbsp; Drumil Rughani (Roll No. 52)
      &nbsp;&nbsp;&bull;&nbsp;&nbsp; <span>Guide:</span> {GUIDE_NAME} &nbsp;&nbsp;&bull;&nbsp;&nbsp; <span>Group No:</span> {GROUP_NO} &nbsp;&nbsp;&bull;&nbsp;&nbsp; <span>AY:</span> {ACADEMIC_YEAR}
    </div>
  </div>

  <!-- Two-Column Poster Body -->
  <div class="main-grid">
    <!-- LEFT COLUMN -->
    <div class="col">
      <div class="card">
        <div class="card-hdr">1. Abstract &amp; Key Indicators</div>
        <div class="card-body">
          <p>
            Monsoon drought assessment in Maharashtra frequently suffers from two operational bottlenecks: severe July&ndash;August cloud contamination that blinds optical Sentinel-2 sensors, and coarse district aggregation that masks acute taluka-level deficits alongside canal-irrigated corridors. <strong>DroughtVision AI</strong> implements a serverless Google Earth Engine (GEE) multi-sensor fusion pipeline combining seven Earth Observation streams (Sentinel-2 L2A, Sentinel-1 VV/VH SAR, MODIS MOD13A1, CHIRPS, GPM IMERG, NASA SMAP L4, and ESA WorldCover) against a dynamic rolling 5-year baseline (<em>t&minus;5</em> to <em>t&minus;1</em>), paired with leave-one-out regional rainfall-anomaly taluka downscaling and an interactive 3D Maharashtra Streamlit dashboard.
          </p>
          <div class="kpi-row">
            <div class="kpi-box"><div class="kpi-val">102 / 351</div><div class="kpi-lbl">District-Yrs &amp; Talukas Tested</div></div>
            <div class="kpi-box"><div class="kpi-val">{prop_d['roc_auc']:.3f}</div><div class="kpi-lbl">District ROC-AUC (Fusion)</div></div>
            <div class="kpi-box"><div class="kpi-val">{prop_d['accuracy_pct']:.1f}%</div><div class="kpi-lbl">District Accuracy vs GoM GR</div></div>
            <div class="kpi-box"><div class="kpi-val">{prop_t['far_canal_pct']:.1f}%</div><div class="kpi-lbl">Canal FAR (71.9% Optical)</div></div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-hdr">2. Background &amp; System Architecture</div>
        <div class="card-body">
          <ul>
            <li><strong>Optical Monsoon Blackout:</strong> Dense Kharif cloud cover causes optical VCI/NDVI pipelines to drop to <strong>{opt_d['accuracy_pct']:.2f}% accuracy</strong> ({opt_d['roc_auc']:.3f} ROC-AUC) against official declarations.</li>
            <li><strong>Shadow-Zone &amp; Canal Confounding:</strong> Static single-year thresholds confuse normal dry-season senescence in Western Ghats rainfall zones (e.g., Western vs. Eastern Satara) with true rain-fed agricultural stress.</li>
          </ul>
          <div class="fig-box">
            <img src="{b64_img(FIGS_DIR / 'fig0_architecture.png')}" style="max-height: 98mm;" alt="Architecture"/>
            <div class="fig-cap">Fig. 1: End-to-end 7-sensor GEE fusion, dynamic baseline, taluka downscaling, and interactive Streamlit pipeline.</div>
          </div>
          <div class="green-callout">
            <strong>Core Empirical Finding:</strong> Fusing C-band Sentinel-1 SAR (recovering up to <strong>99.78%</strong> clouded pixels in Pune 2018 and <strong>98.13%</strong> in Ahilyanagar 2018) with CHIRPS SPI, SMAP root-zone wetness, and taluka rainfall downscaling lifts district ROC-AUC from <strong>{opt_d['roc_auc']:.3f}</strong> to <strong>{prop_d['roc_auc']:.3f}</strong> (McNemar <em>p</em> &lt; 0.0001).
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-hdr">3. Objectives &amp; Hypotheses</div>
        <div class="card-body">
          <ul>
            <li><strong>Cloud-Resilient Multi-Sensor Fusion (H1):</strong> Combine 7 GEE data streams so July&ndash;August monsoon cloud cover no longer blinds agricultural monitoring (statistically outperforming optical-only VCI).</li>
            <li><strong>Taluka Downscaling &amp; Canal Filtering (H2):</strong> Disaggregate district scores across 351 rural talukas via leave-one-out rainfall anomalies to eliminate canal-irrigated false alarms.</li>
            <li><strong>Physics Fusion vs. Scratch U-Net (H3):</strong> Benchmark physically normalized multi-sensor indices against a local scratch 4-band U-Net trained on real Sentinel-2 patches.</li>
          </ul>
        </div>
      </div>

      <div class="card">
        <div class="card-hdr">4. Methodology &amp; Formulation</div>
        <div class="card-body">
          <ul>
            <li><strong>Dynamic Rolling Baseline:</strong> Automatically calibrates expected seasonal phenology over years <em>[t&minus;5, t&minus;1]</em> per target year <em>t</em>.</li>
            <li><strong>Cloud-Resilient Cropland Stress (S2 + S1 + MODIS):</strong> Cropland-masked (ESA WorldCover class 40) optical NDVI/NDMI fused with Sentinel-1 VH/VV cross-ratio and MODIS gap-fill.</li>
            <li><strong>Smooth Regime-Adaptive Scoring:</strong> Logistic rain transition over 20&ndash;100 mm eliminates hard spatial boundary cliffs, supplemented by Jun&ndash;Sep Kharif soil-moisture carryover.</li>
          </ul>
          <div class="eq-box">
            DSI = w<sub>veg</sub>&middot;S<sub>veg</sub> + w<sub>rain</sub>&middot;S<sub>SPI</sub> + w<sub>soil</sub>&middot;S<sub>SMAP</sub> + w<sub>dry</sub>&middot;S<sub>persist</sub> &nbsp;&nbsp;|&nbsp;&nbsp;
            &Delta;DSI<sub>taluka</sub> = &alpha;<sub>canal</sub> &middot; Clip(SPI<sub>ref</sub> &minus; SPI<sub>taluka</sub>)
          </div>
          <ul>
            <li><strong>Non-Circular Validation:</strong> Audited strictly against 102 district-years and 1,053 taluka-years of Government of Maharashtra Revenue &amp; Forest Department Gazette Notifications (Kharif 2018, 2021, 2023) with 1,000-replicate bootstrap CIs and McNemar tests.</li>
          </ul>
        </div>
      </div>

      <div class="card">
        <div class="card-hdr">5. Key References</div>
        <div class="card-body">
          <ol class="ref-list">
            <li>N. Gorelick et al., &ldquo;Google Earth Engine: Planetary-scale geospatial analysis for everyone,&rdquo; <em>Remote Sens. Environ.</em>, vol. 202, pp. 18&ndash;27, 2017.</li>
            <li>M. Drusch et al., &ldquo;Sentinel-2: ESA&rsquo;s Optical High-Resolution Mission,&rdquo; <em>Remote Sens. Environ.</em>, vol. 120, pp. 25&ndash;36, 2012.</li>
            <li>C. Funk et al., &ldquo;The climate hazards infrared precipitation with stations (CHIRPS),&rdquo; <em>Sci. Data</em>, vol. 2, 150066, 2015.</li>
            <li>D. Entekhabi et al., &ldquo;The Soil Moisture Active Passive (SMAP) mission,&rdquo; <em>Proc. IEEE</em>, vol. 98, no. 5, pp. 704&ndash;716, 2010.</li>
            <li>O. Ronneberger et al., &ldquo;U-Net: Convolutional Networks for Biomedical Image Segmentation,&rdquo; <em>MICCAI</em>, pp. 234&ndash;241, 2015.</li>
            <li>Gov. of Maharashtra, Relief &amp; Rehabilitation Dept., <em>Kharif Drought Declaration GRs</em> (2018 &amp; 2023).</li>
          </ol>
        </div>
      </div>
    </div>

    <!-- RIGHT COLUMN -->
    <div class="col">
      <div class="card">
        <div class="card-hdr">6. Experimental Results &amp; Validation</div>
        <div class="card-body">
          <div class="fig-pair">
            <div class="fig-box">
              <img src="{b64_img(FIGS_DIR / 'fig1_ablation_comparison.png')}" alt="Ablation"/>
              <div class="fig-cap">Fig. 2: District (N=102) &amp; Taluka (N=1,053) ablation accuracy &amp; F1.</div>
            </div>
            <div class="fig-box">
              <img src="{b64_img(FIGS_DIR / 'fig4_roc_curves.png')}" alt="ROC"/>
              <div class="fig-cap">Fig. 3: Multi-scale ROC curves against non-circular GoM GRs.</div>
            </div>
          </div>
          <div class="fig-box" style="margin-bottom: 2mm;">
            <img src="{b64_img(FIGS_DIR / 'fig3_maharashtra_spatial_summary.png')}" style="max-height: 44mm;" alt="Spatial"/>
            <div class="fig-cap">Fig. 4: Statewide spatial case-study trajectories &amp; July&ndash;Aug SAR gap recovery ({sar_pct:.2f}% mean).</div>
          </div>
          <div class="fig-pair">
            <div class="fig-box">
              <img src="{b64_img(FIGS_DIR / 'fig2_weight_sensitivity.png')}" alt="Sensitivity"/>
              <div class="fig-cap">Fig. 5: Fusion weight perturbation &amp; canal FAR.</div>
            </div>
            <div class="fig-box">
              <img src="{b64_img(FIGS_DIR / 'fig5_unet_confusion_matrix.png')}" alt="UNet CM"/>
              <div class="fig-cap">Fig. 6: Holdout U-Net confusion matrix (4.13% mIoU).</div>
            </div>
          </div>

          <table>
            <thead>
              <tr>
                <th>Configuration / Scale</th>
                <th>ROC-AUC [95% CI]</th>
                <th>Acc. (%)</th>
                <th>F1-Score</th>
                <th>Canal FAR / Note</th>
              </tr>
            </thead>
            <tbody>
              <tr class="highlight">
                <td>Proposed Fusion (District, N=102)</td>
                <td>{prop_d['roc_auc']:.4f} [{prop_d['auc_ci95'][0]:.3f}, {prop_d['auc_ci95'][1]:.3f}]</td>
                <td>{prop_d['accuracy_pct']:.2f}%</td>
                <td>{prop_d['f1_severe']:.4f}</td>
                <td>PR-AUC {prop_d['pr_auc']:.4f}</td>
              </tr>
              <tr>
                <td>Equal-Weight Baseline (District)</td>
                <td>{eq_d['roc_auc']:.4f}</td>
                <td>{eq_d['accuracy_pct']:.2f}%</td>
                <td>{eq_d['f1_severe']:.4f}</td>
                <td>McNemar <em>p</em> = {eq_d['mcnemar_p_vs_proposed']:.2f}</td>
              </tr>
              <tr>
                <td>CHIRPS Rainfall Only (District)</td>
                <td>{ch_d['roc_auc']:.4f}</td>
                <td>{ch_d['accuracy_pct']:.2f}%</td>
                <td>{ch_d['f1_severe']:.4f}</td>
                <td><em>p</em> = {ch_d['mcnemar_p_vs_proposed']:.4f}</td>
              </tr>
              <tr>
                <td>MODIS Vegetation Only (District)</td>
                <td>{md_d['roc_auc']:.4f}</td>
                <td>{md_d['accuracy_pct']:.2f}%</td>
                <td>{md_d['f1_severe']:.4f}</td>
                <td><em>p</em> = {md_d['mcnemar_p_vs_proposed']:.4f}</td>
              </tr>
              <tr>
                <td>Optical-Only Sentinel-2 (District)</td>
                <td>{opt_d['roc_auc']:.4f}</td>
                <td>{opt_d['accuracy_pct']:.2f}%</td>
                <td>{opt_d['f1_severe']:.4f}</td>
                <td><em>p</em> &lt; 0.0001 (cloud fail)</td>
              </tr>
              <tr class="highlight">
                <td>Taluka Downscaled (Taluka, N=1,053)</td>
                <td>{prop_t['roc_auc']:.4f} [{prop_t['auc_ci95'][0]:.3f}, {prop_t['auc_ci95'][1]:.3f}]</td>
                <td>{prop_t['accuracy_pct']:.2f}%</td>
                <td>{prop_t['f1_severe']:.4f}</td>
                <td><strong>{prop_t['far_canal_pct']:.2f}%</strong> (<em>p</em>={prop_t['mcnemar_p_vs_proposed']:.4f})</td>
              </tr>
              <tr>
                <td>Optical-Only (Taluka, N=1,053)</td>
                <td>{opt_t['roc_auc']:.4f}</td>
                <td>{opt_t['accuracy_pct']:.2f}%</td>
                <td>{opt_t['f1_severe']:.4f}</td>
                <td>{opt_t['far_canal_pct']:.2f}% (canal blind)</td>
              </tr>
              <tr>
                <td>Local 4-Band U-Net Holdout (3 dist.)</td>
                <td>mIoU {u_met['mean_iou_pct']:.2f}%</td>
                <td>{u_met['overall_accuracy_pct']:.2f}%</td>
                <td>{u_met['macro_f1']:.4f}</td>
                <td>Negative result (&kappa;={u_met['cohen_kappa']:.3f})</td>
              </tr>
            </tbody>
          </table>

          <ul style="margin-top: 2mm;">
            <li><strong>Interactive 3D Application:</strong> Built a Streamlit web dashboard featuring real 3&times;3 sub-district spatial relief, Taluka Comparison table (358 talukas), adaptive Light/Dark &amp; 4-palette accessible themes, and live on-demand GEE updates.</li>
            <li><strong>Negative-Result Audit on U-Net:</strong> Training a scratch 4-band U-Net on 12 real Sentinel-2 patches yielded <strong>{u_met['overall_accuracy_pct']:.2f}%</strong> holdout pixel accuracy (mIoU <strong>{u_met['mean_iou_pct']:.2f}%</strong>), confirming physically grounded multi-sensor GEE fusion far outperforms small-sample scratch CNNs.</li>
          </ul>
        </div>
      </div>

      <div class="card">
        <div class="card-hdr">7. Conclusion, Applications &amp; Future Scope</div>
        <div class="card-body">
          <ul>
            <li><strong>Conclusion:</strong> DroughtVision AI bridges meteorological, radar, soil-moisture, and optical satellite observations to produce cloud-resilient drought severity intelligence across 34 Maharashtra administrative units and 351 evaluated talukas, reaching <strong>0.9096</strong> district ROC-AUC and cutting irrigated-canal false alarms fourfold.</li>
            <li><strong>Applications:</strong> District Collectorate early-warning bulletins, PMFBY crop-insurance trigger verification, reservoir/canal allocation planning, and Gram Panchayat relief prioritization.</li>
            <li><strong>Future Work:</strong> Integrating sub-seasonal IMD/GPM rainfall forecasts, district groundwater piezometer records, and self-supervised geospatial foundation embeddings (e.g., Clay/Prithvi) in place of scratch U-Nets.</li>
          </ul>
        </div>
      </div>

      <div class="card">
        <div class="card-hdr">8. Acknowledgement</div>
        <div class="card-body">
          <p style="margin-bottom: 0;">
            This work was carried out as a Project Based Learning (PBL) Mini Project Lab-I in the {DEPT} at {COLLEGE}, Sion, Mumbai, under the supervision and guidance of <strong>{GUIDE_NAME}</strong>. We thank the ESA Copernicus programme, NASA/UCSB CHIRPS &amp; SMAP teams, Google Earth Engine, and the Government of Maharashtra Relief &amp; Rehabilitation Department for open datasets and public Gazette records.
          </p>
        </div>
      </div>
    </div>
  </div>

  <div class="footer-bar">
    <span>PBL Mini Project Lab-I &bull; Group No. {GROUP_NO} &bull; Dept. of AI&amp;DS, KJSIT Mumbai</span>
    <span>Contact: shlok.shedge@somaiya.edu &bull; ORCID: 0009-0008-6806-3442</span>
  </div>
</body>
</html>
"""
    html_path = out_dir / "_poster_src.html"
    pdf_path = out_dir / "DroughtVision_Poster.pdf"
    png_path = out_dir / "DroughtVision_Poster.png"
    html_path.write_text(html, encoding="utf-8")
    render_pdf_via_edge(html_path, pdf_path)
    # 395mm x 559mm at ~96 DPI = ~1493 x 2113 px
    render_png_via_edge(html_path, png_path, 1493, 2113)
    html_path.unlink(missing_ok=True)
    return pdf_path, png_path


def build_one_pager(metrics: dict) -> tuple[Path, Path]:
    out_dir = REPO_ROOT / "01_One_Page_Document"
    out_dir.mkdir(parents=True, exist_ok=True)
    bench = metrics["bench"]
    d_rows = bench["district_benchmarks"]
    t_rows = bench["benchmarks"]
    prop_d = by_model(d_rows, "Proposed: DroughtVision")
    opt_d = by_model(d_rows, "Baseline: Optical Only")
    prop_t = by_model(t_rows, "Proposed + Taluka")
    opt_t = by_model(t_rows, "Baseline: Optical Only")
    unet = metrics["unet"]

    # 1. Word DOCX strictly tuned to fit on 1 A4 page
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Inches(8.27)
    sec.page_height = Inches(11.69)
    sec.left_margin = Inches(0.55)
    sec.right_margin = Inches(0.55)
    sec.top_margin = Inches(0.45)
    sec.bottom_margin = Inches(0.45)
    set_page_border(sec, "9B1C1C")

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10)

    p_banner = doc.add_paragraph()
    p_banner.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_banner.paragraph_format.space_before = Pt(0)
    p_banner.paragraph_format.space_after = Pt(4)
    p_banner.add_run().add_picture(str(LOGOS_DIR / "kjsit_header_banner.png"), width=Inches(6.9))

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(2)
    p_title.paragraph_format.space_after = Pt(2)
    r = p_title.add_run("ONE-PAGE PROJECT SYNOPSIS — PBL MINI PROJECT LAB-I (AY 2026–27)")
    r.bold = True
    r.font.size = Pt(10.5)
    r.font.color.rgb = RGBColor(0x9B, 0x1C, 0x1C)

    p_proj = doc.add_paragraph()
    p_proj.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_proj.paragraph_format.space_after = Pt(4)
    r2 = p_proj.add_run(
        "DroughtVision AI: Multi-Sensor Earth Observation Fusion & Taluka-Scale Downscaling "
        "for Cloud-Resilient Drought Severity Index (DSI) Mapping in Maharashtra"
    )
    r2.bold = True
    r2.font.size = Pt(12)

    # Compact metadata table
    meta_tbl = doc.add_table(rows=2, cols=2)
    meta_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    meta_tbl.style = "Table Grid"
    meta_cells = [
        ("Department / Group", f"{DEPT} (Group No. {GROUP_NO})"),
        ("Project Guide", GUIDE_NAME),
        (
            "Group Members",
            "Shlok Shedge (Roll No. 64)  |  Mani Reddy (Roll No. 51)  |  Drumil Rughani (Roll No. 52)",
        ),
        ("Dataset Coverage", "34 Maharashtra Units, 351 Talukas (Kharif 2018, 2021, 2023 + Live GEE)"),
    ]
    for idx, (k, v) in enumerate(meta_cells):
        c = meta_tbl.rows[idx // 2].cells[idx % 2]
        set_cell_margins(c, 35, 35, 70, 70)
        set_cell_shading(c, "FDF2F2")
        p = c.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        rk = p.add_run(f"{k}: ")
        rk.bold = True
        rk.font.size = Pt(9.2)
        rk.font.color.rgb = RGBColor(0x9B, 0x1C, 0x1C)
        rv = p.add_run(v)
        rv.font.size = Pt(9.2)

    def add_hdr(txt: str):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        pBdr = OxmlElement("w:pBdr")
        bot = OxmlElement("w:bottom")
        bot.set(qn("w:val"), "single")
        bot.set(qn("w:sz"), "6")
        bot.set(qn("w:color"), "9B1C1C")
        pBdr.append(bot)
        p._p.get_or_add_pPr().append(pBdr)
        run = p.add_run(txt)
        run.bold = True
        run.font.size = Pt(10.5)
        run.font.color.rgb = RGBColor(0x9B, 0x1C, 0x1C)

    add_hdr("1. Problem Statement & Motivation")
    p1 = doc.add_paragraph(
        "Rain-fed agriculture across Maharashtra faces acute Kharif droughts, yet optical satellite monitoring (Sentinel-2 NDVI/VCI) "
        "breaks down under July–August monsoon cloud cover (39.22% district accuracy vs. Government of Maharashtra declarations) "
        "and overlooks taluka-level deficits masked by canal-irrigated belts. Static single-year thresholds also create false dry-season "
        "alerts across rainfall-shadow districts such as Satara, Pune, and Nashik."
    )
    p1.paragraph_format.space_after = Pt(2)

    add_hdr("2. Proposed Multi-Sensor Fusion & System Architecture")
    bullets = [
        ("7-Source GEE Cloud Fusion: ", "Combines Sentinel-2 L2A (10 m NDVI/NDMI), Sentinel-1 SAR (VV/VH radar cloud recovery), MODIS MOD13A1, CHIRPS precipitation SPI, GPM IMERG, NASA SMAP L4 root-zone soil wetness, and ESA WorldCover cropland masking (class 40)."),
        ("Dynamic Rolling Baseline & Physics Stabilization: ", "Automatically sets a 5-year reference window [t−5, t−1], uses continuous logistic blending (20–100 mm) instead of step cliffs, and carries Kharif (Jun–Sep) soil moisture into post-monsoon assessments."),
        ("Taluka LOO Anomaly Downscaling & Interactive 3D App: ", "Adjusts district EO DSI using taluka CHIRPS rainfall deviations across 358 cataloged talukas inside an accessible Streamlit 3D Relief & Analytics web dashboard (Google Earth Engine + cached instant playback)."),
    ]
    for b_bold, b_rest in bullets:
        bp = doc.add_paragraph(style="List Bullet")
        bp.paragraph_format.space_before = Pt(0)
        bp.paragraph_format.space_after = Pt(1.5)
        rb = bp.add_run(b_bold)
        rb.bold = True
        rb.font.size = Pt(9.5)
        rr = bp.add_run(b_rest)
        rr.font.size = Pt(9.5)

    add_hdr("3. Quantitative Validation vs. Official Maharashtra Declarations")
    res_tbl = doc.add_table(rows=5, cols=5)
    res_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    res_tbl.style = "Table Grid"
    headers = ["Method / Evaluation Scope", "Sample Size", "ROC-AUC", "Accuracy (%)", "F1 / Key Diagnostic"]
    rows_data = [
        ("Proposed 7-Sensor Fusion (District)", "N = 102 dist-yrs", f"{prop_d['roc_auc']:.4f}", f"{prop_d['accuracy_pct']:.2f}%", f"F1 = {prop_d['f1_severe']:.4f} | PR-AUC {prop_d['pr_auc']:.4f}"),
        ("Optical-Only Sentinel-2 (District)", "N = 102 dist-yrs", f"{opt_d['roc_auc']:.4f}", f"{opt_d['accuracy_pct']:.2f}%", f"F1 = {opt_d['f1_severe']:.4f} (McNemar p < 0.0001)"),
        ("Proposed + Taluka Downscaling", "N = 1,053 tal-yrs", f"{prop_t['roc_auc']:.4f}", f"{prop_t['accuracy_pct']:.2f}%", f"Canal FAR = {prop_t['far_canal_pct']:.2f}% (vs {opt_t['far_canal_pct']:.2f}% Optical)"),
        ("Local 4-Band U-Net Holdout (Negative)", "49,152 px (3 dist.)", f"mIoU {unet['mean_iou_pct']:.2f}%", f"{unet['overall_accuracy_pct']:.2f}%", f"Macro-F1 = {unet['macro_f1']:.4f} | Kappa = {unet['cohen_kappa']:.4f}"),
    ]
    for ci, h in enumerate(headers):
        c = res_tbl.rows[0].cells[ci]
        set_cell_shading(c, "9B1C1C")
        set_cell_margins(c, 35, 35, 60, 60)
        p = c.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        rh = p.add_run(h)
        rh.bold = True
        rh.font.size = Pt(8.8)
        rh.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for ri, rdata in enumerate(rows_data, 1):
        for ci, val in enumerate(rdata):
            c = res_tbl.rows[ri].cells[ci]
            set_cell_margins(c, 30, 30, 60, 60)
            if ri in (1, 3):
                set_cell_shading(c, "FEF2F2")
            p = c.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            rv = p.add_run(val)
            rv.font.size = Pt(8.7)
            if ri in (1, 3) and ci in (0, 2, 3):
                rv.bold = True

    add_hdr("4. Deliverables, Technology Stack & Impact")
    p4 = doc.add_paragraph(
        f"Implemented using Python 3.14, Google Earth Engine, PyTorch, Streamlit, Plotly, and ESA/NASA open feeds. "
        f"Mean monsoon Sentinel-1 SAR recovery reached {bench['mean_sar_gap_recovery_pct']:.2f}% statewide (up to 99.78% in Pune and 98.13% in Ahilyanagar 2018). "
        f"Provides Gram Panchayat and District Collectorates with transparent, non-circular early-warning maps."
    )
    p4.paragraph_format.space_after = Pt(2)

    p_sig = doc.add_paragraph()
    p_sig.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sig.paragraph_format.space_before = Pt(4)
    rs = p_sig.add_run(f"Group {GROUP_NO}: Shlok Shedge (64)  •  Mani Reddy (51)  •  Drumil Rughani (52)   |   Guide: {GUIDE_NAME}   |   KJSIT AI&DS")
    rs.bold = True
    rs.font.size = Pt(8.8)
    rs.font.color.rgb = RGBColor(0x37, 0x41, 0x51)

    docx_path = out_dir / "DroughtVision_One_Page_Document.docx"
    doc.save(docx_path)

    # 2. Exact crisp 1-page A4 PDF matching the DOCX cleanly via Edge
    onepage_html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"/>
<style>
  @page {{ size: A4 portrait; margin: 0; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 210mm;
    padding: 7.5mm 9.5mm;
    font-family: 'Times New Roman', Georgia, serif;
    color: #111827;
  }}
  .frame {{
    border: 0.65mm solid #9b1c1c;
    padding: 4.5mm 6mm;
    min-height: 280mm;
    display: flex; flex-direction: column; justify-content: space-between;
  }}
  .banner {{ text-align: center; border-bottom: 0.4mm solid #d1d5db; padding-bottom: 1.8mm; }}
  .banner img {{ width: 158mm; height: auto; }}
  .subhead {{ text-align: center; color: #9b1c1c; font-weight: 700; font-size: 10pt; margin-top: 1.8mm; letter-spacing: 0.4pt; }}
  h1 {{ text-align: center; font-size: 12pt; margin: 1.5mm 0 2.2mm 0; line-height: 1.22; }}
  .meta-grid {{
    display: grid; grid-template-columns: 1fr 1fr; border: 0.35mm solid #9ca3af; background: #fdf2f2;
    font-size: 8.8pt; margin-bottom: 2mm;
  }}
  .meta-grid div {{ padding: 1.3mm 2.2mm; border: 0.2mm solid #d1d5db; }}
  .meta-grid b {{ color: #9b1c1c; }}
  h2 {{
    color: #9b1c1c; font-size: 10pt; border-bottom: 0.4mm solid #9b1c1c;
    padding-bottom: 0.6mm; margin: 2mm 0 1.2mm 0; text-transform: uppercase;
  }}
  p {{ font-size: 9.2pt; line-height: 1.32; text-align: justify; margin-bottom: 1.3mm; }}
  ul {{ padding-left: 4.5mm; font-size: 9.1pt; line-height: 1.31; }}
  li {{ margin-bottom: 1mm; text-align: justify; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 8.3pt; margin-top: 1.2mm; }}
  th {{ background: #9b1c1c; color: #fff; padding: 1.2mm 1.5mm; text-align: left; border: 0.25mm solid #7f1d1d; }}
  td {{ padding: 1mm 1.5mm; border: 0.25mm solid #9ca3af; }}
  tr.hl td {{ background: #fef2f2; font-weight: 700; }}
  .fig-strip {{ text-align: center; margin: 1.5mm 0 1mm 0; display: flex; justify-content: center; gap: 4mm; }}
  .fig-strip img {{ height: 34mm; width: auto; border: 0.25mm solid #e5e7eb; }}
  .sig {{
    border-top: 0.4mm solid #9b1c1c; padding-top: 1.8mm; margin-top: 2mm;
    text-align: center; font-size: 8.6pt; font-weight: 700; color: #374151;
  }}
</style></head>
<body><div class="frame">
  <div>
    <div class="banner"><img src="{b64_img(LOGOS_DIR / 'kjsit_header_banner.png')}" alt="KJSIT"/></div>
    <div class="subhead">ONE-PAGE PROJECT SYNOPSIS &mdash; PBL MINI PROJECT LAB-I (AY {ACADEMIC_YEAR})</div>
    <h1>DroughtVision AI: Multi-Sensor Earth Observation Fusion &amp; Taluka-Scale Downscaling for Cloud-Resilient Drought Severity Index (DSI) Mapping</h1>
    <div class="meta-grid">
      <div><b>Department:</b> AI &amp; Data Science (Group No. {GROUP_NO})</div>
      <div><b>Guide:</b> {GUIDE_NAME}</div>
      <div><b>Members:</b> Shlok Shedge (64), Mani Reddy (51), Drumil Rughani (52)</div>
      <div><b>Validation Scale:</b> 34 Districts (N=102), 351 Talukas (N=1,053)</div>
    </div>

    <h2>1. Problem Statement &amp; Motivation</h2>
    <p>Monsoon drought monitoring across Maharashtra fails under July&ndash;August Sentinel-2 cloud contamination (optical-only VCI drops to {opt_d['accuracy_pct']:.2f}% accuracy against official Government of Maharashtra declarations), while district averages obscure intra-district rainfall heterogeneity and irrigated canal belts. DroughtVision AI delivers cloud-resilient, dynamic-baseline drought analytics from district relief to 358 Maharashtra talukas.</p>

    <h2>2. Multi-Sensor Fusion &amp; Pipeline Architecture</h2>
    <ul>
      <li><b>7-Sensor Serverless GEE Fusion:</b> Integrates Sentinel-2 L2A NDVI/NDMI (10 m cropland-masked via ESA WorldCover), Sentinel-1 VV/VH SAR backscatter recovery, MODIS MOD13A1, CHIRPS SPI, GPM IMERG, and NASA SMAP L4 root-zone soil wetness.</li>
      <li><b>Dynamic Rolling Baseline &amp; Continuous Transition:</b> Automatically calibrates baseline years <em>[t&minus;5, t&minus;1]</em>, applies smooth logistic weighting across 20&ndash;100 mm rainfall, and propagates June&ndash;September Kharif carryover into post-monsoon dry months.</li>
      <li><b>Taluka LOO Anomaly Downscaling &amp; 3D Web Platform:</b> Disaggregates district scores using leave-one-out taluka rainfall anomalies inside an interactive Streamlit 3D Relief &amp; Comparison dashboard.</li>
    </ul>

    <div class="fig-strip">
      <img src="{b64_img(FIGS_DIR / 'fig1_ablation_comparison.png')}" alt="Ablation Summary"/>
      <img src="{b64_img(FIGS_DIR / 'fig4_roc_curves.png')}" alt="ROC Curves"/>
    </div>

    <h2>3. Empirical Benchmark vs. Government of Maharashtra Gazette Records</h2>
    <table>
      <thead><tr><th>Configuration / Scale</th><th>Sample Size</th><th>ROC-AUC [95% CI]</th><th>Accuracy</th><th>F1 / Diagnostic</th></tr></thead>
      <tbody>
        <tr class="hl"><td>Proposed 7-Sensor Fusion (District)</td><td>N = 102 dist-yrs</td><td>{prop_d['roc_auc']:.4f} [{prop_d['auc_ci95'][0]:.3f}, {prop_d['auc_ci95'][1]:.3f}]</td><td>{prop_d['accuracy_pct']:.2f}%</td><td>F1 = {prop_d['f1_severe']:.4f} | PR-AUC {prop_d['pr_auc']:.4f}</td></tr>
        <tr><td>Optical-Only Sentinel-2 (District)</td><td>N = 102 dist-yrs</td><td>{opt_d['roc_auc']:.4f}</td><td>{opt_d['accuracy_pct']:.2f}%</td><td>F1 = {opt_d['f1_severe']:.4f} (McNemar p &lt; 0.0001)</td></tr>
        <tr class="hl"><td>Proposed + Taluka Downscaling</td><td>N = 1,053 tal-yrs</td><td>{prop_t['roc_auc']:.4f} [{prop_t['auc_ci95'][0]:.3f}, {prop_t['auc_ci95'][1]:.3f}]</td><td>{prop_t['accuracy_pct']:.2f}%</td><td>Canal FAR = {prop_t['far_canal_pct']:.2f}% (vs {opt_t['far_canal_pct']:.2f}% Opt.)</td></tr>
        <tr><td>Local 4-Band U-Net Holdout (Negative)</td><td>49,152 px (3 dist.)</td><td>mIoU {unet['mean_iou_pct']:.2f}%</td><td>{unet['overall_accuracy_pct']:.2f}%</td><td>Macro-F1 {unet['macro_f1']:.4f} (&kappa; = {unet['cohen_kappa']:.4f})</td></tr>
      </tbody>
    </table>

    <h2>4. Key Outcomes &amp; Impact</h2>
    <p>Achieved <b>{bench['mean_sar_gap_recovery_pct']:.2f}%</b> statewide Sentinel-1 SAR cloud recovery (reaching <b>99.78%</b> in Pune 2018 and <b>98.13%</b> in Ahilyanagar 2018), cut canal-irrigated false alarms fourfold (<b>{opt_t['far_canal_pct']:.2f}% &rarr; {prop_t['far_canal_pct']:.2f}%</b>), and empirically demonstrated why physics-guided GEE fusion outperforms small-sample scratch U-Net segmentation.</p>
  </div>
  <div class="sig">
    K. J. Somaiya Institute of Technology, Sion, Mumbai &bull; Group {GROUP_NO}: Shlok Shedge (64), Mani Reddy (51), Drumil Rughani (52) &bull; Guide: {GUIDE_NAME}
  </div>
</div></body></html>"""
    html_p = out_dir / "_onepage_src.html"
    pdf_path = out_dir / "DroughtVision_One_Page_Document.pdf"
    png_path = out_dir / "_onepage_preview.png"
    html_p.write_text(onepage_html, encoding="utf-8")
    render_pdf_via_edge(html_p, pdf_path)
    render_png_via_edge(html_p, png_path, 794, 1123)
    html_p.unlink(missing_ok=True)
    return docx_path, pdf_path


if __name__ == "__main__":
    m = load_metrics()
    p_pdf, p_png = build_poster(m)
    o_docx, o_pdf = build_one_pager(m)
    print("Poster PDF:", p_pdf, p_pdf.stat().st_size)
    print("Poster PNG:", p_png, p_png.stat().st_size)
    print("One-Pager DOCX:", o_docx, o_docx.stat().st_size)
    print("One-Pager PDF:", o_pdf, o_pdf.stat().st_size)
