#!/usr/bin/env node
// omniroute_db.js — Direct OmniRoute SQLite DB operations (no inference, no API auth).
//
// Usage:
//   node omniroute_db.js sync-keys     # Sync provider keys from env → DB
//   node omniroute_db.js set-priority  # Set all combos to priority strategy, cerebras last,
//                                       # prune DEAD_MODELS, ensure GOOD_MODEL is present
//
// Environment:
//   OMNIROUTE_DB_PATH  (default /opt/data/.omniroute/storage.sqlite)
//   OMNIROUTE_ENV_PATH (default /opt/data/.omniroute/.env — contains STORAGE_ENCRYPTION_KEY)
//   OPENROUTER_API_KEY, NVIDIA_API_KEY, CEREBRAS_API_KEY, GROQ_API_KEY — provider keys

'use strict';
const { scryptSync, randomBytes, createCipheriv, createDecipheriv } = require('crypto');
const Database = require('/usr/lib/node_modules/omniroute/node_modules/better-sqlite3');
const fs = require('fs');

const DB_PATH  = process.env.OMNIROUTE_DB_PATH  || '/opt/data/.omniroute/storage.sqlite';
const ENV_PATH = process.env.OMNIROUTE_ENV_PATH || '/opt/data/.omniroute/.env';

// OmniRoute encryption constants (must match src/lib/db/encryption.ts)
const SALT      = 'omniroute-field-encryption-v1';
const KEY_LEN   = 32;
const ALGORITHM = 'aes-256-gcm';
const PREFIX    = 'enc:v1:';

function loadEncryptionKey() {
  try {
    const content = fs.readFileSync(ENV_PATH, 'utf8');
    const m = content.match(/^STORAGE_ENCRYPTION_KEY=(.+)$/m);
    return m ? m[1].trim() : null;
  } catch { return null; }
}

function deriveKey(secret) {
  return scryptSync(secret, SALT, KEY_LEN);
}

function encrypt(plaintext, dk) {
  if (!plaintext) return plaintext;
  if (plaintext.startsWith(PREFIX)) return plaintext; // already encrypted
  const iv = randomBytes(16);
  const cipher = createCipheriv(ALGORITHM, dk, iv);
  let enc = cipher.update(plaintext, 'utf8', 'hex') + cipher.final('hex');
  return `${PREFIX}${iv.toString('hex')}:${enc}:${cipher.getAuthTag().toString('hex')}`;
}

function decrypt(ciphertext, dk) {
  if (!ciphertext || !ciphertext.startsWith(PREFIX)) return ciphertext;
  const [ivHex, encHex, tagHex] = ciphertext.slice(PREFIX.length).split(':');
  const decipher = createDecipheriv(ALGORITHM, dk, Buffer.from(ivHex, 'hex'));
  decipher.setAuthTag(Buffer.from(tagHex, 'hex'));
  return decipher.update(encHex, 'hex', 'utf8') + decipher.final('utf8');
}

// Map OmniRoute provider name → env var that holds its API key
const PROVIDER_KEY_MAP = {
  openrouter: 'OPENROUTER_API_KEY',
  nvidia:     'NVIDIA_API_KEY',
  cerebras:   'CEREBRAS_API_KEY',
  groq:       'GROQ_API_KEY',
};

// Failover order: higher priority = lower index; unknown providers slot into the middle
const PROVIDER_PRIORITY = { openrouter: 0, nvidia: 1, groq: 2 };
const CEREBRAS_PRIORITY = 99; // always last

function priorityOf(providerId) {
  if (providerId === 'cerebras') return CEREBRAS_PRIORITY;
  const v = PROVIDER_PRIORITY[providerId];
  return v !== undefined ? v : 50;
}

// Models confirmed dead (404 from upstream, or a decommissioned NVIDIA
// serverless function behind OpenRouter) — pruned from every combo on each
// setup run. 2026-08-28: groq/llama-3.3-70b-versatile 404'd on Groq and
// silently starved chinook_daily's Telegram post; the other two below were
// found dead the same day while chasing that failure.
const DEAD_MODELS = new Set([
  'groq/llama-3.3-70b-versatile',
  'openrouter/nvidia/nemotron-3-ultra-550b-a55b:free',
  'nvidia/llama-3.3-70b-instruct',
]);

