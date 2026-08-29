import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import YAML from 'yaml';
import { getEnrichedRules } from '../../server/streamnet.mjs';

async function makeOsRoot() {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'streamnet-rules-'));
  await fsp.mkdir(path.join(dir, 'system/vera'), { recursive: true });
  await fsp.mkdir(path.join(dir, 'system/logs'), { recursive: true });
  return dir;
}

async function writeRules(dir, rules) {
  await fsp.writeFile(path.join(dir, 'system/vera/rules.yaml'), YAML.stringify({ rules }));
}

async function writeState(dir, state) {
  await fsp.writeFile(path.join(dir, 'system/vera/state.json'), JSON.stringify(state));
}

async function writeEvents(dir, lines) {
  await fsp.writeFile(path.join(dir, 'system/logs/events.jsonl'), lines.map((l) => JSON.stringify(l)).join('\n') + '\n');
}

test('getEnrichedRules keeps the four existing fields and adds priority/reason/light', async () => {
  const dir = await makeOsRoot();
  await writeRules(dir, [{
    id: 'agent_failure', priority: 1,
    trigger: { type: 'log_failure', consecutive: 3 },
    action: { type: 'hermes_workflow', workflow: 'failure_diagnosis' },
    reason: 'Agent has failed 3 consecutive times', throttle_minutes: 60,
  }]);
  await writeState(dir, {});
  const [rule] = await getEnrichedRules(dir);
  assert.equal(rule.name, 'agent_failure');
  assert.equal(rule.sensor, 'log_failure');
  assert.equal(rule.action, 'hermes_workflow');
  assert.equal(rule.throttle_minutes, 60);
  assert.equal(rule.priority, 1);
  assert.equal(rule.reason, 'Agent has failed 3 consecutive times');
  assert.ok(['green', 'amber', 'red'].includes(rule.light));
});

test('a rule with a fresh clean run computes green', async () => {
  const dir = await makeOsRoot();
  await writeRules(dir, [{
    id: 'vectors_stale', priority: 7,
    trigger: { type: 'data_stale', path: 'memory/vectors/index.db', max_age_hours: 168 },
    action: { type: 'trigger_script', script: 'ingest_vectors.py', agent: 'devops.archivist' },
    reason: 'Vector index older than 7 days', throttle_minutes: 60,
  }]);
  // Fresh file: age well under max_age_hours -> not due.
  await fsp.mkdir(path.join(dir, 'memory/vectors'), { recursive: true });
  await fsp.writeFile(path.join(dir, 'memory/vectors/index.db'), 'x');
  await writeState(dir, { throttle: {} });
  await writeEvents(dir, [
    { ts: '2026-08-28T10:00:00-06:00', run_id: 'r1', agent: 'devops.archivist', op: 'run_end', outcome: 'ok' },
  ]);

  const [rule] = await getEnrichedRules(dir);
  assert.equal(rule.light, 'green');
});

test('a rule past its staleness window with no recent success, inside its throttle window, computes amber', async () => {
  const dir = await makeOsRoot();
  await writeRules(dir, [{
    id: 'vectors_stale', priority: 7,
    trigger: { type: 'data_stale', path: 'memory/vectors/index.db', max_age_hours: 168 },
    action: { type: 'trigger_script', script: 'ingest_vectors.py', agent: 'devops.archivist' },
    reason: 'Vector index older than 7 days', throttle_minutes: 60,
  }]);
  await fsp.mkdir(path.join(dir, 'memory/vectors'), { recursive: true });
  const stalePath = path.join(dir, 'memory/vectors/index.db');
  await fsp.writeFile(stalePath, 'x');
  // Back-date mtime well past max_age_hours (168h).
  const staleTime = new Date(Date.now() - 200 * 3600 * 1000);
  await fsp.utimes(stalePath, staleTime, staleTime);
  // Throttled: last-fail timestamp inside the 60-minute window.
  await writeState(dir, { throttle: { 'devops.archivist': Date.now() / 1000 - 5 * 60 } });
  // No events at all — no recent success to clear it.

  const [rule] = await getEnrichedRules(dir);
  assert.equal(rule.light, 'amber');
});

test('a rule whose last associated event has outcome: error computes red', async () => {
  const dir = await makeOsRoot();
  await writeRules(dir, [{
    id: 'budget_exceeded_alert', priority: 3,
    trigger: { type: 'flag_newer_than_state', flag: 'data/vera/budget_alert_flag', state_key: 'last_budget_alert' },
    action: { type: 'telegram_alert', agent: 'budget.alert', message: 'Budget exceeded' },
    reason: 'OpenRouter budget cap hit', throttle_minutes: 360,
  }]);
  await writeState(dir, { throttle: {} });
  await writeEvents(dir, [
    { ts: '2026-08-28T09:00:00-06:00', run_id: 'r1', agent: 'budget.alert', op: 'run_end', outcome: 'ok' },
    { ts: '2026-08-28T10:00:00-06:00', run_id: 'r2', agent: 'budget.alert', op: 'run_end', outcome: 'error' },
  ]);

  const [rule] = await getEnrichedRules(dir);
  assert.equal(rule.light, 'red');
});

test('missing rules.yaml degrades to an empty list, not a thrown error', async () => {
  const dir = await makeOsRoot();
  const rules = await getEnrichedRules(dir);
  assert.deepEqual(rules, []);
});
