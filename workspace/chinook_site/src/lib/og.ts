// src/lib/og.ts — social preview ("OG") card generation.
//
// Astro/SVG has no text auto-wrap, so headline wrapping is done here by
// character budget, not measured glyph widths — good enough at the fixed
// sizes/weights this card uses. Kept as plain, unit-testable functions
// (no Astro/sharp import) so wrapText()/buildCardSvg() can be exercised
// without a render.
//
// Palette/type mirror src/styles/global.css's --paper/--ink/--coral/--amber
// tokens and the Fraunces/IBM Plex Mono pairing. Fraunces itself isn't
// installed as a system font on the build host, so the family stack falls
// back to DejaVu Serif (confirmed present) — close enough for a card;
// vendoring the actual Fraunces TTF is a later nice-to-have, not required.

const CARD_WIDTH = 1200;
const CARD_HEIGHT = 630;
export const CARD_ASPECT_RATIO = CARD_WIDTH / CARD_HEIGHT;

// Thumbnail size for entry-list rows (index/archive/layer pages) — a
// separate, natively-rendered-at-this-size SVG, not a downscaled raster of
// the full card. Rendering vector at its actual target size keeps the tiny
// eyebrow/date text crisp and keeps the file small (a resized 1200x630
// raster would carry detail the thumbnail never shows).
export const THUMB_WIDTH = 480;
export const THUMB_HEIGHT = Math.round(THUMB_WIDTH / CARD_ASPECT_RATIO);

const COLORS = {
  paper: "#edeee7",
  ink: "#1b2430",
  amber: "#e08a3c",
  coral: "#c1512f",
  steel: "#5b6b7a",
};

const FONT_DISPLAY = "Fraunces, 'DejaVu Serif', Georgia, serif";
const FONT_MONO = "'IBM Plex Mono', 'DejaVu Sans Mono', ui-monospace, monospace";

const HEADLINE_SIZE = 58;
const HEADLINE_LINE_HEIGHT = 68;
const MAX_HEADLINE_LINES = 4;
// Empirical average glyph width for a serif face at this weight/size,
// as a fraction of font-size — not exact, just enough to keep lines from
// overflowing the card's safe width.
const AVG_CHAR_WIDTH_RATIO = 0.56;
const MARGIN = 80;
const SAFE_WIDTH = CARD_WIDTH - 2 * MARGIN;

export function wrapText(text: string, fontSize: number, maxWidth: number, maxLines: number): string[] {
  const maxChars = Math.max(4, Math.floor(maxWidth / (fontSize * AVG_CHAR_WIDTH_RATIO)));
  const words = text.split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let current = "";

  for (const word of words) {
    const candidate = current ? `${current} ${word}` : word;
    if (candidate.length > maxChars && current) {
      lines.push(current);
      current = word;
    } else {
      current = candidate;
    }
    if (lines.length === maxLines - 1 && current.length > maxChars) {
      // Last allowed line is about to overflow too — stop collecting words
      // and let the truncation step below add the ellipsis.
      break;
    }
  }
  if (current) lines.push(current);

  if (lines.length > maxLines) {
    lines.length = maxLines;
  }
  const last = lines.length - 1;
  if (lines.length === maxLines) {
    const consumedWords = lines.join(" ").split(/\s+/).length;
    const totalWords = words.length;
    if (consumedWords < totalWords || lines[last].length > maxChars) {
      let truncated = lines[last];
      while (truncated.length > maxChars - 1 && truncated.includes(" ")) {
        truncated = truncated.slice(0, truncated.lastIndexOf(" "));
      }
      lines[last] = `${truncated.replace(/[.,;:—-]*$/, "")}…`;
    }
  }
  return lines;
}

function escapeXml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export interface CardData {
  eyebrow: string; // e.g. "THE CHINOOK BRIEF · DEPLOYMENT"
  title: string;
  dateLabel: string; // e.g. "September 5, 2026"
}

export function buildCardSvg({ eyebrow, title, dateLabel }: CardData, width: number = CARD_WIDTH): string {
  // Every metric below is defined at full (1200-wide) card scale, then
  // multiplied by `scale` — so a thumbnail is a genuinely smaller render
  // (crisp text, smaller file), not a shrunk copy of the full card's markup.
  const scale = width / CARD_WIDTH;
  const height = Math.round(CARD_HEIGHT * scale);
  const margin = MARGIN * scale;
  const headlineSize = HEADLINE_SIZE * scale;
  const headlineLineHeight = HEADLINE_LINE_HEIGHT * scale;
  const eyebrowSize = 24 * scale;
  const footerSize = 22 * scale;
  const wordmarkSize = 26 * scale;
  const archHeight = Math.max(2, 10 * scale);

  const lines = wrapText(title, HEADLINE_SIZE, SAFE_WIDTH, MAX_HEADLINE_LINES);
  const blockHeight = lines.length * headlineLineHeight;
  const startY = height / 2 - blockHeight / 2 + headlineSize * 0.7;

  const titleTspans = lines
    .map((line, i) => `<tspan x="${margin}" y="${startY + i * headlineLineHeight}">${escapeXml(line)}</tspan>`)
    .join("");

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">
  <rect width="${width}" height="${height}" fill="${COLORS.paper}" />
  <rect x="0" y="0" width="${width}" height="${archHeight}" fill="url(#arch)" />
  <defs>
    <linearGradient id="arch" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="${COLORS.paper}" />
      <stop offset="30%" stop-color="${COLORS.coral}" />
      <stop offset="55%" stop-color="${COLORS.amber}" />
      <stop offset="78%" stop-color="${COLORS.coral}" />
      <stop offset="100%" stop-color="${COLORS.paper}" />
    </linearGradient>
  </defs>
  <text x="${margin}" y="${96 * scale}" font-family="${FONT_MONO}" font-size="${eyebrowSize}" letter-spacing="${2 * scale}" fill="${COLORS.steel}">${escapeXml(eyebrow.toUpperCase())}</text>
  <text font-family="${FONT_DISPLAY}" font-weight="700" font-size="${headlineSize}" fill="${COLORS.ink}">${titleTspans}</text>
  <text x="${margin}" y="${height - 56 * scale}" font-family="${FONT_MONO}" font-size="${footerSize}" fill="${COLORS.steel}">${escapeXml(dateLabel)}</text>
  <text x="${width - margin}" y="${height - 56 * scale}" text-anchor="end" font-family="${FONT_DISPLAY}" font-weight="700" font-size="${wordmarkSize}" fill="${COLORS.ink}">Chinook Brief</text>
</svg>`;
}

export const OG_CARD_WIDTH = CARD_WIDTH;
export const OG_CARD_HEIGHT = CARD_HEIGHT;

const CARD_DATE_FMT = new Intl.DateTimeFormat('en-CA', { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' });

/** Shared eyebrow/title/date derivation so the full card and the thumbnail
 * endpoints render identical content at different sizes, not two
 * independently-maintained copies of this logic. */
export function cardDataFor(entry: { data: { title: string; layer?: string; date: Date } }, collection: string): CardData {
  return {
    eyebrow: entry.data.layer ? `The Chinook Brief · ${entry.data.layer}` : `The Chinook Brief · ${collection}`,
    title: entry.data.title,
    dateLabel: CARD_DATE_FMT.format(entry.data.date),
  };
}
