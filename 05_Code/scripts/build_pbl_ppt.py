"""Build 04_PPT/DroughtVision_PBL_Presentation.pptx on the KJSIT Somaiya PPT template."""

import json
import shutil
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parent
SRC_PPTX = Path(r"C:\Users\User\Downloads\DroughtVision_AI_PBL_Presentation2.pptx")
OUT_DIR = REPO_ROOT / "04_PPT"
FIGS_DIR = ROOT / "paper_figures"


def by_model(rows: list[dict], prefix: str) -> dict:
    for r in rows:
        if r["model"].startswith(prefix):
            return r
    raise KeyError(prefix)


def set_text_preserve_style(shape, new_text: str, font_size_pt: float | None = None):
    tf = shape.text_frame
    # Capture styling from first existing run if present
    base_name, base_size, base_bold, base_italic, base_color = None, None, None, None, None
    for p in tf.paragraphs:
        for r in p.runs:
            base_name = r.font.name
            base_size = r.font.size
            base_bold = r.font.bold
            base_italic = r.font.italic
            try:
                if r.font.color and r.font.color.type is not None:
                    base_color = r.font.color.rgb
            except Exception:
                base_color = None
            break
        if base_size or base_name:
            break

    lines = new_text.split("\n")
    # Clear existing paragraphs cleanly by resetting text then applying lines
    first_p = tf.paragraphs[0]
    first_align = first_p.alignment
    tf.clear()
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = first_align
        r = p.add_run()
        r.text = line
        if base_name:
            r.font.name = base_name
        if font_size_pt is not None:
            r.font.size = Pt(font_size_pt)
        elif base_size:
            r.font.size = base_size
        if base_bold is not None:
            r.font.bold = base_bold
        if base_italic is not None:
            r.font.italic = base_italic
        if base_color is not None:
            r.font.color.rgb = base_color


def replace_picture_fit(slide, old_shape, img_path: Path, box=None):
    left, top, width, height = (
        (Inches(box[0]), Inches(box[1]), Inches(box[2]), Inches(box[3]))
        if box
        else (old_shape.left, old_shape.top, old_shape.width, old_shape.height)
    )
    sp = old_shape._element
    sp.getparent().remove(sp)

    with Image.open(img_path) as im:
        iw, ih = im.size
    box_ratio = float(width) / float(height)
    img_ratio = iw / ih
    if img_ratio > box_ratio:
        draw_w = width
        draw_h = int(width / img_ratio)
    else:
        draw_h = height
        draw_w = int(height * img_ratio)
    draw_l = int(left + (width - draw_w) / 2)
    draw_t = int(top + (height - draw_h) / 2)
    slide.shapes.add_picture(str(img_path), draw_l, draw_t, width=draw_w, height=draw_h)


def make_results_composite(out_path: Path):
    """Combine Fig 1 (Ablation) and Fig 4 (ROC) cleanly stacked for Slide 12."""
    f1 = Image.open(FIGS_DIR / "fig1_ablation_comparison.png").convert("RGB")
    f4 = Image.open(FIGS_DIR / "fig4_roc_curves.png").convert("RGB")
    w = 1400
    h1 = int(w * f1.height / f1.width)
    h4 = int(w * f4.height / f4.width)
    r1 = f1.resize((w, h1), Image.Resampling.LANCZOS)
    r4 = f4.resize((w, h4), Image.Resampling.LANCZOS)
    gap = 20
    canvas = Image.new("RGB", (w, h1 + h4 + gap), (255, 255, 255))
    canvas.paste(r1, (0, 0))
    canvas.paste(r4, (0, h1 + gap))
    canvas.save(out_path, quality=95)


