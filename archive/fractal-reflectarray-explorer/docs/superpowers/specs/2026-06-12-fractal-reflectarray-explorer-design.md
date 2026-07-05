# Fractal Reflectarray Explorer — Design

**Date:** 2026-06-12
**Source paper:** D. Oloumi et al., "Miniaturized Reflectarray Unit Cell Using Fractal-Shaped Patch-Slot Configuration," IEEE Antennas and Wireless Propagation Letters, vol. 11, 2012 (`/opt/data/projects/Miniaturized-Reflectarray-Unit-Cell-Using-Fractal-Shaped-Patch-Slot-Configuration.pdf`)

## Purpose

An interactive, browser-based **engineering explorer** for the paper's core ideas: Minkowski fractal patch-slot reflectarray unit cells, slot-length phase tuning, and how unit-cell miniaturization widens the grating-lobe-free beam-scanning range. Single user (the paper's reader), opened locally by double-clicking an HTML file.

Not a simulator: all curves come from an analytic resonator model **calibrated to the paper's measured data** (Tables I–II). The UI states this explicitly in a footer.

## Deliverable & packaging

Project at `/opt/data/projects/fractal-reflectarray-explorer/`, its own git repo:

```
index.html            — all UI, layout, SVG/Canvas rendering, interactions
model.js              — pure math + paper data tables (UMD-style: window global
                        + CommonJS export guard) so the same file runs in the
                        browser via <script src> and under node --test
tests/model.test.mjs  — node:test unit tests, zero dependencies
docs/superpowers/specs/2026-06-12-fractal-reflectarray-explorer-design.md
```

No build step, no network dependencies, works from `file://` (plain scripts, no ES modules).

## Layout & interaction

One page: shared control bar on top, two panels side by side (stack vertically under ~900 px width).

### Control bar
- **Patch shape:** segmented buttons — Square / 1st Minkowski / 2nd Minkowski / 3rd Minkowski. The 3rd-order button carries a small "extrapolated" badge (see Calibration): its geometry is exact, but its electrical parameters are extrapolated beyond the paper's data.
- **Frequency slider:** 7–12 GHz; default jumps to the selected shape's f_Δ (10.4 / 8.7 / 8.3 GHz measured; ≈8.21 GHz extrapolated for 3rd order)
- **Element spacing slider:** in mm, with the current grating-lobe-free limit `d < λ/(1+|sin θ₀|)` drawn as a moving marker
- **Array size:** N = 15 / 21 / 31 elements (1-D linear array)

### Left panel — Unit cell (SVG)
- Drawn-to-scale layered view: fractal patch on top, ground-plane slot beneath (6.5 × 6.5 mm cell, 31-mil RO4003 noted in caption)
- Switching fractal order animates the Minkowski generation (vertex morph, ~400 ms, ease-in-out), reproducing the paper's Fig. 1(b) sequence
- **Inspected-element slot slider** (Ls = 0–6 mm): live readout of modeled reflection phase at the current frequency, modeled |Γ| in dB, and the shape's available phase swing Δ

### Right panel — Beam steering (Canvas)
- Linear reflectarray of unit-cell thumbnails (each drawn with its own slot length), feed horn at a fixed focal height above array center, far-field pattern in polar dB form
- **Drag the beam arrow** to target angle θ₀ (clamped to ±60°). Full chain on every drag/slider change:
  1. each element n computes required phase `φ_req,n = k·R_n − k·x_n·sin θ₀` (R_n = feed-to-element distance)
  2. inverts the unit-cell model → slot length per element
  3. element thumbnails redraw with their new slots
  4. far-field pattern recomputes from achieved (clamped) phases and per-element |Γ| amplitudes
