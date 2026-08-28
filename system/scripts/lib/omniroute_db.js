#!/usr/bin/env node
// omniroute_db.js — Direct OmniRoute SQLite DB operations.
//
// Usage:
//   node omniroute_db.js sync-keys       # Sync provider keys from env → DB (auto-creates
//                                         # connection rows for new providers with a key set)
//   node omniroute_db.js set-priority    # Set all combos to priority strategy, cerebras last,
//                                         # prune DEAD_MODELS, ensure GOOD_MODEL is present.
//                                         # Deterministic — no network calls.
//   node omniroute_db.js optimize-models # Network: fetch each active provider's live model
//                                         # catalog, rank free-tier models by context length,
//                                         # test-call top candidates, and rebuild every combo
//                                         # from whichever ones actually respond. Falls back to
//                                         # the static DEAD_MODELS/GOOD_MODEL rules for any
//                                         # provider whose catalog fetch fails (e.g. offline).
//
// Environment:
//   OMNIROUTE_DB_PATH  (default /opt/data/.omniroute/storage.sqlite)
//   OMNIROUTE_ENV_PATH (default /opt/data/.omniroute/.env — contains STORAGE_ENCRYPTION_KEY)
//   OMNIROUTE_PROXY_URL (default http://127.0.0.1:20128 — used by optimize-models liveness tests)
//   OPENROUTER_API_KEY, NVIDIA_API_KEY, CEREBRAS_API_KEY, GROQ_API_KEY,
//   GOOGLE_API_KEY, MISTRAL_API_KEY — provider keys

'use strict';
const { scryptSync, randomBytes, createCipheriv, createDecipheriv, randomUUID } = require('crypto');
const Database = require('/usr/lib/node_modules/omniroute/node_modules/better-sqlite3');
const fs = require('fs');

const DB_PATH  = process.env.OMNIROUTE_DB_PATH  || '/opt/data/.omniroute/storage.sqlite';
const ENV_PATH = process.env.OMNIROUTE_ENV_PATH || '/opt/data/.omniroute/.env';
const PROXY_URL = process.env.OMNIROUTE_PROXY_URL || 'http://127.0.0.1:20128';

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

// Map OmniRoute provider name → env var that holds its API key. Note:
// OmniRoute's internal provider id for Google AI Studio is "gemini", not
// "google" — a "google" connection silently misroutes to a fallback
// aggregator ("api-airforce") instead of your actual key, with no clear
// error (just a bogus "expired" status and wrong-provider responses).
// Discovered 2026-08-28 chasing a key that tested "dead" despite being
// perfectly valid. Keep the env var name GOOGLE_API_KEY (user-facing) even
// though the provider id is gemini.
const PROVIDER_KEY_MAP = {
  openrouter: 'OPENROUTER_API_KEY',
  nvidia:     'NVIDIA_API_KEY',
  cerebras:   'CEREBRAS_API_KEY',
  groq:       'GROQ_API_KEY',
  gemini:     'GOOGLE_API_KEY',
  mistral:    'MISTRAL_API_KEY',
};

// Failover order: higher priority = lower index; unknown providers slot into the middle.
// Gemini/Mistral sit after the providers with a track record (NVIDIA/OpenRouter/Groq) but
// ahead of Cerebras, which stays last regardless (see CEREBRAS_PRIORITY).
const PROVIDER_PRIORITY = { openrouter: 0, nvidia: 1, groq: 2, gemini: 3, mistral: 4 };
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
// found dead the same day while chasing that failure. Kept as a manual
// override layer for optimize-models too, in case a model tests live once
// but is known-flaky for other reasons (e.g. lies about being free until a
// real request lands, like several OpenRouter :free listings did 2026-08-28).
const DEAD_MODELS = new Set([
  'groq/llama-3.3-70b-versatile',
  'openrouter/nvidia/nemotron-3-ultra-550b-a55b:free',
  'nvidia/llama-3.3-70b-instruct',
  // Retired for new API-key users regardless of billing status — Google's
  // error names the replacement, but the "-latest" alias (below) is a
  // better pick than chasing pinned version numbers as they retire.
  'gemini/gemini-2.5-flash',
  'gemini/gemini-2.5-pro',
]);

// Live, large-context (262K) OpenRouter/NVIDIA free model — added as a
// first-priority entry if a combo doesn't already have it, so the failover
// chain always has something above the 64K floor Hermes CLI requires. Used
// as the set-priority fallback when optimize-models' network fetch is
// unavailable.
const GOOD_MODEL = {
  model: 'openrouter/nvidia/nemotron-3-super-120b-a12b:free',
  providerId: 'openrouter',
  kind: 'model',
  weight: 0,
  label: 'main',
};

