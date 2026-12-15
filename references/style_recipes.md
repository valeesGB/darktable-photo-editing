# Verified Darktable 5.6.x Style Recipes

All presets below use Darktable 5.6.x scene-referred defaults (`RCD` demosaic, camera WB + `CAT16` color calibration, camera input profile, scene-referred tone mapping) with the module stack:
`exposure (v7) → denoiseprofile (v12) → toneequal (v2) → colorbalancergb (v5) → diffuse (v2: sharpen demosaicing | AA filter)` (+ optional `crop v3`, `vignette v4`, `grain v2`).

---

## 1. `portra_editorial` — Warm Editorial / Kodak Portra (Web / Instagram)
*Classical rich shadows + crisp cool-slate darks + luminous warm skin + creamy highlight rolloff.*
- **exposure:** `black = +0.0006`, calibrated per-photo `ev`
- **toneequal:** `soft` (`medium` only for extreme dynamic range)
- **denoiseprofile:** `chroma` (`1.00`) for clean low-ISO; `full` (`radius=1.2`, `str=0.45–0.80`) for indoor high-ISO
- **colorbalancergb (v5, JzAzBz):**
  - Shadows: `Y = -0.038, C = 0.022, H = 225.0°`
  - Midtones: `Y = +0.004, C = 0.010, H = 42.0°`
  - Highlights: `Y = -0.032, C = 0.016, H = 46.0°`
  - Global: `Y = 0.0, C = 0.0020, H = 232.0°` *(keeps dark suits/blacks clean cool-slate instead of reddish-brown; dial to `0.0011` on cooler native camera WB)*
  - Chroma: `shadows +0.03, highlights -0.02, global +0.06, midtones +0.06`
  - Saturation: `global +0.16, highlights -0.18, midtones +0.14, shadows +0.24`
  - Brilliance: `global 0.0, highlights -0.04, midtones +0.03, shadows -0.09`
  - `hue_angle = 0.0`, `vibrance = +0.14`, `contrast = +0.15`, `grey_fulcrum = 0.1845`

---

## 2. `portra_lobby_warm` — Cool Lobby / Fluorescent / Blue-Hour Variant
*Neutralizes cool/greenish ambient light (`wb_RB ~ 0.85–1.35`) without shifting neutral greys brown (`hue_angle` stays `0.0`).*
- **exposure:** `black = +0.0008` (web) / `+0.0002` (print)
- **colorbalancergb (v5):**
  - Shadows: `Y = -0.040, C = 0.022, H = 225.0°` (print: `Y = -0.022`)
  - Midtones: `Y = +0.004, C = 0.018, H = 38.0°` (print: `Y = +0.006`)
  - Highlights: `Y = -0.030, C = 0.022, H = 44.0°` (print: `Y = -0.024`)
  - Global: `Y = 0.0, C = 0.0010, H = 232.0°`
  - Same chroma/saturation/vibrance/contrast as `portra_editorial` (or print deltas below).

---

## 3. `portra_print` — Print-Optimized Paper Compensation
*Reflective photo paper (Fujifilm DP II Matte/Silk, Hahnemühle Baryta/Photo Rag) prints shadows ~0.3–0.5 stops darker than backlit displays.*
Applied automatically by `dt_engine.py --mode print`:
- **exposure:** `ev += 0.18`, `black = 0.0000` (normal) / `+0.0002` (lobby) / `+0.0008` (fisheye)
- **colorbalancergb:**
  - `shadows_Y = -0.020`, `brilliance_shadows = -0.04`
  - `midtones_Y = +0.006`, `highlights_Y = -0.026`, `brilliance_highlights = -0.03`
  - `saturation_highlights = -0.16`, `saturation_shadows = +0.22`
  - `vibrance = +0.16`, `contrast = +0.12`
- **Highlight QA target:** White walls, shirts, and paper should measure `p99 ≈ 208–232` (neither muddy grey `<195` nor clipped bare paper `255`).

---

## 4. `fisheye_editorial` — Circular Fisheye (Pitch-Black Rim Safe)
*CRITICAL: `global_C` MUST remain `0.0` so linear additive offsets never tint the pitch-black circular outer border.*
- **exposure:** `black = +0.0012` (web) / `+0.0008` (print)
- **colorbalancergb (v5):**
  - Shadows: `Y = -0.025` (print `-0.014`), `C = 0.010, H = 225.0°`
  - Midtones: `Y = +0.005` (print `+0.007`), `C = 0.020, H = 48.0°`
  - Highlights: `Y = -0.010, C = 0.038` (print `0.036`), `H = 56.0°`
  - Global: `0.0, 0.0, 0.0`
  - Chroma: `0.0, -0.04, 0.04, 0.03`
  - Saturation: `global +0.16, highlights -0.38` (print `-0.34`), `midtones +0.06, shadows +0.20`
  - Brilliance: `0.0, -0.02, +0.03, -0.05` (print `-0.02`)
  - `vibrance = +0.08` (print `+0.10`), `contrast = +0.14` (print `+0.12`)

---

## 5. `analog_35mm_roll` — Matte 35mm Film Roll (Smartphone JPEGs / Candid)
- **exposure:** `black = -0.0020`, `ev = +0.10` to `+0.26`
- **colorbalancergb (v5):**
  - Shadows: `Y = +0.012..0.014, C = 0.022, H = 218.0°`
  - Midtones: `Y = +0.006, C = 0.018..0.024, H = 44.0°`
  - Highlights: `Y = -0.012, C = 0.030..0.036, H = 48.0°`
  - `vibrance = +0.13`, `contrast = +0.09`
- **vignette (v4):** `scale = 78.0, falloff = 55.0, brightness = -0.22, saturation = -0.08`
- **grain (v2):** `ISO = 1400`, `strength = 30.0`, `midtone_bias = 85.0`

---

## 6. `editorial_magazine` — High-Contrast Spotlight Editorial
- **exposure:** `black = +0.0020`, calibrated `ev`
- **colorbalancergb (v5):** `shadows_Y = -0.048 @ 222°`, `midtones_Y = +0.012 @ 42°`, `contrast = +0.16`
- **vignette (v4):** `brightness = -0.36` (centered on main subject via `cx, cy`)
- **grain (v2):** `ISO = 900`, `strength = 12.0`, `midtone_bias = 85.0`

---

## 7. Adapting to Any New Style Request
Start from `portra_editorial` and pass `cb_overrides` in the manifest:
- **Shadow mood:** `shadows` `Y` (`+0.012` matte ↔ `-0.048` deep glossy), `H` (`210–235°` cool slate, `30–50°` warm sepia).
- **Skin & highlight warmth:** `midtones` `C` (`0.008–0.024` @ `38–48°`), `highlights` `C` (`0.012–0.038` @ `44–56°` warm or `200–225°` cool).
- **Dark-clothing neutrality:** `global_` `C` (`0.0000–0.0025` @ `232°`).
- **B&W:** `sat = (-1.0, 0.0, 0.0, 0.0)`, `chroma = (0.0, 0.0, -1.0, 0.0)`, higher `contrast` (`+0.18..+0.28`), optional `grain`.
