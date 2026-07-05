import { memo, useEffect, useRef } from 'react';
import type { SystemState } from '../../theme/tokens';
import { stateColor } from '../../theme/tokens';

/** Parse 6-digit hex color to integer RGB channels. */
function hexToRgb(hex: string) {
  return {
    r: parseInt(hex.slice(1, 3), 16),
    g: parseInt(hex.slice(3, 5), 16),
    b: parseInt(hex.slice(5, 7), 16),
  };
}

/**
 * Liquid metaball layer — offscreen canvas density field + CSS contrast
 * threshold for true blob merge/split behaviour. Blobs are drawn with a
 * Gaussian blur on an offscreen canvas; copying to the visible canvas and
 * applying CSS contrast(20) thresholds the summed density into sharp-edged
 * metaballs that visibly merge when blobs approach and split when they
 * separate. Color lerps smoothly on state change (~60 frames to 95%).
 */
export const LiquidCore = memo(function LiquidCore({
  state,
  activity,
}: {
  state: SystemState;
  activity: number;
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const activityRef = useRef(activity);
  activityRef.current = activity;
  const stateRef = useRef(state);
  stateRef.current = state;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const size = 224; // matches h-56 w-56
    const dpr = Math.min(window.devicePixelRatio, 2);
    canvas.width = size * dpr;
    canvas.height = size * dpr;
    ctx.scale(dpr, dpr);

    // Offscreen canvas: blurred blob density field — never added to the DOM.
    const off = document.createElement('canvas');
    off.width = size * dpr;
    off.height = size * dpr;
    const offCtx = off.getContext('2d')!;
    offCtx.scale(dpr, dpr);

    const blobs = Array.from({ length: 5 }, (_, i) => ({
      phase: (i / 5) * Math.PI * 2,
      radius: 26 + (i % 3) * 10,
      orbit: 30 + (i % 2) * 22,
      speed: 0.4 + i * 0.13,
    }));

    // Color lerp: each frame interpolates ~5% of the remaining distance,
    // reaching 95% of the target in roughly 60 frames (~1 s at 60 fps).
    let cur = hexToRgb(stateColor[stateRef.current]);
    let tgt = { ...cur };
    let prevState = stateRef.current;

    let raf = 0;
    let t = 0;
    let running = true;

    const draw = () => {
      if (!running) return;

      // Activity speeds the liquid up: 0.3× at idle → 1.5× fully active.
      t += 0.008 * (0.3 + activityRef.current * 1.2);

      // Detect state change and update target color.
      const nowState = stateRef.current;
      if (nowState !== prevState) {
        tgt = hexToRgb(stateColor[nowState]);
        prevState = nowState;
      }

      // Lerp each RGB channel toward target.
      const lf = 0.05;
      cur = {
        r: Math.round(cur.r + (tgt.r - cur.r) * lf),
        g: Math.round(cur.g + (tgt.g - cur.g) * lf),
        b: Math.round(cur.b + (tgt.b - cur.b) * lf),
      };

      const c = size / 2;

      // --- Offscreen pass: Gaussian-blurred radial gradients ---
      // The blur spreads each blob's density outward.  Where two blobs are
      // close their blurred halos overlap: the combined pre-multiplied alpha
      // at the merge zone exceeds the 0.5 threshold that CSS contrast(20) on
      // the visible canvas snaps to fully opaque, producing the characteristic
      // metaball merge boundary.  When blobs separate the combined density
      // falls below threshold and the boundary snaps back — the split.
      offCtx.clearRect(0, 0, size, size);
      offCtx.filter = 'blur(14px)';
      for (const b of blobs) {
        const x = c + Math.cos(t * b.speed + b.phase) * b.orbit;
        const y = c + Math.sin(t * b.speed * 1.3 + b.phase) * b.orbit * 0.8;
        const g = offCtx.createRadialGradient(x, y, 0, x, y, b.radius);
        g.addColorStop(0, `rgba(${cur.r},${cur.g},${cur.b},1)`);
        g.addColorStop(1, `rgba(${cur.r},${cur.g},${cur.b},0)`);
        offCtx.fillStyle = g;
        offCtx.beginPath();
        offCtx.arc(x, y, b.radius, 0, Math.PI * 2);
        offCtx.fill();
      }
      offCtx.filter = 'none';

      // --- Main canvas pass: blit the density field ---
      // CSS contrast(20) on the canvas element (see JSX below) thresholds
      // the blurred result into sharp metaballs without any additional JS.
      ctx.clearRect(0, 0, size, size);
      ctx.drawImage(off, 0, 0, size, size);

      raf = requestAnimationFrame(draw);
    };

    const onVisibility = () => {
      running = document.visibilityState === 'visible';
      if (running) raf = requestAnimationFrame(draw);
      else cancelAnimationFrame(raf);
    };
    document.addEventListener('visibilitychange', onVisibility);
    raf = requestAnimationFrame(draw);

    return () => {
      running = false;
      cancelAnimationFrame(raf);
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, []);

  // contrast(20) + brightness(1.2): thresholds the blurred density field so
  // regions above the merge boundary snap to full opacity (sharp metaball
  // edges) while sub-threshold blurred halos vanish.  mix-blend-screen
  // composites the glowing blobs over the dark hub background.
  return (
    <canvas
      ref={canvasRef}
      className="absolute inset-0 h-full w-full mix-blend-screen"
      style={{ filter: 'contrast(20) brightness(1.2)', opacity: 0.7 }}
      aria-hidden
    />
  );
});
