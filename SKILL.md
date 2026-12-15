---
name: darktable-photo-editing
description: >-
  End-to-end automated photo editing, color grading, batch RAW/JPEG processing,
  print preparation (300 DPI, 100% sRGB JPEG), and zero-quality-loss full-resolution
  retouching using Darktable 5.6.x CLI and Python. Use whenever the user asks to
  edit, color-grade, match, crop, retouch, or prepare photos for Instagram, web,
  or physical printing in a specific visual style (e.g., Kodak Portra, Warm
  Editorial, Analog 35mm Roll, Editorial Magazine, or matching a reference photo).
---

# Darktable Photo Editing Skill

Harness-agnostic, reproducible darkroom workflow powered by **Darktable 5.6.x CLI** (`darktable-cli`) and Python (`rawpy`, `Pillow`, `numpy`). Works in any coding agent that supports the Agent Skills standard (Claude Code, Codex, Antigravity, Cursor, Gemini CLI, OpenCode) or standalone via CLI.

## Non-Negotiable Rules

1. **Never write to an SD card or camera volume** (e.g. `/Volumes/...`, `/media/...`). Copy RAWs to a local working directory before processing.
2. **Never overwrite untouched user JPEGs without a backup.** Copy originals to a local backup directory first.
3. **Never modify the user's global Darktable database (`~/.config/darktable/`).** Always clone `data.db` into an isolated scratch `--configdir` and pass `--library :memory:`.
4. **Keep agent visual inspection compact.** Never load full-resolution 24MP exports into an agent's context window—always inspect via resized contact sheets (`~150–350 KB`, `~1400 px` wide) or targeted `~1000 px` comparison crops.
5. **Maintain `edit_notes.txt`.** Keep a versioned revision log (`v1`, `v2`, ...) inside the output directory recording lighting groups, recipes, and iterations.

## Prerequisites

- **Darktable 5.6.x** (`darktable-cli` on `PATH`, at `/Applications/darktable.app/Contents/MacOS/darktable-cli`, or via `DARKTABLE_CLI`).
- **Python 3.10+** with `numpy`, `Pillow`, and `rawpy` (see `requirements.txt`).
- Darktable must have been launched at least once so its preset database (`data.db`) exists (or point `DARKTABLE_DATA_DB` to it).

---

## 6-Step Autonomous Pipeline

### Step 1: Intake, Backup & Metering
Run [scripts/meter_batch.py](./scripts/meter_batch.py) on the local source directory:
```bash
python3 scripts/meter_batch.py \
  --input <source_dir> \
  --sheet <scratch/raw_contact.jpg>
```
This logs orientation, camera WB ratio (`R/B`), and luminance percentiles (`mean`, `p50`, `p95`, `p99`), flags likely circular fisheyes (`p50 <= 6.5` and `p99 >= 90`), and writes ONE compact contact sheet for visual review.

Cluster photos by lighting environment before grading:
- **Warm tungsten indoor:** `wb_RB ~ 0.45–0.65`
- **Cool lobby / fluorescent:** `wb_RB ~ 0.80–1.10`
- **Daylight / twilight / flash:** `wb_RB ~ 1.25–1.90`
- **Circular fisheye:** very dark outer rim (`p50 <= 6.5`)

### Step 2: Style Translation & Per-Photo Calibration
Translate the user's target look (or reference photo) into a JSON manifest (see [examples/recipes_example.json](./examples/recipes_example.json)) using the verified presets in [references/style_recipes.md](./references/style_recipes.md) and binary structs in [references/darktable_562_structs.md](./references/darktable_562_structs.md).

Core calibration rules:
- **Anchor to one hero frame** in the main lighting group and match skin luminance and dark-clothing `R/B` across frames.
- **Compensate cool/greenish ambient light** using warm midtone/highlight shifts (`portra_lobby_warm`) rather than shifting global `hue_angle` (which turns neutral greys brown).
- **Never apply `global_C > 0` to circular fisheyes**—linear additive offsets tint the pitch-black circular outer border. Keep `global_C = 0.0` and `black >= +0.0008`.
- **Protect bright walls and white garments:** default to `toneequal = "soft"`; use `"medium"` only on extreme dynamic range scenes, keeping white highlights around `p99 ≈ 210–230` (creamy ivory, neither muddy grey nor clipped).

### Step 3: Export Target (`web` vs. `print`)

| Setting | `--mode web` (Instagram / Retina) | `--mode print` (Photo Labs / FineArt) |
| :--- | :--- | :--- |
| **Resolution** | `2048 px` max edge (`--hq true`) | Full native sensor resolution (`--hq true`) |
| **JPEG Quality** | `90` (`~260–900 KB`, avoids social recompression) | `100` (`12–45 MB`) |
| **Color & DPI** | Embedded `sRGB` ICC | Embedded `sRGB` ICC + verified `300×300 DPI` |
| **Tone Curve** | Deep classical shadows (`black +0.0006`, `shadows_Y -0.038`, `contrast +0.15`) | **Paper compensation:** `+0.18 EV`, open black toe (`0.0000`), `shadows_Y -0.020`, `brilliance_shadows -0.04`, `contrast +0.12`, `vibrance +0.16` |
| **Output Path** | `<output_dir>/<stem>.jpg` | `<output_dir>/ready/<stem>.jpg` (isolated from RAWs) |

### Step 4: Batch Render via `dt_engine.py`
Run [scripts/dt_engine.py](./scripts/dt_engine.py):
```bash
python3 scripts/dt_engine.py \
  --manifest <scratch/recipes.json> \
  --configdir <scratch/dt_cfg> \
  --mode web   # or --mode print
```
Use `--only FILE1.ARW FILE2.ARW` to re-render outliers selectively. The script automatically verifies pixel dimensions, `DPI`, and embedded `sRGB` ICC profile on every exported JPEG.

### Step 5: Visual & Numerical QA Loop
1. Generate ONE compact contact sheet of the rendered outputs (`~150–350 KB`) and inspect it with your vision tool.
2. For tight color continuity across scenes, build a compact side-by-side strip against the anchor hero shot and verify sampled patch `lum` (within `±3`) and `R/B` (within `±0.04`).
3. Re-render only outliers (`--only ...`) until the batch feels like one cohesive roll.
4. Append the revision summary and parameter table to `<output_dir>/edit_notes.txt`.

### Step 6: Zero-Quality-Loss Object Removal / Retouching (Optional)
Never replace a full-resolution photo with raw AI image-editor output (which downscales and subtly alters untouched faces/textures):
1. Back up the full-resolution Darktable export.
2. Send a working copy (`~2000–2400 px` PNG) to any image-editing tool/model (e.g., Gemini/Nano Banana image edit, GPT Image, Photoshop Generative Fill, or local inpainting) instructing it to remove ONLY the unwanted subject/object while keeping framing and colors identical.
3. Run [scripts/regional_composite.py](./scripts/regional_composite.py) to align, build a tightly feathered diff-guided mask inside the object's normalized `--roi`, match border RGB, synthesize matching local high-ISO sensor grain, and composite ONLY that patch onto the untouched full-res original:
```bash
python3 scripts/regional_composite.py \
  --orig <backup_fullres.jpg> \
  --edited <ai_edited.jpg> \
  --out <final_fullres.jpg> \
  --roi 0.13,0.20,0.47,1.00 \
  --qa-dir <scratch/>
```
4. Inspect `qa_full.jpg`, `qa_seam.jpg` (100% crop), and `qa_mask.jpg` to verify zero seam and zero bleed onto protected subjects.
