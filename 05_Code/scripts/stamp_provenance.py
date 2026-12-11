"""Stamp verifiable non-destructive creator provenance across repo artifacts."""

import hashlib
import json
import zipfile
from pathlib import Path

from docx import Document
from PIL import Image, PngImagePlugin
from pptx import Presentation

CODE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = CODE_ROOT.parent

AUTHOR = "Shlok Shedge"
ORCID = "0009-0008-6806-3442"
EMAIL = "shlok.shedge@somaiya.edu"
REPO_URL = "https://github.com/Shlok-Shedge/Drought_Vision_"
CANONICAL_STRING = f"{AUTHOR}|{ORCID}|{EMAIL}|DroughtVision AI"
FINGERPRINT = hashlib.sha256(CANONICAL_STRING.encode("utf-8")).hexdigest()

COMMENT_TEXT = (
    f"Creator: {AUTHOR} | ORCID: https://orcid.org/{ORCID} | "
    f"Email: {EMAIL} | Repo: {REPO_URL} | SHA256: {FINGERPRINT}"
)


def stamp_office_docs() -> list[str]:
    updated = []
    docx_files = [
        REPO_ROOT / "01_One_Page_Document" / "DroughtVision_One_Page_Document.docx",
        REPO_ROOT / "03_Report" / "DroughtVision_PBL_Report.docx",
        REPO_ROOT / "06_Research_Paper" / "DroughtVision_Wiley_Manuscript.docx",
        REPO_ROOT / "06_Research_Paper" / "Wiley_Cover_Letter.docx",
    ]
    for path in docx_files:
        if path.exists():
            doc = Document(str(path))
            cp = doc.core_properties
            cp.author = AUTHOR
            cp.last_modified_by = f"{AUTHOR} ({ORCID})"
            cp.identifier = f"orcid:{ORCID}"
            cp.comments = COMMENT_TEXT
            doc.save(str(path))
            updated.append(str(path.relative_to(REPO_ROOT)))

    pptx_path = REPO_ROOT / "04_PPT" / "DroughtVision_PBL_Presentation.pptx"
    if pptx_path.exists():
        prs = Presentation(str(pptx_path))
        cp = prs.core_properties
        cp.author = AUTHOR
        cp.last_modified_by = f"{AUTHOR} ({ORCID})"
        cp.identifier = f"orcid:{ORCID}"
        cp.comments = COMMENT_TEXT
        prs.save(str(pptx_path))
        updated.append(str(pptx_path.relative_to(REPO_ROOT)))
    return updated


def stamp_png_chunks() -> int:
    png_targets = list((CODE_ROOT / "paper_figures").glob("*.png"))
    png_targets += list((REPO_ROOT / "06_Research_Paper" / "paper_figures").glob("*.png"))
    poster_png = REPO_ROOT / "07_Poster" / "DroughtVision_Poster.png"
    if poster_png.exists():
        png_targets.append(poster_png)

    count = 0
    for path in png_targets:
        with Image.open(path) as im:
            meta = PngImagePlugin.PngInfo()
            meta.add_text("Author", AUTHOR)
            meta.add_text("ORCID", ORCID)
            meta.add_text("Copyright", f"Copyright (c) 2026 {AUTHOR}")
            meta.add_text("Source", REPO_URL)
            meta.add_text("ProvenanceSHA256", FINGERPRINT)
            im.save(path, pnginfo=meta)
        count += 1
    return count


def stamp_pth_zip_comments() -> int:
    count = 0
    for path in (CODE_ROOT / "models").glob("*.pth"):
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path, "a") as zf:
                zf.comment = COMMENT_TEXT.encode("utf-8")
            count += 1
    return count


def stamp_json_caches() -> int:
    prov = {
        "creator": AUTHOR,
        "orcid": ORCID,
        "email": EMAIL,
        "repository": REPO_URL,
        "fingerprint_sha256": FINGERPRINT,
    }
    json_targets = [
        CODE_ROOT / "cache" / "wiley_eval_benchmarks.json",
        CODE_ROOT / "cache" / "wiley_unet_eval.json",
    ]
    json_targets += sorted((CODE_ROOT / "cache" / "hindcasts").glob("*.json"))
    count = 0
    for path in json_targets:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data["_provenance"] = prov
                path.write_text(json.dumps(data, indent=2), encoding="utf-8")
                count += 1
    return count


def update_code_hashes() -> None:
    init_path = CODE_ROOT / "src" / "__init__.py"
    if init_path.exists():
        txt = init_path.read_text(encoding="utf-8")
        lines = [
            f'__provenance__ = "{FINGERPRINT}"' if l.startswith("__provenance__") else l
            for l in txt.splitlines()
        ]
        init_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    html_path = CODE_ROOT / "src" / "components" / "map_3d_frontend" / "index.html"
    if html_path.exists():
        htxt = html_path.read_text(encoding="utf-8")
        new_lines = []
        for l in htxt.splitlines():
            if 'name="provenance-sha256"' in l:
                new_lines.append(f'  <meta name="provenance-sha256" content="{FINGERPRINT}">')
            else:
                new_lines.append(l)
        html_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    update_code_hashes()
    print("Fingerprint SHA-256:", FINGERPRINT)
    print("Office docs stamped:", stamp_office_docs())
    print("PNG chunks stamped:", stamp_png_chunks())
    print("PyTorch .pth comments stamped:", stamp_pth_zip_comments())
    print("JSON caches stamped:", stamp_json_caches())
