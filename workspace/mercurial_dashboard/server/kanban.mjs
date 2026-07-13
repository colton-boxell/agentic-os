/**
 * kanban.mjs — pure/fs logic for the kanban board feature.
 * Imported by agentic-bridge.mjs; also directly testable without an HTTP server.
 *
 * Exports:
 *   parseTodoMarkdown(markdown, boardId)  → Card[]
 *   taskKey(boardId, text)                → string (sha1 hex)
 *   resolveColumn(card, overlay)          → 'backlog'|'in_progress'|'done'
 *   loadOverlay(filePath)                 → Promise<OverlayFile>
 *   saveOverlay(filePath, data)           → Promise<void>  (atomic temp+rename)
 *   pruneOverlay(overlay, liveKeys, now)  → OverlayFile    (30-day rule)
 *   buildBoards(osRoot, overlay)          → Promise<Board[]>
 */

import crypto from 'node:crypto';
import fsp    from 'node:fs/promises';
import path   from 'node:path';
import os     from 'node:os';

// Mirrors the SCAN_EXCLUDE set in agentic-bridge.mjs.
export const SCAN_EXCLUDE = new Set([
  'scripts', 'graphify-out', 'curiosity_physics', 'fractal-reflectarray-explorer',
  'accounting_and_forecast_logs', 'accounting_and_forecast_raw', 'node_modules',
]);

// ── taskKey ───────────────────────────────────────────────────────────────────

/**
 * Stable sha1 identifier: sha1(boardId + "\0" + normalizedText).
 * normalizedText has the *(DONE ...)* marker stripped and is trimmed.
 */
export function taskKey(boardId, text) {
  const normalized = stripDoneMarker(text).trim();
  return crypto.createHash('sha1').update(boardId + '\0' + normalized).digest('hex');
}

// ── helpers ───────────────────────────────────────────────────────────────────

function stripDoneMarker(text) {
  return text.replace(/\*\(DONE[^)]*\)\*/g, '').trim();
}

function stripCheckboxPrefix(line) {
  // Returns the text after "- [ ] " or "- [x] ", preserving any *(DONE ...)* for marker detection
  return line.replace(/^\s*- \[[ x]\]\s*/, '');
}

// Detect indentation depth: count leading spaces/tabs (tabs = 4 spaces)
function indentDepth(line) {
  let depth = 0;
  for (const ch of line) {
    if (ch === ' ')  depth += 1;
    else if (ch === '\t') depth += 4;
    else break;
  }
  return depth;
}

// ── parseTodoMarkdown ─────────────────────────────────────────────────────────

/**
 * Parse a TODO.md string into Card objects.
 * Rules (applied in order per spec §5):
 *   1. Headings (^#{1,6} ...) → update currentTag; reset autonomyMode if heading text
 *      does NOT contain "AUTONOMY CHECKLIST".
 *   2. Lines in autonomyMode (✓/✗) → skip.
 *   3. Heading "AUTONOMY CHECKLIST" → set autonomyMode = true.
 *   4. Top-level checkbox lines (indentDepth <= baseIndent) → new Card.
 *   5. Indented checkbox lines under an open card → subItems.
 *   6. Everything else → ignored.
 */