// Per-provider candidates to test-call before giving up on that provider,
// and how many live ones are enough to stop early.
const MAX_CANDIDATES_PER_PROVIDER = 10;
const TARGET_LIVE_PER_PROVIDER = 3;
const TEST_TIMEOUT_MS = 15000;
const MAX_COOLDOWN_WAIT_MS = 90000; // don't let one provider's cooldown stall setup for more than this

function modelEntry(comboName, provider, connectionId, modelId, contextLength) {
  return {
    id: `${comboName}-model-${provider}-${modelId}`.replace(/[^a-z0-9]+/gi, '-').toLowerCase(),
    kind: 'model',
    model: `${provider}/${modelId}`,
    providerId: provider,
    connectionId,
    weight: 0,
    label: contextLength ? `auto (${contextLength} ctx)` : 'auto',
  };
}

// --- commands ---

function syncKeys() {
  const secret = loadEncryptionKey();
  if (!secret) { console.error('ERROR: STORAGE_ENCRYPTION_KEY not found in ' + ENV_PATH); process.exit(1); }
  const dk = deriveKey(secret);
  const db = new Database(DB_PATH);

  let updated = 0, created = 0, skipped = 0;
  for (const [provider, envVar] of Object.entries(PROVIDER_KEY_MAP)) {
    const newKey = process.env[envVar];
    if (!newKey) {
      console.log(`SKIP  ${provider}: ${envVar} not set in environment`);
      skipped++;
      continue;
    }
    const row = db.prepare('SELECT id, api_key FROM provider_connections WHERE provider = ?').get(provider);
    if (!row) {
      const id = randomUUID();
      db.prepare(`INSERT INTO provider_connections
          (id, provider, auth_type, name, priority, is_active, api_key, test_status, created_at, updated_at)
        VALUES (?, ?, 'apikey', 'main', 1, 1, ?, 'untested', datetime('now'), datetime('now'))`)
        .run(id, provider, encrypt(newKey, dk));
      console.log(`NEW   ${provider}: connection created`);
      created++;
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
  console.log(`\nResult: ${created} created, ${updated} updated, ${skipped} skipped`);
  return updated + created;
}

// Shared combo finalization: dedupe/sort by provider priority, lock in the
// priority strategy. Callers mutate data.models before calling this.
function finalizeCombo(db, row, data, notes) {
  data.models.sort((a, b) => priorityOf(a.providerId) - priorityOf(b.providerId));
  data.strategy = 'priority';
  data.config = { ...data.config, maxRetries: 1, retryDelayMs: 1000 };

  db.prepare("UPDATE combos SET data = ?, updated_at = datetime('now') WHERE id = ?")
    .run(JSON.stringify(data), row.id);

  const order = data.models.map(m => `${m.providerId}(${m.model.split('/').pop()})`).join(' → ');
  console.log(`${row.name}: priority`);
  for (const n of notes) console.log(`  ${n}`);
  console.log(`  order: ${order}`);
}

function setPriority() {
  const db = new Database(DB_PATH);
  const combos = db.prepare('SELECT id, name, data FROM combos').all();
  if (!combos.length) { console.log('No combos found in DB.'); db.close(); return; }

  for (const row of combos) {
    const data = JSON.parse(row.data);
    const notes = [];

    const beforeCount = data.models.length;
    data.models = data.models.filter(m => !DEAD_MODELS.has(m.model));
    const pruned = beforeCount - data.models.length;
    if (pruned) notes.push(`pruned ${pruned} dead model(s)`);

    if (!data.models.some(m => m.model === GOOD_MODEL.model)) {
      const openrouterConn = data.models.find(m => m.providerId === 'openrouter');
      data.models.push({
        ...GOOD_MODEL,
        id: `${data.name}-model-${GOOD_MODEL.model.replace(/[^a-z0-9]+/gi, '-')}`,
        connectionId: openrouterConn ? openrouterConn.connectionId : undefined,
      });
    }

    finalizeCombo(db, row, data, notes);
  }

  db.close();
  console.log('\nDone.');
}

// --- optimize-models: live catalog discovery ---

// Per-provider catalog fetch. Returns [{ id, context }] sorted by context
// descending (unknown context sorts last, not first — an untested context
// size shouldn't outrank a confirmed large one).
async function fetchCatalog(provider, apiKey) {
  const auth = { Authorization: `Bearer ${apiKey}` };
  if (provider === 'openrouter') {
    const res = await fetch('https://openrouter.ai/api/v1/models', { headers: auth });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const { data } = await res.json();
    return data
      .filter(m => m.id.endsWith(':free'))
      .map(m => ({ id: m.id, context: m.context_length || 0 }));
  }
  if (provider === 'nvidia') {
    const res = await fetch('https://integrate.api.nvidia.com/v1/models', { headers: auth });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const { data } = await res.json();
    return data.map(m => ({ id: m.id, context: 0 }));
  }
  if (provider === 'groq') {
    const res = await fetch('https://api.groq.com/openai/v1/models', { headers: auth });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const { data } = await res.json();
    return data.map(m => ({ id: m.id, context: m.context_window || 0 }));
  }
  if (provider === 'cerebras') {
    const res = await fetch('https://api.cerebras.ai/v1/models', { headers: auth });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const { data } = await res.json();
    return data.map(m => ({ id: m.id, context: m.context_length || 0 }));
  }
  if (provider === 'mistral') {
    const res = await fetch('https://api.mistral.ai/v1/models', { headers: auth });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const { data } = await res.json();
    return data.map(m => ({ id: m.id, context: m.max_context_length || 0 }));
  }
  if (provider === 'gemini') {
    const res = await fetch(`https://generativelanguage.googleapis.com/v1beta/models?key=${apiKey}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const { models } = await res.json();
    return (models || [])
      .filter(m => (m.supportedGenerationMethods || []).includes('generateContent'))
      .map(m => ({ id: m.name.replace(/^models\//, ''), context: m.inputTokenLimit || 0 }));
  }
  throw new Error(`no catalog fetcher for provider ${provider}`);
}

const TEST_CALL_DELAY_MS = 400; // spacing between test calls — avoid tripping OmniRoute's short-lived per-provider cooldown
const sleep = ms => new Promise(r => setTimeout(r, ms));

// A single dead candidate trips OmniRoute's own short per-provider cooldown
// ("reset after Xm Ys" in the error) — it's not proof the model is dead,
// just that this provider connection needs to sit out briefly. Parsed into
// milliseconds so the caller can wait it out instead of giving up.
function cooldownMs(message) {
  const m = /reset after(?:\s+(\d+)m)?(?:\s+(\d+)s)?/i.exec(message || '');
  if (!m) return null;
  const mins = parseInt(m[1] || '0', 10);
  const secs = parseInt(m[2] || '0', 10);
  return (mins * 60 + secs) * 1000;
}

// Returns { ok, cooldownMs } — cooldownMs set means the proxy needs to sit
// out that long before this provider is worth trying again.
async function testModelLive(provider, modelId) {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), TEST_TIMEOUT_MS);
    const res = await fetch(`${PROXY_URL}/v1/chat/completions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        model: `${provider}/${modelId}`,
        messages: [{ role: 'user', content: 'ping' }],
        max_tokens: 5,
        stream: false,
      }),
      signal: controller.signal,
    });
    clearTimeout(timer);
    const body = await res.json().catch(() => ({}));
    const msg = body && body.error && body.error.message;
    const cd = cooldownMs(msg);
    if (cd !== null) return { ok: false, cooldownMs: cd };
    return { ok: res.ok && !body.error, cooldownMs: null };
  } catch {
    return { ok: false, cooldownMs: null };
  }
}

