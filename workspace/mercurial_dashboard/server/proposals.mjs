/**
 * proposals.mjs — agent → kanban backlog proposal pipeline.
 * Scans system/bus/board/inbox/ for type=task_proposal messages and,
 * on approval, writes the task into the target project's TODO.md inside
 * a <!-- human-locked --> block (Iris-safe sentinel) tagged with an inner
 * marker comment.
 *
 * Exports:
 *   listProposals(boardInboxDir)                                → Promise<Proposal[]>
 *   decideProposal(osRoot, boardInboxDir, boardProcessedDir,
 *                  id, verdict)                                 → Promise<{written, project, from}>
 *   insertAgentIntakeLine(markdown, line)                       → string  (pure)
 */

import fsp  from 'node:fs/promises';
import path from 'node:path';
import { parseTodoMarkdown, taskKey, atomicWrite, resolveTodoPath } from './kanban.mjs';

// Iris's LOCKED_RE (system/scripts/iris_plan.py) only tolerates whitespace
// between "human-locked" and "-->" — a label on the delimiter itself (the
// old `<!-- human-locked: agent-intake -->` form) breaks the match entirely
// and leaves the block unprotected. So the label lives as its own inner
// marker comment, first line inside a bare `<!-- human-locked -->` block,
// used only to find "this feature's" block among any others in the file.
const AGENT_INTAKE_OPEN   = '<!-- human-locked -->';
const AGENT_INTAKE_CLOSE  = '<!-- /human-locked -->';
const AGENT_INTAKE_MARKER = '<!-- agentic-os:agent-intake -->';

// ── insertAgentIntakeLine ─────────────────────────────────────────────────────

/**
 * Insert `line` into the agent-intake locked block, creating the block at
 * end-of-file if it doesn't exist yet. Locates "its" block by searching for
 * AGENT_INTAKE_MARKER first, then the nearest open/close sentinels around
 * it — so an unrelated bare <!-- human-locked --> block a human added by
 * hand is never mistaken for the agent-intake block. Pure string transform
 * — no I/O.
 */
export function insertAgentIntakeLine(markdown, line) {
  const markerIdx = markdown.indexOf(AGENT_INTAKE_MARKER);
  if (markerIdx === -1) {
    const base = markdown.replace(/\n*$/, '');
    return `${base}\n\n${AGENT_INTAKE_OPEN}\n${AGENT_INTAKE_MARKER}\n${line}\n${AGENT_INTAKE_CLOSE}\n`;
  }
  const openIdx = markdown.lastIndexOf(AGENT_INTAKE_OPEN, markerIdx);
  const closeIdx = markdown.indexOf(AGENT_INTAKE_CLOSE, markerIdx);
  if (openIdx === -1 || closeIdx === -1) {
    throw new Error('agent-intake block is missing its closing sentinel');
  }
  return markdown.slice(0, closeIdx) + `${line}\n` + markdown.slice(closeIdx);
}

// ── listProposals ─────────────────────────────────────────────────────────────

export async function listProposals(boardInboxDir) {
  let entries = [];
  try {
    entries = await fsp.readdir(boardInboxDir);
  } catch {
    return [];
  }

  const proposals = [];
  for (const name of entries) {
    if (!name.endsWith('.json')) continue;
    let msg;
    try {
      msg = JSON.parse(await fsp.readFile(path.join(boardInboxDir, name), 'utf8'));
    } catch {
      continue; // malformed JSON — skip, don't crash the scan
    }
    if (msg.type !== 'task_proposal') continue;
    if (typeof msg.id !== 'string' || typeof msg.subject !== 'string') continue;
    proposals.push({
      id:      msg.id,
      from:    msg.from,
      project: msg.project,
      subject: msg.subject,
      body:    msg.body ?? '',
      ts:      msg.ts,
    });
  }
  proposals.sort((a, b) => String(a.ts).localeCompare(String(b.ts)));
  return proposals;
}

// ── decideProposal ────────────────────────────────────────────────────────────

async function findProposalFile(boardInboxDir, id) {
  let entries = [];
  try {
    entries = await fsp.readdir(boardInboxDir);
  } catch {
    return null;
  }
  for (const name of entries) {
    if (!name.endsWith('.json')) continue;
    const filePath = path.join(boardInboxDir, name);
    let msg;
    try {
      msg = JSON.parse(await fsp.readFile(filePath, 'utf8'));
    } catch {
      continue;
    }
    if (msg.type === 'task_proposal' && msg.id === id) {
      return { msg, filePath, name };
    }
  }
  return null;
}

async function writeApprovedTask(osRoot, msg) {
  const project = msg.project;
  if (typeof project !== 'string' || project === 'global') {
    const err = new Error(`project must be a non-global project id, got ${JSON.stringify(project)}`);
    err.status = 400;
    throw err;
  }
  const todoPath = resolveTodoPath(osRoot, project); // throws 400 on an unsafe project id
  let md;
  try {
    md = await fsp.readFile(todoPath, 'utf8');
  } catch (err) {
    if (err.code === 'ENOENT') {
      const e = new Error(`project ${project} has no TODO.md`);
      e.status = 400;
      throw e;
    }
    throw err;
  }

  const key = taskKey(project, msg.subject);
  const liveKeys = new Set(parseTodoMarkdown(md, project).map(c => c.key));
  if (liveKeys.has(key)) return false;

  const date = String(msg.ts ?? new Date().toISOString()).slice(0, 10);
  const line = `- [ ] ${msg.subject} *(from ${msg.from}, ${date})*`;
  await atomicWrite(todoPath, insertAgentIntakeLine(md, line));
  return true;
}

/**
 * @param {string} osRoot
 * @param {string} boardInboxDir
 * @param {string} boardProcessedDir
 * @param {string} id
 * @param {'approve'|'reject'} verdict
 * @returns {Promise<{written: boolean, project: string, from: string}>}
 */
export async function decideProposal(osRoot, boardInboxDir, boardProcessedDir, id, verdict) {
  if (verdict !== 'approve' && verdict !== 'reject') {
    const err = new Error(`verdict must be 'approve' or 'reject', got ${verdict}`);
    err.status = 400;
    throw err;
  }

  const match = await findProposalFile(boardInboxDir, id);
  if (!match) {
    const err = new Error(`no pending task_proposal with id ${id}`);
    err.status = 404;
    throw err;
  }
  const { msg, filePath, name } = match;

  let written = false;
  if (verdict === 'approve') {
    written = await writeApprovedTask(osRoot, msg);
  }

  await fsp.mkdir(boardProcessedDir, { recursive: true });
  await fsp.rename(filePath, path.join(boardProcessedDir, name));

  return { written, project: msg.project, from: msg.from };
}
