"""Generate 03_Report/DroughtVision_PBL_Report.docx matching ThermoScope/KJSIT PBL Report format."""

import json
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

PROJECT_TITLE = (
    "DroughtVision AI: Multi-Sensor Earth Observation Fusion & Taluka-Scale Downscaling "
    "for Drought Severity Mapping"
)
SUBTITLE = (
    "Cloud-Resilient Integration of Sentinel-2, Sentinel-1 SAR, MODIS, CHIRPS, GPM IMERG & SMAP L4 "
    "for District & Taluka Drought Intelligence Across Maharashtra"
)
TEAM = [
    ("Shlok Shedge", "64"),
    ("Mani Reddy", "51"),
    ("Drumil Rughani", "52"),
]
GUIDE_NAME = "Prof. Ganesh Wadmare"
GROUP_NO = "16"
DEPT = "Department of Artificial Intelligence and Data Science"
COLLEGE = "K J Somaiya Institute of Technology"
AFFIL = "An Autonomous Institute Permanently Affiliated to University of Mumbai."
YEAR_SPAN = "2026-27"
CRIMSON = RGBColor(0x9B, 0x1C, 0x1C)
NAVY = RGBColor(0x1E, 0x29, 0x3B)


def load_data() -> dict:
    bench = json.loads((ROOT / "cache" / "wiley_eval_benchmarks.json").read_text(encoding="utf-8"))
    unet = json.loads((ROOT / "cache" / "wiley_unet_eval.json").read_text(encoding="utf-8"))
    return {"bench": bench, "unet": unet}


def by_model(rows: list[dict], prefix: str) -> dict:
    for r in rows:
        if r["model"].startswith(prefix):
            return r
    raise KeyError(prefix)


def set_cell_shading(cell, hex_color: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def set_cell_margins(cell, top=60, bottom=60, left=100, right=100) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for k, v in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{k}")
        node.set(qn("w:w"), str(v))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def add_page_number_footer(section) -> None:
    section.different_first_page_header_footer = True
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p.add_run("K. J. Somaiya Institute of Technology  |  Department of AI&DS  |  Page ")
    r1.font.name = "Times New Roman"
    r1.font.size = Pt(9.5)
    r1.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    fldSimple = OxmlElement("w:fldSimple")
    fldSimple.set(qn("w:instr"), "PAGE")
    r_pg = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    rFonts = OxmlElement("w:rFonts")
    rFonts.set(qn("w:ascii"), "Times New Roman")
    rFonts.set(qn("w:hAnsi"), "Times New Roman")
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "19")
    rPr.append(rFonts)
    rPr.append(sz)
    r_pg.append(rPr)
    fldSimple.append(r_pg)
    p._p.append(fldSimple)


def add_styled_table(doc: Document, headers: list[str], rows: list[list[str]], col_widths: list[float] | None = None):
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Table Grid"
    for ci, h in enumerate(headers):
        c = tbl.rows[0].cells[ci]
        set_cell_shading(c, "9B1C1C")
        set_cell_margins(c, 70, 70, 95, 95)
        p = c.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(10)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for ri, rdata in enumerate(rows):
        bg = "FDF2F2" if ri % 2 == 1 else "FFFFFF"
        for ci, val in enumerate(rdata):
            c = tbl.rows[ri + 1].cells[ci]
            set_cell_shading(c, bg)
            set_cell_margins(c, 55, 55, 95, 95)
            p = c.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(val))
            r.font.name = "Times New Roman"
            r.font.size = Pt(9.5)
    if col_widths:
        for row in tbl.rows:
            for ci, w in enumerate(col_widths):
                row.cells[ci].width = Inches(w)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)
    return tbl


def add_figure(doc: Document, img_path: Path, caption: str, width_in: float = 5.9):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(str(img_path), width=Inches(width_in))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(0)
    cap.paragraph_format.space_after = Pt(8)
    rc = cap.add_run(caption)
    rc.italic = True
    rc.bold = True
    rc.font.name = "Times New Roman"
    rc.font.size = Pt(10)


