"""
Batch Monthly Refresh Utility for DroughtVision.
Populates disk cache (JSON + permanent PNG heatmaps) for all 34 Maharashtra districts
in one pass so the 3D Relief Map and Month-vs-Month Comparison tab have complete state coverage.

Usage:
    python scripts/batch_refresh_month.py --year 2025 --window seasonal
"""

import argparse
import os
import sys
import time

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from src.gee_pipeline import (
    DISTRICT_CONFIGS,
    initialize_gee,
    run_pbl_phase1_drought_analysis,
)


def main():
    parser = argparse.ArgumentParser(description="Batch pre-compute monthly DroughtVision GEE telemetry.")
    parser.add_argument("--year", type=int, default=2025, help="Target assessment year (2020-2026)")
    parser.add_argument(
        "--window",
        choices=["seasonal", "rolling_60d"],
        default="seasonal",
        help="GEE time window mode",
    )
    args = parser.parse_args()

    ok, msg = initialize_gee()
    if not ok:
        print(f"[ERROR] GEE initialization failed: {msg}")
        sys.exit(1)
    print(f"[OK] {msg}")

    districts = [d for d in DISTRICT_CONFIGS.keys() if d != "Ahmednagar"]
    print(f"Starting batch analysis for {len(districts)} districts (year={args.year}, window={args.window})...\n")

    passed, failed = 0, []
    for idx, dist in enumerate(districts, start=1):
        t0 = time.time()
        try:
            res = run_pbl_phase1_drought_analysis(
                district_name=dist,
                target_year=args.year,
                analysis_window=args.window,
            )
            dt = time.time() - t0
            tag = "CACHE" if res.get("from_cache") else "GEE"
            print(f"[{idx:02d}/{len(districts)}] [{tag}] {dist:26s} Score={res['drought_score']:.4f} Affected={res['drought_affected_percent']:.1f}% ({dt:.1f}s)")
            passed += 1
        except Exception as e:
            print(f"[{idx:02d}/{len(districts)}] [FAIL] {dist}: {e}")
            failed.append((dist, str(e)))

    print(f"\nBatch complete: {passed}/{len(districts)} succeeded, {len(failed)} failed.")
    if failed:
        for d, err in failed:
            print(f"  - {d}: {err}")


if __name__ == "__main__":
    main()