// Discover live, free, large-context models for one provider. Returns
// [{ id, context }] — up to TARGET_LIVE_PER_PROVIDER, tested in descending
// context order, capped at MAX_CANDIDATES_PER_PROVIDER attempts. The known-
// good OpenRouter model (GOOD_MODEL) is tried first so a pick is secured
// before any cooldown risk from working through the rest of the catalog.
async function discoverLiveModels(provider, apiKey) {
  let candidates;
  try {
    candidates = await fetchCatalog(provider, apiKey);
  } catch (e) {
    console.log(`  ${provider}: catalog fetch failed (${e.message}) — skipping discovery`);
    return null; // signal "use static fallback" to the caller
  }
  candidates.sort((a, b) => b.context - a.context);
  if (provider === 'openrouter') {
    const goodId = GOOD_MODEL.model.slice('openrouter/'.length);
    const idx = candidates.findIndex(c => c.id === goodId);
    if (idx > 0) candidates.unshift(candidates.splice(idx, 1)[0]);
  }

  const live = [];
  let tried = 0;
  for (const c of candidates) {
    if (live.length >= TARGET_LIVE_PER_PROVIDER || tried >= MAX_CANDIDATES_PER_PROVIDER) break;
    if (DEAD_MODELS.has(`${provider}/${c.id}`)) continue;
    if (tried > 0) await sleep(TEST_CALL_DELAY_MS);
    tried++;
    let { ok, cooldownMs: cd } = await testModelLive(provider, c.id);
    if (cd !== null) {
      if (cd > MAX_COOLDOWN_WAIT_MS) {
        console.log(`  ${provider}/${c.id}: cooldown ${Math.round(cd / 1000)}s exceeds wait budget — giving up on ${provider} this run`);
        break;
      }
      console.log(`  ${provider}/${c.id}: cooldown, waiting ${Math.round(cd / 1000)}s...`);
      await sleep(cd + 1000);
      ({ ok, cooldownMs: cd } = await testModelLive(provider, c.id));
      if (cd !== null) {
        console.log(`  ${provider}/${c.id}: still cooling down after wait — giving up on ${provider} this run`);
        break;
      }
    }
    console.log(`  ${provider}/${c.id} (ctx ${c.context || 'unknown'}): ${ok ? 'LIVE' : 'dead'}`);
    if (ok) live.push(c);
  }
  // Zero live results — whether from real 404s or exhausted test budget —
  // is inconclusive, not proof the provider has nothing usable. Signal the
  // caller to leave that provider's existing combo entries alone rather
  // than replacing them with an empty list.
  if (live.length === 0) return null;
  return live;
}

