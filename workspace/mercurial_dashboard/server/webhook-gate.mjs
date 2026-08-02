#!/usr/bin/env node
/**
 * webhook-gate — the ONLY thing a Cloudflare quick tunnel is allowed to
 * point at. n8n itself (127.0.0.1:5678) also serves its editor UI, REST
 * API, and login form — pointing a tunnel straight at it would publish all
 * of that. This proxy forwards exactly two path prefixes to n8n and 404s
 * everything else, so the tunnel can only ever reach webhook triggers.
 *
 * Binds 127.0.0.1 only — n8n_tunnel.sh points cloudflared at THIS port,
 * never at 5678 directly.
 */
import http from 'node:http';

const N8N_HOST = '127.0.0.1';
const ALLOWED_PREFIXES = ['/webhook/', '/webhook-test/'];

export function isAllowedPath(pathname) {
  return ALLOWED_PREFIXES.some((p) => pathname === p.slice(0, -1) || pathname.startsWith(p));
}

/** n8nPort is read at call time (not module load) so tests can point the gate at a stub. */
export function createGate(n8nPort = Number(process.env.N8N_PORT) || 5678) {
  return http.createServer((req, res) => {
    // Constructing the URL resolves any `..` segments per the WHATWG URL
    // spec before we ever check the prefix, so `/webhook/../rest/login`
    // becomes `/rest/login` and is rejected below — no manual traversal
    // handling needed.
    const { pathname } = new URL(req.url, `http://${N8N_HOST}`);

    if (!isAllowedPath(pathname)) {
      res.writeHead(404, { 'Content-Type': 'text/plain' });
      res.end('Not Found');
      return;
    }

    const proxyReq = http.request(
      { host: N8N_HOST, port: n8nPort, path: req.url, method: req.method, headers: req.headers },
      (proxyRes) => {
        res.writeHead(proxyRes.statusCode, proxyRes.headers);
        proxyRes.pipe(res);
      },
    );
    proxyReq.on('error', (err) => {
      console.error(`[webhook-gate] proxy error for ${pathname}:`, err.message);
      res.writeHead(502, { 'Content-Type': 'text/plain' });
      res.end('Bad Gateway - n8n unreachable');
    });
    req.pipe(proxyReq);
  });
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const PORT = Number(process.env.WEBHOOK_GATE_PORT) || 5688;
  const n8nPort = Number(process.env.N8N_PORT) || 5678;
  createGate(n8nPort).listen(PORT, '127.0.0.1', () => {
    console.log(`[webhook-gate] listening on 127.0.0.1:${PORT}, forwarding ${ALLOWED_PREFIXES.join(', ')} -> ${N8N_HOST}:${n8nPort}`);
  });
}