def add_equation(doc: Document, eq_text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run(eq_text)
    r.italic = True
    r.bold = True
    r.font.name = "Cambria Math"
    r.font.size = Pt(11)


def add_h1(doc: Document, text: str, page_break: bool = True):
    if page_break:
        doc.add_page_break()
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    pBdr = OxmlElement("w:pBdr")
    bot = OxmlElement("w:bottom")
    bot.set(qn("w:val"), "single")
    bot.set(qn("w:sz"), "8")
    bot.set(qn("w:color"), "9B1C1C")
    pBdr.append(bot)
    p._p.get_or_add_pPr().append(pBdr)
    r = p.add_run(text)
    r.bold = True
    r.font.name = "Times New Roman"
    r.font.size = Pt(16)
    r.font.color.rgb = CRIMSON
    return p


def add_h2(doc: Document, text: str):
    p = doc.add_paragraph(style="Heading 2")
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    r.bold = True
    r.font.name = "Times New Roman"
    r.font.size = Pt(13)
    r.font.color.rgb = NAVY
    return p


def add_body(doc: Document, text: str, bold_prefix: str = ""):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.15
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
        rb.font.name = "Times New Roman"
        rb.font.size = Pt(12)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    return p


def add_bullet(doc: Document, bold_prefix: str, text: str):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.15
    rb = p.add_run(bold_prefix)
    rb.bold = True
    rb.font.name = "Times New Roman"
    rb.font.size = Pt(11.5)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(11.5)
    return p


def build_report(data: dict) -> Path:
    bench = data["bench"]
    d_rows = bench["district_benchmarks"]
    t_rows = bench["benchmarks"]
    unet = data["unet"]

    prop_d = by_model(d_rows, "Proposed: DroughtVision")
    eq_d = by_model(d_rows, "Ablation: Equal-Weight")
    ch_d = by_model(d_rows, "Baseline: Unimodal CHIRPS")
    md_d = by_model(d_rows, "Baseline: Unimodal MODIS")
    opt_d = by_model(d_rows, "Baseline: Optical Only")

    prop_t = by_model(t_rows, "Proposed + Taluka")
    eo_t = by_model(t_rows, "Proposed: DroughtVision")
    eq_t = by_model(t_rows, "Ablation: Equal-Weight")
    opt_t = by_model(t_rows, "Baseline: Optical Only")
    md_t = by_model(t_rows, "Baseline: Unimodal MODIS")
    ch_t = by_model(t_rows, "Baseline: Unimodal CHIRPS")
    sar_pct = bench["mean_sar_gap_recovery_pct"]
    ys = bench["yearly_summary"]

    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Inches(8.27)
    sec.page_height = Inches(11.69)
    sec.left_margin = Inches(1.0)
    sec.right_margin = Inches(1.0)
    sec.top_margin = Inches(0.9)
    sec.bottom_margin = Inches(0.9)
    add_page_number_footer(sec)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)

    # =========================================================================
    # PAGE 1: COVER PAGE (matching ThermoScope P00-P16)
    # =========================================================================
    def c_para(text="", bold=False, italic=False, size=12, after=6, before=0, color=None):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(before)
        p.paragraph_format.space_after = Pt(after)
        if text:
            r = p.add_run(text)
            r.bold = bold
            r.italic = italic
            r.font.name = "Times New Roman"
            r.font.size = Pt(size)
            if color:
                r.font.color.rgb = color
        return p

    c_para(COLLEGE, bold=True, size=20, after=5, color=CRIMSON)
    c_para(AFFIL, bold=True, size=12, after=14)
    c_para("A Project Based Learning (Minor Project Lab-I)", bold=True, size=12, after=6)
    c_para("Report On", bold=True, size=12, after=10)

    p_logo = doc.add_paragraph()
    p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_logo.paragraph_format.space_after = Pt(12)
    p_logo.add_run().add_picture(str(LOGOS_DIR / "somaiya_vidyavihar_crest.png"), width=Inches(1.15))

    c_para(f'“{PROJECT_TITLE}”', bold=True, size=16.5, after=6)
    c_para(SUBTITLE, italic=True, size=11, after=16)

    c_para("SUBMITTED BY", bold=True, size=12, after=8)
    for name, roll in TEAM:
        c_para(f"{name} -- (TY AI&DS Roll No. {roll})", bold=True, size=13, after=5)

    c_para(f"Group No. {GROUP_NO}", bold=True, size=12, before=6, after=16)
    c_para("Guide", bold=True, size=12, after=4)
    c_para(GUIDE_NAME, bold=True, size=14, after=12)
    c_para(DEPT, bold=True, size=14, after=10)
    c_para(YEAR_SPAN, bold=True, size=14, after=0)

    # =========================================================================
    # PAGE 2: CERTIFICATE PAGE (matching ThermoScope P18-P30 & Table 1)
    # =========================================================================
    doc.add_page_break()
    p_mu = doc.add_paragraph()
    p_mu.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_mu.paragraph_format.space_after = Pt(8)
    p_mu.add_run().add_picture(str(LOGOS_DIR / "mumbai_university_crest.png"), width=Inches(1.2))

    c_para(COLLEGE, bold=True, size=20, after=8, color=CRIMSON)
    c_para("UNIVERSITY OF MUMBAI", bold=True, size=13, after=8)
    c_para("CERTIFICATE", bold=True, size=14, after=14)

    p_cert = doc.add_paragraph()
    p_cert.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_cert.paragraph_format.line_spacing = 1.25
    p_cert.paragraph_format.space_after = Pt(12)
    for txt, is_b in [
        ("This is to certify that the project titled ", False),
        (f'“{PROJECT_TITLE}”', True),
        (
            " is completed under my supervision and guidance in partial fulfilment of the requirements of the course "
            "Project Based Learning - Minor Project Lab-I (Group No. 16), by the following students:",
            False,
        ),
    ]:
        rn = p_cert.add_run(txt)
        rn.bold = is_b
        rn.font.name = "Times New Roman"
        rn.font.size = Pt(12)

    for name, roll in TEAM:
        c_para(f"{name} -- (Roll No. {roll})", bold=True, size=13, after=5)

    p_cert2 = doc.add_paragraph()
    p_cert2.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_cert2.paragraph_format.line_spacing = 1.25
    p_cert2.paragraph_format.space_before = Pt(10)
    p_cert2.paragraph_format.space_after = Pt(36)
    rc2 = p_cert2.add_run(
        f"The course is a part of Semester V of the {DEPT} during the academic year 2026–2027. "
        "The said work has been assessed and is found to be satisfactory."
    )
    rc2.font.name = "Times New Roman"
    rc2.font.size = Pt(12)

    sig_tbl = doc.add_table(rows=1, cols=2)
    sig_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for ci, txt in enumerate([
        f"({GUIDE_NAME})\n(Internal Guide Name and Signature)",
        "(External Examiner Name and Signature)",
    ]):
        c = sig_tbl.rows[0].cells[ci]
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(txt)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(11)

    c_para("", after=28)
    c_para("College Seal", italic=True, size=11, after=0)

    # =========================================================================
    # PAGE 3: ACKNOWLEDGEMENT & FRONT MATTER
    # =========================================================================
    add_h1(doc, "ACKNOWLEDGEMENT", page_break=True)
    add_body(
        doc,
        f"We take this opportunity to express our sincere gratitude to our project guide, {GUIDE_NAME}, "
        f"in the {DEPT} at {COLLEGE}, for his consistent mentorship, constructive evaluation feedback, and encouragement throughout Project Based Learning – Minor Project Lab-I. "
        "We also thank the Head of Department and the faculty evaluation panel for guiding the transition from a preliminary proof-of-concept into an empirically audited statewide multi-sensor platform.",
    )
    add_body(
        doc,
        "We gratefully acknowledge the European Space Agency (Copernicus Sentinel-1 and Sentinel-2), NASA (SMAP L4 and GPM IMERG), MODIS Science Teams, UC Santa Barbara Climate Hazards Center (CHIRPS), Google Earth Engine, and the Government of Maharashtra Relief & Rehabilitation Department for open satellite datasets and public Gazette notifications.",
    )

    add_h1(doc, "TABLE OF CONTENTS", page_break=True)
    toc_rows = [
        ["1", "INTRODUCTION (Abstract, Background, Problem Statement, Motivation, Scope)", "Ch. 1"],
        ["2", "AIM & OBJECTIVE (Aim, Objectives, Hypotheses, Project Milestones)", "Ch. 2"],
        ["3", "LITERATURE SURVEY (Comparative Matrix, Algorithms, Research Gap)", "Ch. 3"],
        ["4", "SOCIAL IMPACT / EFFECT OF PROBLEM (Stakeholders & Policy Impact)", "Ch. 4"],
        ["5", "SYSTEM DESIGN (Architecture, Multi-Sensor Datasets, Fusion Modules)", "Ch. 5"],
        ["6", "FLOW CHART & MATHEMATICAL FORMULATION (Indices, Blending & LOO Downscaling)", "Ch. 6"],
        ["7", "SYSTEM IMPLEMENTATION (Stack, Cloud + U-Net Code, 3D Dashboard, Testing)", "Ch. 7"],
        ["8", "RESULTS AND ANALYSIS (District/Taluka Benchmarks, SAR Recovery, Negative U-Net)", "Ch. 8"],
        ["9", "CONCLUSION (Summary, Real-World Applications, Future Scope)", "Ch. 9"],
        ["10", "REFERENCES (Peer-Reviewed & Government Sources)", "Ch. 10"],
    ]
    add_styled_table(doc, ["Sr. No.", "Chapter / Content", "Section"], toc_rows, [0.8, 4.4, 0.9])

    add_h2(doc, "List of Figures")
    lof_rows = [
        ["Figure 5.1", "End-to-End Four-Layer Multi-Sensor Architecture of DroughtVision AI", "Ch. 5"],
        ["Figure 8.1", "District (N=102) and Taluka (N=1,053) Ablation Benchmark Comparison", "Ch. 8"],
        ["Figure 8.2", "Multi-Scale ROC Curves vs. Official Government of Maharashtra Declarations", "Ch. 8"],
        ["Figure 8.3", "Fusion Weight Sensitivity Perturbation & Canal False-Alarm Comparison", "Ch. 8"],
        ["Figure 8.4", "Statewide Spatial Hindcast Case Studies & Monsoon SAR Cloud-Gap Recovery", "Ch. 8"],
        ["Figure 8.5", "Held-Out Pixel Confusion Matrix for Local Scratch 4-Band U-Net Baseline", "Ch. 8"],
    ]
    add_styled_table(doc, ["Figure No.", "Caption", "Chapter"], lof_rows, [1.2, 4.1, 0.8])

    add_h2(doc, "List of Tables")
    lot_rows = [
        ["Table 1.1", "Official Drought Severity Categories (USDM-Aligned D0–D4 Taxonomy)", "Ch. 5"],
        ["Table 2.1", "10-Week PBL Project Milestones and Deliverables (Group No. 16)", "Ch. 2"],
        ["Table 3.1", "Comparative Literature Review of Remote-Sensing Drought Studies", "Ch. 3"],
        ["Table 3.2", "Comparison of Algorithmic Paradigms Evaluated in DroughtVision AI", "Ch. 3"],
        ["Table 4.1", "Stakeholder Pain Points and DroughtVision AI Operational Benefits", "Ch. 4"],
        ["Table 5.1", "Multi-Sensor Earth Observation Streams and Auxiliary Reference Catalog", "Ch. 5"],
        ["Table 7.1", "Software & Cloud Computing Stack", "Ch. 7"],
        ["Table 8.1", "Annual Statewide Hindcast Summary Across Evaluated Kharif Seasons", "Ch. 8"],
        ["Table 8.2", "District-Scale Ablation vs. GoM Gazette Declarations (N = 102)", "Ch. 8"],
        ["Table 8.3", "Taluka-Scale Downscaling & Canal False-Alarm Reduction (N = 1,053)", "Ch. 8"],
        ["Table 8.4", "Representative Case-Study District Diagnostics (Solapur, Ahilyanagar, Mumbai)", "Ch. 8"],
        ["Table 8.5", "Held-Out Local 4-Band U-Net Segmentation Audit (49,152 Real Sentinel-2 Pixels)", "Ch. 8"],
        ["Table 8.6", "Hypothesis Verification Summary", "Ch. 8"],
    ]
    add_styled_table(doc, ["Table No.", "Caption", "Chapter"], lot_rows, [1.2, 4.1, 0.8])

    add_h2(doc, "List of Abbreviations")
    abbr_rows = [
        ["CHIRPS", "Climate Hazards Group InfraRed Precipitation with Station Data"],
        ["DSI", "Drought Severity Index (Continuous 0–1 Operational Score)"],
        ["EO", "Earth Observation"],
        ["FAR", "False Alarm Rate (Canal-Irrigated False-Positive Fraction)"],
        ["GAUL", "FAO Global Administrative Unit Layers (Level-2 Districts)"],
        ["GEE", "Google Earth Engine"],
        ["GoM GR", "Government of Maharashtra Revenue & Forest Dept. Gazette Notification"],
        ["GPM IMERG", "Global Precipitation Measurement Integrated Multi-satellitE Retrievals"],
        ["LOO", "Leave-One-Out Regional Rainfall Anomaly Downscaling"],
        ["MODIS", "Moderate Resolution Imaging Spectroradiometer (MOD13A1)"],
        ["NDMI / NDVI", "Normalized Difference Moisture Index / Normalized Difference Vegetation Index"],
        ["ROC-AUC / PR-AUC", "Receiver Operating Characteristic / Precision-Recall Area Under Curve"],
        ["SAR", "Synthetic Aperture Radar (Sentinel-1 C-Band VV/VH Backscatter)"],
        ["SMAP L4", "NASA Soil Moisture Active Passive Level-4 Root-Zone Soil Moisture"],
        ["SPI", "Standardized Precipitation Index (30-Year Gamma/Z-Score Calibration)"],
        ["VCI", "Vegetation Condition Index"],
    ]
    add_styled_table(doc, ["Abbreviation", "Full Form"], abbr_rows, [1.8, 4.3])

    # =========================================================================
    # CHAPTER 1: INTRODUCTION
    # =========================================================================
    add_h1(doc, "1. INTRODUCTION", page_break=True)
    add_h2(doc, "1.1 Abstract")
    add_body(
        doc,
        "Monsoon agriculture in Maharashtra experiences recurrent rain-fed Kharif droughts, yet operational satellite monitoring suffers from two structural limitations: persistent July–August monsoon cloud cover blinds optical Sentinel-2 sensors, and coarse district aggregation masks acute localized deficits in rain-shadow belts and canal-irrigated talukas. "
        f"DroughtVision AI addresses both bottlenecks via a cloud-native Google Earth Engine (GEE) multi-sensor fusion pipeline integrating Sentinel-2 L2A (10 m optical NDVI/NDMI), Sentinel-1 C-band SAR (VV/VH radar gap recovery), MODIS MOD13A1, CHIRPS and GPM IMERG precipitation SPI, NASA SMAP L4 root-zone soil wetness, and ESA WorldCover cropland masking against a dynamic rolling 5-year baseline (t−5 to t−1).",
    )
    add_body(
        doc,
        f"Audited strictly against non-circular Government of Maharashtra Gazette declarations across all 34 agricultural/administrative districts (N = 102 district-years) and 351 evaluated talukas (N = 1,053 taluka-years) in Kharif 2018, 2021, and 2023, the proposed fusion model achieves {prop_d['roc_auc']:.4f} district ROC-AUC ({prop_d['accuracy_pct']:.2f}% accuracy, F1 = {prop_d['f1_severe']:.4f}) compared with {opt_d['roc_auc']:.4f} ROC-AUC ({opt_d['accuracy_pct']:.2f}% accuracy) for optical-only monitoring (McNemar p < 0.0001). At the taluka scale, leave-one-out rainfall downscaling lifts ROC-AUC to {prop_t['roc_auc']:.4f} and reduces canal-irrigated false alarms nearly fourfold from {opt_t['far_canal_pct']:.2f}% to {prop_t['far_canal_pct']:.2f}%.",
    )
    add_body(doc, "Drought Severity Index, Google Earth Engine, Multi-Sensor Fusion, Sentinel-1 SAR, CHIRPS SPI, SMAP L4, Taluka Downscaling, Maharashtra.", bold_prefix="Keywords: ")

    add_h2(doc, "1.2 Background")
    add_body(
        doc,
        "Over 80% of Maharashtra's cropped area depends on the southwest monsoon (June–September). Rain-shadow tracts across Solapur, Ahilyanagar, Beed, Dharashiv, and eastern Satara frequently sustain severe mid-season rainfall breaks (dry spells) even when cumulative annual totals look moderate. Official relief declarations historically rely on sparse taluka rain-gauge totals and manual Paisewari crop-cutting surveys that lag onset of vegetative wilt.",
    )

    add_h2(doc, "1.3 Problem Statement")
    add_body(
        doc,
        "Design and validate a scalable, transparent, and cloud-resilient geospatial decision-support platform that accurately quantifies agricultural and meteorological drought severity at both district and sub-district taluka scales across Maharashtra using open satellite archives, eliminating monsoon cloud blindness, dry-season baseline distortion, and irrigated-canal false alarms.",
    )

    add_h2(doc, "1.4 Motivation")
    add_bullet(doc, "Cloud Blackout in Optical Remote Sensing: ", "During peak Kharif sowing (July–August), optical Sentinel-2 pixels experience heavy cloud occlusion; pure VCI/NDVI pipelines collapse in accuracy.")
    add_bullet(doc, "Intra-District Rainfall Steep Gradients: ", "Districts straddling the Western Ghats and Deccan Plateau (e.g., Satara, Pune, Nashik) exhibit wet western catchments alongside semi-arid eastern talukas.")
    add_bullet(doc, "Empirical Honesty Over Unproven Deep Learning: ", "Rather than assuming small-sample CNN segmentation succeeds out-of-the-box, this project rigorously benchmarks both cloud physics fusion and a scratch 4-band U-Net on held-out real Sentinel-2 imagery.")

    add_h2(doc, "1.5 Scope of the Project")
    add_bullet(doc, "Spatial & Temporal Coverage: ", "All 34 Maharashtra administrative districts and 358 cataloged talukas (351 rural/semi-urban talukas evaluated), with live on-demand GEE analysis for arbitrary years/months using rolling [t−5, t−1] baselines.")
    add_bullet(doc, "Interactive Web Decision Tool: ", "Streamlit dashboard featuring an interactive 3D Maharashtra spatial relief globe/map with 3×3 intra-district spatial gradients, multi-palette light/dark UI, and taluka-level drill-down.")

    add_h2(doc, "1.6 Organisation of the Report")
    add_body(
        doc,
        "Chapter 2 defines the project aim, objectives, hypotheses, and 10-week schedule. Chapter 3 surveys prior satellite drought research. Chapter 4 outlines societal impact. Chapters 5–6 detail multi-sensor architecture and mathematical formulations. Chapter 7 documents software implementation and validation tests. Chapter 8 presents empirical ablation benchmarks and case studies, followed by Conclusions (Chapter 9) and References (Chapter 10).",
    )

    # =========================================================================
    # CHAPTER 2: AIM & OBJECTIVE
    # =========================================================================
    add_h1(doc, "2. AIM & OBJECTIVE", page_break=True)
    add_h2(doc, "2.1 Aim")
    add_body(
        doc,
        "To build and empirically validate a multi-sensor satellite drought intelligence system (DroughtVision AI) capable of cloud-resilient monitoring, taluka-level anomaly downscaling, and interactive 3D geospatial visualization across Maharashtra.",
    )
    add_h2(doc, "2.2 Objectives")
    add_bullet(doc, "1. Cloud-Resilient Multi-Sensor Fusion: ", "Integrate 7 GEE datasets (Sentinel-2, Sentinel-1 SAR, MODIS, CHIRPS, GPM IMERG, SMAP L4, ESA WorldCover) within an adaptive fusion index.")
    add_bullet(doc, "2. Dynamic Rolling Baseline & Regime Stability: ", "Replace static 2019/2020 reference windows with automatic [t−5, t−1] baselines, smooth logistic rain blending (20–100 mm), and Jun–Sep Kharif moisture carryover.")
    add_bullet(doc, "3. Sub-District Taluka Downscaling: ", "Disaggregate district signals to 351 rural talukas via leave-one-out CHIRPS SPI deviation scaling and irrigation-canal awareness.")
    add_bullet(doc, "4. Non-Circular Empirical Benchmarking: ", "Validate against official Government of Maharashtra Kharif declarations with 1,000-replicate bootstrap CIs and McNemar significance tests.")
    add_bullet(doc, "5. Scratch U-Net Baseline Audit & UI Delivery: ", "Evaluate a local 4-band Multispectral U-Net on real Sentinel-2 holdout patches and deploy an accessible Streamlit 3D Analytics dashboard.")

    add_h2(doc, "2.3 Hypotheses")
    add_bullet(doc, "H1 (Multi-Sensor Superiority): ", "Combining SAR, precipitation SPI, and SMAP soil wetness with optical VCI will statistically significantly outperform Optical-Only monitoring (McNemar p < 0.01).")
    add_bullet(doc, "H2 (Taluka Downscaling Efficacy): ", "Leave-one-out rainfall anomaly downscaling will improve taluka-level ROC-AUC while cutting canal-irrigated false alarms versus un-downscaled EO output.")
    add_bullet(doc, "H3 (Physics Fusion vs. Small-Patch Scratch CNN): ", "Without large-scale multi-year labeled pixel corpora, physics-guided EO index fusion will substantially outperform a scratch-trained 4-band U-Net on held-out districts.")

    add_h2(doc, "2.4 Project Milestones")
    m_rows = [
        ["Weeks 1–2", "Literature review, GEE API setup & GoM Gazette curation", "Cataloged 34 districts, 358 talukas & 2018/2021/2023 GR labels"],
        ["Weeks 3–4", "Optical + SAR + WorldCover GEE ingestion & cloud masking", "SAR gap recovery pipeline operational across monsoon months"],
        ["Weeks 5–6", "Dynamic rolling baseline, SMAP L4 & smooth SPI integration", "Stabilized dry-season & Western Ghats boundary behavior"],
        ["Weeks 7–8", "Taluka LOO downscaling & 4-band U-Net training on real patches", "Evaluated 102 district-yrs, 1,053 taluka-yrs & 49,152 holdout px"],
        ["Weeks 9–10", "3D Streamlit UI, accessibility theme overhaul, report & manuscript", "Verified AppTest pass, 300-DPI figures, Poster & PBL Repo"],
    ]
    add_styled_table(doc, ["Phase", "Activity", "Verified Deliverable"], m_rows, [1.2, 2.5, 2.4])

    # =========================================================================
    # CHAPTER 3: LITERATURE SURVEY
    # =========================================================================
    add_h1(doc, "3. LITERATURE SURVEY", page_break=True)
    lit_rows = [
        ["Gorelick et al. (2017)", "Cloud geospatial compute", "Google Earth Engine planetary platform", "Scalable cloud reductions; lacks domain drought calibration"],
        ["Drusch et al. (2012)", "Multispectral EO sensor", "Sentinel-2 10–20 m L2A optical mission", "Severe cloud occlusion during Indian Kharif peak"],
        ["Funk et al. (2015)", "Precipitation archive", "CHIRPS 0.05° quasi-global daily rain", "No root-zone soil retention or vegetation health sensing"],
        ["Entekhabi et al. (2010)", "Microwave soil moisture", "NASA SMAP L4 surface & root-zone flux", "Coarse 9 km resolution requires optical/rainfall fusion"],
        ["Ronneberger et al. (2015)", "Encoder-decoder CNN", "U-Net biomedical segmentation", "Data-hungry under domain shift across agro-climatic zones"],
        ["Svoboda et al. (2002)", "Operational drought classification", "U.S. Drought Monitor D0–D4 blending", "Manual expert blending; not automated for Indian talukas"],
    ]
    add_styled_table(doc, ["Study", "Focus", "Method / Dataset", "Research Gap Identified"], lit_rows, [1.3, 1.3, 1.7, 1.8])

    add_h2(doc, "3.1 Critical Insights")
    add_body(
        doc,
        "Existing literature treats optical vegetation indices (NDVI/VCI), meteorological precipitation (CHIRPS/SPI), and microwave soil moisture (SMAP) in isolation or evaluates only district averages. Furthermore, purely optical pipelines suffer catastrophic degradation during cloudy July–August windows unless reinforced with cloud-penetrating Sentinel-1 SAR backscatter and hydro-meteorological drivers.",
    )
    add_h2(doc, "3.2 Comparison of Algorithms Used")
    alg_rows = [
        ["Optical-Only VCI", "Single-modality index", "High 10 m spatial detail on clear days", "Collapses under monsoon clouds; 71.91% canal FAR"],
        ["CHIRPS SPI Unimodal", "Meteorological index", "Cloud-proof rain deficit tracking", "Ignores soil retention & irrigated buffering"],
        ["7-Sensor Adaptive Fusion", "Physics-guided composite", "Cloud-resilient, non-circular, 0.9096 AUC", "Relies on coarse SMAP/CHIRPS without downscaling"],
        ["Fusion + Taluka LOO", "Multi-scale downscaling", "Pinpoints taluka scarcity; 17.98% canal FAR", "Static irrigation prior needs periodic update"],
        ["Scratch 4-Band U-Net", "Deep semantic CNN", "Learned spatial context at 10 m resolution", "Fails under sparse sample shift (4.13% mIoU)"],
    ]
    add_styled_table(doc, ["Model", "Category", "Strengths", "Observed Weakness"], alg_rows, [1.4, 1.2, 1.8, 1.7])

    add_h2(doc, "3.3 Research Gap and Contribution")
    add_body(
        doc,
        "DroughtVision AI closes these gaps by unifying 7 cloud-hosted sensors with continuous logistic rainfall transitions, dynamic [t−5, t−1] baselines, leave-one-out taluka downscaling across 358 sub-district units, and transparent negative-result auditing of deep CNN segmentation under limited labels.",
    )

    # =========================================================================
    # CHAPTER 4: SOCIAL IMPACT / EFFECT OF PROBLEM
    # =========================================================================
    add_h1(doc, "4. SOCIAL IMPACT / EFFECT OF PROBLEM", page_break=True)
    add_h2(doc, "4.1 Agricultural Livelihoods & Rain-Fed Vulnerability")
    add_body(doc, "Delayed drought recognition leaves smallholders without timely contingency crop advisories or fodder subsidies during critical reproductive crop stages.")
    add_h2(doc, "4.2 Crop Insurance & Relief Governance")
    add_body(doc, "Objective satellite–weather corroboration strengthens Pradhan Mantri Fasal Bima Yojana (PMFBY) claim triggers and state relief fund allocation.")
    add_h2(doc, "4.3 Irrigation Equity & Canal Bias")
    add_body(doc, "Taluka downscaling prevents lush canal-fed strips from hiding severe distress in adjacent rain-fed dryland talukas within the same district.")
    add_h2(doc, "4.4 Water Resource Planning & Climate Resilience")
    add_body(doc, "Early detection of root-zone SMAP depletion enables reservoir rationing and tanker scheduling weeks before acute drinking-water scarcity develops.")

    stk_rows = [
        ["Smallholder Farmers", "Delayed relief & manual crop survey lag", "Timely taluka-level severity visibility (D0–D4)"],
        ["District Collectorates", "Clouded optical imagery & uniform alerts", "Cloud-proof SAR+SPI+SMAP scores & 3D relief map"],
        ["Irrigation & WRD", "False drought alarms along irrigated canals", "4x lower canal false-alarm rate (17.98% vs 71.91%)"],
        ["Insurance & Policy Makers", "Opaque heuristic indices without validation", "Non-circular GoM Gazette ROC-AUC & McNemar proofs"],
    ]
    add_styled_table(doc, ["Stakeholder", "Problem Without DroughtVision AI", "Operational Benefit"], stk_rows, [1.5, 2.2, 2.4])

    # =========================================================================
    # CHAPTER 5: SYSTEM DESIGN
    # =========================================================================
    add_h1(doc, "5. SYSTEM DESIGN", page_break=True)
    add_h2(doc, "5.1 System Architecture")
    add_body(
        doc,
        "DroughtVision AI follows a four-layer decoupled design isolating GEE cloud ingestion, multi-sensor physical normalization, sub-district downscaling / local inference, and interactive Streamlit presentation (Figure 5.1).",
    )
    add_figure(doc, FIGS_DIR / "fig0_architecture.png", "Figure 5.1: End-to-End Four-Layer Multi-Sensor Architecture of DroughtVision AI")

    add_h2(doc, "5.2 Dataset & Multi-Sensor Inventory")
    ds_rows = [
        ["Sentinel-2 L2A (S2_SR_HARMONIZED)", "Optical 10–20 m", "NDVI, NDMI & VCI over WorldCover croplands"],
        ["Sentinel-1 GRD (S1_GRD)", "C-band SAR 10 m", "VV/VH backscatter cross-ratio for cloud recovery"],
        ["MODIS MOD13A1 v061", "Optical 500 m", "16-day EVI/NDVI continuity for historical baseline"],
        ["CHIRPS Daily (v2.0)", "Rainfall 0.05°", "30-year SPI & rolling baseline precipitation deficit"],
        ["GPM IMERG V07", "Rainfall 0.1°", "Near-real-time monsoon onset & dry-spell validation"],
        ["NASA SMAP L4 (SPL4SMGP/008)", "Soil Moisture 9 km", "Root-zone moisture percentile wetness stress"],
        ["ESA WorldCover v200", "Land Cover 10 m", "Class-40 cropland masking (removes urban/forest bias)"],
        ["GoM Gazette Notifications", "Official Administrative", "Non-circular ground truth across 2018, 2021, 2023"],
    ]
    add_styled_table(doc, ["Dataset / Collection", "Resolution / Type", "Role in DroughtVision AI"], ds_rows, [2.2, 1.3, 2.6])

    add_h2(doc, "5.3 Dynamic Rolling Baseline & Smooth Physics Transitions")
    add_body(
        doc,
        "Unlike brittle fixed-year thresholds, `get_baseline_years(target_year)` automatically selects the preceding five years [target_year − 5, target_year − 1]. Furthermore, to prevent artificial rectangular cliffs in Western Ghats districts (such as western vs. eastern Satara), dry-regime blending transitions continuously via a logistic ramp across 20–100 mm rainfall while incorporating June–September Kharif carryover.",
    )

    add_h2(doc, "5.4 Classification Scheme & Module Design")
    cls_rows = [
        ["Normal (No Drought)", "DSI < 0.12", "Vegetation, rainfall & root-zone moisture within historical normal"],
        ["D0 – Abnormally Dry", "0.12 ≤ DSI < 0.25", "Early dry spell or mild rainfall shortfall; watch status"],
        ["D1 – Moderate Drought", "0.25 ≤ DSI < 0.40", "Sustained soil-moisture stress; contingency crop advisory"],
        ["D2 – Severe Drought", "0.40 ≤ DSI < 0.60", "Widespread canopy stress matching typical GoM trigger"],
        ["D3 – Extreme Drought", "0.60 ≤ DSI < 0.80", "Acute multi-sensor failure requiring emergency relief"],
        ["D4 – Exceptional Drought", "DSI ≥ 0.80", "Catastrophic multi-quarter crop and hydrological collapse"],
    ]
    add_styled_table(doc, ["Category", "DSI Threshold", "Operational Interpretation"], cls_rows, [1.8, 1.4, 2.9])

    # =========================================================================
    # CHAPTER 6: FLOW CHART & MATHEMATICAL FORMULATION
    # =========================================================================
    add_h1(doc, "6. FLOW CHART & MATHEMATICAL FORMULATION", page_break=True)
    add_h2(doc, "6.1 End-to-End Execution Pipeline")
    add_body(
        doc,
        "1) District & target period selection (no auto-run on dropdown change); 2) GEE cloud query computing rolling [t−5, t−1] baselines; 3) Cropland masking (WorldCover = 40); 4) Sentinel-1 SAR recovery where optical cloud fraction peaks; 5) Multi-sensor DSI & 3×3 spatial grid generation; 6) Taluka LOO downscaling across 358 talukas; 7) Caching and Streamlit rendering.",
    )
    add_h2(doc, "6.2 Spectral, Radar, Precipitation & Soil Indices")
    add_equation(doc, "NDVI = (B8 − B4) / (B8 + B4)     |     NDMI = (B8 − B11) / (B8 + B11)")
    add_equation(doc, "S_fusion = w_veg · S_veg(S2/S1/MODIS) + w_rain · S_SPI(CHIRPS/IMERG) + w_soil · S_SMAP + w_dry · S_persist")
    add_h2(doc, "6.3 Taluka Leave-One-Out Downscaling")
    add_body(
        doc,
        "Each district score is disaggregated to constituent talukas via leave-one-out regional CHIRPS SPI deviation modulation scaled by agro-climatic canal exposure:",
    )
    add_equation(doc, "DSI_taluka = Clip(DSI_district + α_canal · (SPI_district_LOO − SPI_taluka), 0, 1)")
    add_h2(doc, "6.4 Validation Metrics")
    add_body(
        doc,
        f"Binary GoM declaration alignment uses a common operational threshold (DSI ≥ {bench['common_threshold']}), reported with ROC-AUC, PR-AUC, F1-score, Spearman ρ, 1,000-replicate stratified bootstrap 95% confidence intervals, and paired McNemar chi-squared hypothesis testing.",
    )

    # =========================================================================
    # CHAPTER 7: SYSTEM IMPLEMENTATION
    # =========================================================================
    add_h1(doc, "7. SYSTEM IMPLEMENTATION", page_break=True)
    add_h2(doc, "7.1 Technology Stack")
    stack_rows = [
        ["Cloud Geospatial Engine", "Google Earth Engine (earthengine-api)", "Serverless multi-sensor reductions & dynamic baselines"],
        ["Application Framework", "Streamlit + Plotly + Custom HTML/SVG 3D", "Interactive dashboard, 3×3 spatial relief & dark/light palettes"],
        ["Deep Learning Ablation", "PyTorch (MultispectralUNet, 4-band)", "Holdout benchmarking on real 128×128 Sentinel-2 patches"],
        ["Statistical Benchmarking", "NumPy, SciPy, scikit-learn", "1,000-bootstrap CIs, McNemar exact tests & ROC curves"],
        ["Reproducibility", "JSON/CSV caches & Automated AppTest", "102 offline district hindcasts + UI regression suite"],
    ]
    add_styled_table(doc, ["Layer", "Technology", "Responsibility"], stack_rows, [1.5, 2.1, 2.5])

    add_h2(doc, "7.2 Dashboard Features")
    add_bullet(doc, "Interactive 3D Maharashtra Spatial Relief: ", "True data-driven Gaussian-clipped 3×3 spatial sub-district gradients reflecting actual rainfall-shadow transitions.")
    add_bullet(doc, "Explicit Execution Control & Clean Reloads: ", "Period selectors allow configuring year/month freely before clicking Run; browser reloads cleanly reset to home state.")
    add_bullet(doc, "Adaptive High-Contrast Theming: ", "Full CSS/Plotly Light & Dark modes across 4 selectable colorblind-friendly palettes.")

    add_h2(doc, "7.3 Testing & Verification Plan")
    test_rows = [
        ["T1", "GEE Band Consistency Test", "Handled 0-band optical tiles cleanly via SAR/MODIS fallback"],
        ["T2", "Streamlit AppTest Regression", "Verified zero uncaught exceptions across main_view & taluka_view"],
        ["T3", "Statewide Hindcast Audit", "Executed 102 live GEE evaluations (34 districts × 2018, 2021, 2023)"],
        ["T4", "Holdout U-Net Evaluation", "Evaluated 49,152 pixels on unseen Beed, Satara_E & Gadchiroli districts"],
    ]
    add_styled_table(doc, ["ID", "Verification Check", "Observed Result"], test_rows, [0.7, 2.2, 3.2])

    # =========================================================================
    # CHAPTER 8: RESULTS AND ANALYSIS
    # =========================================================================
    add_h1(doc, "8. RESULTS AND ANALYSIS", page_break=True)
    add_h2(doc, "8.1 Statewide Annual Hindcasts & SAR Cloud Recovery")
    add_body(
        doc,
        f"Across all 102 district-year evaluations in Kharif 2018, 2021, and 2023, Sentinel-1 SAR recovered an average of {sar_pct:.2f}% clouded optical observations statewide—peaking at {ys['2018']['mean_sar_gap_pct']:.2f}% in monsoon 2018 (reaching 99.78% in Pune and 98.13% in Ahilyanagar 2018).",
    )
    yr_rows = [
        [yr, str(ys[yr]["n_districts"]), f"{ys[yr]['mean_score']:.4f}", f"{ys[yr]['mean_sar_gap_pct']:.2f}%"]
        for yr in ["2018", "2021", "2023"]
    ]
    add_styled_table(doc, ["Kharif Year", "Districts Evaluated", "Mean Statewide DSI", "Mean SAR Cloud Recovery"], yr_rows, [1.2, 1.5, 1.7, 1.7])

    add_h2(doc, "8.2 District-Scale Ablation Benchmarks (N = 102)")
    add_figure(doc, FIGS_DIR / "fig1_ablation_comparison.png", "Figure 8.1: District (N=102) and Taluka (N=1,053) Ablation Benchmark Comparison")
    dist_tbl_rows = [
        [
            r["model"],
            f"{r['roc_auc']:.4f} [{r['auc_ci95'][0]:.3f}, {r['auc_ci95'][1]:.3f}]",
            f"{r['accuracy_pct']:.2f}%",
            f"{r['f1_severe']:.4f}",
            f"{r['pr_auc']:.4f}",
            f"{r['mcnemar_p_vs_proposed']:.4f}" if r["mcnemar_p_vs_proposed"] > 0 else "< 0.0001",
        ]
        for r in d_rows
    ]
    add_styled_table(doc, ["Configuration", "ROC-AUC [95% CI]", "Accuracy", "F1-Score", "PR-AUC", "McNemar p"], dist_tbl_rows, [2.0, 1.35, 0.7, 0.65, 0.65, 0.75])

    add_h2(doc, "8.3 Taluka Downscaling & Canal False-Alarm Reduction (N = 1,053)")
    add_figure(doc, FIGS_DIR / "fig4_roc_curves.png", "Figure 8.2: Multi-Scale ROC Curves vs. Official Government of Maharashtra Declarations")
    tal_tbl_rows = [
        [
            r["model"],
            f"{r['roc_auc']:.4f}",
            f"{r['accuracy_pct']:.2f}%",
            f"{r['f1_severe']:.4f}",
            f"{r['far_canal_pct']:.2f}%",
            f"{r['mcnemar_p_vs_proposed']:.4f}" if r["mcnemar_p_vs_proposed"] > 0 else "< 0.0001",
        ]
        for r in t_rows
    ]
    add_styled_table(doc, ["Configuration (Taluka N=1,053)", "ROC-AUC", "Accuracy", "F1-Score", "Canal FAR", "McNemar p"], tal_tbl_rows, [2.2, 0.75, 0.75, 0.7, 0.85, 0.85])

    add_h2(doc, "8.4 Sensitivity & Spatial Case Studies")
    add_figure(doc, FIGS_DIR / "fig2_weight_sensitivity.png", "Figure 8.3: Fusion Weight Sensitivity Perturbation & Canal False-Alarm Comparison")
    add_figure(doc, FIGS_DIR / "fig3_maharashtra_spatial_summary.png", "Figure 8.4: Statewide Spatial Hindcast Case Studies & Monsoon SAR Cloud-Gap Recovery")
    case_rows = [
        ["Solapur (Rain-Shadow)", "0.3139 (48.92%)", "0.0590 (0.0%)", "0.3268 (54.17%)"],
        ["Ahilyanagar (Semi-Arid)", "0.3595 (71.11%, SAR 98.13%)", "0.1074 (1.68%)", "0.3275 (55.38%, SMAP 0.6203)"],
        ["Mumbai (Coastal Non-Ag)", "0.0945 (0.23%)", "0.0899 (0.25%)", "0.0467 (0.10%)"],
    ]
    add_styled_table(doc, ["District Profile", "Kharif 2018 DSI (High-Risk %)", "Kharif 2021 DSI", "Kharif 2023 DSI"], case_rows, [1.6, 1.65, 1.25, 1.6])

    add_h2(doc, "8.5 Local Scratch 4-Band U-Net Holdout Audit (Negative Result)")
    add_figure(doc, FIGS_DIR / "fig5_unet_confusion_matrix.png", "Figure 8.5: Held-Out Pixel Confusion Matrix for Local Scratch 4-Band U-Net Baseline")
    unet_rows = [
        ["Train / Val / Held-Out Split", "48 aug train / 3 val / 3 held-out districts (Beed, Satara_E, Gadchiroli)"],
        ["Held-Out Evaluated Pixels", f"{unet['test_pixels']:,} pixels (best validation epoch {unet['best_epoch']})"],
        ["Overall Pixel Accuracy / mIoU", f"{unet['overall_accuracy_pct']:.2f}%  /  {unet['mean_iou_pct']:.2f}%"],
        ["Macro-F1 / Cohen's Kappa", f"{unet['macro_f1']:.4f}  /  {unet['cohen_kappa']:.4f}"],
    ]
    add_styled_table(doc, ["Evaluation Dimension", "Observed Empirical Outcome"], unet_rows, [2.2, 3.9])

    add_h2(doc, "8.6 Hypothesis Assessment & Limitations")
    hyp_rows = [
        ["H1 (Multi-Sensor vs Optical)", f"ROC-AUC {prop_d['roc_auc']:.4f} vs {opt_d['roc_auc']:.4f}, McNemar p < 0.0001", "Supported"],
        ["H2 (Taluka Downscaling)", f"Taluka AUC {prop_t['roc_auc']:.4f}, Canal FAR {prop_t['far_canal_pct']:.2f}% vs {opt_t['far_canal_pct']:.2f}%", "Supported"],
        ["H3 (Fusion vs Scratch U-Net)", f"Fusion 85.29% dist. acc vs U-Net {unet['overall_accuracy_pct']:.2f}% pixel acc ({unet['mean_iou_pct']:.2f}% mIoU)", "Supported"],
    ]
    add_styled_table(doc, ["Hypothesis", "Empirical Evidence", "Verdict"], hyp_rows, [1.7, 3.4, 1.0])
    add_body(
        doc,
        "Limitations: (1) Canal exposure relies on static Water Resources Department priors rather than dynamic weekly reservoir releases; (2) scratch-trained 4-band U-Net severely underfits minority D0–D4 pixels under small labeled-patch regimes.",
    )

    # =========================================================================
    # CHAPTER 9: CONCLUSION
    # =========================================================================
    add_h1(doc, "9. CONCLUSION", page_break=True)
    add_h2(doc, "9.1 Conclusion")
    add_body(
        doc,
        f"DroughtVision AI demonstrates that physically anchored multi-sensor fusion inside Google Earth Engine provides reliable, non-circular drought assessment across Maharashtra ({prop_d['roc_auc']:.4f} district ROC-AUC, {prop_d['accuracy_pct']:.2f}% accuracy across N = 102 district-years), overcoming severe July–August optical cloud blindness while cutting canal false alarms nearly fourfold via taluka rainfall downscaling across 351 evaluated talukas.",
    )
    add_h2(doc, "9.2 Applications")
    add_bullet(doc, "District Collectorate Bulletins: ", "Automated Kharif dry-spell screening prior to field Paisewari cutting surveys.")
    add_bullet(doc, "Crop Insurance Auditing (PMFBY): ", "Corroborating rainfall-deficit triggers using SMAP L4 root-zone moisture and SAR backscatter.")
    add_bullet(doc, "Gram Panchayat Tanker Planning: ", "Sub-district visibility into drought-prone eastern rain-shadow talukas.")
    add_h2(doc, "9.3 Future Scope")
    add_bullet(doc, "Sub-Seasonal Forecasting: ", "Couple IMD/GPM lead forecasts with SMAP depletion trajectories.")
    add_bullet(doc, "Geospatial Foundation Models: ", "Fine-tune pre-trained Earth Observation backbones (e.g., Clay/Prithvi) instead of training CNN decoders from scratch.")

    # =========================================================================
    # CHAPTER 10: REFERENCES
    # =========================================================================
    add_h1(doc, "10. REFERENCES", page_break=True)
    refs = [
        "[1] N. Gorelick, M. Hancher, M. Dixon, S. Ilyushchenko, D. Thau, and R. Moore, “Google Earth Engine: Planetary-scale geospatial analysis for everyone,” Remote Sensing of Environment, vol. 202, pp. 18–27, 2017.",
        "[2] M. Drusch et al., “Sentinel-2: ESA’s Optical High-Resolution Mission for GMES Operational Services,” Remote Sensing of Environment, vol. 120, pp. 25–36, 2012.",
        "[3] R. Torres et al., “GMES Sentinel-1 mission,” Remote Sensing of Environment, vol. 120, pp. 9–24, 2012.",
        "[4] C. Funk et al., “The climate hazards infrared precipitation with stations—a new environmental record for monitoring extremes,” Scientific Data, vol. 2, art. 150066, 2015.",
        "[5] G. J. Huffman et al., “NASA Global Precipitation Measurement (GPM) Integrated Multi-satellitE Retrievals for GPM (IMERG),” Algorithm Theoretical Basis Document, NASA, 2020.",
        "[6] D. Entekhabi et al., “The Soil Moisture Active Passive (SMAP) Mission,” Proceedings of the IEEE, vol. 98, no. 5, pp. 704–716, 2010.",
        "[7] D. Zanaga et al., “ESA WorldCover 10 m 2021 v200,” European Space Agency, 2022.",
        "[8] F. N. Kogan, “Remote sensing of weather impacts on vegetation in non-homogeneous areas,” Int. J. Remote Sensing, vol. 11, no. 8, pp. 1405–1419, 1990.",
        "[9] T. B. McKee, N. J. Doesken, and J. Kleist, “The relationship of drought frequency and duration to time scales,” Proc. 8th Conf. Applied Climatology, pp. 179–184, 1993.",
        "[10] M. Svoboda et al., “The Drought Monitor,” Bulletin of the American Meteorological Society, vol. 83, no. 8, pp. 1181–1190, 2002.",
        "[11] O. Ronneberger, P. Fischer, and T. Brox, “U-Net: Convolutional Networks for Biomedical Image Segmentation,” MICCAI, pp. 234–241, 2015.",
        "[12] Government of Maharashtra, Revenue and Forest Department (Relief & Rehabilitation), Kharif Drought Declaration Gazette Notifications (2018 & 2023).",
    ]
    for ref in refs:
        add_body(doc, ref)

    out_dir = REPO_ROOT / "03_Report"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "DroughtVision_PBL_Report.docx"
    doc.save(out_path)
    return out_path


if __name__ == "__main__":
    p = build_report(load_data())
    print("Report DOCX saved:", p, p.stat().st_size, "bytes")
