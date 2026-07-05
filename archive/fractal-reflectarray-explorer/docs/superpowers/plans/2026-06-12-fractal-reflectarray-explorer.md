# Fractal Reflectarray Explorer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A single-page, zero-dependency browser explorer for Minkowski fractal patch-slot reflectarray unit cells (Oloumi et al., IEEE AWPL 2012): animated fractal geometry (orders 0–3), a reflection model calibrated to the paper's measured data, and a drag-to-steer linear reflectarray demo with honest phase-clamping and grating-lobe behavior.

**Architecture:** Pure math lives in `model.js` (UMD: `window.RA` in the browser, CommonJS export for `node --test`). `index.html` holds all UI (SVG unit-cell panel, Canvas beam panel) and consumes only the public `RA` API. No build step; opens from `file://`.

**Tech Stack:** Vanilla JS, SVG, Canvas 2D, `node:test` (no npm packages at all).

**Working directory:** `/opt/data/projects/fractal-reflectarray-explorer` (existing git repo). All paths below are relative to it. Run tests with `node --test tests/` from the repo root.

**Spec:** `docs/superpowers/specs/2026-06-12-fractal-reflectarray-explorer-design.md` — the authoritative requirements. Key paper data is embedded in Task 3 below; you do not need the PDF.

---

## File structure

| File | Responsibility |
|---|---|
| `model.js` | All math: monotone-cubic interpolation, Minkowski generators (island + open curve + morph helpers), paper data tables, order-3 extrapolation, calibrated Γ(f) model, slot-for-phase inversion, array design + far-field pattern |
| `tests/model.test.mjs` | `node:test` unit tests for everything in `model.js` |
| `index.html` | Layout, CSS, controls, SVG unit-cell rendering + morph animation, Canvas beam panel + drag interaction |
| `README.md` | Two paragraphs: what it is, how to open/test |

Conventions used throughout: polygons/polylines are arrays of `[x, y]` pairs in mm; shapes are keyed `'square' | 'mink1' | 'mink2' | 'mink3'`; angles in degrees at API boundaries, radians internally; frequency in GHz; `C_MM_GHZ = 299.792458` (so λ_mm = C_MM_GHZ / f_GHz).

---

### Task 1: Scaffolding + monotone cubic interpolation

**Files:**
- Create: `model.js`
- Create: `tests/model.test.mjs`

- [ ] **Step 1: Write the failing test**

Create `tests/model.test.mjs`:

```js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const RA = require('../model.js');

// ---------- monotoneCubic ----------
test('monotoneCubic passes exactly through its knots', () => {
  const xs = [0, 2, 4, 6], ys = [11.23, 11.16, 10.65, 9.82];
  const f = RA.monotoneCubic(xs, ys);
  for (let i = 0; i < xs.length; i++) {
    assert.ok(Math.abs(f(xs[i]) - ys[i]) < 1e-12, `knot ${i}`);
  }
});

test('monotoneCubic preserves monotonicity between knots', () => {
  const f = RA.monotoneCubic([0, 2, 4, 6], [11.23, 11.16, 10.65, 9.82]);
  let prev = f(0);
  for (let x = 0.01; x <= 6; x += 0.01) {
    const v = f(x);
    assert.ok(v <= prev + 1e-9, `non-increasing at x=${x}`);
    prev = v;
  }
});

test('monotoneCubic clamps outside the knot range', () => {
  const f = RA.monotoneCubic([0, 2, 4, 6], [1, 2, 3, 4]);
  assert.equal(f(-5), 1);
  assert.equal(f(99), 4);
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /opt/data/projects/fractal-reflectarray-explorer && node --test tests/`
Expected: FAIL — `Cannot find module '../model.js'`

- [ ] **Step 3: Write minimal implementation**

Create `model.js`:

```js
/* Fractal Reflectarray Explorer — model layer.
 * UMD-ish: attaches to globalThis.RA in the browser, exports via CommonJS for node --test.
 * Calibrated to measured data from D. Oloumi et al., IEEE AWPL vol. 11, 2012. */
(function (root, factory) {
  const api = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (root) root.RA = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  const C_MM_GHZ = 299.792458; // free-space c, in mm·GHz
  const CELL_MM = 6.5;         // unit-cell size (paper Fig. 1a)
  const PATCH_MM = 5.2;        // drawn patch outer dimension (visual, constant across orders)
  const W_INDENT = 0.75;       // Minkowski indentation factor w (paper's choice)
  const LS_PTS = [0, 2, 4, 6]; // slot lengths with measured data, mm

  // ---- interpolation: Fritsch–Carlson monotone cubic ----
  function monotoneCubic(xs, ys) {
    const n = xs.length;
    const h = [], m = [];
    for (let i = 0; i < n - 1; i++) {
      h.push(xs[i + 1] - xs[i]);
      m.push((ys[i + 1] - ys[i]) / h[i]);
    }
    const c1 = [m[0]];
    for (let i = 1; i < n - 1; i++) {
      if (m[i - 1] * m[i] <= 0) c1.push(0);
      else {
        const w1 = 2 * h[i] + h[i - 1], w2 = h[i] + 2 * h[i - 1];
        c1.push((w1 + w2) / (w1 / m[i - 1] + w2 / m[i]));
      }
    }
    c1.push(m[n - 2]);
    return function (x) {
      if (x <= xs[0]) return ys[0];
      if (x >= xs[n - 1]) return ys[n - 1];
      let i = n - 2;
      for (let k = 0; k < n - 1; k++) if (x < xs[k + 1]) { i = k; break; }
      const t = (x - xs[i]) / h[i], t2 = t * t, t3 = t2 * t;
      return (2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h[i] * c1[i]
           + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h[i] * c1[i + 1];
    };
  }

  return {
    C_MM_GHZ, CELL_MM, PATCH_MM, W_INDENT, LS_PTS,
    monotoneCubic,
  };
});
```

- [ ] **Step 4: Run test to verify it passes**

Run: `node --test tests/`
Expected: 3 pass, 0 fail.

- [ ] **Step 5: Commit**

```bash
git add model.js tests/model.test.mjs
git commit -m "feat: model scaffold with monotone cubic interpolation"
```

---

### Task 2: Minkowski fractal generators + morph helpers

**Files:**
- Modify: `model.js` (add before the `return`, and add exports)
- Modify: `tests/model.test.mjs` (append)

- [ ] **Step 1: Write the failing tests**

Append to `tests/model.test.mjs`:

