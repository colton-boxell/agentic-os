import fsp from 'node:fs/promises';
import YAML from 'yaml';

const VALID_STATUSES = new Set(['pending', 'open', 'in_progress', 'done', 'skipped']);

/**
 * Update a milestone's status in ROADMAP.yaml, append to the completions audit
 * log, and manage the Vera flag file. All writes are atomic (tmp + rename for
 * the YAML; append for the log). Throws an Error with a `.status` property on
 * validation failure (400) or missing milestone (404).
 */
export async function patchMilestoneStatus(roadmapPath, completionsPath, flagPath, id, newStatus) {
  if (!VALID_STATUSES.has(newStatus)) {
    const err = new Error(`invalid status: ${newStatus}`);
    err.status = 400;
    throw err;
  }

  const raw = await fsp.readFile(roadmapPath, 'utf8');
  const doc = YAML.parse(raw);
  const milestone = (doc.milestones ?? []).find((m) => m.id === id);
  if (!milestone) {
    const err = new Error(`milestone not found: ${id}`);
    err.status = 404;
    throw err;
  }

  const prevStatus = milestone.status ?? 'pending';
  if (prevStatus === newStatus) return;

  const updated = replaceStatusInBlock(raw, id, newStatus);
  const tmp = roadmapPath + '.tmp';
  await fsp.writeFile(tmp, updated, 'utf8');
  await fsp.rename(tmp, roadmapPath);

  const entry = JSON.stringify({ id, name: milestone.name, status: newStatus, prev: prevStatus, at: new Date().toISOString() }) + '\n';
  await fsp.appendFile(completionsPath, entry, 'utf8');

  if (newStatus === 'done') {
    await fsp.writeFile(flagPath, JSON.stringify({ id, name: milestone.name, at: new Date().toISOString() }), 'utf8');
  } else if (prevStatus === 'done') {
    await fsp.unlink(flagPath).catch(() => {});
  }
}

/**
 * Line-level replacement of the status field within a named milestone block.
 * Finds "  - id: <id>" then replaces the first "    status: <value>" line
 * inside that block. Preserves all comments, ordering, and formatting.
 */
function replaceStatusInBlock(raw, id, newStatus) {
  const lines = raw.split('\n');
  let inBlock = false;
  let statusReplaced = false;
  return lines.map((line) => {
    if (line === `  - id: ${id}`) {
      inBlock = true;
      statusReplaced = false;
    } else if (inBlock && /^  - id:/.test(line)) {
      inBlock = false;
    }
    if (inBlock && !statusReplaced && /^\s+status:/.test(line)) {
      statusReplaced = true;
      return line.replace(/status:\s*\S+/, `status: ${newStatus}`);
    }
    return line;
  }).join('\n');
}
