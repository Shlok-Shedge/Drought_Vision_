# DroughtVision AI — PBL Mini Project Lab-I Submission (Group No. 16)

[![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25160081-007ec6?logo=zenodo&logoColor=white)](https://doi.org/10.5281/zenodo.25160081)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0008--6806--3442-A6CE39?logo=orcid&logoColor=white)](https://orcid.org/0009-0008-6806-3442)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

> **Archival Zenodo Release (`v1.0.0`):** `https://doi.org/10.5281/zenodo.25160081` · See [`CITATION.cff`](CITATION.cff) and [`NOTICE`](NOTICE) for citation & authorship attribution.

**Department of Artificial Intelligence and Data Science**  
**K. J. Somaiya Institute of Technology, Sion, Mumbai 400022**  
*(An Autonomous Institute Permanently Affiliated to University of Mumbai • AY 2026–27)*

| Role | Name | Roll No. / Contact |
|---|---|---|
| **Lead Student & System Architect** | Shlok Shedge | Roll No. 64 (`shlok.shedge@somaiya.edu` • [ORCID](https://orcid.org/0009-0008-6806-3442)) |
| **Team Member** | Mani Reddy | Roll No. 51 (`mani.reddy@somaiya.edu`) |
| **Team Member** | Drumil Rughani | Roll No. 52 (`drumil.r@somaiya.edu`) |
| **Project Guide** | Prof. Ganesh Wadmare | Department of AI&DS |

---

## Repository Index (All 7 PBL Submission Deliverables)

| # | Requirement | Folder / Artifact |
|---|---|---|
| **1)** | **One-Page Document** | [`01_One_Page_Document/DroughtVision_One_Page_Document.pdf`](01_One_Page_Document/DroughtVision_One_Page_Document.pdf) & [`.docx`](01_One_Page_Document/DroughtVision_One_Page_Document.docx) |
| **2)** | **Scan Copy of Logbook** | [`02_Logbook/LogBook.pdf`](02_Logbook/LogBook.pdf) |
| **3)** | **Project Report** | [`03_Report/DroughtVision_PBL_Report.docx`](03_Report/DroughtVision_PBL_Report.docx) |
| **4)** | **Presentation PPT** | [`04_PPT/DroughtVision_PBL_Presentation.pptx`](04_PPT/DroughtVision_PBL_Presentation.pptx) |
| **5)** | **Code & Datasets** | [`05_Code/`](05_Code/) (`app_modern.py`, `src/`, `scripts/`, `models/`, `cache/`, `colab/`, `assets/`) |
| **6)** | **Research Paper** | [`06_Research_Paper/DroughtVision_Wiley_Manuscript.docx`](06_Research_Paper/DroughtVision_Wiley_Manuscript.docx) & [`.md`](06_Research_Paper/DroughtVision_Wiley_Manuscript.md) |
| **7)** | **Poster** | [`07_Poster/DroughtVision_Poster.pdf`](07_Poster/DroughtVision_Poster.pdf) & [`.png`](07_Poster/DroughtVision_Poster.png) |

---

## Key Empirical Highlights

Validated non-circularly against **Government of Maharashtra Revenue & Forest Department Kharif Drought Gazette Declarations (2018, 2021, 2023)** across **34 administrative units (102 district-years)** and **351 evaluated talukas (1,053 taluka-years)**:

- **District-Scale Performance (`N = 102`):** **0.9096 ROC-AUC** (`[0.8244, 0.9696]`), **85.29% Accuracy**, **0.6939 F1-Score**, **0.8054 PR-AUC** vs. Optical-Only **0.5447 ROC-AUC / 39.22% Accuracy** (*McNemar p < 0.0001*).
- **Taluka Downscaling (`N = 1,053`):** **0.8555 ROC-AUC** (`[0.8248, 0.8842]`), **83.57% Accuracy**, cutting canal-irrigated false alarms fourfold from **71.91% → 17.98%**.
- **Monsoon SAR Cloud Recovery:** **14.49% mean statewide recovery** across all 102 runs, peaking at **99.78% in Pune (2018)** and **98.13% in Ahilyanagar (2018)**.
- **Holdout 4-Band U-Net Audit (Negative Result):** Evaluated on **49,152 pixels** across unseen districts (`Beed`, `Satara_E`, `Gadchiroli`): **20.57% Pixel Accuracy**, **4.13% mIoU**, confirming cloud-hosted multi-sensor fusion outperforms scratch CNN training on scarce regional patches.

---

## Running the Interactive Application

```bash
cd 05_Code
pip install -r requirements.txt
streamlit run app_modern.py
```

*Note: All 102 historical district-year caches live in `05_Code/cache/hindcasts/` for offline playback without requiring live Google Earth Engine credentials.*