export function parseTodoMarkdown(markdown, boardId) {
  const lines = markdown.split('\n');
  const cards = [];
  let currentTag = undefined;
  let autonomyMode = false;
  let baseIndent = null;  // indentation of first top-level checkbox found

  // Working card accumulator
  let current = null;

  function pushCurrent() {
    if (!current) return;
    if (current.subItems && current.subItems.total === 0) {
      delete current.subItems;
    }
    cards.push(current);
    current = null;
  }

  for (const line of lines) {
    // 1. Section headings
    if (/^#{1,6}\s/.test(line)) {
      pushCurrent();
      const headingText = line.replace(/^#{1,6}\s+/, '').trim();
      if (headingText.includes('AUTONOMY CHECKLIST')) {
        autonomyMode = true;
        // Don't update currentTag for the AUTONOMY CHECKLIST heading itself
      } else {
        autonomyMode = false;
        currentTag = headingText;
      }
      continue;
    }

    // 2. Skip autonomy checklist content (✓/✗ lines, but also plain lines inside)
    if (autonomyMode) {
      // Exit autonomy mode on the next non-empty, non-✓/✗ line that is also not a checkbox
      if (/^\s*[✓✗]/.test(line) || line.trim() === '') continue;
      // A real checkbox line ends autonomy mode
      if (/^\s*- \[[ x]\]/.test(line)) {
        autonomyMode = false;
        // fall through to checkbox handling below
      } else {
        continue;
      }
    }

    // 3. Checkbox lines
    if (/^\s*- \[[ x]\]/.test(line)) {
      const depth = indentDepth(line);

      // Determine base indent from the first checkbox found
      if (baseIndent === null) baseIndent = depth;

      if (depth <= baseIndent) {
        // Top-level card
        pushCurrent();
        const raw     = stripCheckboxPrefix(line);
        const checked = /^\s*- \[x\]/.test(line);
        const hasMarker = /\*\(DONE[^)]*\)\*/.test(raw);
        const text    = stripDoneMarker(raw).trim();

        current = {
          key:        taskKey(boardId, text),
          text,
          checked,
          doneMarker: hasMarker,
          ...(currentTag !== undefined ? { tag: currentTag } : {}),
        };
      } else {
        // Nested sub-item — count under current card
        if (current) {
          if (!current.subItems) current.subItems = { total: 0, done: 0 };
          current.subItems.total += 1;
          if (/^\s*- \[x\]/.test(line)) current.subItems.done += 1;
        }
      }
      continue;
    }

    // 4. Everything else (prose, blank lines) — ignored
    // If we see a non-checkbox, non-heading, non-blank line at base level,
    // it doesn't affect the current card.
  }

  pushCurrent();
  return cards;
}

// ── resolveColumn ─────────────────────────────────────────────────────────────

/**
 * Determine a card's column at read time.
 * Source truth (checked / doneMarker) always wins; overlay cannot set done.
 */
export function resolveColumn(card, overlay) {
  if (card.checked || card.doneMarker) return 'done';
  const entry = overlay.overlay?.[card.key];
  if (entry?.column === 'in_progress') return 'in_progress';
  return 'backlog';
}

// ── loadOverlay ───────────────────────────────────────────────────────────────

/**
 * Load the overlay JSON from disk. Returns an empty overlay if the file
 * does not exist (normal on first launch).
 */
export async function loadOverlay(filePath) {
  try {
    const raw = await fsp.readFile(filePath, 'utf8');
    return JSON.parse(raw);
  } catch (err) {
    if (err.code === 'ENOENT') {
      return { overlay: {}, lastPruned: new Date().toISOString() };
    }
    throw err;
  }
}

// ── saveOverlay ───────────────────────────────────────────────────────────────

/**
 * Write overlay JSON atomically: write to a temp file in the same directory,
 * then fs.rename (same filesystem → atomic on POSIX).
 */
export async function saveOverlay(filePath, data) {
  const dir  = path.dirname(filePath);
  const tmp  = path.join(dir, `.kanban_tmp_${Date.now()}_${Math.random().toString(36).slice(2)}.json`);
  try {
    await fsp.mkdir(dir, { recursive: true });
    await fsp.writeFile(tmp, JSON.stringify(data, null, 2), 'utf8');
    await fsp.rename(tmp, filePath);
  } catch (err) {
    await fsp.unlink(tmp).catch(() => {});
    throw err;
  }
}

// ── pruneOverlay ──────────────────────────────────────────────────────────────

const PRUNE_MS = 30 * 24 * 60 * 60 * 1000; // 30 days

/**
 * Remove overlay entries whose key is NOT in liveKeys AND whose movedAt is
 * older than 30 days. Returns a new overlay object with lastPruned updated.
 */
export function pruneOverlay(overlay, liveKeys, now) {
  const cutoff = now.getTime() - PRUNE_MS;
  const next = {};
  for (const [key, entry] of Object.entries(overlay.overlay ?? {})) {
    const age = new Date(entry.movedAt).getTime();
    // Keep if still live (regardless of age) OR if not yet 30 days old
    if (liveKeys.has(key) || age > cutoff) {
      next[key] = entry;
    }
  }
  return { overlay: next, lastPruned: now.toISOString() };
}
