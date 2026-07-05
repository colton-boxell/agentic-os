import os
import re
import json
import requests
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller
import datetime
import warnings

warnings.filterwarnings('ignore') # Suppress statsmodels warnings for clean output

_HERE        = os.path.dirname(os.path.abspath(__file__))
TRADING_ROOT = os.path.dirname(_HERE)
DATA_ROOT    = '/opt/data/agentic-os-root/data/trading'
ALIASES_FILE = os.path.join(TRADING_ROOT, 'ticker_aliases.json')

# Strips common legal suffixes before deriving aliases from a company name.
_SUFFIX_RE = re.compile(
    r'\s*\b(inc\.?|corp\.?|co\.?|ltd\.?|llc|plc|company|corporation|'
    r'holdings|group|& co\.?|limited)\s*$',
    re.IGNORECASE,
)

# Alpaca API configuration (Using provided Paper Keys as fallback defaults)
API_KEY = os.environ.get('APCA_API_KEY_ID', '')
SECRET_KEY = os.environ.get('APCA_API_SECRET_KEY', '')
BASE_URL = 'https://data.alpaca.markets' # Historical data uses the data API

# Define our universes (Top 10 highly liquid stocks per sector for the initial scan)
SECTORS = {
    'Tech':             ['AAPL','MSFT','GOOGL','NVDA','AMD','INTC','CRM','ORCL','CSCO','IBM'],
    'Energy':           ['XOM','CVX','COP','EOG','SLB','OXY','MPC','PSX','VLO','HAL'],
    'Financials':       ['JPM','BAC','WFC','C','GS','MS','AXP','V','MA','SCHW'],
    'Healthcare':       ['JNJ','ABT','PFE','MRK','UNH','BMY','AMGN','GILD','CVS','CI'],
    'ConsumerStaples':  ['PG','KO','PEP','CL','GIS','K','MKC','CAG','CPB','HRL'],
    'Industrials':      ['HON','MMM','GE','CAT','DE','EMR','ETN','PH','ROK','ITW'],
    'Utilities':        ['NEE','DUK','SO','AEP','EXC','SRE','PPL','ED','FE','XEL'],
    'REITs':            ['PLD','AMT','EQIX','SPG','PSA','O','AVB','EQR','DLR','VTR'],
}

def _enrich_ticker_aliases(pairs: list) -> None:
    """Fetch Alpaca asset names for any ticker in pairs not yet in ticker_aliases.json
    and derive search aliases. Runs after each scanner write so news_sentiment.py
    can match new tickers by company name without manual updates."""
    existing: dict[str, list[str]] = {}
    if os.path.exists(ALIASES_FILE):
        try:
            with open(ALIASES_FILE) as f:
                existing = json.load(f)
        except Exception:
            pass

    broker_headers = {'APCA-API-KEY-ID': API_KEY, 'APCA-API-SECRET-KEY': SECRET_KEY}
    new_count = 0
    for pair in pairs:
        for sym in pair:
            if sym in existing:
                continue
            try:
                r = requests.get(
                    f'https://paper-api.alpaca.markets/v2/assets/{sym}',
                    headers=broker_headers, timeout=10,
                )
                if r.status_code != 200:
                    continue
                name = r.json().get('name', '').strip()
                if not name:
                    continue
                clean = _SUFFIX_RE.sub('', name).strip().lower()
                aliases = [clean] if clean else []
                # Also add the first word when the name is multi-word and long enough
                # to be distinctive (avoids noisy single-syllable first words).
                parts = clean.split()
                if len(parts) > 1 and len(parts[0]) > 3:
                    aliases.append(parts[0])
                existing[sym] = aliases
                new_count += 1
                print(f"[ALIASES] {sym} → {aliases}")
            except Exception as e:
                print(f"[ALIASES] Could not fetch name for {sym}: {e}")

    if new_count:
        with open(ALIASES_FILE, 'w') as f:
            json.dump(existing, f, indent=2, sort_keys=True)
        print(f"[ALIASES] {ALIASES_FILE} updated ({new_count} new ticker(s))")


def get_historical_data(symbols, days=90):
    print(f"Fetching {days} days of historical close data using standard requests...")
    end_date = datetime.datetime.utcnow() - datetime.timedelta(days=1)
    start_date = end_date - datetime.timedelta(days=days)
    
    start_str = start_date.strftime('%Y-%m-%dT00:00:00Z')
    end_str = end_date.strftime('%Y-%m-%dT23:59:59Z')
    
    dfs = []
    headers = {
        'APCA-API-KEY-ID': API_KEY,
        'APCA-API-SECRET-KEY': SECRET_KEY
    }
    
    # Process symbols in batches of 10 to avoid URI too long errors
    for i in range(0, len(symbols), 10):
        batch = symbols[i:i+10]
        url = f"{BASE_URL}/v2/stocks/bars?symbols={','.join(batch)}&timeframe=1Day&start={start_str}&end={end_str}&limit=10000"
        
        try:
            response = requests.get(url, headers=headers)
            data = response.json()
            if 'bars' in data:
                for sym, bars in data['bars'].items():
                    if bars:
                        df = pd.DataFrame(bars)
                        df['symbol'] = sym
                        df['timestamp'] = pd.to_datetime(df['t'])
                        df['close'] = df['c']
                        dfs.append(df[['timestamp', 'symbol', 'close']])
        except Exception as e:
            print(f"Error fetching batch {batch}: {e}")
            pass
            
    if not dfs:
        return pd.DataFrame()
        
    all_bars = pd.concat(dfs)
    # Pivot to get close prices where columns are symbols and rows are dates
    close_prices = all_bars.reset_index(drop=True).pivot(index='timestamp', columns='symbol', values='close')
    close_prices.dropna(axis=1, how='any', inplace=True) # Ensure complete datasets for accurate OLS
    return close_prices

