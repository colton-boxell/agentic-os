"""
Statistical Arbitrage Engine
Multi-pair, dynamic hedge ratio, Hurst regime detection, sentiment veto.

Usage:
  python strategy.py          # continuous mode (5-min cycle until market close)
  python strategy.py --once   # single cycle (for cron)
  python scanner.py           # rediscover cointegrated pairs
  python sentiment.py         # run sentiment sidecar
  python backtest.py          # backtest all pairs
  python performance.py       # account performance report
"""
import os
import sys
import time
import json
import warnings
import subprocess
import numpy as np
import pandas as pd
import requests
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'risk'))
from performance import log_trade

warnings.filterwarnings('ignore')

try:
    import statsmodels.api as sm
    from statsmodels.tsa.stattools import coint
    HAS_STATSMODELS = True
except ImportError:
    HAS_STATSMODELS = False
    print("[WARN] statsmodels not installed — cointegration testing disabled.")

# ── Configuration ─────────────────────────────────────────────────────────────

API_KEY    = os.environ.get('APCA_API_KEY_ID', '')
SECRET_KEY = os.environ.get('APCA_API_SECRET_KEY', '')
BASE_URL   = 'https://paper-api.alpaca.markets'
DATA_URL   = 'https://data.alpaca.markets'
HEADERS    = {'APCA-API-KEY-ID': API_KEY, 'APCA-API-SECRET-KEY': SECRET_KEY}

MAX_POSITIONS      = 4      # max concurrent pairs in position
ALLOCATION_PER_LEG = 2500   # $ per leg (total $5,000 exposure per pair)
Z_ENTRY            = 2.0
Z_EXIT             = 0.25
Z_STOP             = 4.0
LOOKBACK_DAYS      = 60
MIN_HALF_LIFE      = 2      # days
MAX_HALF_LIFE      = 50     # days

# Sector-diversified fallback pairs; max 2 per sector across 6 sectors.
# Used only when discovered_pairs.json is missing or stale. Run scanner.py to refresh.
DEFAULT_PAIRS = [
    ('JPM', 'BAC'),    # Financials
    ('GS',  'MS'),     # Financials
    ('MSFT','ORCL'),   # Tech
    ('NVDA','AMD'),    # Tech
    ('XOM', 'CVX'),    # Energy
    ('COP', 'OXY'),    # Energy
    ('JNJ', 'ABT'),    # Healthcare
    ('PFE', 'MRK'),    # Healthcare
    ('PG',  'CL'),     # Consumer Staples
    ('HON', 'MMM'),    # Industrials
]

_HERE        = os.path.dirname(os.path.abspath(__file__))
TRADING_ROOT = os.path.dirname(_HERE)   # trading/ regardless of which subdir this file lives in
DATA_ROOT    = '/opt/data/agentic-os-root/data/trading'

DISCOVERED_PAIRS_FILE = os.path.join(DATA_ROOT,    'discovered_pairs.json')
PAIRS_MAX_AGE_DAYS    = 7

PAIRS_STATE_FILE     = os.path.join(DATA_ROOT,    'pairs_state.json')
PORTFOLIO_STATE_FILE = os.path.join(DATA_ROOT,    'portfolio_state.json')
SENTIMENT_STATE_FILE = os.path.join(DATA_ROOT,    'sentiment_state.json')
PERFORMANCE_FILE     = os.path.join(DATA_ROOT,    'performance_log.csv')

MARKET_CLOSE_HOUR = 14  # 14:00 MDT = 16:00 EST


# ── Engine ────────────────────────────────────────────────────────────────────

