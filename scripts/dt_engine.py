#!/usr/bin/env python3
"""Manifest-driven Darktable 5.6.x CLI batch renderer (Web/Instagram & 300 DPI Print)."""
import argparse
import json
import os
import shutil
import sqlite3
import struct
import subprocess
from pathlib import Path

from PIL import Image


def find_darktable_cli() -> str:
    env_bin = os.environ.get("DARKTABLE_CLI")
    if env_bin and Path(env_bin).exists():
        return env_bin
    on_path = shutil.which("darktable-cli")
    if on_path:
        return on_path
    candidates = [
        "/Applications/darktable.app/Contents/MacOS/darktable-cli",
        r"C:\Program Files\darktable\bin\darktable-cli.exe",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    raise RuntimeError(
        "darktable-cli not found. Install Darktable 5.6.x and add darktable-cli to PATH "
        "or set the DARKTABLE_CLI environment variable."
    )


def find_base_data_db() -> Path:
    env_db = os.environ.get("DARKTABLE_DATA_DB")
    if env_db and Path(env_db).exists():
        return Path(env_db)
    candidates = [
        Path.home() / ".config/darktable/data.db",
        Path.home() / "AppData/Local/darktable/data.db",
    ]
    for c in candidates:
        if c.exists():
            return c
    raise RuntimeError(
        "Base Darktable preset database (data.db) not found. Launch Darktable once to "
        "initialize ~/.config/darktable/data.db or set DARKTABLE_DATA_DB."
    )


# Base colorbalancergb v5 parameter dicts (32 floats + 1 int saturation_formula=1)
STYLE_PRESETS = {
    "portra_editorial": dict(
        shadows=(-0.038, 0.022, 225.0),
        midtones=(0.004, 0.010, 42.0),
        highlights=(-0.032, 0.016, 46.0),
        global_=(0.0, 0.0020, 232.0),
        chroma=(0.03, -0.02, 0.06, 0.06),
        sat=(0.16, -0.18, 0.14, 0.24),
        hue=0.0,
        bril=(0.0, -0.04, 0.03, -0.09),
        vibrance=0.14,
        contrast=0.15,
        default_black=0.0006,
    ),
    "portra_lobby_warm": dict(
        shadows=(-0.040, 0.022, 225.0),
        midtones=(0.004, 0.018, 38.0),
        highlights=(-0.030, 0.022, 44.0),
        global_=(0.0, 0.0010, 232.0),
        chroma=(0.03, -0.02, 0.06, 0.06),
        sat=(0.16, -0.18, 0.14, 0.24),
        hue=0.0,
        bril=(0.0, -0.04, 0.03, -0.09),
        vibrance=0.14,
        contrast=0.15,
        default_black=0.0008,
    ),
    "fisheye_editorial": dict(
        shadows=(-0.025, 0.010, 225.0),
        midtones=(0.005, 0.020, 48.0),
        highlights=(-0.010, 0.038, 56.0),
        global_=(0.0, 0.0, 0.0),
        chroma=(0.0, -0.04, 0.04, 0.03),
        sat=(0.16, -0.38, 0.06, 0.20),
        hue=0.0,
        bril=(0.0, -0.02, 0.03, -0.05),
        vibrance=0.08,
        contrast=0.14,
        default_black=0.0012,
    ),
    "analog_35mm_roll": dict(
        shadows=(0.014, 0.022, 218.0),
        midtones=(0.006, 0.024, 44.0),
        highlights=(-0.012, 0.036, 48.0),
        global_=(0.0, 0.0, 0.0),
        chroma=(0.01, -0.02, 0.05, 0.06),
        sat=(0.15, -0.18, 0.13, 0.18),
        hue=0.0,
        bril=(0.0, -0.01, 0.03, -0.02),
        vibrance=0.13,
        contrast=0.09,
        default_black=-0.0020,
    ),
    "editorial_magazine": dict(
        shadows=(-0.048, 0.020, 222.0),
        midtones=(0.012, 0.012, 42.0),
        highlights=(-0.020, 0.018, 46.0),
        global_=(0.0, 0.0, 0.0),
        chroma=(0.02, -0.02, 0.05, 0.06),
        sat=(0.16, -0.18, 0.14, 0.22),
        hue=0.0,
        bril=(0.0, -0.03, 0.04, -0.08),
        vibrance=0.14,
        contrast=0.16,
        default_black=0.0020,
    ),
}


def apply_print_compensation(p: dict, style_name: str) -> dict:
    """Adjust web colorbalancergb params for reflective photo paper dot gain."""
    out = {k: (tuple(v) if isinstance(v, (list, tuple)) else v) for k, v in p.items()}
    sY, sC, sH = out["shadows"]
    mY, mC, mH = out["midtones"]
    hY, hC, hH = out["highlights"]
    bG, bH, bM, bS = out["bril"]
    sG, sHi, sM, sSh = out["sat"]

    if style_name == "fisheye_editorial":
        out["shadows"] = (max(sY, -0.014), sC, sH)
        out["midtones"] = (mY + 0.002, mC, mH)
        out["highlights"] = (hY, max(0.0, hC - 0.002), hH)
        out["bril"] = (bG, bH, bM, max(bS, -0.02))
        out["sat"] = (sG, min(sHi + 0.04, 0.0), sM + 0.01, max(sSh - 0.02, 0.0))
        out["vibrance"] = out["vibrance"] + 0.02
        out["contrast"] = max(0.08, out["contrast"] - 0.02)
        out["default_black"] = 0.0008
    else:
        out["shadows"] = (max(sY, -0.020 if style_name != "portra_lobby_warm" else -0.022), sC, sH)
        out["midtones"] = (mY + 0.002, mC, mH)
        out["highlights"] = (min(hY + 0.006, -0.010), hC, hH)
        out["bril"] = (bG, max(bH, -0.03), bM, max(bS, -0.04))
        out["sat"] = (sG, min(sHi + 0.02, 0.0), sM, max(sSh - 0.02, 0.0))
        out["vibrance"] = out["vibrance"] + 0.02
        out["contrast"] = max(0.08, out["contrast"] - 0.03)
        out["default_black"] = 0.0002 if style_name == "portra_lobby_warm" else 0.0000
    return out


def pack_cb(p: dict) -> bytes:
    return struct.pack(
        "<32fi",
        *p["shadows"],
        *p["midtones"],
        *p["highlights"],
        *p["global_"],
        1.0, 0.0, 1.0,
        *p["chroma"],
        *p["sat"],
        float(p["hue"]),
        *p["bril"],
        0.1845, float(p["vibrance"]), 0.1845, float(p["contrast"]),
        1,
    )


def ensure_configdir(cfg_dir: Path) -> Path:
    cfg_dir.mkdir(parents=True, exist_ok=True)
    db_path = cfg_dir / "data.db"
    if not db_path.exists():
        shutil.copy2(find_base_data_db(), db_path)
    return db_path


def build_and_render(
    manifest_path: Path,
    cfg_dir: Path,
    mode: str,
    only: set[str] | None,
    skip_print_lift: bool,
    opencl: str,
):
    dt_cli = find_darktable_cli()
    manifest = json.loads(manifest_path.read_text())
    src_dir = Path(manifest["source_dir"]).expanduser()
    out_dir = Path(manifest["output_dir"]).expanduser()
    if mode == "print" and manifest.get("print_subdir", True) and out_dir.name != "ready":
        out_dir = out_dir / "ready"
    out_dir.mkdir(parents=True, exist_ok=True)

    db_path = ensure_configdir(cfg_dir)
    con = sqlite3.connect(db_path)

    def get_preset(op, name):
        row = con.execute(
            "SELECT op_version, op_params, blendop_version, blendop_params FROM presets WHERE operation=? AND name=?",
            (op, name),
        ).fetchone()
        if not row:
            raise RuntimeError(f"Preset not found in {db_path}: {op} / {name}")
        return row

    _, _, normal_bv, normal_bp = get_preset("exposure", "_builtin_scene-referred default")
    dn_ver, dn_p_base, dn_chroma_bv, dn_chroma_bp = get_preset("denoiseprofile", "_builtin_wavelets: chroma only")
    cb_ver, _, cb_bv, cb_bp = get_preset("colorbalancergb", "_builtin_basic colorfulness | natural skin")
    te_soft = get_preset("toneequal", "_builtin_compress shadows/highlights | EIGF | soft")
    te_med = get_preset("toneequal", "_builtin_compress shadows/highlights | EIGF | medium")
    df_ver, df_p, df_bv, df_bp = get_preset("diffuse", "_builtin_sharpen demosaicing | AA filter")

    jobs = []
    for entry in manifest["photos"]:
        fname = entry["file"]
        if only and fname not in only:
            continue
        style_name = entry.get("style", "portra_editorial")
        if style_name not in STYLE_PRESETS:
            raise ValueError(f"Unknown style '{style_name}'. Available: {list(STYLE_PRESETS)}")

        cb_params = dict(STYLE_PRESETS[style_name])
        if mode == "print" and not skip_print_lift and not entry.get("raw_print_calibrated", False):
            cb_params = apply_print_compensation(cb_params, style_name)

        if "wb_cool" in entry:
            wc = float(entry["wb_cool"])
            cb_params["global_"] = (0.0, wc, 232.0 if wc > 0 else 0.0)
        if "cb_overrides" in entry:
            cb_params.update(entry["cb_overrides"])

        ev = float(entry.get("ev", 0.0))
        if mode == "print" and not skip_print_lift and not entry.get("raw_print_calibrated", False):
            ev += float(entry.get("print_ev_lift", 0.18))
        black = float(entry.get("black", cb_params["default_black"]))

        sname = f"dteng_{mode}_{Path(fname).stem}"
        con.execute("DELETE FROM style_items WHERE styleid IN (SELECT id FROM styles WHERE name=?)", (sname,))
        con.execute("DELETE FROM styles WHERE name=?", (sname,))
        sid = con.execute("INSERT INTO styles (name, description, iop_list) VALUES (?, ?, ?)", (sname, style_name, "")).lastrowid

        items = []
        if "crop" in entry:
            l, t, r, b = entry["crop"]
            items.append((3, "crop", struct.pack("<ffffii", l, t, r, b, -1, -1), 1, normal_bp, normal_bv, 0, "", 0))

        ev_p = struct.pack("<iffffii", 0, black, ev, 50.0, -4.0, 0, 0)
        items.append((7, "exposure", ev_p, 1, normal_bp, normal_bv, 0, "", 0))

        is_raster = Path(fname).suffix.lower() in {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
        dn_mode = entry.get("dn_mode", "none" if is_raster else "full")
        if dn_mode != "none":
            dn_p = bytearray(dn_p_base)
            struct.pack_into("<f", dn_p, 0, 1.2 if dn_mode == "full" else 1.0)
            struct.pack_into("<f", dn_p, 8, float(entry.get("dn_str", 0.50 if dn_mode == "full" else 1.00)))
            dn_bv, dn_bp = (normal_bv, normal_bp) if dn_mode == "full" else (dn_chroma_bv, dn_chroma_bp)
            items.append((dn_ver, "denoiseprofile", bytes(dn_p), 1, dn_bp, dn_bv, 0, "", 0))

        te = entry.get("te", "none" if is_raster else "soft")
        if te in ("soft", "medium"):
            tv, tp, tbv, tbp = te_med if te == "medium" else te_soft
            items.append((tv, "toneequal", tp, 1, tbp, tbv, 0, "", 0))

        items.append((cb_ver, "colorbalancergb", pack_cb(cb_params), 1, cb_bp, cb_bv, 0, "", 0))

        if entry.get("sharpen", not is_raster):
            items.append((df_ver, "diffuse", df_p, 1, df_bp, df_bv, 0, "", 0))

        if "vignette" in entry:
            v = entry["vignette"]
            vig_p = struct.pack(
                "<ffffffiffii",
                float(v.get("scale", 78.0)),
                float(v.get("falloff", 55.0)),
                float(v.get("brightness", -0.22)),
                float(v.get("saturation", -0.08)),
                float(v.get("cx", 0.0)),
                float(v.get("cy", 0.0)),
                1, 1.0, 1.0, 0, 1,
            )
            items.append((4, "vignette", vig_p, 1, normal_bp, normal_bv, 0, "", 0))

        if "grain" in entry:
            g = entry["grain"]
            gr_p = struct.pack(
                "<ifff",
                2,
                float(g.get("iso", 1400.0)) / 213.2,
                float(g.get("strength", 30.0)),
                float(g.get("midtone_bias", 85.0)),
            )
            items.append((2, "grain", gr_p, 1, normal_bp, normal_bv, 0, "", 0))

        for idx, it in enumerate(items):
            con.execute("INSERT INTO style_items VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (sid, idx, *it))

        jobs.append((entry, sname))

    con.commit()
    con.close()

    for entry, sname in jobs:
        fname = entry["file"]
        src = Path(entry.get("src_override", src_dir / fname)).expanduser()
        dst = out_dir / f"{Path(fname).stem}.jpg"
        if dst.exists():
            dst.unlink()

        cmd = [dt_cli, str(src), str(dst), "--style", sname, "--hq", "true", "--icc-type", "SRGB"]
        if mode == "web":
            w = int(entry.get("width", 2048))
            h = int(entry.get("height", 2048))
            cmd += ["--width", str(w), "--height", str(h)]
            if entry.get("upscale"):
                cmd += ["--upscale", "true"]
            quality = int(entry.get("quality", 90))
        else:
            if "width" in entry and "height" in entry:
                cmd += ["--width", str(entry["width"]), "--height", str(entry["height"])]
                if entry.get("upscale"):
                    cmd += ["--upscale", "true"]
            quality = int(entry.get("quality", 100))

        cmd += [
            "--core",
            "--library", ":memory:",
            "--configdir", str(cfg_dir),
            "--conf", f"opencl={opencl}",
            "--conf", f"plugins/imageio/format/jpeg/quality={quality}",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0 or not dst.exists():
            print(f"ERROR {fname}: rc={res.returncode}\n{res.stdout}\n{res.stderr}", flush=True)
            continue

        with Image.open(dst) as im:
            dpi = im.info.get("dpi")
            icc_b = len(im.info.get("icc_profile", b""))
            sz = im.size
        size_str = f"{dst.stat().st_size / (1024*1024):5.2f} MB" if mode == "print" else f"{dst.stat().st_size / 1024:6.1f} KB"
        print(f"OK {dst.name:<28} {sz[0]}x{sz[1]} dpi={dpi} icc={icc_b}B  {size_str}", flush=True)


def main():
    ap = argparse.ArgumentParser(description="Batch render RAWs/JPEGs with Darktable 5.6.x CLI.")
    ap.add_argument("--manifest", required=True, help="Path to JSON recipe manifest")
    ap.add_argument("--configdir", required=True, help="Isolated scratch darktable configdir")
    ap.add_argument("--mode", choices=["web", "print"], default="web", help="Export mode: web (2048px q90) or print (full-res q100 300DPI)")
    ap.add_argument("--only", nargs="*", help="Optional list of filenames to render selectively")
    ap.add_argument("--no-print-lift", action="store_true", help="Disable automatic print paper compensation")
    ap.add_argument("--opencl", choices=["true", "false"], default="true", help="Enable/disable Darktable OpenCL GPU acceleration")
    args = ap.parse_args()
    build_and_render(
        Path(args.manifest),
        Path(args.configdir),
        args.mode,
        set(args.only) if args.only else None,
        args.no_print_lift,
        args.opencl,
    )


if __name__ == "__main__":
    main()
