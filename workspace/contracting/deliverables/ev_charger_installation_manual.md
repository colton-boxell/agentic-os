# EV Charger (Level 2 EVSE) Installation Manual — Edmonton, Alberta

> **DISCLAIMER — READ FIRST.** This document is informational only. All electrical work must comply with the current **Canadian Electrical Code (CEC)** as adopted under the **Alberta Safety Codes Act**, and with City of Edmonton permit requirements. An electrical permit is required for every EVSE installation. Unless you qualify for a homeowner permit (see §1.2), the work must be performed by a licensed electrical contractor. Where this manual flags **[verify with AHJ/manufacturer]**, confirm with the Authority Having Jurisdiction or the product's installation manual before proceeding — do not guess.

*Prepared by the contracting project (Theo, draft; Grace, field review; sources: ESA Bulletin 86-1-6, Technical Safety BC EVSE/EVEMS bulletin, SCC recognized-marks list, City of Edmonton electrical permit page, ASCA permit application, manufacturer/comparison pages. Full citations at end.)*

---

## 1. Safety

### 1.1 Electrical hazards
- **De-energize and lock out.** Turn off the branch-circuit breaker and apply a lockout device before touching any conductor. **Verify absence of voltage** with a meter you have first tested on a known live source.
- **Treat all conductors as live until proven dead.** A 240 V residential circuit can deliver a fatal shock; panel work also carries arc-flash risk.
- **Panel work is the highest-risk step.** The panel bus remains energized even with the main breaker off. If you are not fully confident working in a live panel, stop and hire a licensed electrician for that step.
- Use insulated tools and safety glasses; keep the work area dry.

### 1.2 Permits and the licensed-work boundary (Edmonton)
- An **electrical permit is required** for EV charging station installations under the Alberta Safety Codes Act.
- A **homeowner may pull their own permit only if all of the following hold**: they own **and live in** a single-family dwelling (not a rental, apartment-style condo, semi-detached, stacked, or row-house unit); they **do the work themselves**; and the wiring is **not concealed** at permit time (walls open). The ASCA application requires an owner declaration to this effect.
- If any condition fails, a **licensed electrical contractor** (with a valid City of Edmonton business licence) must pull the permit and do the work.
- Work is not complete until it **passes inspection** (see §5, step 5).

### 1.3 Ground-fault protection
- EVSE circuits in dwellings require **ground-fault protection**. Most certified Level 2 units include an internal charging-circuit interrupting device (CCID); plug-in installations may additionally require a **GFCI breaker on the receptacle circuit** under recent CEC editions — **[verify with AHJ]** which applies to your permit's code edition.

### 1.4 Mechanical protection
- Install and guard the EVSE, cable, and conduit so they cannot be mechanically damaged (CEC Rule 2-200) — e.g., protect wiring in garages below 1.5 m or where vehicles can strike it, and use steel nail plates where cable passes close to framing edges.

---

## 2. Operational Principles

- **Level 2 AC charging** supplies 208–240 V AC to the **vehicle's onboard charger**, which converts it to DC for the battery. Power ≈ voltage × current (e.g., 240 V × 32 A ≈ 7.7 kW; 240 V × 48 A ≈ 11.5 kW).
- The **EVSE is a smart switch, not a charger**: it signals the available current to the vehicle over the pilot line and interrupts the supply on fault. The vehicle draws no more than the lower of (EVSE setting, onboard charger limit).
- **Connector standards:** SAE **J1772** (most vehicles) or **NACS** (Tesla and newer adopters). Adapters exist in both directions; buy the connector matching your vehicle.
- **Charging is a continuous load.** The CEC sizes the circuit at 125 % of the EVSE's rated current — equivalently, the EVSE may draw at most 80 % of the breaker rating continuously. This drives all sizing in §5.
- **EVEMS (Electric Vehicle Energy Management System):** normally the EVSE needs its own **dedicated branch circuit** (CEC Rule 86-300(1)); an EVEMS permits sharing a circuit or avoiding a service upgrade by monitoring load and throttling the EVSE, and it must **fail safe** so actual load never exceeds the circuit rating (Rule 86-300(2)).
- **Adjustable-current units:** the set current may be used as the basis for conductor/breaker sizing **only if** the manufacturer's instructions are followed, the setting is **not user-accessible** (tool-required enclosure or password-protected software), and a **permanent label** shows the set charging current, overcurrent-device rating, and installed conductor size.

---

## 3. Market Options and Variances

### 3.1 The two connection styles
| | Hardwired | Plug-in (NEMA 14-50 or 6-50) |
|---|---|---|
| Max continuous charging | Up to unit max (48–50 A common) with correctly sized circuit | **40 A max** on a 50 A receptacle (80 % rule) |
| Portability | Fixed | Unit can move with you |
| Receptacle cost/rules | None | Receptacle must be CSA/cUL-listed for the exact NEMA configuration and rating; GFCI rules per §1.3 |
| Typical use | 48 A+ charging, permanent installs | 32–40 A charging, renters-adjacent flexibility |

### 3.2 Common models (Canadian market)
| Model | Max output | Adjustable range | Connection | Certification noted in research |
|---|---|---|---|---|
| ChargePoint Home Flex | 50 A | 16/24/32/40/48/50 A (app) | Hardwired (20–80 A circuit) or NEMA 14-50/6-50 | UL-referenced fault indicator; confirm CSA/cUL mark on unit |
| Emporia Level 2 | 48 A | [verify with manufacturer] | J1772 & NACS variants | ENERGY STAR; safety mark [verify with manufacturer] |
| Grizzl-E Classic / Smart | 40 A | [verify with manufacturer] | [verify with manufacturer] | [verify with manufacturer] |
| Tesla Wall Connector Gen 3 | [verify with manufacturer] | [verify with manufacturer] | [verify with manufacturer] | [verify with manufacturer] |
| FLO Home X5 / G5 | [verify with manufacturer] | [verify with manufacturer] | [verify with manufacturer] | [verify with manufacturer] |