```js
// ---------- fractal generators ----------
function polyPerimeter(poly, closed) {
  let s = 0;
  const lim = closed ? poly.length : poly.length - 1;
  for (let i = 0; i < lim; i++) {
    const p = poly[i], q = poly[(i + 1) % poly.length];
    s += Math.hypot(q[0] - p[0], q[1] - p[1]);
  }
  return s;
}

test('minkowski island vertex counts: 4·5^n', () => {
  assert.equal(RA.minkowski(0, 6.5).length, 4);
  assert.equal(RA.minkowski(1, 6.5).length, 20);
  assert.equal(RA.minkowski(2, 6.5).length, 100);
  assert.equal(RA.minkowski(3, 6.5).length, 500);
});

test('minkowski island keeps a fixed outer bounding box', () => {
  for (const n of [0, 1, 2, 3]) {
    const b = RA.bbox(RA.minkowski(n, 6.5));
    assert.ok(Math.abs(b.minX + 3.25) < 1e-9 && Math.abs(b.maxX - 3.25) < 1e-9, `x order ${n}`);
    assert.ok(Math.abs(b.minY + 3.25) < 1e-9 && Math.abs(b.maxY - 3.25) < 1e-9, `y order ${n}`);
  }
});

test('minkowski island perimeter grows by 1+2w/3 = 1.5 per iteration', () => {
  let prev = polyPerimeter(RA.minkowski(0, 6.5), true);
  for (const n of [1, 2, 3]) {
    const p = polyPerimeter(RA.minkowski(n, 6.5), true);
    assert.ok(Math.abs(p / prev - 1.5) < 1e-9, `order ${n}`);
    prev = p;
  }
});

test('minkowskiCurve: 5^n+1 vertices, endpoints preserved', () => {
  for (const n of [0, 1, 2, 3]) {
    const c = RA.minkowskiCurve(n, 6);
    assert.equal(c.length, Math.pow(5, n) + 1, `count order ${n}`);
    assert.deepEqual(c[0], [0, 0]);
    assert.ok(Math.abs(c[c.length - 1][0] - 6) < 1e-9 && Math.abs(c[c.length - 1][1]) < 1e-9);
  }
});

test('insertCollinear: 5x vertices, same shape (perimeter unchanged)', () => {
  const p1 = RA.minkowski(1, 6.5);
  const fat = RA.insertCollinear(p1, true);
  assert.equal(fat.length, p1.length * 5);
  assert.ok(Math.abs(polyPerimeter(fat, true) - polyPerimeter(p1, true)) < 1e-9);
});

test('expandOnce(order n) equals minkowski(order n+1)', () => {
  const direct = RA.minkowski(2, 6.5);
  const stepped = RA.expandOnce(RA.minkowski(1, 6.5), true);
  assert.deepEqual(stepped, direct);
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `node --test tests/`
Expected: new tests FAIL with `RA.minkowski is not a function`; Task 1 tests still pass.

- [ ] **Step 3: Implement**

In `model.js`, add after the `monotoneCubic` definition (before the `return`):

```js
  // ---- Minkowski fractal generators ----
  // One iteration of edge replacement. Polygons are CCW; the interior is to the
  // LEFT of each directed edge, so the left normal points inward and the
  // indentation cuts into the shape (fixed outer bounding box).
  function expandOnce(poly, closed) {
    const out = [];
    const n = poly.length;
    const lim = closed ? n : n - 1;
    for (let i = 0; i < lim; i++) {
      const p = poly[i], q = poly[(i + 1) % n];
      const dx = q[0] - p[0], dy = q[1] - p[1];
      const L = Math.hypot(dx, dy);
      const ux = dx / L, uy = dy / L;
      const nx = -uy, ny = ux;            // left normal
      const d = W_INDENT * L / 3;
      const a = [p[0] + ux * L / 3, p[1] + uy * L / 3];
      const b = [a[0] + nx * d, a[1] + ny * d];
      const c = [p[0] + ux * 2 * L / 3 + nx * d, p[1] + uy * 2 * L / 3 + ny * d];
      const e = [p[0] + ux * 2 * L / 3, p[1] + uy * 2 * L / 3];
      out.push(p, a, b, c, e);
    }
    if (!closed) out.push(poly[n - 1]);
    return out;
  }

  // Same shape, 5x vertices: collinear points at 1/3,1/3,2/3,2/3 of each edge.
  // Vertex-for-vertex morph source for expandOnce's output.
  function insertCollinear(poly, closed) {
    const out = [];
    const n = poly.length;
    const lim = closed ? n : n - 1;
    for (let i = 0; i < lim; i++) {
      const p = poly[i], q = poly[(i + 1) % n];
      const lerp = t => [p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t];
      out.push(p, lerp(1 / 3), lerp(1 / 3), lerp(2 / 3), lerp(2 / 3));
    }
    if (!closed) out.push(poly[n - 1]);
    return out;
  }

  // Closed Minkowski island of given order, centered at origin, CCW.
  function minkowski(order, size) {
    const s = size / 2;
    let poly = [[-s, -s], [s, -s], [s, s], [-s, s]];
    for (let i = 0; i < order; i++) poly = expandOnce(poly, true);
    return poly;
  }

  // Open Minkowski curve from [0,0] to [span,0] (the ground-plane slot shape).
  function minkowskiCurve(order, span) {
    let poly = [[0, 0], [span, 0]];
    for (let i = 0; i < order; i++) poly = expandOnce(poly, false);
    return poly;
  }

  function bbox(poly) {
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    for (const [x, y] of poly) {
      if (x < minX) minX = x; if (x > maxX) maxX = x;
      if (y < minY) minY = y; if (y > maxY) maxY = y;
    }
    return { minX, minY, maxX, maxY };
  }
```

Add to the returned object: `expandOnce, insertCollinear, minkowski, minkowskiCurve, bbox,`

- [ ] **Step 4: Run tests to verify they pass**

Run: `node --test tests/`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add model.js tests/model.test.mjs
git commit -m "feat: Minkowski island/curve generators with morph helpers"
```

---

### Task 3: Paper data tables + order-3 extrapolation

**Files:**
- Modify: `model.js`
- Modify: `tests/model.test.mjs`

- [ ] **Step 1: Write the failing tests**

Append to `tests/model.test.mjs`:

```js
// ---------- data + extrapolation ----------
test('measured tables present for square/mink1/mink2', () => {
  assert.deepEqual(RA.DATA.square.fr, [11.23, 11.16, 10.65, 9.82]);
  assert.deepEqual(RA.DATA.mink1.fr, [9.45, 9.30, 8.77, 7.92]);
  assert.deepEqual(RA.DATA.mink2.s11, [-3.8, -4.0, -4.3, -4.8]);
  assert.equal(RA.DATA.square.delta, 258);
  assert.equal(RA.DATA.mink2.fDelta, 8.3);
});

test('order-3 fr extrapolation: geometric decay per point', () => {
  // v3 = v2 + (d2/d1)*d2, e.g. Ls=0: 8.80 + (-0.65/-1.78)*(-0.65) = 8.56264...
  const expected = [8.5626404, 8.4733333, 8.0271809, 7.2884211];
  for (let i = 0; i < 4; i++) {
    assert.ok(Math.abs(RA.DATA.mink3.fr[i] - expected[i]) < 1e-4, `fr[${i}]`);
  }
  // monotone decreasing in Ls and strictly below 2nd order
  for (let i = 0; i < 4; i++) assert.ok(RA.DATA.mink3.fr[i] < RA.DATA.mink2.fr[i]);
  for (let i = 1; i < 4; i++) assert.ok(RA.DATA.mink3.fr[i] < RA.DATA.mink3.fr[i - 1]);
});

test('order-3 delta and fDelta extrapolation', () => {
  assert.ok(Math.abs(RA.DATA.mink3.delta - 315.7234) < 1e-3);   // 314 + (9/47)*9
  assert.ok(Math.abs(RA.DATA.mink3.fDelta - 8.2058824) < 1e-4); // 8.3 + (0.4/1.7)*(-0.4)
});

test('order-3 loss: uniform mean-ratio shift, monotone in Ls, below mink2', () => {
  // meanD1 = -1.525, meanD2 = -1.225, shift = (meanD2/meanD1)*meanD2 = -0.9840164
  const shift = -0.9840164;
  for (let i = 0; i < 4; i++) {
    assert.ok(Math.abs(RA.DATA.mink3.s11[i] - (RA.DATA.mink2.s11[i] + shift)) < 1e-4, `s11[${i}]`);
    assert.ok(RA.DATA.mink3.s11[i] < RA.DATA.mink2.s11[i]);
  }
  for (let i = 1; i < 4; i++) assert.ok(RA.DATA.mink3.s11[i] < RA.DATA.mink3.s11[i - 1]);
});

test('shape registry', () => {
  assert.deepEqual(RA.SHAPES, ['square', 'mink1', 'mink2', 'mink3']);
  assert.deepEqual(RA.ORDER, { square: 0, mink1: 1, mink2: 2, mink3: 3 });
  assert.equal(RA.DATA.mink3.extrapolated, true);
  assert.ok(!RA.DATA.square.extrapolated);
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `node --test tests/`
Expected: new tests FAIL (`RA.DATA` undefined).

- [ ] **Step 3: Implement**

In `model.js`, add after the fractal section:

```js
  // ---- calibration data: MEASURED values from Tables I–II of the paper ----
  // fr/s11 indexed by LS_PTS = [0,2,4,6] mm. delta = max phase swing (deg) at fDelta (GHz).
  const DATA = {
    square: { fr: [11.23, 11.16, 10.65, 9.82], s11: [-0.95, -1.1, -1.45, -2.4], delta: 258, fDelta: 10.4 },
    mink1:  { fr: [9.45, 9.30, 8.77, 7.92],    s11: [-2.0, -2.5, -3.6, -3.9],   delta: 305, fDelta: 8.7 },
    mink2:  { fr: [8.80, 8.68, 8.20, 7.42],    s11: [-3.8, -4.0, -4.3, -4.8],   delta: 314, fDelta: 8.3 },
  };

  // ---- order-3 extrapolation (the paper stops at order 2) ----
  // Diminishing-increment trend: v3 = v2 + r·d2. Per-point ratio for fr/delta/fDelta;
  // loss uses one uniform mean-ratio shift because per-point ratios on the noisy
  // measured S11 increments would break the monotone loss-vs-Ls trend.
  function extrapolate(v0, v1, v2) {
    const d1 = v1 - v0, d2 = v2 - v1;
    const r = Math.abs(d1) < 1e-9 ? 1 : d2 / d1;
    return v2 + r * d2;
  }
  (function buildMink3() {
    const mean = a => a.reduce((s, v) => s + v, 0) / a.length;
    const d1 = DATA.mink1.s11.map((v, i) => v - DATA.square.s11[i]);
    const d2 = DATA.mink2.s11.map((v, i) => v - DATA.mink1.s11[i]);
    const lossShift = (mean(d2) / mean(d1)) * mean(d2);
    DATA.mink3 = {
      fr: DATA.square.fr.map((v, i) => extrapolate(v, DATA.mink1.fr[i], DATA.mink2.fr[i])),
      s11: DATA.mink2.s11.map(v => v + lossShift),
      delta: extrapolate(DATA.square.delta, DATA.mink1.delta, DATA.mink2.delta),
      fDelta: extrapolate(DATA.square.fDelta, DATA.mink1.fDelta, DATA.mink2.fDelta),
      extrapolated: true,
    };
  })();

  const SHAPES = ['square', 'mink1', 'mink2', 'mink3'];
  const ORDER = { square: 0, mink1: 1, mink2: 2, mink3: 3 };
```

Add to the returned object: `DATA, SHAPES, ORDER,`

- [ ] **Step 4: Run tests to verify they pass**

Run: `node --test tests/`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add model.js tests/model.test.mjs
git commit -m "feat: paper data tables with order-3 extrapolation"
```

---

### Task 4: Calibrated reflection model Γ(f)

**Files:**
- Modify: `model.js`
- Modify: `tests/model.test.mjs`

The model: normalized parallel-RLC impedance `z = r / (1 + jx)`, `x = Q·(f/fr − fr/f)`, so `Γ = (z−1)/(z+1) = (r−1−jx)/(r+1+jx)`. At resonance `|Γ| = (r−1)/(r+1)` (the loss dip); the phase sweeps +180° → 0 → −180° through resonance (the reflectarray S-curve). `fr(Ls)` and `r(Ls)` are monotone cubics through the table points; `Q` per shape is bisected so the phase swing at `fDelta` equals the table's `delta`.

- [ ] **Step 1: Write the failing tests**

Append to `tests/model.test.mjs`:

```js
// ---------- reflection model ----------
test('resonantFreq reproduces Table I points exactly', () => {
  for (const s of RA.SHAPES) {
    RA.LS_PTS.forEach((ls, i) => {
      assert.ok(Math.abs(RA.resonantFreq(s, ls) - RA.DATA[s].fr[i]) < 1e-9, `${s} Ls=${ls}`);
    });
  }
});

test('|Γ| dip at resonance matches Table I S11 values', () => {
  for (const s of RA.SHAPES) {
    RA.LS_PTS.forEach((ls, i) => {
      const fr = RA.resonantFreq(s, ls);
      const dB = 20 * Math.log10(RA.gammaMag(s, ls, fr));
      assert.ok(Math.abs(dB - RA.DATA[s].s11[i]) < 1e-6, `${s} Ls=${ls}: ${dB}`);
    });
  }
});

test('phase swing at fDelta matches Table II delta (Q calibration)', () => {
  for (const s of RA.SHAPES) {
    const swing = RA.phaseSwing(s, RA.DATA[s].fDelta);
    assert.ok(Math.abs(swing - RA.DATA[s].delta) < 1, `${s}: ${swing} vs ${RA.DATA[s].delta}`);
  }
});

test('phase is monotone decreasing in Ls at fDelta', () => {
  for (const s of RA.SHAPES) {
    const f = RA.DATA[s].fDelta;
    let prev = RA.phaseDeg(s, 0, f);
    for (let ls = 0.05; ls <= 6.0001; ls += 0.05) {
      const p = RA.phaseDeg(s, ls, f);
      assert.ok(p <= prev + 1e-6, `${s} at Ls=${ls.toFixed(2)}`);
      prev = p;
    }
  }
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `node --test tests/`
Expected: new tests FAIL (`RA.resonantFreq` undefined).

- [ ] **Step 3: Implement**

In `model.js`, add after the SHAPES/ORDER section:

```js
  // ---- calibrated reflection model ----
  // Per-shape interpolants: fr(Ls) in GHz, r(Ls) = resonance resistance from the
  // measured dip |Γ|res = 10^(S11/20) => r = (1+|Γ|)/(1−|Γ|).
  const frFn = {}, rFn = {};
  for (const s of SHAPES) {
    frFn[s] = monotoneCubic(LS_PTS, DATA[s].fr);
    rFn[s] = monotoneCubic(LS_PTS, DATA[s].s11.map(dB => {
      const g = Math.pow(10, dB / 20);
      return (1 + g) / (1 - g);
    }));
  }

  function gammaRaw(fr, r, Q, f) {
    const x = Q * (f / fr - fr / f);
    // Γ = (r−1−jx)/(r+1+jx)
    const reN = r - 1, imN = -x, reD = r + 1, imD = x;
    const den = reD * reD + imD * imD;
    return { re: (reN * reD + imN * imD) / den, im: (imN * reD - reN * imD) / den };
  }
  const argDeg = g => Math.atan2(g.im, g.re) * 180 / Math.PI;

  // Q per shape: bisected so phase(Ls=0) − phase(Ls=6) at fDelta equals Table II's delta.
  // Swing is monotone increasing in Q (→ 360° as Q → ∞), so bisection is safe.
  const QCAL = {};
  for (const s of SHAPES) {
    const fD = DATA[s].fDelta;
    const swingAt = Q =>
      argDeg(gammaRaw(frFn[s](0), rFn[s](0), Q, fD)) -
      argDeg(gammaRaw(frFn[s](6), rFn[s](6), Q, fD));
    let lo = 0.5, hi = 5000;
    for (let i = 0; i < 80; i++) {
      const mid = (lo + hi) / 2;
      if (swingAt(mid) < DATA[s].delta) lo = mid; else hi = mid;
    }
    QCAL[s] = (lo + hi) / 2;
  }

  function resonantFreq(shape, Ls) { return frFn[shape](Ls); }
  function gamma(shape, Ls, f) {
    return gammaRaw(frFn[shape](Ls), rFn[shape](Ls), QCAL[shape], f);
  }
  function phaseDeg(shape, Ls, f) { return argDeg(gamma(shape, Ls, f)); }
  function gammaMag(shape, Ls, f) {
    const g = gamma(shape, Ls, f);
    return Math.hypot(g.re, g.im);
  }
  function phaseSwing(shape, f) {
    return phaseDeg(shape, 0, f) - phaseDeg(shape, 6, f);
  }
