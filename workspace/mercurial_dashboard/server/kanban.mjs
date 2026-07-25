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
 *   resolveTodoPath(osRoot, boardId)      → string         (validated TODO.md path)
 *   atomicWrite(filePath, content)        → Promise<void>  (shared atomic file writer)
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
 * normalizedText has trailing metadata markers (e.g. *(DONE ...)*,
 * *(from ...)*) stripped and is trimmed.
 */
export function taskKey(boardId, text) {
  const normalized = stripMetadataMarkers(text).trim();
  return crypto.createHash('sha1').update(boardId + '\0' + normalized).digest('hex');
}

// ── helpers ───────────────────────────────────────────────────────────────────

// Strips trailing status/provenance metadata markers appended to task text —
// *(DONE 2026-07-10)* from markTaskDone, *(from <agent>, <date>)* from the
// agent-intake proposal pipeline — so a task's identity (key) is based on
// its text alone, regardless of which markers happen to be present.
function stripMetadataMarkers(text) {
  return text.replace(/\*\((?:DONE|from)[^)]*\)\*/g, '').trim();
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
        const text    = stripMetadataMarkers(raw).trim();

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
 * Write a file atomically: write to a temp file in the same directory,
 * then fs.rename (same filesystem → atomic on POSIX).
 */
export async function atomicWrite(filePath, content) {
  const dir  = path.dirname(filePath);
  const tmp  = path.join(dir, `.kanban_tmp_${Date.now()}_${Math.random().toString(36).slice(2)}.json`);
  try {
    await fsp.mkdir(dir, { recursive: true });
    await fsp.writeFile(tmp, content, 'utf8');
    await fsp.rename(tmp, filePath);
  } catch (err) {
    await fsp.unlink(tmp).catch(() => {});
    throw err;
  }
}

export async function saveOverlay(filePath, data) {
  await atomicWrite(filePath, JSON.stringify(data, null, 2));
}

// ── resolveTodoPath ───────────────────────────────────────────────────────────

// Matches every real workspace dirname in use; rejects path separators,
// '..', and anything else that could escape osRoot when joined in.
const SAFE_BOARD_ID = /^[A-Za-z0-9_-]+$/;

/**
 * Resolve a boardId to its TODO.md path, validating boardId first — the
 * single choke point every caller that turns a boardId into a filesystem
 * path must go through (markTaskDone here, and proposals.mjs's approval
 * write both route through this).
 *
 * @throws {Error & {status: 400}} if boardId is not 'global' and doesn't
 *   match SAFE_BOARD_ID
 */
export function resolveTodoPath(osRoot, boardId) {
  if (boardId !== 'global' && !SAFE_BOARD_ID.test(boardId)) {
    const err = new Error(`invalid boardId: ${JSON.stringify(boardId)}`);
    err.status = 400;
    throw err;
  }
  return boardId === 'global'
    ? path.join(osRoot, 'docs', 'TODO.md')
    : path.join(osRoot, 'workspace', boardId, 'TODO.md');
}

// ── markTaskDone ──────────────────────────────────────────────────────────────

/**
 * Flip the source TODO.md checkbox for the card matching `key` from
 * "- [ ]" to "- [x]". This is the ONLY way a card enters the done column —
 * source truth stays in the markdown, downstream readers (Iris, Vera) see it.
 *
 * @returns {Promise<string>} the task text that was marked done
 * @throws {Error & {status}} 404 if no unchecked task matches the key
 */
export async function markTaskDone(osRoot, boardId, key) {
  const todoPath = resolveTodoPath(osRoot, boardId);

  const md    = await fsp.readFile(todoPath, 'utf8');
  const lines = md.split('\n');
  const idx   = lines.findIndex(l =>
    /^\s*- \[ \]/.test(l) && taskKey(boardId, stripCheckboxPrefix(l)) === key,
  );
  if (idx === -1) {
    const err = new Error(`no unchecked task with key ${key} in ${todoPath}`);
    err.status = 404;
    throw err;
  }
  lines[idx] = lines[idx].replace('- [ ]', '- [x]');
  await atomicWrite(todoPath, lines.join('\n'));
  return stripMetadataMarkers(stripCheckboxPrefix(lines[idx])).trim();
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

// ── buildBoards ───────────────────────────────────────────────────────────────

/**
 * Scan osRoot for todos, merge overlay, prune stale overlay entries,
 * persist updated overlay, and return boards array.
 *
 * @param {string} osRoot      - path to the agentic-os-root (env-overridable)
 * @param {string} overlayPath - path to kanban_state.json
 * @returns {Promise<Board[]>}
 */
export async function buildBoards(osRoot, overlayPath) {
  const overlay = await loadOverlay(overlayPath);
  const boards  = [];

  // Global board: docs/TODO.md
  const globalPath = path.join(osRoot, 'docs', 'TODO.md');
  try {
    const md = await fsp.readFile(globalPath, 'utf8');
    const cards = parseTodoMarkdown(md, 'global').map(c => ({
      ...c,
      column: resolveColumn(c, overlay),
    }));
    boards.push({ id: 'global', label: 'Portfolio', cards });
  } catch { /* docs/TODO.md doesn't exist — skip */ }

  // Project boards: workspace/*/TODO.md
  const workspaceRoot = path.join(osRoot, 'workspace');
  let entries = [];
  try {
    entries = await fsp.readdir(workspaceRoot, { withFileTypes: true });
  } catch { /* workspace dir missing in tests */ }

  const projectBoards = [];
  for (const entry of entries) {
    if (!entry.isDirectory()) continue;
    if (SCAN_EXCLUDE.has(entry.name)) continue;
    const todoPath = path.join(workspaceRoot, entry.name, 'TODO.md');
    try {
      const md = await fsp.readFile(todoPath, 'utf8');
      const cards = parseTodoMarkdown(md, entry.name).map(c => ({
        ...c,
        column: resolveColumn(c, overlay),
      }));
      projectBoards.push({ id: entry.name, label: entry.name, cards });
    } catch { /* no TODO.md — skip */ }
  }
  // Sort project boards alphabetically by id
  projectBoards.sort((a, b) => a.id.localeCompare(b.id));
  boards.push(...projectBoards);

  // Prune overlay: collect all live keys from all boards
  const liveKeys = new Set(boards.flatMap(b => b.cards.map(c => c.key)));
  const pruned = pruneOverlay(overlay, liveKeys, new Date());
  await saveOverlay(overlayPath, pruned);

  return boards;
}
