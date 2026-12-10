"""
Real-Data Multispectral U-Net Training & Spatial Holdout Evaluation
===================================================================
Downloads cloud-masked Sentinel-2 SR patches (B2, B3, B4, B8) from Google Earth
Engine across strict spatially held-out Maharashtra train / val / test districts,
supervises classes (0-5) using an independent CHIRPS + SMAP + MODIS + WorldCover
drought target, trains `MultispectralUNet`, saves weights to `models/drought_unet.pth`,
and logs held-out test metrics (per-class IoU, mIoU, Macro-F1, Cohen's Kappa, and
Confusion Matrix) to `cache/wiley_unet_eval.json` plus a confusion matrix figure.
"""

import os
import sys
import io
import json
import time
import datetime
import urllib.request
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from PIL import Image
import ee

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.model import MultispectralUNet
from src.gee_pipeline import initialize_gee, CACHE_DIR

FIG_DIR = os.path.join(PROJECT_ROOT, "paper_figures")
PATCH_CACHE_DIR = os.path.join(CACHE_DIR, "s2_real_patches")
MODEL_OUT_PATH = os.path.join(PROJECT_ROOT, "models", "drought_unet.pth")
UNET_EVAL_PATH = os.path.join(CACHE_DIR, "wiley_unet_eval.json")

SEED = 42
BAND_LIST = ["B2", "B3", "B4", "B8"]

# Strict spatial-block district split (test districts never seen in train/val)
TRAIN_SITES = [
    ("Solapur", 75.91, 17.66, 2023), ("Solapur_W", 75.33, 17.68, 2023),
    ("Ahilyanagar", 74.75, 19.09, 2023), ("Ahilyanagar_W", 74.35, 19.01, 2023),
    ("Pune_E", 74.58, 18.47, 2023), ("Pune_W", 73.50, 18.75, 2021),
    ("Jalna", 75.88, 19.83, 2023), ("Latur", 76.56, 18.40, 2024),
    ("Yavatmal", 78.12, 20.39, 2020), ("Kolhapur", 74.24, 16.70, 2021),
    ("Ratnagiri", 73.31, 16.99, 2021), ("Nashik_E", 74.48, 20.04, 2023),
]
VAL_SITES = [
    ("Dharashiv", 76.04, 18.18, 2023),
    ("Sangli_E", 75.15, 17.05, 2023),
    ("Thane", 72.97, 19.22, 2021),
]
TEST_SITES = [
    ("Beed", 75.76, 18.99, 2023),
    ("Satara_E", 74.55, 17.70, 2023),
    ("Gadchiroli", 80.00, 20.18, 2021),
]


