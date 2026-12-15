#!/usr/bin/env python3
"""Meter a batch of RAWs/JPEGs and build a compact contact sheet (media-budget safe)."""
import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
import rawpy

RAW_EXTS = {".arw", ".cr2", ".cr3", ".nef", ".dng", ".raf", ".orf", ".rw2"}
IMG_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}


def meter_file(path: Path, thumb_box=(260, 220)):
    ext = path.suffix.lower()
    if ext in RAW_EXTS:
        with rawpy.imread(str(path)) as raw:
            wb = raw.camera_whitebalance
            rb = float(wb[0] / wb[2]) if wb[2] else 0.0
            rgb = raw.postprocess(use_camera_wb=True, half_size=True, no_auto_bright=True, output_bps=8)
            h, w = rgb.shape[:2]
            lum = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
            rgb_vis = raw.postprocess(use_camera_wb=True, half_size=True, no_auto_bright=False, output_bps=8)
            im = Image.fromarray(rgb_vis)
            im.thumbnail(thumb_box)
            return dict(
                name=path.name,
                stem=path.stem,
                kind="RAW",
                orient="P" if h > w else ("L" if w > h else "S"),
                wb_rb=rb,
                mean=float(lum.mean()),
                p50=float(np.percentile(lum, 50)),
                p95=float(np.percentile(lum, 95)),
                p99=float(np.percentile(lum, 99)),
                thumb=im,
            )
    else:
        with Image.open(path) as im_in:
            w, h = im_in.size
            im_c = im_in.convert("RGB")
            im_small = im_c.copy()
            im_small.thumbnail((640, 640))
            arr = np.asarray(im_small, dtype=np.float32)
            lum = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
            rb = float(arr[:, :, 0].mean() / (arr[:, :, 2].mean() + 1e-6))
            im_c.thumbnail(thumb_box)
            return dict(
                name=path.name,
                stem=path.stem,
                kind="IMG",
                orient="P" if h > w else ("L" if w > h else "S"),
                wb_rb=rb,
                mean=float(lum.mean()),
                p50=float(np.percentile(lum, 50)),
                p95=float(np.percentile(lum, 95)),
                p99=float(np.percentile(lum, 99)),
                thumb=im_c,
            )


def classify_hint(m: dict) -> str:
    if m["kind"] == "RAW":
        if m["p50"] <= 6.5 and m["p99"] >= 90.0:
            return "fisheye?"
        if m["wb_rb"] < 0.65:
            return "tungsten"
        if m["wb_rb"] < 1.10:
            return "lobby/cool"
        return "daylight/flash"
    return "jpeg"


def main():
    ap = argparse.ArgumentParser(description="Meter RAW/JPEG folder and create a compact contact sheet.")
    ap.add_argument("--input", required=True, help="Input directory containing RAW/JPEG files")
    ap.add_argument("--sheet", required=True, help="Output path for compact contact sheet JPEG")
    ap.add_argument("--cols", type=int, default=5, help="Columns in contact sheet (default: 5)")
    ap.add_argument("--only-raw", action="store_true", help="Only process RAW files")
    ap.add_argument("--only-img", action="store_true", help="Only process JPEG/PNG/TIFF files")
    args = ap.parse_args()

    in_dir = Path(args.input)
    exts = RAW_EXTS if args.only_raw else (IMG_EXTS if args.only_img else (RAW_EXTS | IMG_EXTS))
    files = sorted([p for p in in_dir.iterdir() if p.is_file() and p.suffix.lower() in exts])
    if not files:
        raise SystemExit(f"No matching image files found in {in_dir}")

    print(f"Found {len(files)} files in {in_dir}")
    results = []
    for f in files:
        m = meter_file(f)
        hint = classify_hint(m)
        m["hint"] = hint
        results.append(m)
        print(
            f"{m['kind']} {m['name']:<34} {m['orient']} RB={m['wb_rb']:.3f} [{hint:<14}] "
            f"mean={m['mean']:5.1f} p50={m['p50']:5.1f} p95={m['p95']:5.1f} p99={m['p99']:5.1f}"
        )

    cols = max(1, args.cols)
    rows = math.ceil(len(results) / cols)
    cw, ch, pad = 260, 246, 8
    sheet = Image.new("RGB", (cols * cw + (cols + 1) * pad, rows * ch + (rows + 1) * pad), (22, 22, 22))
    draw = ImageDraw.Draw(sheet)
    for i, m in enumerate(results):
        r, c = divmod(i, cols)
        x0 = pad + c * (cw + pad)
        y0 = pad + r * (ch + pad)
        im = m["thumb"]
        sheet.paste(im, (x0 + (cw - im.width) // 2, y0 + (ch - 24 - im.height) // 2))
        label = m["stem"][:18]
        draw.text((x0 + 4, y0 + ch - 21), f"{label} RB={m['wb_rb']:.2f} m={m['mean']:.0f}", fill=(235, 235, 235))

    out_path = Path(args.sheet)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="JPEG", quality=80)
    print(f"Saved contact sheet: {out_path} ({sheet.size}, {out_path.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