- Elements whose required phase is **unreachable** (outside the shape's phase swing, mod 360°) are flagged red; their phase is clamped, so the pattern degrades honestly
- Grating lobes emerge naturally from the array factor when spacing/scan exceed the limit — the paper's miniaturization payoff is demonstrated by switching Square → 2nd Minkowski, tightening spacing, and re-scanning

### Footer
One line: "Analytic model calibrated to measured data from Oloumi et al., IEEE AWPL 2012 — not full-wave simulation."

## Math models (`model.js`)

### 1. Minkowski geometry generator
Iterated edge replacement on a square outline. Per iteration: divide each edge in thirds, displace the middle third inward by `w·(L/3)`, `w = 3/4` (paper's value). Orders n = 0, 1, 2, 3 (the paper stops at 2; order 3 is a straightforward additional iteration). Outer bounding box fixed across orders (the paper's same-footprint premise). Also generates the matching fractal slot outline for the ground plane.

### 2. Calibrated unit-cell reflection model
Γ(f) of a lossy parallel-RLC resonator seen through a normalized impedance — yields the reflectarray phase S-curve and the loss dip from one model. Per-shape calibration to **measured** values:

- `fr(shape, Ls)`: monotone cubic (Fritsch–Carlson) through Table I measured points

  | shape | Ls=0 | 2 | 4 | 6 mm |
  |---|---|---|---|---|
  | Square | 11.23 | 11.16 | 10.65 | 9.82 GHz |
  | 1st Minkowski | 9.45 | 9.30 | 8.77 | 7.92 GHz |
  | 2nd Minkowski | 8.80 | 8.68 | 8.20 | 7.42 GHz |

- Loss `R(shape, Ls)`: interpolated so |Γ| dips match Table I S11 (−0.95 … −2.4 dB square; −2.0 … −3.9 dB 1st; −3.8 … −4.8 dB 2nd)
- Q per shape: tuned so max phase swing Δ at f_Δ matches Table II measured values (258° / 305° / 314°); steeper slope for fractals reflects the paper's bandwidth trade-off

**3rd-order Minkowski (extrapolated).** The paper has no order-3 data, and itself observes that most of the improvement comes from the 1st iteration with the 2nd "incremental." Order-3 electrical parameters are therefore extrapolated by continuing the diminishing-increment trend, `v₃ = v₂ + r·d₂` with `d₁ = v₁ − v₀`, `d₂ = v₂ − v₁`:

- **fr(Ls) points, Δ, f_Δ:** per-quantity ratio `r = d₂/d₁` (if `|d₁|` is negligible, `r = 1`). Example: fr at Ls = 0 → 11.23, 9.45, 8.80 gives d₁ = −1.78, d₂ = −0.65, r = 0.365, v₃ ≈ 8.56 GHz. Yields Δ ≈ 315.7°, f_Δ ≈ 8.21 GHz, and an fr(Ls) curve that stays monotone and below 2nd order.
- **Loss (S11) points:** per-point ratios on the measured loss values produce a non-monotonic loss-vs-Ls curve (measurement noise dominates the increments), so loss instead uses a single uniform shift: `r̄ = mean(d₂)/mean(d₁)` across the four Ls points, `s11₃(Ls) = s11₂(Ls) + r̄·mean(d₂)` (≈ −0.98 dB). This continues the across-order trend while preserving the measured monotone Ls-shape.

The UI badges every 3rd-order readout "extrapolated — not measured in the paper."

API consumed by the UI:
- `phase(shape, Ls, f)` → degrees; `gammaMag(shape, Ls, f)` → linear
- `slotForPhase(shape, f, targetPhaseDeg)` → bisection over Ls ∈ [0, 6] (valid because `fr(Ls)` is monotone); returns `{Ls, reachable}` — when the target (taken mod 360° into the swing window) is outside the achievable range, returns the clamped endpoint with `reachable: false`

### 3. Reflectarray array factor
`AF(θ) = Σₙ |Γₙ| · cos^q(θₙ_feed) · exp(j(k·xₙ·sin θ + φₙ_achieved))`, q ≈ 1 feed taper, evaluated at ~720 angles over ±90°, plotted normalized in dB (floor −40 dB). Grating-lobe-free limit shown as `d/λ < 1/(1+|sin θ₀|)`.

## Error handling
Inputs are all clamped sliders/drags, so genuine error paths are minimal by design:
- Unreachable element phase → red flag + clamp (a feature, surfaced visually)
- Beam drag clamped to ±60°
- Frequency/spacing/slot sliders hard-clamped to their ranges

## Performance
All recomputation synchronous inside `requestAnimationFrame` per input event. Worst case ≈ 31 elements × 720 angles of complex sums — well under 1 ms; 60 fps throughout. Fractal morph animation interpolates vertex arrays (lower-order outline gets collinear points inserted to match higher-order vertex count, then eases to target).

## Testing
Unit tests (`node --test`, no dependencies) on the pure math:
- Fractal generator: vertex counts per order (including order 3), fixed bounding box, perimeter ratio per iteration
- Calibration: `fr` reproduces Table I points exactly; Δ at f_Δ within ±5° of Table II
- Extrapolation: order-3 values continue the monotone trend (fr below 2nd-order values, Δ slightly above 314°, loss slightly above 2nd order) and match the geometric-decay formula
- Inversion: `slotForPhase(phase(Ls))` round-trips across Ls ∈ [0, 6]; out-of-swing targets report `reachable: false`
- Array factor: broadside case peaks at 0°; a known over-spaced case puts a grating lobe at the predicted angle

Final verification: open `index.html` with Playwright, drive shape buttons / sliders / beam drag, screenshot both panels, confirm red-flag and grating-lobe behaviors visually.

## Out of scope (YAGNI)
- 2-D planar arrays, mutual-coupling modeling, variable indentation w, substrate parameter sweeps, reconfigurable/MEMS dynamics, export/share features, fractal orders above 3.