def export_real_patch(name: str, lon: float, lat: float, year: int, size: int = 128, radius_m: int = 12800):
    os.makedirs(PATCH_CACHE_DIR, exist_ok=True)
    cache_npz = os.path.join(PATCH_CACHE_DIR, f"{name}_{year}_{size}.npz")
    if os.path.exists(cache_npz):
        z = np.load(cache_npz)
        return z["x"], z["y"]

    roi = ee.Geometry.Point([lon, lat]).buffer(radius_m).bounds()
    s_dt, e_dt = f"{year}-06-01", f"{year}-10-01"

    def _mask_s2(img):
        scl = img.select("SCL")
        clear = scl.neq(3).And(scl.neq(6)).And(scl.neq(8)).And(scl.neq(9)).And(scl.neq(10))
        return img.updateMask(clear).select(BAND_LIST)

    s2_coll = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(roi).filterDate(s_dt, e_dt)
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 70))
        .map(_mask_s2)
    )
    s2_fallback = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(roi).filterDate(f"{year}-09-15", f"{year}-11-15")
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 80))
        .map(_mask_s2)
    )
    s2_fb_img = ee.Image(ee.Algorithms.If(
        s2_fallback.size().gt(0),
        s2_fallback.median().divide(10000.0),
        ee.Image.constant([0.15, 0.15, 0.15, 0.25]).rename(BAND_LIST),
    ))
    s2_med = ee.Image(ee.Algorithms.If(
        s2_coll.size().gt(0),
        s2_coll.median().divide(10000.0),
        s2_fb_img,
    )).clamp(0.0, 1.0).unmask(0.15).clip(roi)

    # Independent hydro-meteorological ground truth (CHIRPS 1991-2020 SPI + SMAP L4 + MODIS EVI + WorldCover)
    precip = ee.ImageCollection("UCSB-CHG/CHIRPS/DAILY").filterBounds(roi).filterDate(s_dt, e_dt).select("precipitation").sum()
    clim_mean = (
        ee.ImageCollection("UCSB-CHG/CHIRPS/DAILY")
        .filterBounds(roi)
        .filter(ee.Filter.calendarRange(1991, 2020, "year"))
        .filter(ee.Filter.calendarRange(6, 9, "month"))
        .select("precipitation").sum().divide(30.0)
    )
    sample_yrs = [1992, 1995, 1998, 2002, 2005, 2009, 2012, 2015, 2018, 2020]
    clim_samples = ee.ImageCollection.fromImages([
        ee.ImageCollection("UCSB-CHG/CHIRPS/DAILY").filterBounds(roi).filterDate(f"{y}-06-01", f"{y}-10-01").select("precipitation").sum()
        for y in sample_yrs
    ])
    clim_std = clim_samples.reduce(ee.Reducer.stdDev()).max(10.0)
    spi = precip.subtract(clim_mean).divide(clim_std).clamp(-3.0, 3.0)
    rain_stress = ee.Image(0.20).subtract(spi.multiply(0.38)).clamp(0.0, 1.0)

    smap = ee.ImageCollection("NASA/SMAP/SPL4SMGP/008").filterBounds(roi).filterDate(s_dt, e_dt).select("sm_surface_wetness").mean()
    soil_stress = ee.Image(0.78).subtract(smap).divide(0.24).clamp(0.0, 1.0).unmask(0.25)

    modis = ee.ImageCollection("MODIS/061/MOD13A1").filterBounds(roi).filterDate(s_dt, e_dt).select("EVI").median().multiply(0.0001)
    evi_stress = ee.Image(0.45).subtract(modis).divide(0.32).clamp(0.0, 1.0).unmask(0.25)

    wc = ee.ImageCollection("ESA/WorldCover/v200").filterBounds(roi).first().select("Map")
    veg_mask = wc.neq(50).And(wc.neq(80)).And(wc.neq(70))
    rf_gate = rain_stress.divide(0.25).clamp(0.20, 1.0)

    ind_score = (rain_stress.multiply(0.40).add(soil_stress.multiply(0.30)).add(evi_stress.multiply(0.30))).multiply(rf_gate)
    label_img = (
        ee.Image(0)
        .where(ind_score.gte(0.14), 1)
        .where(ind_score.gte(0.22), 2)
        .where(ind_score.gte(0.34), 3)
        .where(ind_score.gte(0.48), 4)
        .where(ind_score.gte(0.65), 5)
        .where(veg_mask.Not(), 0)
        .toByte().rename("Label")
    )

    stacked = s2_med.addBands(label_img)
    arr = None
    last_err = None
    for attempt in range(4):
        try:
            dl_url = stacked.getDownloadURL({"name": f"{name}_{year}", "region": roi, "scale": 200, "format": "NPY"})
            req = urllib.request.Request(dl_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                arr = np.load(io.BytesIO(resp.read()), allow_pickle=False)
            break
        except Exception as dl_err:
            last_err = dl_err
            if attempt < 3:
                time.sleep(2.5 * (attempt + 1))
    if arr is None:
        raise RuntimeError(f"Download failed for {name} ({year}): {last_err}")

    planes = []
    for b in BAND_LIST:
        p = Image.fromarray(np.asarray(arr[b], dtype=np.float32), mode="F").resize((size, size), Image.BILINEAR)
        planes.append(np.clip(np.asarray(p, dtype=np.float32), 0.0, 1.0))
    lbl_pil = Image.fromarray(np.asarray(arr["Label"], dtype=np.uint8), mode="L").resize((size, size), Image.NEAREST)
    x = np.stack(planes, axis=0).astype(np.float32)
    y = np.asarray(lbl_pil, dtype=np.int64)
    np.savez_compressed(cache_npz, x=x, y=y)
    return x, y


class RealS2Dataset(Dataset):
    def __init__(self, xs, ys):
        self.xs = xs
        self.ys = ys

    def __len__(self):
        return len(self.xs)

    def __getitem__(self, i):
        return torch.from_numpy(self.xs[i]), torch.from_numpy(self.ys[i])


def _confusion_matrix(y_true: np.ndarray, y_pred: np.ndarray, num_classes: int = 6) -> np.ndarray:
    cm = np.zeros((num_classes, num_classes), dtype=np.int64)
    for yt, yp in zip(y_true, y_pred):
        if 0 <= yt < num_classes and 0 <= yp < num_classes:
            cm[yt, yp] += 1
    return cm


def _cohen_kappa(cm: np.ndarray) -> float:
    total = float(cm.sum())
    if total <= 0:
        return 0.0
    po = float(np.trace(cm)) / total
    pe = float(np.sum(cm.sum(axis=0) * cm.sum(axis=1))) / (total * total)
    return round((po - pe) / (1.0 - pe), 4) if abs(1.0 - pe) > 1e-12 else 0.0


def main():
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    ok, msg = initialize_gee()
    if not ok:
        raise RuntimeError(f"GEE init failed: {msg}")

    def _load_split(sites, tag, augment=False):
        xs, ys = [], []
        for name, lon, lat, yr in sites:
            x, y = export_real_patch(name, lon, lat, yr, size=128)
            xs.append(x)
            ys.append(y)
            if augment:
                xs.append(np.flip(x, axis=2).copy())
                ys.append(np.flip(y, axis=1).copy())
                xs.append(np.rot90(x, k=1, axes=(1, 2)).copy())
                ys.append(np.rot90(y, k=1).copy())
                xs.append(np.flip(x, axis=1).copy())
                ys.append(np.flip(y, axis=0).copy())
            print(f"[{tag}] {name} ({yr}): shape={x.shape}, class_counts={np.bincount(y.ravel(), minlength=6).tolist()}", flush=True)
        return xs, ys

    train_x, train_y = _load_split(TRAIN_SITES, "TRAIN", augment=True)
    val_x, val_y = _load_split(VAL_SITES, "VAL", augment=False)
    test_x, test_y = _load_split(TEST_SITES, "TEST", augment=False)

    # Inverse-frequency class weighting (clamped to avoid unstable rare-class explosion)
    all_tr_y = np.concatenate([y.ravel() for y in train_y])
    counts = np.bincount(all_tr_y, minlength=6).astype(np.float32)
    weights = np.where(counts > 0, np.sqrt(counts.max() / np.maximum(counts, 1.0)), 0.0)
    weights = np.clip(weights, 0.5, 4.0)
    class_weights = torch.tensor(weights, dtype=torch.float32, device=device)

    train_loader = DataLoader(RealS2Dataset(train_x, train_y), batch_size=6, shuffle=True)
    val_loader = DataLoader(RealS2Dataset(val_x, val_y), batch_size=3, shuffle=False)
    test_loader = DataLoader(RealS2Dataset(test_x, test_y), batch_size=3, shuffle=False)

    model = MultispectralUNet(in_channels=len(BAND_LIST), num_classes=6).to(device)
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=25)

    os.makedirs(os.path.dirname(MODEL_OUT_PATH), exist_ok=True)
    best_val_loss = float("inf")
    best_epoch = 0
    epochs = 25
    for epoch in range(epochs):
        model.train()
        tr_loss = 0.0
        for bx, by in train_loader:
            bx, by = bx.to(device), by.to(device)
            optimizer.zero_grad()
            loss = criterion(model(bx), by)
            loss.backward()
            optimizer.step()
            tr_loss += float(loss.item())
        scheduler.step()
        model.eval()
        val_loss = 0.0
        with torch.no_grad():
            for bx, by in val_loader:
                val_loss += float(criterion(model(bx.to(device)), by.to(device)).item())
        val_loss /= max(1, len(val_loader))
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            best_epoch = epoch + 1
            torch.save(model.state_dict(), MODEL_OUT_PATH)
        if (epoch + 1) % 5 == 0 or epoch == 0:
            print(f"Epoch {epoch+1:02d}/{epochs} | train={tr_loss/len(train_loader):.4f} | val={val_loss:.4f} (best@{best_epoch}={best_val_loss:.4f})", flush=True)

    # Strict Holdout Evaluation
    try:
        sd = torch.load(MODEL_OUT_PATH, map_location=device, weights_only=True)
    except TypeError:
        sd = torch.load(MODEL_OUT_PATH, map_location=device)
    model.load_state_dict(sd)
    model.eval()
    yt_list, yp_list = [], []
    with torch.no_grad():
        for bx, by in test_loader:
            preds = torch.argmax(model(bx.to(device)), dim=1).cpu().numpy().ravel()
            yp_list.append(preds)
            yt_list.append(by.numpy().ravel())

    y_true = np.concatenate(yt_list)
    y_pred = np.concatenate(yp_list)
    cm = _confusion_matrix(y_true, y_pred, num_classes=6)

    class_names = ["Normal", "D0 Dry", "D1 Moderate", "D2 Severe", "D3 Extreme", "D4 Exceptional"]
    class_ious, class_f1s = {}, {}
    active_ious, active_f1s = [], []
    for c in range(6):
        tp = float(cm[c, c])
        fp = float(cm[:, c].sum() - tp)
        fn = float(cm[c, :].sum() - tp)
        union = tp + fp + fn
        support = int(cm[c, :].sum())
        if support > 0 and union > 0:
            iou = tp / union
            f1 = (2 * tp) / (2 * tp + fp + fn) if (2 * tp + fp + fn) > 0 else 0.0
            class_ious[class_names[c]] = round(iou, 4)
            class_f1s[class_names[c]] = round(f1, 4)
            active_ious.append(iou)
            active_f1s.append(f1)

    overall_acc = round(float((y_true == y_pred).mean()) * 100.0, 2)
    miou = round(float(np.mean(active_ious)) * 100.0, 2) if active_ious else 0.0
    macro_f1 = round(float(np.mean(active_f1s)), 4) if active_f1s else 0.0
    kappa = _cohen_kappa(cm)

    # Export Confusion Matrix figure (Fig 5)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.makedirs(FIG_DIR, exist_ok=True)
    present_idx = [c for c in range(6) if cm[c, :].sum() > 0 or cm[:, c].sum() > 0]
    cm_sub = cm[np.ix_(present_idx, present_idx)]
    cm_norm = cm_sub.astype(float) / np.maximum(cm_sub.sum(axis=1, keepdims=True), 1.0)
    fig, ax = plt.subplots(figsize=(6.0, 4.8), dpi=300)
    im = ax.imshow(cm_norm, cmap="Blues", vmin=0.0, vmax=1.0)
    lbls = [class_names[i] for i in present_idx]
    ax.set_xticks(range(len(lbls)))
    ax.set_xticklabels(lbls, rotation=25, ha="right", fontsize=8.5)
    ax.set_yticks(range(len(lbls)))
    ax.set_yticklabels(lbls, fontsize=8.5)
    for i in range(len(lbls)):
        for j in range(len(lbls)):
            val = cm_norm[i, j]
            ax.text(j, i, f"{val*100:.1f}%\n({cm_sub[i,j]})", ha="center", va="center",
                    fontsize=7.2, color=("white" if val > 0.55 else "black"))
    plt.colorbar(im, ax=ax, label="Row-Normalized Recall")
    ax.set_xlabel("Predicted U-Net Severity Class")
    ax.set_ylabel("Reference Multi-Sensor Class")
    ax.set_title(f"Held-Out District U-Net Confusion Matrix (Beed, Satara, Gadchiroli)\nAcc={overall_acc}% | mIoU={miou}% | Kappa={kappa}", fontsize=9.5, fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig5_unet_confusion_matrix.png"), dpi=300)
    plt.close(fig)

    summary = {
        "generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "device": str(device),
        "train_patches": len(train_x),
        "val_patches": len(val_x),
        "test_patches": len(test_x),
        "test_pixels": int(len(y_true)),
        "best_epoch": best_epoch,
        "best_val_loss": round(best_val_loss, 4),
        "overall_accuracy_pct": overall_acc,
        "mean_iou_pct": miou,
        "macro_f1": macro_f1,
        "cohen_kappa": kappa,
        "per_class_iou": class_ious,
        "per_class_f1": class_f1s,
        "confusion_matrix_classes": present_idx,
        "confusion_matrix": cm_sub.tolist(),
    }
    with open(UNET_EVAL_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("=== REAL SENTINEL-2 U-NET TEST RESULTS ===", flush=True)
    print(json.dumps({k: v for k, v in summary.items() if k != "confusion_matrix"}, indent=2), flush=True)


if __name__ == "__main__":
    main()
