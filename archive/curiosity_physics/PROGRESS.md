# Progress Log — UHECR/LIV/UWB Precursor Research

**Date:** 2026-06-24  
**Session:** Hermes Agent (Nemotron 3 Ultra)  
**Context:** Exploring connection between Daniel Oloumi's UWB radar precursor filtering and UHECR Lorentz Invariance Violation signatures

---

## Completed

### 1. Literature Search & Paper Retrieval
- **Sommerfeld-Brillouin precursors in UWB/dispersive media** — 18 papers retrieved via Firecrawl research search
  - Key paper: *Jakobsen & Mansuripur, "On the Nature of the Sommerfeld-Brillouin Forerunners"* (arXiv:1911.03590)
  - Core math: Saddle-point asymptotics for Lorentz-model dielectric, precursor chirp rates, front velocity = c
- **LIV in UHECR propagation & air showers** — 18 papers retrieved
  - Key papers:
    - *Homogeneously Modified Special Relativity (HMSR) + SimProp* (arXiv:2110.09900) — modified Mandelstam s, inelasticity K(s), GZK horizon
    - *Vacuum Cherenkov in CONEX* (arXiv:2303.05849) — X_max shift ~15 g/cm² at 3 EeV for κ=10⁻²⁰, mass threshold effects
    - *Photon decay bounds* (arXiv:1710.02507, 0811.2230, 0906.1735)

### 2. Conceptual Synthesis (Delivered to User)
- **Precursor ↔ LIV mapping table** — Daniel's filtered "superluminal artifacts" = causal front of dispersive medium; UHECR shower "fuzziness" = precursor structure of quantum spacetime
- **Noether/LIV clarification** — Lorentz boost violation ≠ energy non-conservation; independent Poincaré generators
- **Transactional interpretation link** — Sommerfeld precursor = advanced wave (future absorber), Brillouin = retarded wave (past source)
- **Testable prediction** — Re-analyze UWB data with LIV-modified dispersion as medium model; fit f_p(E) to precursor structure

### 3. Code/Simulation Targets Identified
| Code | Repo | LIV Implementation Location |
|------|------|----------------------------|
| SimProp | github.com/SimProp/SimProp | src/physics/PhotopionProduction.cpp |
| CONEX | github.com/conex-air-shower/conex | src/VChRadiation.cc (per arXiv:2303.05849) |
| CRPropa3 | github.com/CRPropa/CRPropa3 | src/modules/LIVPropagation.cpp |

---

## Attempted (Stream Stalled)

### 1. Toy FDTD Simulation (Subagent Task 0)
**Goal:** Python script simulating Gaussian pulse + step modulation in Lorentz medium with LIV term δn_LIV ~ (E/E_Planck)²
- Extract precursor chirp via Hilbert transform / wavelet analysis
- Map: precursor onset delay → X_max shift, precursor/main overlap → composition bias
- **Status:** Subagent started, stream stalled mid `write_file` — no output produced

### 2. Saddle-Point Derivation (Subagent Task 1)
**Goal:** Exact formulas from Jakobsen & Mansuripur for:
- Sommerfeld saddle points: ω_s ~ ±∞ on real axis, ω_inst(t) ~ (t - z₀/c)^(-1/2)
- Brillouin saddle points: near origin on imaginary axis
- Amplitude envelopes A_Sommerfeld(t), A_Brillouin(t)
- Transition time τ_trans where precursors overlap
- **Status:** Subagent fetched paper content (35KB), began derivation, stream stalled mid `write_file`

### 3. Docker/Container Check (Subagent Task 2)
**Goal:** Check CONEX, SimProp, CRPropa3 for official Docker images / containerization
- Provide `docker pull` commands, usage examples, LIV module enablement
- **Status:** Subagent timed out after 600s (11 API calls) — likely stuck on slow GitHub/Docker Hub requests

---

## Next Steps (When Resuming)

1. **Re-run subagent tasks sequentially** (not parallel) to avoid timeout/stalls
2. **Priority order:**
   - Saddle-point derivation (pure math, no network) → Task 1
   - Docker check (quick web searches) → Task 2
   - Toy simulation (heavy compute, local only) → Task 0
3. **Alternative:** Write saddle-point formulas directly from paper content already in context (no subagent needed)
4. **Daniel's data:** If accessible, request specific Lorentz parameters (ω_p, ω_0, γ, sample thickness) for concrete mapping

---

## Key Equations Captured (for quick restart)

**Lorentz model:** `n(ω) = 1 + ω_p²/(ω_0² - ω² - iγω)`

**Saddle-point condition:** `d/dω [ω(n(ω) - τ)] = 0` where `τ = ct/z₀`

**Sommerfeld (|ω|→∞):** `n(ω) → 1 - ½(ω_p/ω)²` → saddle points at `ω ~ ±∞`, front at `t = z₀/c`

**Brillouin (ω→0):** `n(ω) ≈ n(0) + n'(0)ω` → saddle points near imaginary axis

**HMSR modified s:** `s = (E_p + ε)² - (p_p[1 + f_p/2] + p_γ)²` with `f_p(p_p)` = proton LIV function

**VCh threshold:** `E_th = m/√(2κ)` for photon-sector LIV parameter κ

**X_max shift:** ΔX_max ≈ -15 g/cm² at 3 EeV for κ = 10⁻²⁰ (CONEX/SIBYLL 2.3d)

---

## Files in Context
- `/opt/data/projects/trading/OpenAlice/CLAUDE.md` — OpenAlice architecture (workspace launcher + UTA injector)
- `/opt/data/projects/amazon_storefront/` — Complete FBA pipeline design (not relevant to this thread)
- Firecrawl research results cached in session memory