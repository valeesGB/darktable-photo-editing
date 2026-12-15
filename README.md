# darktable-photo-editing

A harness-agnostic **Agent Skill** and CLI toolkit for automated RAW/JPEG photo editing, consistent batch color grading, **300 DPI print preparation**, and **zero-quality-loss full-resolution retouching** using **Darktable 5.6.x CLI** and Python.

Works in any coding agent supporting the [Agent Skills](https://agentskills.io) standard (**Claude Code, Codex, Antigravity, Cursor, Gemini CLI, OpenCode**) or directly from the command line.

---

## How to Use

### 1. Prerequisites
- **Darktable 5.6.x** installed (launch it once so `~/.config/darktable/data.db` exists; set `DARKTABLE_CLI` / `DARKTABLE_DATA_DB` if non-standard).
- **Python 3.10+** with dependencies:
  ```bash
  pip install -r requirements.txt
  ```

### 2. Install as an Agent Skill
Clone directly into your harness's skills directory (or install via `npx skills`):

```bash
# Universal (~/.agents/skills — Antigravity, Codex, OpenCode, etc.)
git clone https://github.com/valeesGB/darktable-photo-editing ~/.agents/skills/darktable-photo-editing

# Claude Code
git clone https://github.com/valeesGB/darktable-photo-editing ~/.claude/skills/darktable-photo-editing

# Or via skills CLI
npx skills add valeesGB/darktable-photo-editing
```

Then prompt your agent naturally:
> *"Edit the RAWs in `~/Pictures/shoot` in a Warm Editorial Kodak Portra style for Instagram, and also export a 300 DPI 100% sRGB print set."*

### 3. Run Standalone via CLI
```bash
# 1. Meter RAWs/JPEGs and generate a compact contact sheet
python3 scripts/meter_batch.py --input ./raws --sheet ./scratch/contact.jpg

# 2. Batch render from a JSON manifest (web = 2048px q90, print = full-res q100 300DPI)
python3 scripts/dt_engine.py --manifest ./recipes.json --configdir ./scratch/dt_cfg --mode web
python3 scripts/dt_engine.py --manifest ./recipes.json --configdir ./scratch/dt_cfg --mode print

# 3. Optional: composite a local AI object-removal edit back onto the untouched 24MP original
python3 scripts/regional_composite.py \
  --orig ./backup_24mp.jpg --edited ./ai_removed.jpg --out ./final_24mp.jpg \
  --roi 0.13,0.20,0.47,1.00 --qa-dir ./scratch/
```

---

## How It's Built

```text
darktable-photo-editing/
├── SKILL.md                             # Harness-agnostic agent runbook & guardrails
├── scripts/
│   ├── meter_batch.py                   # RAW WB/luminance metering + compact contact sheet
│   ├── dt_engine.py                     # SQLite binary style packer + darktable-cli GPU renderer
│   └── regional_composite.py            # Zero-loss 24MP masked patch compositor + grain match
├── references/
│   ├── style_recipes.md                 # Calibrated film/editorial presets + print compensation
│   └── darktable_562_structs.md         # Verified Darktable 5.6.x C struct layouts
└── examples/
    └── recipes_example.json             # Manifest schema example
```

1. **Metering (`meter_batch.py`):** Uses `rawpy` to read camera white balance (`R/B`) and luminance percentiles (`mean/p50/p95/p99`), clusters shots by lighting environment (tungsten, cool lobby, twilight, circular fisheye), and renders a single `~200 KB` contact sheet.
2. **Binary Style Injection (`dt_engine.py`):** Clones `data.db` into an isolated scratch `--configdir`, packs verified Darktable 5.6.x C structs (`exposure` v7, `denoiseprofile` v12, `toneequal` v2, `colorbalancergb` v5, `diffuse` v2, plus optional `crop`/`vignette`/`grain`) into SQLite styles, and renders via `darktable-cli --library :memory: --hq true --icc-type SRGB` with OpenCL GPU acceleration.
3. **Print vs. Web Profiles:** `--mode web` exports `2048 px` JPEG `q90` (sharp on Retina, below social recompression thresholds). `--mode print` exports full native sensor resolution, JPEG `q100`, `300 DPI`, embedded `sRGB`, and applies paper dot-gain compensation (`+0.18 EV`, opened black toe/shadows, gentler contrast).
4. **Zero-Loss Retouching (`regional_composite.py`):** Subpixel-aligns an AI-edited working copy to the original 24MP export, builds a diff-guided feathered mask strictly inside `--roi`, matches border RGB, synthesizes matching high-ISO sensor grain, and composites only that patch onto untouched original pixels (`4:4:4` JPEG `q100`, `300 DPI`, original ICC).

---

## Why It's Built This Way

- **True optical RAW processing, not AI mush:** LLMs and diffusion editors hallucinate textures and downscale photos. Delegating demosaicing, profiled wavelet denoising, and perceptual (`JzAzBz`) color grading to Darktable's real scene-referred pipeline keeps 100% optical sharpness and camera fidelity.
- **Reproducible & non-destructive:** Never touches SD cards or `~/.config/darktable/library.db`. Every edit is a deterministic JSON manifest + revision log (`edit_notes.txt`) so single outliers can be re-rendered in seconds (`--only ...`).
- **Built for multimodal agent limits:** Inspecting 20+ full-resolution images quickly hits LLM inline media caps (e.g. 24 MiB). Compact contact sheets (`~200 KB`) and numerical patch stats let any vision-capable agent QA dozens of photos in a single turn.
- **Paper is reflective, screens are backlit:** Web-graded shadows crush into flat black on matte/lustre photo paper; automatic print compensation keeps dark suits and highlights balanced for labs like Saal Digital or WhiteWall.
- **Surgical 24MP retouching:** Keeping 90%+ of the image bit-for-bit untouched while matching local sensor grain inside the removed-object mask avoids the softness and face drift of full-frame AI edits.