**Regardless of model:** before purchase, confirm the unit bears a certification mark recognized in Canada (§4) — a bare UL (US-only) or no mark is not acceptable, and inspectors will fail it.

---

## 4. CSA / cUL Approved Materials

- **The EVSE itself** must carry a certification mark recognized for Canada. The authoritative list is the **Standards Council of Canada (SCC)** publication *Recognized Canadian Electrical Product and Equipment Approval Marks*. Common acceptable marks: **CSA**, **cUL** (UL evaluated to Canadian standards), **cETL** (Intertek to Canadian standards). A plain "UL" or "ETL" mark without the "c" indicates US-only certification and is **not** acceptable.
- **Every component of the installation must be certified**, not just the charger:
  - **Conductors/cable** — CSA-marked NMD90, RW90/THHN in conduit, TECK90 or AC90 where armour is needed.
  - **Breakers** — certified and **listed for your specific panel** (check the panel's approved-breaker label).
  - **Receptacles** (plug-in installs) — CSA/cUL-listed for the exact NEMA configuration (14-50 or 6-50) and rating; industrial-grade receptacles are strongly recommended for EV duty cycles.
  - **Boxes, conduit, fittings, connectors, disconnects** — all bearing recognized marks.
- ENERGY STAR is an **efficiency** label, not a safety certification — it does not substitute for CSA/cUL/cETL.

---

## 5. Installation Procedure

> Steps 2–4 involve panel work and code-driven sizing. Under a homeowner permit you may do this work yourself in your own occupied single-family home; otherwise this is licensed-contractor work.

**Step 1 — Permit.** Apply for a City of Edmonton electrical permit before starting. Homeowner applicants check "Owner" on the ASCA application and sign the occupancy/self-performance declaration. Have the EVSE model chosen first — the permit reflects the load.

**Step 2 — Load calculation.** Determine the EVSE current you will install at (the locked adjustable setting counts if §2's labelling/locking conditions are met). Add it to the dwelling's calculated load per CEC Section 8 (demand factors per Table 38 apply when no EVEMS is installed). Compare against your service size (100 A services frequently need an EVEMS or a service upgrade for 48 A charging) — **[verify with AHJ]** if the margin is tight.

**Step 3 — Circuit sizing and rough-in.**
- **Breaker:** 2-pole, sized at **125 % of the EVSE continuous rating, rounded up to the next standard size**: 32 A → 40 A; 40 A → 50 A; 48 A → 60 A; 50 A → 70 A. *(The breaker protects the wire; the EVSE setting must never exceed 80 % of the breaker.)*
- **Conductors:** copper sized to the breaker per CEC Table 2 at the correct termination temperature — typically **#6 AWG Cu for 50–60 A**, **#4 AWG Cu for 70 A**; upsize for long runs (voltage drop) — **[verify against CEC tables for your run]**.
- **Cable type:** **NMD90** inside finished walls/ceilings (not US "NM-B"); RW90 in conduit, or TECK90/AC90 where exposed to damage. Steel nail plates where cable passes within 32 mm of framing edges.
- **Dedicated circuit** — no other loads (unless an EVEMS is installed and permitted as such).

**Step 4 — Termination.**
- **At the panel:** land the conductors on the new 2-pole breaker and the neutral/ground bars as applicable (NEMA 14-50 needs a neutral; most hardwired EVSE and NEMA 6-50 do not). **Torque every termination to the manufacturer's specification** with a torque screwdriver — loose EV-load terminations are a leading failure point.
- **Hardwired:** line-line-ground to the EVSE terminals per its manual, with strain relief at the entry.
- **Plug-in:** mount a listed NEMA 14-50 or 6-50 receptacle on a securely fastened box; torque terminals to spec.
- If the EVSE lacks a readily accessible means of disconnection, a separate disconnect may be required — **[verify with AHJ]** for your unit and code edition.

**Step 5 — Inspection and commissioning.**
- Request **rough-in inspection before concealing any wiring**; request final inspection when complete. Concealing unapproved wiring voids the homeowner-permit conditions.
- Set and lock the charging current per the manufacturer's manual; apply the **permanent label** (set current / breaker rating / conductor size) if using an adjustable setting.
- Test with the vehicle: confirm expected charge rate, no fault indications, and that the ground-fault function trips when tested (where a test facility exists).

---

## Sources
1. ESA Bulletin 86-1-6 (CEC Section 86, EVSE branch circuits, EVEMS, Table 38 demand factors) — esasafe.com
2. Technical Safety BC — Information Bulletin: EVSE/EVEMS (adjustable settings, labelling, fail-safe, Rule 2-200)
3. ESA — Recognized certification marks; EV charging systems (permit/licensing, Ontario framing)
4. Standards Council of Canada — *Recognized Canadian Electrical Product and Equipment Approval Marks*
5. City of Edmonton — Electrical permit (homeowner eligibility conditions)
6. ASCA electrical permit application (owner declaration)
7. ChargePoint Home Flex product page; chooseev.com EVSE comparison (model specs)

*Research gaps carried forward: Tesla Wall Connector Gen 3 and FLO Home X5/G5 specs, per-model safety-certification marks, Alberta-specific CEC amendments, and current-edition GFCI/disconnect rule numbers were not confirmed by sources and are flagged [verify] above.*