def calculate_half_life(spread):
    # Ornstein-Uhlenbeck process half-life calculation
    df_spread = pd.DataFrame({'spread': spread})
    spread_lag = df_spread['spread'].shift(1)
    spread_lag.iloc[0] = spread_lag.iloc[1]
    spread_ret = df_spread['spread'] - spread_lag
    spread_ret.iloc[0] = spread_ret.iloc[1]
    
    spread_lag2 = sm.add_constant(spread_lag)
    model = sm.OLS(spread_ret, spread_lag2)
    res = model.fit()
    
    # halflife = -ln(2) / lambda
    if res.params['spread'] < 0:
        halflife = round(-np.log(2) / res.params['spread'], 2)
        return halflife
    return 999 # Non-mean reverting

def main():
    all_symbols = [sym for sector in SECTORS.values() for sym in sector]
    data = get_historical_data(all_symbols, days=90)
    
    if data.empty:
        print("Failed to fetch data. Check API keys and network connection.")
        return

    all_pairs = []
    
    for sector_name, symbols in SECTORS.items():
        # Filter data for just this sector's symbols that successfully downloaded
        sector_symbols = [sym for sym in symbols if sym in data.columns]
        n = len(sector_symbols)
        
        print(f"\nAnalyzing {sector_name} sector ({n} symbols, {n*(n-1)//2} possible pairs)...")
        
        for i in range(n):
            for j in range(i+1, n):
                S1 = data[sector_symbols[i]]
                S2 = data[sector_symbols[j]]
                
                # Step 1: OLS Regression to find the Hedge Ratio
                S1_c = sm.add_constant(S1)
                result = sm.OLS(S2, S1_c).fit()
                hedge_ratio = result.params[sector_symbols[i]]
                
                # Step 2: Calculate the Spread
                spread = S2 - (hedge_ratio * S1)
                
                # Step 3: Augmented Dickey-Fuller Test on the Spread
                adf_result = adfuller(spread, maxlag=1)
                p_value = adf_result[1]
                
                # Step 4: Evaluate Cointegration & Half-Life
                # If p-value < 0.05, we have 95% confidence the spread is stationary
                if p_value < 0.05:
                    halflife = calculate_half_life(spread)
                    
                    # Filter for practical half-lives (between 1 and 45 days)
                    if 1 < halflife < 45:
                        all_pairs.append({
                            'Sector': sector_name,
                            'Pair': f"{sector_symbols[i]} / {sector_symbols[j]}",
                            'P-Value': p_value,
                            'Hedge Ratio': round(hedge_ratio, 3),
                            'Half-Life (Days)': halflife
                        })
                
    # Compile Results
    df_results = pd.DataFrame(all_pairs)
    if not df_results.empty:
        # Sort by p-value (lowest p-value = highest statistical certainty of cointegration)
        df_results = df_results.sort_values(by='P-Value').reset_index(drop=True)
        print("\n=== Top Cointegrated Pairs Found ===")
        print(df_results.head(10).to_string(index=False))
        
        # Save to CSV for the execution engine to read
        df_results.to_csv(os.path.join(DATA_ROOT, 'cointegrated_pairs.csv'), index=False)
        print("\n[SUCCESS] Full results saved to cointegrated_pairs.csv")

        # Build a sector-diversified pair list (max 2 per sector, p-value ascending)
        # and write discovered_pairs.json in the format strategy.py expects.
        sector_counts = {}
        discovered = []
        for _, row in df_results.iterrows():  # already sorted by P-Value ascending
            if sector_counts.get(row['Sector'], 0) >= 2:
                continue
            sym1, sym2 = [s.strip() for s in row['Pair'].split('/')]
            discovered.append([sym1, sym2])
            sector_counts[row['Sector']] = sector_counts.get(row['Sector'], 0) + 1

        payload = {
            'generated_at': datetime.datetime.utcnow().isoformat(),
            'pairs': discovered,
        }
        with open(os.path.join(DATA_ROOT, 'discovered_pairs.json'), 'w') as f:
            json.dump(payload, f, indent=2)
        print(f"[SUCCESS] {len(discovered)} diversified pairs saved to discovered_pairs.json")
        _enrich_ticker_aliases(discovered)
    else:
        print("\nNo strongly cointegrated pairs found matching our half-life criteria in this window.")

if __name__ == "__main__":
    main()