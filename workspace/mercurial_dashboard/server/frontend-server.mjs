#!/usr/bin/env node
/**
 * frontend-server.mjs — production HTTP server for Mercurial dashboard frontend
 *
 * Serves pre-built static assets from ../dist/ and proxies /api and /events
 * to the agentic-bridge on 127.0.0.1:8787.
 *
 * Listens on 0.0.0.0:5180 — deliberate, so the host's dashboard-proxy sibling
 * container (nginx + Traefik, reaching in over the docker bridge IP) can
 * connect. Every request still requires Basic Auth (DASHBOARD_USER/PASS),
 * enforced regardless of which interface it arrives on.
 */

import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DIST_DIR = path.resolve(__dirname, '../dist');
const BRIDGE_HOST = '127.0.0.1';
const BRIDGE_PORT = Number(process.env.BRIDGE_PORT) || 8787;
const PORT = Number(process.env.FRONTEND_PORT) || 5180;

function loadEnv() {
  try {
    const raw = fs.readFileSync('/opt/data/.env', 'utf8');
    const get = (key) => raw.match(new RegExp(`^${key}=(.+)$`, 'm'))?.[1]?.trim() ?? null;
    return { user: get('DASHBOARD_USER'), pass: get('DASHBOARD_PASS'), token: get('MERCURIAL_TOKEN') };
  } catch { return { user: null, pass: null, token: null }; }
}
const { user: AUTH_USER, pass: AUTH_PASS, token: MERCURIAL_TOKEN } = loadEnv();

function checkAuth(req, res) {
  if (!AUTH_USER || !AUTH_PASS) return true; // no creds configured — allow
  const header = req.headers['authorization'] ?? '';
  const [scheme, encoded] = header.split(' ');
  if (scheme === 'Basic' && encoded) {
    const [u, p] = Buffer.from(encoded, 'base64').toString().split(':');
    if (u === AUTH_USER && p === AUTH_PASS) return true;
  }
  res.writeHead(401, { 'WWW-Authenticate': 'Basic realm="Mercurial"', 'Content-Type': 'text/plain' });
  res.end('Unauthorized');
  return false;
}

// MIME types for common assets
const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript',
  '.mjs': 'application/javascript',
  '.json': 'application/json',
  '.css': 'text/css',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
  '.eot': 'application/vnd.ms-fontobject',
};

function getMimeType(filename) {
  const ext = path.extname(filename).toLowerCase();
  return MIME_TYPES[ext] || 'application/octet-stream';
}

async function serveFile(filePath, res) {
  try {
    const stat = await fs.promises.stat(filePath);
    if (!stat.isFile()) {
      res.writeHead(404, { 'Content-Type': 'text/plain' });
      res.end('Not Found');
      return;
    }

    const content = await fs.promises.readFile(filePath);
    const mimeType = getMimeType(filePath);
    res.writeHead(200, {
      'Content-Type': mimeType,
      'Content-Length': content.length,
      'Cache-Control': filePath.includes('/assets/') ? 'public, max-age=31536000' : 'no-cache',
    });
    res.end(content);
  } catch (err) {
    if (err.code === 'ENOENT') {
      res.writeHead(404, { 'Content-Type': 'text/plain' });
      res.end('Not Found');
    } else {
      res.writeHead(500, { 'Content-Type': 'text/plain' });
      res.end('Internal Server Error');
    }
  }
}

function proxyRequest(req, res, targetPath) {
  const proxyReq = http.request(
    {
      host: BRIDGE_HOST,
      port: BRIDGE_PORT,
      path: targetPath,
      method: req.method,
      headers: {
        ...req.headers,
        'X-Forwarded-For': req.socket.remoteAddress || 'unknown',
        'X-Forwarded-Proto': 'http',
        ...(MERCURIAL_TOKEN ? { 'X-Mercurial-Token': MERCURIAL_TOKEN } : {}),
      },
    },
    (proxyRes) => {
      res.writeHead(proxyRes.statusCode, proxyRes.headers);
      proxyRes.pipe(res);
    }
  );

  proxyReq.on('error', (err) => {
    console.error(`[frontend-server] proxy error for ${targetPath}:`, err.message);
    res.writeHead(502, { 'Content-Type': 'text/plain' });
    res.end('Bad Gateway - Bridge unreachable');
  });

  // For POST requests, pipe the body
  if (req.method === 'POST') {
    req.pipe(proxyReq);
  } else {
    proxyReq.end();
  }
}

const server = http.createServer(async (req, res) => {
  if (!checkAuth(req, res)) return;
  const { pathname } = new URL(req.url, `http://localhost${req.url.includes('?') ? '' : '/'}`);

  // Proxy /api and /events to bridge
  if (pathname.startsWith('/api') || pathname === '/events') {
    proxyRequest(req, res, pathname + (req.url.includes('?') ? '?' + req.url.split('?')[1] : ''));
    return;
  }

  // Serve static files from dist/
  let filePath = path.join(DIST_DIR, pathname);
  const stat = await fs.promises.stat(filePath).catch(() => null);

  // If path is a directory or doesn't exist, try index.html (SPA routing)
  if (!stat || stat.isDirectory()) {
    filePath = path.join(DIST_DIR, 'index.html');
  }

  // Security: prevent directory traversal
  if (!filePath.startsWith(DIST_DIR)) {
    res.writeHead(403, { 'Content-Type': 'text/plain' });
    res.end('Forbidden');
    return;
  }

  await serveFile(filePath, res);
});

server.listen(PORT, '0.0.0.0', () => {
  console.log(`[frontend-server] listening on 0.0.0.0:${PORT}`);
  console.log(`[frontend-server] proxying /api and /events to bridge on ${BRIDGE_HOST}:${BRIDGE_PORT}`);
});

server.on('error', (err) => {
  console.error('[frontend-server] error:', err);
  process.exit(1);
});

process.on('SIGTERM', () => {
  console.log('[frontend-server] received SIGTERM, shutting down');
  server.close(() => process.exit(0));
});
