# Darktable 5.6.2 Binary Module Struct Reference

Verified against **darktable 5.6.2** on macOS Apple Silicon (`little-endian`, `x86_64/arm64` standard C alignment).

## 1. `exposure` (op_version = `7`)
Format: `<iffffii` (28 bytes)
```python
struct.pack(
    "<iffffii",
    0,              # mode: 0 = manual
    float(black),   # black level correction (-0.0020 matte .. +0.0020 deep)
    float(ev),      # exposure in EV
    50.0,           # deflicker_percentile
    -4.0,           # deflicker_target_level
    0,              # compensate_exposure_bias (bool)
    0,              # compensate_hilite_pres (bool)
)
```

## 2. `colorbalancergb` (op_version = `5`)
Format: `<32fi` (132 bytes)
```python
struct.pack(
    "<32fi",
    shadows_Y, shadows_C, shadows_H,          # 4-ways shadows (H in degrees 0..360)
    midtones_Y, midtones_C, midtones_H,       # 4-ways midtones
    highlights_Y, highlights_C, highlights_H, # 4-ways highlights
    global_Y, global_C, global_H,             # 4-ways global linear offset
    1.0, 0.0, 1.0,                            # shadows_weight, white_fulcrum, highlights_weight
    chroma_shadows, chroma_highlights, chroma_global, chroma_midtones,
    sat_global, sat_highlights, sat_midtones, sat_shadows,
    hue_angle,                                # radians; keep 0.0 to avoid neutral shift
    bril_global, bril_highlights, bril_midtones, bril_shadows,
    0.1845, vibrance, 0.1845, contrast,       # mask_grey_fulcrum, vibrance, grey_fulcrum, contrast
    1,                                        # saturation_formula: 1 = JzAzBz perceptual
)
```

## 3. `denoiseprofile` (op_version from `presets` table, typically `12`)
Start from the built-in preset `_builtin_wavelets: chroma only` (`bytearray(dn_p_base)`):
- Offset `0` (`<f`): `radius` (`1.0` for chroma-only, `1.2` for full luminance+chroma)
- Offset `8` (`<f`): `strength` (`1.00` for chroma-only, `0.45–0.80` for full indoor high-ISO)
- Blendop: use `normal_bp`/`normal_bv` (from `exposure` `_builtin_scene-referred default`) for `full`, or `dn_chroma_bp`/`dn_chroma_bv` for `chroma`-only.

## 4. `toneequal` (op_version from `presets` table, typically `2`)
Fetch directly from `presets` table:
- `soft`: `_builtin_compress shadows/highlights | EIGF | soft`
- `medium`: `_builtin_compress shadows/highlights | EIGF | medium`

## 5. `diffuse` (op_version from `presets` table, typically `2`)
Fetch directly from `presets` table:
- `_builtin_sharpen demosaicing | AA filter` (optical detail restoration without halos).

## 6. `crop` (op_version = `3`)
Format: `<ffffii` (24 bytes)
```python
struct.pack(
    "<ffffii",
    float(left),    # cx: 0.0 .. 1.0
    float(top),     # cy: 0.0 .. 1.0
    float(right),   # cw: 0.0 .. 1.0 (right edge coordinate, NOT width)
    float(bottom),  # ch: 0.0 .. 1.0 (bottom edge coordinate, NOT height)
    -1, -1,         # ratio_n, ratio_d (-1 = free)
)
```

## 7. `grain` (op_version = `2`)
Format: `<ifff` (16 bytes)
```python
struct.pack(
    "<ifff",
    2,                       # channel (2 = Lab L)
    float(iso) / 213.2,      # scale / coarseness (e.g. ISO 1400 -> 6.566)
    float(strength),         # 0..100 (e.g. 30.0 analog 35mm, 12.0 subtle editorial)
    float(midtone_bias),     # 0..100 (e.g. 85.0)
)
```

## 8. `vignette` (op_version = `4`)
Format: `<ffffffiffii` (44 bytes)
```python
struct.pack(
    "<ffffffiffii",
    float(scale),       # e.g. 78.0
    float(falloff),     # e.g. 55.0
    float(brightness),  # negative darkens corners (e.g. -0.22 subtle, -0.36 spotlight)
    float(saturation),  # e.g. -0.08
    float(center_x),    # -1..1 offset from center (0.0 = centered)
    float(center_y),    # -1..1 offset from center
    1,                  # autoratio (bool)
    1.0, 1.0,           # whratio, shape
    0,                  # dithering
    1,                  # unbound
)
```

## 9. `darktable-cli` Export & DPI Facts
- **DPI:** `darktable-cli` natively writes JFIF `300×300 DPI` (`jfif_unit = 1`, `jfif_density = (300, 300)`) readable by macOS `sips` and print labs.
- **ICC:** `--icc-type SRGB` embeds the full `9012`-byte sRGB ICC profile.
- **Full-res print:** Omit `--width` and `--height`, pass `--hq true --conf plugins/imageio/format/jpeg/quality=100`.
- **Upscaling cropped JPEGs:** Pass `--width W --height H --upscale true --hq true`.
- **Sequential GPU execution:** Run `darktable-cli --conf opencl=true` sequentially rather than spawning many parallel GPU processes to avoid OpenCL contention.