```

Add to the returned object: `QCAL, resonantFreq, phaseDeg, gammaMag, phaseSwing,`

- [ ] **Step 4: Run tests to verify they pass**

Run: `node --test tests/`
Expected: all pass. (If the monotonicity test fails at some Ls: the cause would be the r(Ls) interpolant fighting the fr(Ls) term; report it rather than loosening the test — it would break inversion in Task 5.)

- [ ] **Step 5: Commit**

```bash
git add model.js tests/model.test.mjs
git commit -m "feat: calibrated RLC reflection model with Q bisection"
```

---

### Task 5: Slot-for-phase inversion

**Files:**
- Modify: `model.js`
- Modify: `tests/model.test.mjs`

- [ ] **Step 1: Write the failing tests**

Append to `tests/model.test.mjs`:

```js
// ---------- inversion ----------
test('slotForPhase round-trips phase(Ls) across the range', () => {
  for (const s of RA.SHAPES) {
    const f = RA.DATA[s].fDelta;
    for (let ls = 0.25; ls <= 5.75; ls += 0.5) {
      const inv = RA.slotForPhase(s, f, RA.phaseDeg(s, ls, f));
      assert.ok(inv.reachable, `${s} Ls=${ls} reachable`);
      assert.ok(Math.abs(inv.Ls - ls) < 0.01, `${s} Ls=${ls} got ${inv.Ls}`);
    }
  }
});

test('slotForPhase folds targets by 360°', () => {
  const s = 'square', f = RA.DATA.square.fDelta;
  const p = RA.phaseDeg(s, 2.5, f);
  for (const off of [-720, -360, 360, 720]) {
    const inv = RA.slotForPhase(s, f, p + off);
    assert.ok(inv.reachable && Math.abs(inv.Ls - 2.5) < 0.01, `offset ${off}`);
  }
});

