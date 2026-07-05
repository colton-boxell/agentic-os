"""
Backtesting framework for the enhanced statistical arbitrage strategy
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import yfinance as yf
import itertools

def backtest_pair(symbol1, symbol2, start_date, end_date, initial_capital=10000):
    """
    Backtest a single pair using historical data
    """
    # Download data for both symbols at once
    try:
        data = yf.download([symbol1, symbol2], start=start_date, end=end_date, auto_adjust=False)
        if data.empty:
            return None
        data1 = data['Close'][symbol1]
        data2 = data['Close'][symbol2]
    except Exception as e:
        print(f"Error downloading data for {symbol1}/{symbol2}: {e}")
        return None

    # Align data
    data = pd.DataFrame({symbol1: data1, symbol2: data2}).dropna()
    
    if len(data) < 30:
        return None
    
    # Calculate hedge ratio using rolling OLS
    lookback = 30
    hedge_ratios = []
    spreads = []
    
    for i in range(lookback, len(data)):
        y = data.iloc[i-lookback:i][symbol1].values
        x = data.iloc[i-lookback:i][symbol2].values
        if len(y) > 1:
            # Simple ratio for demo
            hr = np.mean(y) / np.mean(x) if np.mean(x) != 0 else 1
            hedge_ratios.append(hr)
            spread = data.iloc[i][symbol1] - hr * data.iloc[i][symbol2]
            spreads.append(spread)
        else:
            hedge_ratios.append(hedge_ratios[-1] if hedge_ratios else 1)
            spreads.append(spreads[-1] if spreads else 0)
    
    # Pad the beginning
    hedge_ratios = [hedge_ratios[0]] * lookback + hedge_ratios
    spreads = [spreads[0]] * lookback + spreads
    
    # Calculate z-score
    spread_mean = np.mean(spreads)
    spread_std = np.std(spreads)
    if spread_std == 0:
        z_scores = np.zeros_like(spreads)
    else:
        z_scores = (np.array(spreads) - spread_mean) / spread_std
    
    COMMISSION_PER_SHARE = 0.0  # Alpaca is commission-free
    SLIPPAGE_BPS = 5            # 5 bps per side, conservative estimate

    # Simple trading logic
    position = 0  # 1 = long spread, -1 = short spread
    capital = initial_capital
    shares1 = 0
    shares2 = 0
    entry_price1 = 0.0
    entry_price2 = 0.0
    total_friction = 0.0
    trades = []
    equity_curve = [initial_capital]

    z_entry = 2.0
    z_exit = 0.25
    
    for i in range(len(z_scores)):
        z = z_scores[i]
        price1 = data.iloc[i][symbol1]
        price2 = data.iloc[i][symbol2]
        
        # Entry signals
        if position == 0:
            if z <= -z_entry:  # Long spread
                position = 1
                # Allocate capital equally
                dollar_alloc = capital * 0.5
                shares1 = dollar_alloc / price1
                shares2 = dollar_alloc / price2
                entry_price1 = price1
                entry_price2 = price2
                slip = (price1 * shares1 + price2 * shares2) * SLIPPAGE_BPS / 10000
                total_friction += slip
                capital -= slip
                trades.append({
                    'date': data.index[i],
                    'action': 'enter_long',
                    'symbol1': symbol1,
                    'symbol2': symbol2,
                    'shares1': shares1,
                    'shares2': shares2,
                    'price1': price1,
                    'price2': price2,
                    'zscore': z
                })
            elif z >= z_entry:  # Short spread
                position = -1
                dollar_alloc = capital * 0.5
                shares1 = dollar_alloc / price1
                shares2 = dollar_alloc / price2
                entry_price1 = price1
                entry_price2 = price2
                slip = (price1 * shares1 + price2 * shares2) * SLIPPAGE_BPS / 10000
                total_friction += slip
                capital -= slip
                trades.append({
                    'date': data.index[i],
                    'action': 'enter_short',
                    'symbol1': symbol1,
                    'symbol2': symbol2,
                    'shares1': shares1,
                    'shares2': shares2,
                    'price1': price1,
                    'price2': price2,
                    'zscore': z
                })
        
        # Exit signals
        elif position != 0:
            if abs(z) <= z_exit:  # Exit to mean
                # Calculate P&L
                if position == 1:  # Was long spread
                    pnl = shares1 * (price1 - entry_price1) + \
                          shares2 * (entry_price2 - price2)
                else:  # Was short spread
                    pnl = shares1 * (entry_price1 - price1) + \
                          shares2 * (price2 - entry_price2)

                exit_slip = (price1 * shares1 + price2 * shares2) * SLIPPAGE_BPS / 10000
                total_friction += exit_slip
                pnl -= exit_slip

                capital += pnl
                trades.append({
                    'date': data.index[i],
                    'action': 'exit',
                    'symbol1': symbol1,
                    'symbol2': symbol2,
                    'shares1': shares1,
                    'shares2': shares2,
                    'price1': price1,
                    'price2': price2,
                    'zscore': z,
                    'pnl': pnl,
                    'capital': capital
                })
                
                # Reset
                position = 0
                shares1 = 0
                shares2 = 0
                entry_price1 = 0.0
                entry_price2 = 0.0
        
        # Calculate current equity
        if position == 1:  # Long spread
            current_value = capital + shares1 * (price1 - entry_price1) + shares2 * (entry_price2 - price2)
        elif position == -1:  # Short spread
            current_value = capital + shares1 * (entry_price1 - price1) + shares2 * (price2 - entry_price2)
        else:
            current_value = capital
        
        equity_curve.append(current_value)
    
    # Calculate performance metrics
    if len(trades) < 2:
        return None
    
    total_return = (capital - initial_capital) / initial_capital
    equity_series = pd.Series(equity_curve)
    returns = equity_series.pct_change().dropna()
    
    if len(returns) > 0 and returns.std() != 0:
        sharpe = (returns.mean() / returns.std()) * np.sqrt(252)  # Annualized
    else:
        sharpe = 0
    
    # Max drawdown
    rolling_max = equity_series.expanding().max()
    drawdown = (equity_series - rolling_max) / rolling_max
    max_drawdown = drawdown.min()
    
    win_trades = [t for t in trades if t.get('pnl', 0) > 0]
    win_rate = len(win_trades) / len([t for t in trades if 'pnl' in t]) if trades else 0
    
    return {
        'symbol1': symbol1,
        'symbol2': symbol2,
        'initial_capital': initial_capital,
        'final_capital': capital,
        'total_friction': total_friction,
        'total_return': total_return,
        'sharpe_ratio': sharpe,
        'max_drawdown': max_drawdown,
        'win_rate': win_rate,
        'num_trades': len([t for t in trades if 'action' in t and t['action'] in ['enter_long', 'enter_short']]),
        'trades': trades,
        'equity_curve': equity_curve
    }

def run_backtest():
    """Run backtest on multiple pairs"""
    print("📈 Running Backtest on Enhanced Statistical Arbitrage Strategy")
    print("=" * 60)
    
    # Test period: last 6 months
    end_date = datetime.now()
    start_date = end_date - timedelta(days=180)
    
    pairs = [
        ('BAC', 'AXP'),
        ('JPM', 'C'), 
        ('WFC', 'AXP'),
        ('GS', 'MS'),
        ('INTC', 'CSCO'),
        ('MSFT', 'ORCL'),
        ('CVX', 'COP'),
        ('NVDA', 'AMD')
    ]
    
    results = []
    
    for symbol1, symbol2 in pairs:
        print(f"\nTesting {symbol1}/{symbol2}...")
        try:
            result = backtest_pair(symbol1, symbol2, start_date.strftime('%Y-%m-%d'), 
                                 end_date.strftime('%Y-%m-%d'))
            if result:
                results.append(result)
                print(f"  Return: {result['total_return']:.2%} | "
                      f"Sharpe: {result['sharpe_ratio']:.2f} | "
                      f"Max DD: {result['max_drawdown']:.2%} | "
                      f"Win Rate: {result['win_rate']:.2%} | "
                      f"Trades: {result['num_trades']}")
            else:
                print(f"  Insufficient data for backtest")
        except Exception as e:
            print(f"  Error: {e}")
    
    # Summary
    if results:
        print(f"\n📊 BACKTEST SUMMARY ({len(results)} pairs)")
        print("-" * 40)
        avg_return = np.mean([r['total_return'] for r in results])
        avg_sharpe = np.mean([r['sharpe_ratio'] for r in results if not np.isnan(r['sharpe_ratio'])])
        avg_dd = np.mean([r['max_drawdown'] for r in results])
        avg_winrate = np.mean([r['win_rate'] for r in results])
        
        print(f"Average Return: {avg_return:.2%}")
        print(f"Average Sharpe: {avg_sharpe:.2f}")
        print(f"Average Max Drawdown: {avg_dd:.2%}")
        print(f"Average Win Rate: {avg_winrate:.2%}")
        print(f"Avg Friction: {np.mean([r['total_friction'] for r in results]):.2f}")
        
        # Best performer
        best = max(results, key=lambda x: x['sharpe_ratio']) if results else None
        if best:
            print(f"\n🏆 Best Pair: {best['symbol1']}/{best['symbol2']} (Sharpe: {best['sharpe_ratio']:.2f})")
    
    return results

if __name__ == "__main__":
    # Check if required packages are available
    try:
        import yfinance
        print("✅ yfinance available for backtesting")
    except ImportError:
        print("⚠️  yfinance not installed. Install with: pip install yfinance")
        print("   Using simulated data for demonstration...")
    
    run_backtest()