def build_ppt() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bench = json.loads((ROOT / "cache" / "wiley_eval_benchmarks.json").read_text(encoding="utf-8"))
    unet = json.loads((ROOT / "cache" / "wiley_unet_eval.json").read_text(encoding="utf-8"))

    d_rows = bench["district_benchmarks"]
    t_rows = bench["benchmarks"]
    prop_d = by_model(d_rows, "Proposed: DroughtVision")
    opt_d = by_model(d_rows, "Baseline: Optical Only")
    prop_t = by_model(t_rows, "Proposed + Taluka")
    opt_t = by_model(t_rows, "Baseline: Optical Only")
    sar_pct = bench["mean_sar_gap_recovery_pct"]

    prs = Presentation(str(SRC_PPTX))

    # Update date stamp across all slides (28/09/2026 -> 10/12/2026)
    for slide in prs.slides:
        for sh in slide.shapes:
            if sh.has_text_frame and sh.text_frame.text.strip() == "28/09/2026":
                set_text_preserve_style(sh, "10/12/2026")

    # Slide 1: Cover
    s1 = prs.slides[0]
    set_text_preserve_style(
        s1.shapes[6],
        "“DroughtVision AI: Multi-Sensor Earth Observation Fusion &\nTaluka-Scale Downscaling for Drought Severity Mapping”",
        font_size_pt=20,
    )
    set_text_preserve_style(
        s1.shapes[7],
        "Domain: Artificial Intelligence  |  Multi-Sensor Fusion  |  Remote Sensing",
    )
    set_text_preserve_style(
        s1.shapes[9],
        "Shlok Shedge (Roll No 64)\nMani Reddy (Roll No 51)\nDrumil Rughani (Roll No 52)",
    )

    # Slide 6: Problem Statement
    s6 = prs.slides[5]
    set_text_preserve_style(
        s6.shapes[9],
        "Develop a cloud-resilient AI & multi-sensor Earth Observation system to map Drought Severity Index (DSI) across Maharashtra's 34 districts and 351 talukas. "
        "Fusing Sentinel-2, Sentinel-1 SAR, MODIS, CHIRPS, GPM IMERG, SMAP L4 & WorldCover against a rolling 5-year [t−5, t−1] baseline overcomes monsoon cloud blackout, "
        "eliminates canal false alarms via taluka downscaling, and benchmarks a local 4-band U-Net on interactive 3D visualizations.",
        font_size_pt=13,
    )
    set_text_preserve_style(
        s6.shapes[11],
        "Focus: non-circular validation against official Government of Maharashtra Kharif drought declarations across 102 district-years and 1,053 taluka-years.",
        font_size_pt=12.5,
    )

    # Slide 7: Objectives
    s7 = prs.slides[6]
    set_text_preserve_style(
        s7.shapes[7],
        "Primary Objective: Deliver cloud-proof multi-sensor drought intelligence and sub-district taluka prioritization across Maharashtra.",
        font_size_pt=13,
    )
    set_text_preserve_style(
        s7.shapes[11],
        "Ingest 7 GEE EO data streams\nDynamic [t−5, t−1] rolling baseline\nTrain & audit 4-band U-Net",
        font_size_pt=12,
    )
    set_text_preserve_style(
        s7.shapes[15],
        "S1 SAR cloud gap recovery\nSmooth 20–100 mm regime fusion\nTaluka LOO SPI downscaling",
        font_size_pt=12,
    )
    set_text_preserve_style(
        s7.shapes[19],
        "Audit 102 dist. & 1,053 tal. vs GoM\nVerify canal FAR cut via McNemar\nDeploy 3D Streamlit dashboard",
        font_size_pt=12,
    )

    # Slide 8: System Architecture
    s8 = prs.slides[7]
    set_text_preserve_style(
        s8.shapes[9],
        "1. Cloud Ingestion (GEE): Sentinel-2 L2A, Sentinel-1 VV/VH SAR, MODIS MOD13A1, CHIRPS, IMERG, SMAP L4 & WorldCover.\n"
        "2. Dynamic Baseline & Recovery: Rolling [t−5, t−1] normalization + SAR gap fill during July–Aug cloud cover.\n"
        "3. Physics Stabilization: Continuous logistic rain ramp (20–100 mm) + Jun–Sep Kharif carryover.\n"
        "4. Taluka Downscaling & UI: Leave-one-out SPI modulation across 358 talukas + interactive 3D Streamlit relief.",
        font_size_pt=11.5,
    )
    replace_picture_fit(s8, s8.shapes[10], FIGS_DIR / "fig0_architecture.png", box=(5.10, 1.88, 4.55, 3.25))

    # Slide 9: Tools, Technologies & Dataset
    s9 = prs.slides[8]
    set_text_preserve_style(
        s9.shapes[10],
        "Python 3.14\nVS Code\nGoogle Colab (T4 GPU)\nGoogle Earth Engine\nStreamlit & MS Edge PDF",
        font_size_pt=12,
    )
    set_text_preserve_style(
        s9.shapes[14],
        "PyTorch (4-band U-Net)\nearthengine-api\nNumPy, SciPy, scikit-learn\nPlotly, Custom HTML/SVG 3D\npython-docx, python-pptx",
        font_size_pt=12,
    )
    set_text_preserve_style(
        s9.shapes[18],
        "Sentinel-2 L2A & Sentinel-1 SAR\nMODIS MOD13A1 & ESA WorldCover\nCHIRPS Daily (0.05°) & GPM IMERG\nNASA SMAP L4 Root-Zone Soil\nGoM Drought Gazettes (2018/21/23)",
        font_size_pt=11.5,
    )

    # Slide 11: Expected Outcomes & Deliverables
    s11 = prs.slides[10]
    set_text_preserve_style(
        s11.shapes[9],
        f"District ROC-AUC = {prop_d['roc_auc']:.4f} ({prop_d['accuracy_pct']:.2f}% acc.) vs {opt_d['roc_auc']:.4f} Optical-Only\n"
        f"Taluka Downscaling ROC-AUC = {prop_t['roc_auc']:.4f} across 1,053 taluka-years\n"
        f"Canal false alarms cut fourfold: {opt_t['far_canal_pct']:.2f}% → {prop_t['far_canal_pct']:.2f}%\n"
        f"Statewide SAR cloud recovery: {sar_pct:.2f}% mean (99.78% Pune '18)\n"
        f"Holdout U-Net empirical audit: {unet['overall_accuracy_pct']:.2f}% acc., {unet['mean_iou_pct']:.2f}% mIoU",
        font_size_pt=11.5,
    )
    set_text_preserve_style(
        s11.shapes[12],
        "01. One-Page Synopsis (DOCX + PDF)\n"
        "02. Logbook Folder (GitHub Ready)\n"
        "03. Complete Somaiya PBL Report\n"
        "04. Updated Final Presentation PPT\n"
        "05. Full Code, Caches & Streamlit 3D App\n"
        "06. Wiley Research Paper & 07. Poster",
        font_size_pt=11.5,
    )

    # Slide 12: Results & Discussion (with composite Fig 1 + Fig 4!)
    s12 = prs.slides[11]
    comp_img = OUT_DIR / "_slide12_results_combo.png"
    make_results_composite(comp_img)
    replace_picture_fit(s12, s12.shapes[11], comp_img, box=(0.30, 1.85, 4.65, 3.28))
    set_text_preserve_style(s12.shapes[7], "Fig: (Top) Multi-Source Ablation vs GoM GRs; (Bottom) Multi-Scale ROC Curves", font_size_pt=8.5)
    set_text_preserve_style(
        s12.shapes[10],
        f"• District Validation (N=102): Proposed Fusion achieves {prop_d['accuracy_pct']:.2f}% acc. (ROC-AUC {prop_d['roc_auc']:.4f}, F1={prop_d['f1_severe']:.4f}) vs Optical-Only {opt_d['accuracy_pct']:.2f}% (p < 0.0001).\n"
        f"• Taluka Downscaling (N=1,053): LOO SPI lifts AUC to {prop_t['roc_auc']:.4f} and reduces canal FAR from {opt_t['far_canal_pct']:.2f}% to {prop_t['far_canal_pct']:.2f}% (p={prop_t['mcnemar_p_vs_proposed']:.4f}).\n"
        f"• Cloud Recovery: Sentinel-1 SAR restores {sar_pct:.2f}% mean pixels (98.13% Ahilyanagar, 99.78% Pune 2018).\n"
        f"• Scratch U-Net Holdout: {unet['overall_accuracy_pct']:.2f}% pixel acc. ({unet['mean_iou_pct']:.2f}% mIoU) proves GEE physics fusion far surpasses small-patch scratch CNNs.",
        font_size_pt=10.8,
    )

    # Slide 13: Conclusion & Future Work
    s13 = prs.slides[12]
    set_text_preserve_style(
        s13.shapes[9],
        f"• Integrated 7 cloud EO datasets in GEE with rolling [t−5, t−1] baselines and continuous logistic transitions.\n"
        f"• Validated non-circularly across 34 Maharashtra districts & 351 talukas ({prop_d['roc_auc']:.4f} dist. AUC; 4x lower canal FAR).\n"
        f"• Deployed an interactive Streamlit 3D Relief & Taluka dashboard cleanly passing AppTest regression checks.",
        font_size_pt=11.5,
    )
    set_text_preserve_style(
        s13.shapes[12],
        "• Couple IMD & GPM sub-seasonal rainfall forecasts with SMAP root-zone persistence.\n"
        "• Incorporate dynamic Water Resources Dept. daily reservoir release telemetry for irrigation priors.\n"
        "• Fine-tune pre-trained geospatial foundation models (Clay/Prithvi) instead of training CNNs from scratch.",
        font_size_pt=11.5,
    )

    # Slide 14: References
    s14 = prs.slides[13]
    set_text_preserve_style(
        s14.shapes[7],
        "1. N. Gorelick et al., “Google Earth Engine: Planetary-scale geospatial analysis,” Remote Sens. Environ., 2017.\n"
        "2. M. Drusch et al., “Sentinel-2: ESA’s Optical High-Resolution Mission,” Remote Sens. Environ., 2012.\n"
        "3. R. Torres et al., “GMES Sentinel-1 mission,” Remote Sens. Environ., 2012.\n"
        "4. C. Funk et al., “CHIRPS—A new environmental record for monitoring extremes,” Scientific Data, 2015.\n"
        "5. D. Entekhabi et al., “The Soil Moisture Active Passive (SMAP) Mission,” Proc. IEEE, 2010.\n"
        "6. M. Svoboda et al., “The Drought Monitor,” Bull. Amer. Meteorol. Soc., 2002.\n"
        "7. O. Ronneberger et al., “U-Net: Convolutional Networks for Image Segmentation,” MICCAI, 2015.\n"
        "8. Gov. of Maharashtra Relief & Rehabilitation Dept., Kharif Drought Gazette Notifications (2018 & 2023).",
        font_size_pt=10.5,
    )

    # Slide 15: Thank You
    s15 = prs.slides[14]
    set_text_preserve_style(
        s15.shapes[10],
        "Department of AI&DS, K. J. Somaiya Institute of Technology, Sion, Mumbai\n"
        "Lead Developer: shlok.shedge@somaiya.edu (ORCID: 0009-0008-6806-3442)\n"
        "Team Contacts: mani.reddy@somaiya.edu  |  drumil.r@somaiya.edu",
        font_size_pt=11,
    )

    out_path = OUT_DIR / "DroughtVision_PBL_Presentation.pptx"
    prs.save(str(out_path))
    comp_img.unlink(missing_ok=True)
    return out_path


if __name__ == "__main__":
    p = build_ppt()
    print("PPTX saved:", p, p.stat().st_size, "bytes")
