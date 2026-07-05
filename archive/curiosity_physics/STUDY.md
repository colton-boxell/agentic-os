# Study Overview — UHECR/LIV/UWB Precursor Connection

## The Core Insight

**Daniel Oloumi's UWB radar work (grad research) and ultra-high-energy cosmic ray (UHECR) air shower anomalies are measuring the same physics: the precursor structure of a dispersive medium.**

- **UWB radar:** Medium = engineered dielectric (Lorentz oscillators). Daniel filtered "superluminal artifacts" = **Sommerfeld-Brillouin precursors** — the causal front of the pulse.
- **UHECR showers:** Medium = quantum spacetime (Planck-scale foam). "Fuzziness" in X_max, muon content, composition = **precursor structure of quantum gravity**.

The "superluminal" artifacts Daniel removed aren't noise — they're the **transfer function of the medium**. UHECRs are doing the same measurement on spacetime itself.

---

## Why This Matters

| Domain | Measurement | "Anomaly" | Real Meaning |
|--------|-------------|-----------|--------------|
| UWB radar | Time-domain pulse through dielectric | Precursor chirp, apparent superluminal v_g | Causal front velocity = c; dispersion encodes medium structure |
| UHECR air showers | Extensive air shower development | X_max shift, muon deficit, composition bias | Modified dispersion from QG; precursor structure of spacetime |

**Noether's theorem clarification:** Lorentz *boost* violation ≠ energy non-conservation. Time-translation (energy) and boost generators are independent in the Poincaré group. LIV modifies *kinematics* (thresholds, inelasticity), not necessarily conservation laws.

---

## Theoretical Bridge

### Precursor Math (Jakobsen & Mansuripur 2019)
```
E(z₀,t) = 2 Re ∫ ℰ(ω) exp[iω(n(ω)z₀/c - t)] dω
Saddle-point condition: d/dω [ω(n(ω) - τ)] = 0, τ = ct/z₀
```

Two saddle-point families → two precursors:
- **Sommerfeld:** ω → ±∞ (real axis), chirped from ∞, arrives at t = z₀/c (luminal front)
- **Brillouin:** ω near 0 (imaginary axis), chirped up to ωₛ, arrives later

### LIV Math (HMSR / SimProp / CONEX)
```
Modified Mandelstam s: s = (E_p + ε)² - (p_p[1 + f_p/2] + p_γ)²
Modified inelasticity: K_LIV(E_p, ε') drops dramatically for f_p ~ 10⁻²³
Vacuum Cherenkov threshold: E_th = m/√(2κ)
X_max shift: ΔX_max ≈ -15 g/cm² at 3 EeV for κ = 10⁻²⁰
```

### The Mapping
| UWB Precursor | UHECR Observable | LIV Parameter |
|---------------|------------------|---------------|
| Sommerfeld chirp rate dω/dt | X_max shift vs. energy | f_p(E) slope |
| Brillouin onset delay | Muon content deficit | κ (photon sector) |
| Precursor/main overlap distance | Composition reconstruction bias | f_π/f_p ratio |

---

## Testable Prediction

**Re-analyze Daniel's UWB data with LIV-modified dispersion as the medium model.** Fit `f_p(E)` to the measured precursor structure. If it converges to a universal form `f_p(E) ~ (E/E_Planck)²` → **UWB radar in complex media is an analogue quantum gravity simulator.**

---

## Simulation Targets (Ready to Run)

| Code | Purpose | LIV Entry Point |
|------|---------|-----------------|
| **SimProp** | UHECR propagation, GZK horizon | `src/physics/PhotopionProduction.cpp` |
| **CONEX** | Air shower development, X_max | `src/VChRadiation.cc` |
| **CRPropa3** | Full propagation + showers | `src/modules/LIVPropagation.cpp` |

All three are C++ with Python bindings. No official Docker images found — build from source.

---

## Next Steps (Priority Order)

1. **Saddle-point derivation** — Exact formulas for ω_inst(t), A(t) from Jakobsen & Mansuripur (pure math, no deps)
2. **Toy FDTD simulation** — 1D Lorentz medium + LIV term; Hilbert transform → precursor chirp; map to X_max
3. **Build SimProp/CONEX/CRPropa3** — Run LIV-modified showers locally
4. **Daniel's data** — If accessible, request Lorentz parameters (ω_p, ω_0, γ, thickness) for concrete fit

---

## Files in This Project

- `PROGRESS.md` — Session log, completed/attempted/next steps
- `SOURCES.md` — 34 cited papers + 3 code repos
- `STUDY.md` — This file (high-level overview)