async function optimizeModels() {
  const secret = loadEncryptionKey();
  if (!secret) { console.error('ERROR: STORAGE_ENCRYPTION_KEY not found in ' + ENV_PATH); process.exit(1); }
  const dk = deriveKey(secret);
  const db = new Database(DB_PATH);

  const connections = db.prepare(
    "SELECT id, provider, api_key FROM provider_connections WHERE is_active = 1"
  ).all();

  // provider -> discovered live models (or null if discovery failed for it)
  const discovered = {};
  for (const conn of connections) {
    if (!PROVIDER_KEY_MAP[conn.provider]) continue; // unmanaged/custom provider — leave alone
    const apiKey = decrypt(conn.api_key, dk);
    if (!apiKey) continue;
    console.log(`Discovering models for ${conn.provider}...`);
    discovered[conn.provider] = { connectionId: conn.id, models: await discoverLiveModels(conn.provider, apiKey) };
  }

  const combos = db.prepare('SELECT id, name, data FROM combos').all();
  if (!combos.length) { console.log('No combos found in DB.'); db.close(); return; }

  for (const row of combos) {
    const data = JSON.parse(row.data);
    const notes = [];
    const managedProviders = new Set(Object.keys(PROVIDER_KEY_MAP));

    // Keep entries from providers we don't manage (e.g. hand-added virtual
    // providers) and from managed providers whose discovery failed — those
    // fall through to the static DEAD_MODELS prune instead of being replaced.
    const keep = data.models.filter(m => {
      if (!managedProviders.has(m.providerId)) return true;
      const d = discovered[m.providerId];
      return !d || d.models === null; // no live connection, or discovery failed
    });

    const replaced = data.models.length - keep.length;
    data.models = keep.filter(m => !DEAD_MODELS.has(m.model));
    if (replaced) notes.push(`replaced ${replaced} model(s) with fresh discovery`);

    for (const [provider, { connectionId, models }] of Object.entries(discovered)) {
      if (!models) continue; // discovery failed — static prune above already ran
      for (const m of models) {
        data.models.push(modelEntry(data.name, provider, connectionId, m.id, m.context));
      }
      notes.push(`${provider}: ${models.length} live model(s) discovered`);
    }

    if (!data.models.length) {
      // Total network failure across every provider — don't leave a combo
      // with zero models. Fall back to the last-known-good static entry.
      const openrouterConn = connections.find(c => c.provider === 'openrouter');
      data.models.push({ ...GOOD_MODEL, id: `${data.name}-model-fallback`, connectionId: openrouterConn && openrouterConn.id });
      notes.push('all discovery failed — inserted static GOOD_MODEL fallback');
    }

    finalizeCombo(db, row, data, notes);
  }

  db.close();
  console.log('\nDone.');
}

const cmd = process.argv[2];
switch (cmd) {
  case 'sync-keys':      syncKeys();     break;
  case 'set-priority':   setPriority();  break;
  case 'optimize-models': optimizeModels().catch(e => { console.error(e); process.exit(1); }); break;
  default:
    console.error('Usage: node omniroute_db.js <sync-keys|set-priority|optimize-models>');
    process.exit(1);
}
