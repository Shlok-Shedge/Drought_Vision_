"""Verify internal creator provenance across code, models, figures, caches, and docs."""

import hashlib
import json
import zipfile
from pathlib import Path

from docx import Document
from PIL import Image
from pptx import Presentation

CODE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = CODE_ROOT.parent

EXPECTED_HASH = hashlib.sha256(
    b"Shlok Shedge|0009-0008-6806-3442|shlok.shedge@somaiya.edu|DroughtVision AI"
).hexdigest()


def main() -> None:
    print(f"Expected Provenance SHA-256: {EXPECTED_HASH}")

    # 1. Python package & HTML frontend
    import sys
    sys.path.insert(0, str(CODE_ROOT))
    import src
    html = (CODE_ROOT / "src" / "components" / "map_3d_frontend" / "index.html").read_text(encoding="utf-8")
    print("src.__provenance__ match:", getattr(src, "__provenance__", None) == EXPECTED_HASH)
    print("map_3d HTML meta match:", EXPECTED_HASH in html and "0009-0008-6806-3442" in html)

    # 2. PyTorch checkpoints
    for p in sorted((CODE_ROOT / "models").glob("*.pth")):
        with zipfile.ZipFile(p, "r") as zf:
            c = zf.comment.decode("utf-8", errors="ignore")
        print(f"Model {p.name}: comment match =", EXPECTED_HASH in c)

    # 3. PNG metadata
    poster = REPO_ROOT / "07_Poster" / "DroughtVision_Poster.png"
    with Image.open(poster) as im:
        print("Poster PNG metadata:", im.info.get("Author"), im.info.get("ORCID"), im.info.get("ProvenanceSHA256") == EXPECTED_HASH)

    # 4. Office documents
    rep = Document(str(REPO_ROOT / "03_Report" / "DroughtVision_PBL_Report.docx"))
    prs = Presentation(str(REPO_ROOT / "04_PPT" / "DroughtVision_PBL_Presentation.pptx"))
    print("Report DOCX author:", rep.core_properties.author, "| hash ok:", EXPECTED_HASH in (rep.core_properties.comments or ""))
    print("Presentation PPTX author:", prs.core_properties.author, "| hash ok:", EXPECTED_HASH in (prs.core_properties.comments or ""))

    # 5. JSON caches
    bench = json.loads((CODE_ROOT / "cache" / "wiley_eval_benchmarks.json").read_text(encoding="utf-8"))
    print("Benchmark JSON provenance match:", bench.get("_provenance", {}).get("fingerprint_sha256") == EXPECTED_HASH)


if __name__ == "__main__":
    main()
