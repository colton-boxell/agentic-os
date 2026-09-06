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
const SAFE_WIDTH = CARD_WIDTH - 2 * 80; // 80px margin each side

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

export function buildCardSvg({ eyebrow, title, dateLabel }: CardData): string {
  const lines = wrapText(title, HEADLINE_SIZE, SAFE_WIDTH, MAX_HEADLINE_LINES);
  const blockHeight = lines.length * HEADLINE_LINE_HEIGHT;
  const startY = CARD_HEIGHT / 2 - blockHeight / 2 + HEADLINE_SIZE * 0.7;

  const titleTspans = lines
    .map((line, i) => `<tspan x="80" y="${startY + i * HEADLINE_LINE_HEIGHT}">${escapeXml(line)}</tspan>`)
    .join("");

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${CARD_WIDTH}" height="${CARD_HEIGHT}" viewBox="0 0 ${CARD_WIDTH} ${CARD_HEIGHT}">
  <rect width="${CARD_WIDTH}" height="${CARD_HEIGHT}" fill="${COLORS.paper}" />
  <rect x="0" y="0" width="${CARD_WIDTH}" height="10" fill="url(#arch)" />
  <defs>
    <linearGradient id="arch" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="${COLORS.paper}" />
      <stop offset="30%" stop-color="${COLORS.coral}" />
      <stop offset="55%" stop-color="${COLORS.amber}" />
      <stop offset="78%" stop-color="${COLORS.coral}" />
      <stop offset="100%" stop-color="${COLORS.paper}" />
    </linearGradient>
  </defs>
  <text x="80" y="96" font-family="${FONT_MONO}" font-size="24" letter-spacing="2" fill="${COLORS.steel}">${escapeXml(eyebrow.toUpperCase())}</text>
  <text font-family="${FONT_DISPLAY}" font-weight="700" font-size="${HEADLINE_SIZE}" fill="${COLORS.ink}">${titleTspans}</text>
  <text x="80" y="${CARD_HEIGHT - 56}" font-family="${FONT_MONO}" font-size="22" fill="${COLORS.steel}">${escapeXml(dateLabel)}</text>
  <text x="${CARD_WIDTH - 80}" y="${CARD_HEIGHT - 56}" text-anchor="end" font-family="${FONT_DISPLAY}" font-weight="700" font-size="26" fill="${COLORS.ink}">Chinook Brief</text>
</svg>`;
}

export const OG_CARD_WIDTH = CARD_WIDTH;
export const OG_CARD_HEIGHT = CARD_HEIGHT;