// Live, large-context (262K) OpenRouter/NVIDIA free model — added as a
// first-priority entry if a combo doesn't already have it, so the failover
// chain always has something above the 64K floor Hermes CLI requires.
const GOOD_MODEL = {
  model: 'openrouter/nvidia/nemotron-3-super-120b-a12b:free',
  providerId: 'openrouter',
  kind: 'model',
  weight: 0,
  label: 'main',
};

// --- commands ---

function syncKeys() {
  const secret = loadEncryptionKey();
  if (!secret) { console.error('ERROR: STORAGE_ENCRYPTION_KEY not found in ' + ENV_PATH); process.exit(1); }
  const dk = deriveKey(secret);
  const db = new Database(DB_PATH);

  let updated = 0, skipped = 0;
  for (const [provider, envVar] of Object.entries(PROVIDER_KEY_MAP)) {
    const newKey = process.env[envVar];
    if (!newKey) {
      console.log(`SKIP  ${provider}: ${envVar} not set in environment`);
      skipped++;
      continue;
    }
    const row = db.prepare('SELECT id, api_key FROM provider_connections WHERE provider = ?').get(provider);
    if (!row) {
      console.log(`SKIP  ${provider}: not in DB — add via OmniRoute dashboard first`);
      skipped++;
      continue;
    }
    const current = decrypt(row.api_key, dk);
    if (current === newKey) {
      console.log(`OK    ${provider}: key unchanged`);
      continue;
    }
    db.prepare("UPDATE provider_connections SET api_key = ?, test_status = 'untested', last_error = NULL, last_tested = NULL WHERE id = ?")
      .run(encrypt(newKey, dk), row.id);
    console.log(`UPD   ${provider}: key updated`);
    updated++;
  }

  db.close();
  console.log(`\nResult: ${updated} updated, ${skipped} skipped`);
  return updated;
}

function setPriority() {
  const db = new Database(DB_PATH);
  const combos = db.prepare('SELECT id, name, data FROM combos').all();
  if (!combos.length) { console.log('No combos found in DB.'); db.close(); return; }

  for (const row of combos) {
    const data = JSON.parse(row.data);
    const before = data.strategy;

    const beforeCount = data.models.length;
    data.models = data.models.filter(m => !DEAD_MODELS.has(m.model));
    const pruned = beforeCount - data.models.length;

    if (!data.models.some(m => m.model === GOOD_MODEL.model)) {
      const openrouterConn = data.models.find(m => m.providerId === 'openrouter');
      data.models.push({
        ...GOOD_MODEL,
        id: `${data.name}-model-${GOOD_MODEL.model.replace(/[^a-z0-9]+/gi, '-')}`,
        connectionId: openrouterConn ? openrouterConn.connectionId : undefined,
      });
    }

    data.models.sort((a, b) => priorityOf(a.providerId) - priorityOf(b.providerId));
    data.strategy = 'priority';
    data.config = { ...data.config, maxRetries: 1, retryDelayMs: 1000 };

    db.prepare("UPDATE combos SET data = ?, updated_at = datetime('now') WHERE id = ?")
      .run(JSON.stringify(data), row.id);

    const order = data.models.map(m => `${m.providerId}(${m.model.split('/').pop()})`).join(' → ');
    console.log(`${row.name}: ${before} → priority`);
    if (pruned) console.log(`  pruned ${pruned} dead model(s)`);
    console.log(`  order: ${order}`);
  }

  db.close();
  console.log('\nDone.');
}

const cmd = process.argv[2];
switch (cmd) {
  case 'sync-keys':   syncKeys();     break;
  case 'set-priority': setPriority(); break;
  default:
    console.error('Usage: node omniroute_db.js <sync-keys|set-priority>');
    process.exit(1);
}