class StatArbEngine:
    def __init__(self):
        self.pairs_data    = {}   # sym1 -> {spread_history, prices1, prices2}
        self.positions     = {}   # symbol -> signed qty
        self.pair_scores   = {}   # latest cycle analysis per pair key
        self._scanner_proc = None # background scanner subprocess handle
        self._load_state()

    # ── State persistence ────────────────────────────────────────────────────

    def _load_state(self):
        for path, attr in ((PAIRS_STATE_FILE, 'pairs_data'),
                           (PORTFOLIO_STATE_FILE, 'positions')):
            try:
                if os.path.exists(path):
                    with open(path) as f:
                        setattr(self, attr, json.load(f))
            except Exception as e:
                print(f"[WARN] Could not load {path}: {e}")

    def _save_state(self):
        try:
            with open(PAIRS_STATE_FILE,     'w') as f: json.dump(self.pairs_data, f)
            with open(PORTFOLIO_STATE_FILE, 'w') as f: json.dump(self.positions,  f)
        except Exception as e:
            print(f"[WARN] Could not save state: {e}")

    # ── Market data ──────────────────────────────────────────────────────────

    def _historical(self, sym1, sym2, days=LOOKBACK_DAYS):
        end   = datetime.utcnow() - timedelta(days=1)
        start = end - timedelta(days=days)
        url   = (f"{DATA_URL}/v2/stocks/bars"
                 f"?symbols={sym1},{sym2}&timeframe=1Day"
                 f"&start={start.strftime('%Y-%m-%dT00:00:00Z')}"
                 f"&end={end.strftime('%Y-%m-%dT23:59:59Z')}&limit=10000")
        try:
            r = requests.get(url, headers=HEADERS, timeout=15).json()
            if 'bars' not in r or sym1 not in r['bars'] or sym2 not in r['bars']:
                return None, None
            df1 = pd.DataFrame(r['bars'][sym1])
            df2 = pd.DataFrame(r['bars'][sym2])
            if df1.empty or df2.empty:
                return None, None
            df1['t'] = pd.to_datetime(df1['t'])
            df2['t'] = pd.to_datetime(df2['t'])
            m = (pd.merge(df1[['t', 'c']], df2[['t', 'c']], on='t', suffixes=('_1', '_2'))
                   .sort_values('t'))
            return m['c_1'].values, m['c_2'].values
        except Exception as e:
            print(f"[ERROR] Historical {sym1}/{sym2}: {e}")
            return None, None

    def _live_prices(self, symbols):
        if not symbols:
            return {}
        url = f"{DATA_URL}/v2/stocks/quotes/latest?symbols={','.join(symbols)}"
        try:
            r = requests.get(url, headers=HEADERS, timeout=10).json()
            if 'quotes' not in r:
                return {s: None for s in symbols}
            def _best_price(q):
                ap = q.get('ap')
                if ap:
                    return ap
                bp = q.get('bp')
                return bp if bp else None

            return {s: _best_price(r['quotes'][s]) if s in r['quotes'] else None
                    for s in symbols}
        except Exception as e:
            print(f"[ERROR] Live prices: {e}")
            return {s: None for s in symbols}

    # ── Quantitative methods ─────────────────────────────────────────────────

    def _hedge_ratio(self, p1, p2):
        fallback = np.mean(p2) / np.mean(p1) if np.mean(p1) else 1.0
        if len(p1) < 10 or not HAS_STATSMODELS:
            return fallback
        try:
            return sm.OLS(p2, sm.add_constant(p1)).fit().params[1]
        except Exception:
            return fallback

    def _cointegration(self, p1, p2):
        """Engle-Granger test; returns (is_cointegrated, p_value, half_life_days)."""
        if not HAS_STATSMODELS or len(p1) < 20:
            return False, 1.0, float('inf')
        try:
            _, p_val, _ = coint(p1, p2)
            if p_val >= 0.05:
                return False, p_val, float('inf')
            hr     = self._hedge_ratio(p1, p2)
            spread = p2 - hr * p1
            lag    = spread[:-1]
            diff   = spread[1:] - lag
            lam    = sm.OLS(diff, sm.add_constant(lag)).fit().params[1]
            hl     = -np.log(2) / lam if lam < 0 else float('inf')
            return True, p_val, hl
        except Exception:
            return False, 1.0, float('inf')

    def _regime(self, p1, p2, hr):
        """Hurst exponent approximation on the spread."""
        if len(p1) < 20:
            return 'unknown', 0.5
        spread = p2 - hr * p1
        lags   = range(2, min(20, len(spread) // 2))
        tau    = [np.sqrt(np.std(spread[lag:] - spread[:-lag])) for lag in lags]
        if len(tau) < 2:
            return 'unknown', 0.5
        try:
            m     = np.polyfit(np.log(list(lags)), np.log(tau), 1)
            hurst = m[0] + 0.5
            if hurst > 0.55:
                return 'trending',       min((hurst - 0.5) * 2, 1.0)
            if hurst < 0.45:
                return 'mean-reverting', min((0.5 - hurst) * 2, 1.0)
            return 'random-walk', 0.5
        except Exception:
            return 'unknown', 0.5

    def _update_history(self, sym1, p1, p2, hr):
        """Append live tick to rolling price + spread history (capped at 100 bars)."""
        d = self.pairs_data.setdefault(sym1, {
            'spread_history': [], 'prices1': [], 'prices2': []
        })
        d['spread_history'].append(float(p2 - hr * p1))
        d['prices1'].append(float(p1))
        d['prices2'].append(float(p2))
        for key in ('spread_history', 'prices1', 'prices2'):
            if len(d[key]) > 100:
                d[key] = d[key][-100:]

    def _zscore(self, sym1, p1, p2, hr):
        hist = self.pairs_data.get(sym1, {}).get('spread_history', [])
        if len(hist) < 10:
            return 0.0
        window  = hist[-50:]
        current = p2 - hr * p1
        std     = np.std(window)
        return (current - np.mean(window)) / std if std > 0 else 0.0

    def _sentiment(self):
        try:
            if os.path.exists(SENTIMENT_STATE_FILE):
                with open(SENTIMENT_STATE_FILE) as f:
                    return json.load(f).get('scores', {})
        except Exception:
            pass
        return {}

    def _load_pairs(self):
        try:
            if os.path.exists(DISCOVERED_PAIRS_FILE):
                with open(DISCOVERED_PAIRS_FILE) as f:
                    d = json.load(f)
                age = (datetime.utcnow() - datetime.fromisoformat(d['generated_at'])).days
                if age < PAIRS_MAX_AGE_DAYS:
                    return [tuple(p) for p in d['pairs']]
        except Exception as e:
            print(f"[WARN] Could not load discovered pairs: {e}")
        return DEFAULT_PAIRS

    # ── Signal generation ────────────────────────────────────────────────────

    def generate_signals(self):
        pairs       = self._load_pairs()
        all_syms    = {s for pair in pairs for s in pair}
        live        = self._live_prices(list(all_syms))
        sentiment   = self._sentiment()
        active_pairs = sum(1 for v in self.positions.values() if v != 0)
        signals      = {}

        for sym1, sym2 in pairs:
            p1, p2 = live.get(sym1), live.get(sym2)
            if p1 is None or p2 is None:
                continue

            p1h, p2h = self._historical(sym1, sym2)
            if p1h is None:
                continue

            hr                  = self._hedge_ratio(p1h, p2h)
            is_coint, p_val, hl = self._cointegration(p1h, p2h)
            regime, reg_conf    = self._regime(p1h, p2h, hr)
            self._update_history(sym1, p1, p2, hr)
            z       = self._zscore(sym1, p1, p2, hr)
            s1, s2  = sentiment.get(sym1, 0.0), sentiment.get(sym2, 0.0)

            self.pair_scores[f"{sym1}/{sym2}"] = dict(
                z=z, hr=hr, p_val=p_val, hl=hl,
                coint=is_coint, regime=regime, reg_conf=reg_conf,
                sent={sym1: s1, sym2: s2},
            )

            in_pos = self.positions.get(sym1, 0) != 0 or self.positions.get(sym2, 0) != 0

            if not in_pos:
                if active_pairs >= MAX_POSITIONS:
                    continue

                def _veto(long_sym1):
                    sl, ss = (s1, s2) if long_sym1 else (s2, s1)
                    if sl <= -0.3 or ss >= 0.3:
                        return 'sentiment'
                    if regime == 'trending' and reg_conf > 0.7:
                        return 'regime'
                    if not is_coint or p_val > 0.05:
                        return 'cointegration'
                    if not (MIN_HALF_LIFE <= hl <= MAX_HALF_LIFE):
                        return 'half_life'
                    return None

                if z <= -Z_ENTRY:
                    v = _veto(long_sym1=True)
                    if v:
                        signals[sym1] = signals[sym2] = ('hold', 0, f'veto_{v}')
                    else:
                        q1, q2 = int(ALLOCATION_PER_LEG / p1), int(ALLOCATION_PER_LEG / p2)
                        signals[sym1] = ('buy',  q1, 'entry')
                        signals[sym2] = ('sell', q2, 'entry')
                        active_pairs += 1

                elif z >= Z_ENTRY:
                    v = _veto(long_sym1=False)
                    if v:
                        signals[sym1] = signals[sym2] = ('hold', 0, f'veto_{v}')
                    else:
                        q1, q2 = int(ALLOCATION_PER_LEG / p1), int(ALLOCATION_PER_LEG / p2)
                        signals[sym1] = ('sell', q1, 'entry')
                        signals[sym2] = ('buy',  q2, 'entry')
                        active_pairs += 1

            else:
                pos1, pos2 = self.positions.get(sym1, 0), self.positions.get(sym2, 0)
                if abs(z) <= Z_EXIT:
                    reason = 'exit'
                elif abs(z) >= Z_STOP:
                    reason = 'stop'
                else:
                    reason = None
                if reason:
                    if pos1: signals[sym1] = ('sell' if pos1 > 0 else 'buy', abs(pos1), reason)
                    if pos2: signals[sym2] = ('buy'  if pos2 < 0 else 'sell', abs(pos2), reason)

        return signals

    # ── Execution ────────────────────────────────────────────────────────────

    def _cancel_open_orders(self, sym):
        """Cancel all pending open orders for sym before submitting a new one.

        Prevents Alpaca's wash-trade rejection when a stale opposite-side order
        from a prior cycle is still open (e.g. a pending BUY while we're short).
        """
        try:
            r = requests.get(f"{BASE_URL}/v2/orders",
                             headers=HEADERS,
                             params={'symbols': sym, 'status': 'open'},
                             timeout=10)
            if r.status_code != 200:
                return
            for order in r.json():
                oid = order.get('id')
                if not oid:
                    continue
                dr = requests.delete(f"{BASE_URL}/v2/orders/{oid}",
                                     headers=HEADERS, timeout=10)
                if dr.status_code in (200, 204):
                    print(f"[CANCEL] {sym} pending order {oid} cancelled")
                else:
                    print(f"[WARN]   {sym} cancel {oid} failed: {dr.status_code}")
        except Exception as e:
            print(f"[WARN]   _cancel_open_orders({sym}): {e}")

    def execute_signals(self, signals):
        submitted = 0
        for sym, (action, qty, reason) in signals.items():
            if action == 'hold' or qty == 0:
                continue
            self._cancel_open_orders(sym)
            payload = {'symbol': sym, 'qty': str(qty), 'side': action,
                       'type': 'market', 'time_in_force': 'day'}
            try:
                r = requests.post(f"{BASE_URL}/v2/orders", headers=HEADERS, json=payload)
                if r.status_code in (200, 201):
                    print(f"[ORDER]  {action.upper()} {qty} {sym} ({reason})")
                    if reason in ('exit', 'stop'):
                        # Pair key: find the counterpart symbol
                        log_trade(
                            pair=sym,
                            direction='long' if self.positions.get(sym, 0) > 0 else 'short',
                            pnl=0.0,   # placeholder — live P&L requires position cost basis tracking
                            capital_after=0.0,  # placeholder — requires account equity fetch
                            reason=reason,
                        )
                    delta = qty if action == 'buy' else -qty
                    self.positions[sym] = self.positions.get(sym, 0) + delta
                    submitted += 1
                else:
                    print(f"[FAIL]   {sym}: {r.text}")
            except Exception as e:
                print(f"[ERROR]  {sym}: {e}")
        self._save_state()
        return submitted

    # ── Cycle ────────────────────────────────────────────────────────────────

    def _maybe_rescan_pairs(self):
        """Launch scanner.py in the background if discovered_pairs.json is stale or missing."""
        if self._scanner_proc is not None and self._scanner_proc.poll() is None:
            return  # already running
        stale = True
        try:
            if os.path.exists(DISCOVERED_PAIRS_FILE):
                with open(DISCOVERED_PAIRS_FILE) as f:
                    d = json.load(f)
                age_days = (datetime.utcnow() - datetime.fromisoformat(d['generated_at'])).days
                stale = age_days >= PAIRS_MAX_AGE_DAYS
        except Exception:
            pass
        if stale:
            script = os.path.join(TRADING_ROOT, 'scanner', 'scanner.py')
            print(f"[SCANNER] pairs stale — launching background rescan")
            self._scanner_proc = subprocess.Popen([sys.executable, script],
                                                   stdout=subprocess.DEVNULL,
                                                   stderr=subprocess.DEVNULL)

    def _refresh_sentiment(self):
        """Run news_sentiment.py to pull fresh OpenAlice headlines into sentiment_state.json."""
        script = os.path.join(TRADING_ROOT, 'intel', 'news_sentiment.py')
        if not os.path.exists(script):
            return
        try:
            subprocess.run([sys.executable, script], timeout=15, check=False,
                           capture_output=False)
        except Exception as e:
            print(f"[WARN]   sentiment refresh failed: {e}")

    def run_cycle(self):
        print(f"[CYCLE]  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        if datetime.now().hour >= MARKET_CLOSE_HOUR:
            print("[INFO]   Market closed — no actions.")
            return 0
        try:
            self._maybe_rescan_pairs()
            self._refresh_sentiment()
            signals = self.generate_signals()

            print("[PAIRS]")
            for key, d in self.pair_scores.items():
                print(f"  {key}: z={d['z']:+.2f}  hr={d['hr']:.3f}  p={d['p_val']:.4f}"
                      f"  hl={d['hl']:.1f}d  {d['regime']}({d['reg_conf']:.2f})"
                      f"  sent={d['sent']}")

            active = {k: v for k, v in signals.items() if v[0] != 'hold'}
            if active:
                print(f"[SIGNALS] {len(active)} active")
                for sym, (act, qty, rsn) in active.items():
                    print(f"  {sym}: {act.upper()} {qty} ({rsn})")
            else:
                print("[SIGNALS] none")

            submitted = self.execute_signals(signals)
            open_pos = {s: q for s, q in self.positions.items() if q != 0}
            print(f"[POSITIONS] {open_pos or 'none'}")
            print(f"[DONE]   {submitted} order(s)")
            return submitted

        except Exception as e:
            print(f"[ERROR]  Cycle fault: {e}")
            import traceback
            traceback.print_exc()
            return -1


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    if not API_KEY or not SECRET_KEY:
        print("[ERROR]  Set APCA_API_KEY_ID and APCA_API_SECRET_KEY.")
        sys.exit(1)

    engine = StatArbEngine()

    if '--once' in sys.argv:
        result = engine.run_cycle()
        sys.exit(0 if result >= 0 else 1)

    print("[INFO]   Continuous mode — 5-min cycle. Ctrl+C to stop.")
    try:
        while True:
            if datetime.now().hour >= MARKET_CLOSE_HOUR:
                print("[INFO]   Market closed.")
                break
            engine.run_cycle()
            time.sleep(300)
    except KeyboardInterrupt:
        print("[STOP]   Engine stopped.")


if __name__ == '__main__':
    main()