test('slotForPhase clamps unreachable targets and flags them', () => {
  const s = 'square', f = RA.DATA.square.fDelta;
  const pMax = RA.phaseDeg(s, 0, f), pMin = RA.phaseDeg(s, 6, f);
  const deadZone = 360 - (pMax - pMin); // > 0 since swing < 360
  const above = RA.slotForPhase(s, f, pMax + deadZone / 3);
  assert.equal(above.reachable, false);
  assert.ok(above.Ls < 0.01, `clamped to Ls=0, got ${above.Ls}`);
  const below = RA.slotForPhase(s, f, pMin - deadZone / 3);
  assert.equal(below.reachable, false);
  assert.ok(below.Ls > 5.99, `clamped to Ls=6, got ${below.Ls}`);
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `node --test tests/`
Expected: FAIL (`RA.slotForPhase` undefined).

- [ ] **Step 3: Implement**

In `model.js`, add after `phaseSwing`:

```js
  // ---- inversion: which slot length gives a target reflection phase at f? ----
  // phase(Ls) is monotone decreasing on [0,6] (fr decreases with Ls), so bisect.
  // The target is first folded by 360° toward the achievable window's center;
  // since the swing is < 360°, at most one fold can land inside the window.
  function slotForPhase(shape, f, targetDeg) {
    const pMax = phaseDeg(shape, 0, f);
    const pMin = phaseDeg(shape, 6, f);
    const center = (pMin + pMax) / 2;
    let t = targetDeg - 360 * Math.round((targetDeg - center) / 360);
    let reachable = true;
    if (t > pMax) { t = pMax; reachable = false; }
    else if (t < pMin) { t = pMin; reachable = false; }
    let lo = 0, hi = 6;
    for (let i = 0; i < 50; i++) {
      const mid = (lo + hi) / 2;
      if (phaseDeg(shape, mid, f) > t) lo = mid; else hi = mid;
    }
    const Ls = (lo + hi) / 2;
    return { Ls, achievedDeg: phaseDeg(shape, Ls, f), reachable };
  }
```

Add to the returned object: `slotForPhase,`

- [ ] **Step 4: Run tests to verify they pass**

Run: `node --test tests/`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add model.js tests/model.test.mjs
git commit -m "feat: slot-for-phase inversion with 360-degree folding"
```

---

### Task 6: Array design + far-field pattern

**Files:**
- Modify: `model.js`
- Modify: `tests/model.test.mjs`

Physics recap for the implementer: feed sits at height `F` above array center; element n at `x_n` needs phase `φ_req,n = k·R_n − k·x_n·sin θ₀` (degrees at the API boundary) so the re-radiated field `exp(j(−k·R_n + φ_n + k·x_n·sin θ))` peaks at `θ = θ₀`. The pattern must therefore include the incident-path term `−k·R_n`.

- [ ] **Step 1: Write the failing tests**

Append to `tests/model.test.mjs`:

```js
// ---------- array ----------
test('gratingFreeSpacing = lambda/(1+|sin theta0|)', () => {
  const lam = RA.C_MM_GHZ / 10;
  assert.ok(Math.abs(RA.gratingFreeSpacing(10, 0) - lam) < 1e-9);
  assert.ok(Math.abs(RA.gratingFreeSpacing(10, 30) - lam / 1.5) < 1e-9);
});

test('arrayDesign: required phase formula and element fields', () => {
  const d = RA.arrayDesign({ shape: 'square', f: 10.4, N: 15, spacingMm: 10, theta0Deg: 25 });
  assert.equal(d.elements.length, 15);
  const k = 2 * Math.PI * 10.4 / RA.C_MM_GHZ;
  const s0 = Math.sin(25 * Math.PI / 180);
  for (const e of d.elements) {
    const expect = (k * e.R - k * e.x * s0) * 180 / Math.PI;
    assert.ok(Math.abs(e.requiredDeg - expect) < 1e-9);
    assert.ok(e.Ls >= 0 && e.Ls <= 6 && e.amp > 0 && e.amp <= 1);
  }
  // symmetric layout around center
  assert.ok(Math.abs(d.elements[0].x + d.elements[14].x) < 1e-9);
});

function peakAngles(pat, floorDb) {
  const out = [];
  for (let i = 1; i < pat.dB.length - 1; i++) {
    if (pat.dB[i] > floorDb && pat.dB[i] >= pat.dB[i - 1] && pat.dB[i] >= pat.dB[i + 1]) {
      out.push(pat.thetaDeg[i]);
    }
  }
  return out;
}

test('pattern: synthetic broadside array peaks at 0', () => {
  const k = 2 * Math.PI * 10 / RA.C_MM_GHZ;
  const elements = [];
  for (let n = 0; n < 8; n++) {
    elements.push({ x: (n - 3.5) * 12, R: 0, achievedDeg: 0, amp: 1 });
  }
  const pat = RA.pattern({ elements, k });
  const best = pat.thetaDeg[pat.dB.indexOf(Math.max(...pat.dB))];
  assert.ok(Math.abs(best) <= 0.5, `peak at ${best}`);
});

test('pattern: over-spaced synthetic array shows grating lobes at asin(±lambda/d)', () => {
  const f = 12, k = 2 * Math.PI * f / RA.C_MM_GHZ;
  const dMm = 37.5; // lambda = 24.98 mm => GL at asin(0.6662) = ±41.77 deg
  const elements = [];
  for (let n = 0; n < 8; n++) elements.push({ x: (n - 3.5) * dMm, R: 0, achievedDeg: 0, amp: 1 });
  const pat = RA.pattern({ elements, k });
  const glDeg = Math.asin((RA.C_MM_GHZ / f) / dMm) * 180 / Math.PI;
  const peaks = peakAngles(pat, -3);
  assert.ok(peaks.some(p => Math.abs(p - glDeg) < 2), `+GL near ${glDeg}: ${peaks}`);
  assert.ok(peaks.some(p => Math.abs(p + glDeg) < 2), `-GL near ${-glDeg}: ${peaks}`);
});

test('full chain: steered design peaks near theta0', () => {
  const design = RA.arrayDesign({ shape: 'mink2', f: 8.3, N: 21, spacingMm: 10, theta0Deg: 25 });
  const pat = RA.pattern(design);
  const best = pat.thetaDeg[pat.dB.indexOf(Math.max(...pat.dB))];
  assert.ok(Math.abs(best - 25) < 3, `peak at ${best}, wanted ~25`);
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `node --test tests/`
Expected: FAIL (`RA.gratingFreeSpacing` undefined).

- [ ] **Step 3: Implement**

In `model.js`, add after `slotForPhase`:

```js
  // ---- reflectarray (1-D linear) ----
  function gratingFreeSpacing(fGHz, theta0Deg) {
    return (C_MM_GHZ / fGHz) / (1 + Math.abs(Math.sin(theta0Deg * Math.PI / 180)));
  }

  // Feed at (0, F), F = 0.8 × aperture. Each element inverts the unit-cell model.
  function arrayDesign({ shape, f, N, spacingMm, theta0Deg }) {
    const k = 2 * Math.PI * f / C_MM_GHZ; // rad/mm
    const F = 0.8 * (N - 1) * spacingMm;
    const s0 = Math.sin(theta0Deg * Math.PI / 180);
    const elements = [];
    for (let n = 0; n < N; n++) {
      const x = (n - (N - 1) / 2) * spacingMm;
      const R = Math.hypot(x, F);
      const requiredDeg = (k * R - k * x * s0) * 180 / Math.PI;
      const inv = slotForPhase(shape, f, requiredDeg);
      const feedTaper = F / R; // cos(theta_feed)
      elements.push({
        x, R, requiredDeg,
        Ls: inv.Ls,
        achievedDeg: inv.achievedDeg,
        amp: gammaMag(shape, inv.Ls, f) * feedTaper,
        reachable: inv.reachable,
      });
    }
    return { elements, focal: F, k };
  }

  // Far field over ±90°, normalized dB (floor −80 dB before normalization clamp).
  function pattern(design, nPts) {
    const { elements, k } = design;
    const n = nPts || 721;
    const thetaDeg = [], mags = [];
    let maxMag = 0;
    for (let i = 0; i < n; i++) {
      const th = -90 + 180 * i / (n - 1);
      const sr = Math.sin(th * Math.PI / 180);
      let re = 0, im = 0;
      for (const e of elements) {
        const ph = k * e.x * sr - k * e.R + e.achievedDeg * Math.PI / 180;
        re += e.amp * Math.cos(ph);
        im += e.amp * Math.sin(ph);
      }
      const m = Math.hypot(re, im) * Math.cos(th * Math.PI / 180); // element/obs factor
      thetaDeg.push(th);
      mags.push(m);
      if (m > maxMag) maxMag = m;
    }
    const dB = mags.map(m => 20 * Math.log10(Math.max(m / maxMag, 1e-4)));
    return { thetaDeg, dB };
  }
```

Add to the returned object: `gratingFreeSpacing, arrayDesign, pattern,`

- [ ] **Step 4: Run tests to verify they pass**

Run: `node --test tests/`
Expected: all pass. The synthetic-element tests exercise `pattern` directly (R=0, exact phases) so lattice properties are tested independently of the reflection model.

- [ ] **Step 5: Commit**

```bash
git add model.js tests/model.test.mjs
git commit -m "feat: reflectarray design chain and far-field pattern"
```

---

### Task 7: index.html skeleton — layout, CSS, controls, state

**Files:**
- Create: `index.html`

No unit tests for UI tasks; each ends with a browser check (Playwright MCP or manual). Rendering functions are stubbed here and filled in Tasks 8–9.

- [ ] **Step 1: Write the file**

Create `index.html` exactly as follows:

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fractal Reflectarray Explorer</title>
<style>
  :root {
    --bg: #11151c; --panel: #1a2029; --ink: #dde4ee; --dim: #8a94a6;
    --accent: #f5b942; --red: #e05555; --grid: #2a3342;
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--ink);
         font: 14px/1.45 system-ui, sans-serif; }
  header { padding: 12px 18px; border-bottom: 1px solid var(--grid); }
  h1 { font-size: 17px; margin: 0 0 10px; }
  h1 small { color: var(--dim); font-weight: normal; }
  .controls { display: flex; flex-wrap: wrap; gap: 16px 22px; align-items: center; }
  .seg { display: inline-flex; border: 1px solid var(--grid); border-radius: 6px; overflow: hidden; }
  .seg button { background: none; border: 0; color: var(--dim); padding: 6px 12px; cursor: pointer; font: inherit; }
  .seg button.active { background: var(--accent); color: #14181f; font-weight: 600; }
  .seg button sup { font-size: 9px; color: var(--red); }
  .seg button.active sup { color: #7a2020; }
  label.ctl { display: flex; align-items: center; gap: 8px; color: var(--dim); }
  label.ctl b { color: var(--ink); font-weight: 600; min-width: 72px; }
  input[type=range] { accent-color: var(--accent); }
  .trackwrap { position: relative; display: inline-flex; }
  #glTick { position: absolute; top: -6px; width: 2px; height: 7px; background: var(--red); pointer-events: none; }
  #glWarn { color: var(--red); font-size: 12px; min-width: 105px; }
  select { background: var(--panel); color: var(--ink); border: 1px solid var(--grid); border-radius: 4px; padding: 4px; }
  main { display: grid; grid-template-columns: minmax(340px, 2fr) 3fr; gap: 14px; padding: 14px 18px; }
  @media (max-width: 900px) { main { grid-template-columns: 1fr; } }
  section { background: var(--panel); border: 1px solid var(--grid); border-radius: 10px; padding: 12px; }
  section h2 { font-size: 13px; margin: 0 0 8px; color: var(--dim); text-transform: uppercase; letter-spacing: .06em; }
  #cellSvg { width: 100%; height: auto; display: block; }
  .readout { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 10px; }
  .readout div { background: var(--bg); border-radius: 6px; padding: 6px 8px; }
  .readout .k { color: var(--dim); font-size: 11px; }
  .readout .v { font-size: 16px; font-weight: 600; }
  #extrapBadge { display: none; margin-top: 8px; color: var(--red); font-size: 12px; }
  #beamCanvas { width: 100%; height: 460px; display: block; touch-action: none; cursor: crosshair; }
  .hint { color: var(--dim); font-size: 12px; margin-top: 6px; }
  footer { color: var(--dim); font-size: 12px; padding: 6px 18px 16px; }
</style>
</head>
<body>
<header>
  <h1>Fractal Reflectarray Explorer <small>— Oloumi et&nbsp;al., IEEE AWPL 2012</small></h1>
  <div class="controls">
    <span class="seg" id="shapeSeg">
      <button data-shape="square" class="active">Square</button>
      <button data-shape="mink1">1st Minkowski</button>
      <button data-shape="mink2">2nd Minkowski</button>
      <button data-shape="mink3">3rd Minkowski&nbsp;<sup>extrap</sup></button>
    </span>
    <label class="ctl">f <input type="range" id="freq" min="7" max="12" step="0.05"> <b id="freqVal"></b></label>
    <label class="ctl">spacing
      <span class="trackwrap"><input type="range" id="spacing" min="6.5" max="20" step="0.1"><span id="glTick"></span></span>
      <b id="spacingVal"></b> <span id="glWarn"></span>
    </label>
    <label class="ctl">elements <select id="nSel"><option>15</option><option>21</option><option>31</option></select></label>
  </div>
</header>
<main>
  <section>
    <h2>Unit cell — patch &amp; ground-plane slot (to scale, 6.5 × 6.5 mm cell, 31-mil RO4003)</h2>
    <svg id="cellSvg" viewBox="-4.2 -4.2 8.4 8.4"></svg>
    <label class="ctl">slot L<sub>s</sub> <input type="range" id="lsSlider" min="0" max="6" step="0.05" style="flex:1"> <b id="lsVal"></b></label>
    <div class="readout">
      <div><div class="k">reflection phase @ f</div><div class="v" id="roPhase">–</div></div>
      <div><div class="k">|Γ| (loss)</div><div class="v" id="roMag">–</div></div>
      <div><div class="k">phase swing Δ @ f</div><div class="v" id="roSwing">–</div></div>
    </div>
    <div id="extrapBadge">3rd-order values are extrapolated — not measured in the paper.</div>
  </section>
  <section>
    <h2>Beam steering — drag the arrow</h2>
    <canvas id="beamCanvas"></canvas>
    <div class="hint">Each element inverts the unit-cell model to pick its slot length. Red-flagged elements cannot reach their required phase. <span id="beamStats"></span></div>
  </section>
</main>
<footer>Analytic model calibrated to measured data from Oloumi et&nbsp;al., IEEE AWPL 2012 — not full-wave simulation.</footer>
<script src="model.js"></script>
<script>
'use strict';
const $ = id => document.getElementById(id);

const state = { shape: 'square', f: RA.DATA.square.fDelta, spacingMm: 10, N: 15, theta0: 20, inspectLs: 3 };

function bindControls() {
  $('shapeSeg').addEventListener('click', e => {
    const b = e.target.closest('button');
    if (b) setShape(b.dataset.shape);
  });
  $('freq').addEventListener('input', () => { state.f = +$('freq').value; update(); });
  $('spacing').addEventListener('input', () => { state.spacingMm = +$('spacing').value; update(); });
  $('nSel').addEventListener('change', () => { state.N = +$('nSel').value; update(); });
  $('lsSlider').addEventListener('input', () => { state.inspectLs = +$('lsSlider').value; update(); });
}

function setShape(s) {
  state.shape = s;
  state.f = Math.min(12, Math.max(7, RA.DATA[s].fDelta));
  startMorph(s);
  update();
}

function syncControls() {
  document.querySelectorAll('#shapeSeg button').forEach(b =>
    b.classList.toggle('active', b.dataset.shape === state.shape));
  $('freq').value = state.f;
  $('freqVal').textContent = state.f.toFixed(2) + ' GHz';
  $('spacing').value = state.spacingMm;
  $('spacingVal').textContent = state.spacingMm.toFixed(1) + ' mm';
  $('lsSlider').value = state.inspectLs;
  $('lsVal').textContent = state.inspectLs.toFixed(2) + ' mm';
  $('extrapBadge').style.display = state.shape === 'mink3' ? 'block' : 'none';
}

function update() { syncControls(); renderCell(); renderBeam(); }

// Stubs — implemented in Tasks 8 and 9.
function startMorph() {}
function renderCell() {}
function renderBeam() {}

bindControls();
update();
</script>
</body>
</html>
```

- [ ] **Step 2: Verify in a browser**

Open `file:///opt/data/projects/fractal-reflectarray-explorer/index.html` (Playwright MCP `browser_navigate` + `browser_take_screenshot`, or manually). Expected: header with 4 shape buttons, three sliders + N selector all updating their value labels, two empty panels, footer disclaimer. Check the console (`browser_console_messages`): no errors. Clicking "3rd Minkowski" shows the extrapolation badge and sets f to 8.21 GHz.

- [ ] **Step 3: Commit**

```bash
git add index.html
git commit -m "feat: page skeleton with controls and state wiring"
```

---

### Task 8: Unit-cell SVG panel + morph animation

**Files:**
- Modify: `index.html` (replace the `startMorph`/`renderCell` stubs; keep the `renderBeam` stub)

- [ ] **Step 1: Implement**

In `index.html`, delete the lines:

```js
// Stubs — implemented in Tasks 8 and 9.
function startMorph() {}
function renderCell() {}
```

and insert in their place:

```js
// ==== unit-cell panel ====
const SVG_NS = 'http://www.w3.org/2000/svg';
const cellSvg = $('cellSvg');
let cellNodes = null;
let shownOrder = 0;
let shownPatch = RA.minkowski(0, RA.PATCH_MM);
let morphAnim = null; // { frames: [{from, to}], idx, t0 }
const MORPH_MS = 400;

function initCell() {
  const mk = (tag, attrs) => {
    const node = document.createElementNS(SVG_NS, tag);
    for (const k in attrs) node.setAttribute(k, attrs[k]);
    cellSvg.appendChild(node);
    return node;
  };
  mk('rect', { x: -RA.CELL_MM / 2, y: -RA.CELL_MM / 2, width: RA.CELL_MM, height: RA.CELL_MM,
               fill: '#23303f', stroke: '#3a4a5e', 'stroke-width': 0.05 });
  cellNodes = {
    patch: mk('polygon', { fill: 'rgba(245,185,66,0.55)', stroke: '#f5b942', 'stroke-width': 0.06 }),
    slot: mk('polyline', { fill: 'none', stroke: '#0c0f14', 'stroke-width': 0.12, 'stroke-linecap': 'round' }),
  };
}

const fmtPts = poly => poly.map(p => p[0].toFixed(4) + ',' + p[1].toFixed(4)).join(' ');

function slotPolyline() {
  const Ls = state.inspectLs;
  if (Ls < 0.05) return [];
  // Fractal slot curve of the current order, span Ls, centered under the patch.
  return RA.minkowskiCurve(RA.ORDER[state.shape], Ls).map(p => [p[0] - Ls / 2, p[1]]);
}

function renderCell() {
  if (!cellNodes) initCell();
  if (!morphAnim) cellNodes.patch.setAttribute('points', fmtPts(shownPatch));
  cellNodes.slot.setAttribute('points', fmtPts(slotPolyline()));
  const { shape, f, inspectLs } = state;
  $('roPhase').textContent = RA.phaseDeg(shape, inspectLs, f).toFixed(0) + '°';
  $('roMag').textContent = (20 * Math.log10(RA.gammaMag(shape, inspectLs, f))).toFixed(2) + ' dB';
  $('roSwing').textContent = RA.phaseSwing(shape, f).toFixed(0) + '°';
}

// Chained vertex morph between fractal orders: each step pairs insertCollinear(order n)
// with expandOnce(order n) = order n+1 (identical vertex counts). Downward steps reverse it.
function startMorph(targetShape) {
  const target = RA.ORDER[targetShape];
  const frames = [];
  let order = shownOrder;
  let poly = RA.minkowski(order, RA.PATCH_MM);
  while (order < target) {
    frames.push({ from: RA.insertCollinear(poly, true), to: RA.expandOnce(poly, true) });
    poly = RA.expandOnce(poly, true);
    order++;
  }
  while (order > target) {
    const lower = RA.minkowski(order - 1, RA.PATCH_MM);
    frames.push({ from: RA.expandOnce(lower, true), to: RA.insertCollinear(lower, true) });
    poly = lower;
    order--;
  }
  shownOrder = target;
  shownPatch = poly;
  if (!frames.length) return;
  morphAnim = { frames, idx: 0, t0: performance.now() };
  requestAnimationFrame(stepMorph);
}

const easeInOut = t => (t < 0.5 ? 2 * t * t : 1 - 2 * (1 - t) * (1 - t));

function stepMorph(now) {
  const m = morphAnim;
  if (!m) return;
  const t = Math.min(1, (now - m.t0) / MORPH_MS);
  const { from, to } = m.frames[m.idx];
  const e = easeInOut(t);
  const pts = from.map((p, i) => [p[0] + (to[i][0] - p[0]) * e, p[1] + (to[i][1] - p[1]) * e]);
  cellNodes.patch.setAttribute('points', fmtPts(pts));
  if (t >= 1) {
    m.idx++;
    if (m.idx >= m.frames.length) {
      morphAnim = null;
      renderCell();
      return;
    }
    m.t0 = now;
  }
  requestAnimationFrame(stepMorph);
}
```

(The slot polyline snaps to the new order rather than morphing — its span also changes with `Ls`, so a vertex morph would be misleading. This is intentional.)

- [ ] **Step 2: Verify in a browser**

Reload the page. Expected:
- Gold square patch on the substrate cell with a dark fractal slot through its center.
- Clicking 1st/2nd/3rd Minkowski animates indentations growing, chaining through intermediate orders (square → 3rd runs three 400 ms steps). Clicking back down animates in reverse.
- Moving the Ls slider stretches the slot and updates the three readouts; phase decreases as Ls grows.
- Console clean.

- [ ] **Step 3: Commit**

```bash
git add index.html
git commit -m "feat: unit-cell SVG panel with fractal morph animation"
```

---

### Task 9: Beam-steering canvas panel

**Files:**
- Modify: `index.html` (replace the `renderBeam` stub)

- [ ] **Step 1: Implement**

Delete the line `function renderBeam() {}` and insert:

```js
// ==== beam-steering panel ====
const beamCanvas = $('beamCanvas');
const bctx = beamCanvas.getContext('2d');

function canvasSize() {
  const dpr = window.devicePixelRatio || 1;
  const w = beamCanvas.clientWidth, h = beamCanvas.clientHeight;
  if (beamCanvas.width !== Math.round(w * dpr)) {
    beamCanvas.width = Math.round(w * dpr);
    beamCanvas.height = Math.round(h * dpr);
  }
  bctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { w, h };
}

function renderBeam() {
  const { w, h } = canvasSize();
  bctx.clearRect(0, 0, w, h);
  const { shape, f, N, spacingMm, theta0 } = state;
  const design = RA.arrayDesign({ shape, f, N, spacingMm, theta0Deg: theta0 });
  const pat = RA.pattern(design);

  const yBase = h - 64, cx = w / 2;
  const aperture = (N - 1) * spacingMm;
  const scale = (0.84 * w) / Math.max(aperture + spacingMm, 1);
  const R0 = Math.min(yBase - 24, 0.46 * w);
  const polar = (deg, r) => {
    const a = deg * Math.PI / 180;
    return [cx + r * Math.sin(a), yBase - r * Math.cos(a)];
  };

  // dB grid arcs + angle spokes
  bctx.strokeStyle = '#2a3342';
  bctx.fillStyle = '#8a94a6';
  bctx.font = '10px system-ui';
  for (let g = 0; g <= 40; g += 10) {
    const r = R0 * (40 - g) / 40;
    bctx.beginPath();
    bctx.arc(cx, yBase, r, Math.PI, 2 * Math.PI);
    bctx.stroke();
    if (g) bctx.fillText('-' + g, cx + r + 2, yBase - 2);
  }
  for (let a = -90; a <= 90; a += 30) {
    bctx.beginPath();
    bctx.moveTo(cx, yBase);
    bctx.lineTo(...polar(a, R0));
    bctx.stroke();
    if (Math.abs(a) < 90) {
      const [tx, ty] = polar(a, R0 + 12);
      bctx.fillText(a + '°', tx - 8, ty);
    }
  }

  // far-field pattern
  bctx.beginPath();
  for (let i = 0; i < pat.thetaDeg.length; i++) {
    const r = R0 * Math.max(0, pat.dB[i] + 40) / 40;
    const [px, py] = polar(pat.thetaDeg[i], r);
    i ? bctx.lineTo(px, py) : bctx.moveTo(px, py);
  }
  bctx.strokeStyle = '#f5b942';
  bctx.lineWidth = 1.6;
  bctx.stroke();
  bctx.lineWidth = 1;

  // draggable beam arrow
  bctx.strokeStyle = '#e05555';
  bctx.fillStyle = '#e05555';
  bctx.beginPath();
  bctx.moveTo(cx, yBase);
  bctx.lineTo(...polar(theta0, R0));
  bctx.stroke();
  bctx.beginPath();
  bctx.arc(...polar(theta0, R0), 5, 0, 7);
  bctx.fill();
  const [lx, ly] = polar(theta0, R0 + 14);
  bctx.fillText('θ₀ = ' + theta0.toFixed(0) + '°', lx - 14, ly);

  // feed horn at the focal point
  const fy = yBase - design.focal * scale;
  bctx.fillStyle = '#dde4ee';
  bctx.beginPath();
  bctx.moveTo(cx - 6, fy - 10);
  bctx.lineTo(cx + 6, fy - 10);
  bctx.lineTo(cx + 3, fy);
  bctx.lineTo(cx - 3, fy);
  bctx.closePath();
  bctx.fill();

  // elements: fill hue encodes slot length, red outline = phase-clamped
  const ew = Math.max(3, Math.min(14, spacingMm * scale * 0.7));
  let nUnreach = 0;
  for (const e of design.elements) {
    const ex = cx + e.x * scale;
    bctx.fillStyle = 'hsl(' + (215 - 170 * e.Ls / 6) + ' 70% 55%)';
    bctx.fillRect(ex - ew / 2, yBase + 8, ew, 14);
    if (!e.reachable) {
      nUnreach++;
      bctx.strokeStyle = '#e05555';
      bctx.lineWidth = 2;
      bctx.strokeRect(ex - ew / 2 - 1, yBase + 7, ew + 2, 16);
      bctx.lineWidth = 1;
    }
  }

  const gld = RA.gratingFreeSpacing(f, theta0);
  $('beamStats').textContent =
    'λ = ' + (RA.C_MM_GHZ / f).toFixed(1) + ' mm · GL-free spacing < ' + gld.toFixed(1) + ' mm' +
    (nUnreach ? ' · ' + nUnreach + ' element(s) phase-clamped' : '');
  updateGlTick(gld);
}

function updateGlTick(gld) {
  const sl = $('spacing');
  const frac = Math.min(1, Math.max(0, (gld - +sl.min) / (+sl.max - +sl.min)));
  $('glTick').style.left = (frac * sl.clientWidth) + 'px';
  $('glWarn').textContent = state.spacingMm > gld ? '⚠ grating lobes' : '';
}

// drag anywhere on the canvas to steer
function steerFromEvent(ev) {
  const rect = beamCanvas.getBoundingClientRect();
  const x = ev.clientX - rect.left, y = ev.clientY - rect.top;
  const ang = Math.atan2(x - rect.width / 2, (rect.height - 64) - y) * 180 / Math.PI;
  state.theta0 = Math.max(-60, Math.min(60, ang));
  update();
}
let dragging = false;
beamCanvas.addEventListener('pointerdown', ev => {
  dragging = true;
  beamCanvas.setPointerCapture(ev.pointerId);
  steerFromEvent(ev);
});
beamCanvas.addEventListener('pointermove', ev => { if (dragging) steerFromEvent(ev); });
beamCanvas.addEventListener('pointerup', () => { dragging = false; });
window.addEventListener('resize', () => renderBeam());
```

- [ ] **Step 2: Verify in a browser**

Reload. Expected behaviors to check one by one:
- Polar grid, gold pattern with main lobe at the red arrow's angle, feed horn above the colored element strip.
- Dragging in the semicircle steers the beam smoothly; element colors re-shuffle as slot lengths re-solve; θ₀ clamps at ±60°.
- Increase spacing past the red tick on the spacing slider → "⚠ grating lobes" appears and a second large lobe appears in the pattern.
- At wide steer + high f, some elements gain red outlines and the stats line reports them; the pattern visibly degrades.
- Square vs 2nd/3rd Minkowski at the same spacing/steer: fractal shapes flag fewer/no elements (bigger swing) — the paper's core argument.
- Console clean; resize window → canvas redraws crisply.

- [ ] **Step 3: Commit**

```bash
git add index.html
git commit -m "feat: drag-to-steer beam panel with grating-lobe and clamping feedback"
```

---

### Task 10: README + end-to-end Playwright verification

**Files:**
- Create: `README.md`

- [ ] **Step 1: Write README.md**

```markdown
# Fractal Reflectarray Explorer

Interactive explorer for *Miniaturized Reflectarray Unit Cell Using Fractal-Shaped
Patch-Slot Configuration* (Oloumi et al., IEEE AWPL vol. 11, 2012). Animated
Minkowski patch-slot unit cell (orders 0–3), reflection model calibrated to the
paper's measured data, and a drag-to-steer linear reflectarray showing phase
clamping and grating lobes. Order 3 is extrapolated — not measured in the paper.
All curves come from an analytic resonator model, not full-wave simulation.

Open `index.html` in any browser (no build, no server, no dependencies).
Run tests with `node --test tests/`.
```

- [ ] **Step 2: Run the full test suite**

Run: `node --test tests/`
Expected: all tests pass (≈20 tests across 6 groups).

- [ ] **Step 3: End-to-end browser verification (Playwright MCP)**

1. `browser_navigate` → `file:///opt/data/projects/fractal-reflectarray-explorer/index.html`
2. `browser_console_messages` → no errors.
3. `browser_take_screenshot` → baseline (square, f = 10.40 GHz, θ₀ = 20°).
4. Click "2nd Minkowski"; wait ~1 s (morph); screenshot → indented fractal patch, f = 8.30 GHz.
5. Click "3rd Minkowski"; verify extrapolation badge is visible and f = 8.21 GHz.
6. `browser_evaluate`: `() => { state.theta0 = 55; state.spacingMm = 19; update(); return document.getElementById('beamStats').textContent; }` → stats string reports GL-free spacing below 19 mm; screenshot → grating lobe visible and "⚠ grating lobes" warning shown.
7. `browser_evaluate`: `() => RA.arrayDesign({shape:'square', f:10.4, N:21, spacingMm:12, theta0Deg:55}).elements.filter(e=>!e.reachable).length` vs the same for `'mink3'` → square count ≥ mink3 count (wider swing helps).
8. Drag check: `browser_drag` from the canvas center-top toward the left edge → screenshot shows the beam arrow moved to a negative angle.

Fix anything found, re-verify, then:

- [ ] **Step 4: Commit**

```bash
git add README.md
git commit -m "docs: README and end-to-end verification"
```

---

## Spec coverage map

| Spec requirement | Task |
|---|---|
| Shape selector incl. 3rd order + extrap badge | 7 (controls), 8 (badge), 3 (data) |
| Frequency/spacing/N controls, f jumps to f_Δ | 7 |
| GL-limit marker on spacing slider | 9 |
| Scale unit-cell SVG, patch + fractal slot | 8 |
| Morph animation between orders (incl. 3) | 2 (helpers), 8 (animation) |
| Ls slider + phase/|Γ|/Δ readouts | 8 |
| Calibrated Γ model (fr, loss, Q↔Δ) | 4 |
| Order-3 extrapolation (fr per-point, loss uniform shift, Δ, f_Δ) | 3 |
| slotForPhase inversion + folding + reachable flag | 5 |
| Full chain drag-to-steer, red flags, honest degradation | 6 (math), 9 (UI) |
| Grating lobes from array factor + limit formula | 6, 9 |
| Footer disclaimer | 7 |
| Unit tests per spec list | 1–6 |
| Playwright final verification | 10 |
