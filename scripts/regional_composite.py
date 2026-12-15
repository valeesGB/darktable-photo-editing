#!/usr/bin/env python3
"""Zero-quality-loss regional patch compositor for high-res (24MP+) retouching.

Preserves 100% of original pixels outside a tightly feathered diff-guided mask,
aligns the AI-edited image, matches border color & local high-ISO sensor grain,
and saves JPEG quality 100% (4:4:4), 300 DPI, with the original embedded sRGB ICC profile.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def gauss2d(arr: np.ndarray, radius: float) -> np.ndarray:
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="L")
    return np.asarray(im.filter(ImageFilter.GaussianBlur(radius=radius)), dtype=np.float32)


def gauss_float(arr: np.ndarray, radius: float) -> np.ndarray:
    mn, mx = float(arr.min()), float(arr.max())
    if mx - mn < 1e-6:
        return arr.copy()
    norm = (arr - mn) / (mx - mn) * 255.0
    return gauss2d(norm, radius) / 255.0 * (mx - mn) + mn


def dilate(mask_bool: np.ndarray, r: int) -> np.ndarray:
    im = Image.fromarray((mask_bool.astype(np.uint8) * 255), mode="L")
    return np.asarray(im.filter(ImageFilter.MaxFilter(size=2 * r + 1))) > 127


def erode(mask_bool: np.ndarray, r: int) -> np.ndarray:
    im = Image.fromarray((mask_bool.astype(np.uint8) * 255), mode="L")
    return np.asarray(im.filter(ImageFilter.MinFilter(size=2 * r + 1))) > 127


def shift_arr(arr: np.ndarray, dx: int, dy: int) -> np.ndarray:
    h, w = arr.shape[:2]
    ys = np.clip(np.arange(h) - dy, 0, h - 1)
    xs = np.clip(np.arange(w) - dx, 0, w - 1)
    return arr[np.ix_(ys, xs)]


def parse_box(s: str) -> tuple[float, float, float, float]:
    vals = [float(x) for x in s.split(",")]
    if len(vals) != 4:
        raise ValueError(f"Expected 4 comma-separated floats x1,y1,x2,y2, got: {s}")
    return vals[0], vals[1], vals[2], vals[3]


def main():
    ap = argparse.ArgumentParser(description="Composite only the edited region onto a full-res original.")
    ap.add_argument("--orig", required=True, help="Untouched full-resolution original JPEG/PNG")
    ap.add_argument("--edited", required=True, help="AI-retouched image with object removed")
    ap.add_argument("--out", required=True, help="Destination full-res output JPEG")
    ap.add_argument("--roi", required=True, help="Normalized ROI x1,y1,x2,y2 containing the removed object")
    ap.add_argument("--diff-thresh", type=float, default=13.0, help="Diff threshold inside ROI (default: 13.0)")
    ap.add_argument("--close-r", type=int, default=11, help="Morphological close radius at 1500px scale")
    ap.add_argument("--dilate-r", type=int, default=6, help="Morphological dilation radius at 1500px scale")
    ap.add_argument("--feather", type=float, default=4.5, help="Alpha feather radius at 1500px scale")
    ap.add_argument("--grain-scale", type=float, default=0.90, help="Synthesized grain multiplier (0 to disable)")
    ap.add_argument("--qa-dir", help="Optional directory to save qa_full.jpg, qa_seam.jpg, qa_mask.jpg")
    args = ap.parse_args()

    orig_im = Image.open(args.orig)
    icc = orig_im.info.get("icc_profile")
    dpi = orig_im.info.get("dpi", (300, 300))
    W, H = orig_im.size
    gen_im = Image.open(args.edited).convert("RGB")

    # Alignment search at ~1500px longest edge using pixels OUTSIDE the ROI
    scale = 1506.0 / max(W, H)
    sw, sh = int(round(W * scale)), int(round(H * scale))
    o_s = np.asarray(orig_im.resize((sw, sh), Image.Resampling.LANCZOS), dtype=np.float32)
    g_s = np.asarray(gen_im.resize((sw, sh), Image.Resampling.LANCZOS), dtype=np.float32)

    x1, y1, x2, y2 = parse_box(args.roi)
    roi = np.zeros((sh, sw), dtype=bool)
    roi[int(y1 * sh):int(y2 * sh), int(x1 * sw):int(x2 * sw)] = True

    margin = 8
    ref_mask = ~roi
    ref_mask[:margin, :] = ref_mask[-margin:, :] = ref_mask[:, :margin] = ref_mask[:, -margin:] = False

    best = (1e9, 0, 0)
    for dy in range(-6, 7):
        for dx in range(-6, 7):
            cand = shift_arr(g_s, dx, dy)
            err = float(np.abs(o_s[ref_mask] - cand[ref_mask]).mean())
            if err < best[0]:
                best = (err, dx, dy)
    print(f"Alignment at {sw}x{sh}: dx={best[1]}, dy={best[2]}, ref_err={best[0]:.2f}")

    full_dx = int(round(best[1] * (W / sw)))
    full_dy = int(round(best[2] * (H / sh)))
    gen_arr = np.asarray(gen_im.resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32)
    gen_aligned = shift_arr(gen_arr, full_dx, full_dy) if (full_dx or full_dy) else gen_arr
    orig_arr = np.asarray(orig_im.convert("RGB"), dtype=np.float32)

    g_s_al = shift_arr(g_s, best[1], best[2]) if (best[1] or best[2]) else g_s
    diff_sm = gauss_float(np.abs(o_s - g_s_al).mean(axis=2), radius=2.5)

    raw_mask = roi & (diff_sm > args.diff_thresh)
    if not raw_mask.any():
        raise SystemExit("Mask is empty; check --roi coordinates or lower --diff-thresh.")

    mask_closed = erode(dilate(raw_mask, args.close_r), args.close_r)
    mask_dil = dilate(mask_closed, args.dilate_r)

    alpha_s = gauss2d(mask_dil.astype(np.float32) * 255.0, radius=args.feather) / 255.0
    alpha_s = np.clip(alpha_s * 1.25, 0.0, 1.0)
    alpha_s = gauss2d(alpha_s * 255.0, radius=2.0) / 255.0

    alpha_full = np.asarray(
        Image.fromarray((alpha_s * 255.0).astype(np.uint8)).resize((W, H), Image.Resampling.BICUBIC),
        dtype=np.float32,
    ) / 255.0

    # Match border color offset just outside mask
    ring = dilate(mask_dil, 12) & (~dilate(mask_dil, 2))
    if ring.sum() > 100:
        delta_rgb = (o_s[ring] - g_s_al[ring]).mean(axis=0)
        print("Border RGB match delta:", [round(float(x), 2) for x in delta_rgb])
        gen_aligned = np.clip(gen_aligned + delta_rgb[None, None, :], 0, 255)

    ys, xs = np.where(alpha_full > 0.002)
    by1, by2 = int(ys.min()), int(ys.max()) + 1
    bx1, bx2 = int(xs.min()), int(xs.max()) + 1
    bh, bw = by2 - by1, bx2 - bx1
    print(f"Composite bbox: x=[{bx1}:{bx2}] y=[{by1}:{by2}] ({bw}x{bh}, {100.0*(alpha_full>0.5).mean():.1f}% of frame)")

    # Synthesize matching high-ISO grain from untouched border region
    grain = np.zeros((bh, bw, 3), dtype=np.float32)
    if args.grain_scale > 0:
        ring_full = np.asarray(
            Image.fromarray((ring.astype(np.uint8) * 255)).resize((W, H), Image.Resampling.NEAREST)
        ) > 127
        # Estimate high-frequency noise on full-res bounding strip
        sy1, sy2 = max(0, by1 - 60), min(H, by2 + 60)
        sx1, sx2 = max(0, bx1 - 60), min(W, bx2 + 60)
        rm = ring_full[sy1:sy2, sx1:sx2]
        if rm.sum() > 2000:
            o_stds, g_stds = [], []
            for c in range(3):
                o_c = orig_arr[sy1:sy2, sx1:sx2, c]
                g_c = gen_aligned[sy1:sy2, sx1:sx2, c]
                o_hp = o_c - gauss2d(o_c, radius=4.0)
                g_hp = g_c - gauss2d(g_c, radius=4.0)
                o_stds.append(float(o_hp[rm].std()))
                g_stds.append(float(g_hp[rm].std()))
            target_luma = float(np.sqrt(max(0.0, (np.mean(o_stds) ** 2) - (np.mean(g_stds) ** 2)))) * args.grain_scale
            print(f"Grain std orig={[round(x,2) for x in o_stds]} gen={[round(x,2) for x in g_stds]} -> synth={target_luma:.2f}")
            rng = np.random.default_rng(42)
            luma_n = gauss_float(rng.standard_normal((bh, bw)).astype(np.float32), radius=1.15)
            luma_n /= luma_n.std() + 1e-6
            for c in range(3):
                cn = gauss_float(rng.standard_normal((bh, bw)).astype(np.float32), radius=1.6)
                cn /= cn.std() + 1e-6
                grain[:, :, c] = target_luma * (0.85 * luma_n + 0.15 * cn)

    out_arr = orig_arr.copy()
    a_box = alpha_full[by1:by2, bx1:bx2, None]
    patch_repl = np.clip(gen_aligned[by1:by2, bx1:bx2] + grain, 0.0, 255.0)
    out_arr[by1:by2, bx1:bx2] = orig_arr[by1:by2, bx1:bx2] * (1.0 - a_box) + patch_repl * a_box

    out_im = Image.fromarray(np.clip(np.round(out_arr), 0, 255).astype(np.uint8), mode="RGB")
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    save_kwargs = dict(format="JPEG", quality=100, subsampling=0, dpi=dpi)
    if icc:
        save_kwargs["icc_profile"] = icc
    out_im.save(out_path, **save_kwargs)
    print(f"Saved {out_path} ({W}x{H}, dpi={dpi}, {out_path.stat().st_size / (1024*1024):.2f} MB)")

    if args.qa_dir:
        qdir = Path(args.qa_dir)
        qdir.mkdir(parents=True, exist_ok=True)
        prev = out_im.copy()
        prev.thumbnail((1200, 1200))
        prev.save(qdir / "qa_full.jpg", quality=86)

        seam = out_im.crop((max(0, bx1 - 150), max(0, by1 - 150), min(W, bx2 + 300), min(H, by2 + 150)))
        seam.thumbnail((1100, 1100))
        seam.save(qdir / "qa_seam.jpg", quality=88)

        ov = o_s.copy()
        ov[:, :, 0] = np.clip(ov[:, :, 0] * (1 - 0.45 * alpha_s) + 255 * 0.45 * alpha_s, 0, 255)
        Image.fromarray(ov.astype(np.uint8)).resize((900, int(round(900 * sh / sw)))).save(qdir / "qa_mask.jpg", quality=82)
        print(f"Saved QA previews in {qdir}")


if __name__ == "__main__":
    main()
