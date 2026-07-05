import os
import sys
import time
import json
import requests
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from datetime import datetime

# --- Configuration ---
API_KEY = os.environ.get('APCA_API_KEY_ID', '')
SECRET_KEY = os.environ.get('APCA_API_SECRET_KEY', '')
NEWS_URL = 'https://data.alpaca.markets/v1beta1/news'
HEADERS = {'APCA-API-KEY-ID': API_KEY, 'APCA-API-SECRET-KEY': SECRET_KEY}

SYMBOLS = [
    'BAC', 'AXP', 'JPM', 'C', 'WFC', 'GS', 'MS',
    'INTC', 'CSCO', 'MSFT', 'ORCL',
    'CVX', 'COP',
    'NVDA', 'AMD',
]
_HERE        = os.path.dirname(os.path.abspath(__file__))
TRADING_ROOT = os.path.dirname(_HERE)
STATE_FILE   = os.path.join(TRADING_ROOT, 'sentiment_state.json')
POLL_INTERVAL = 300 # Poll every 5 minutes

analyzer = SentimentIntensityAnalyzer()

def fetch_and_score():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Polling Alpaca News API for {SYMBOLS}...")
    
    # Store aggregate scores and counts
    scores = {sym: 0.0 for sym in SYMBOLS}
    counts = {sym: 0 for sym in SYMBOLS}
    
    try:
        # Fetch the latest 15 news articles for our pair
        response = requests.get(f"{NEWS_URL}?symbols={','.join(SYMBOLS)}&limit=15", headers=HEADERS)
        
        if response.status_code == 200:
            news_items = response.json().get('news', [])
            
            for item in news_items:
                # Combine headline and summary for maximum context
                text = f"{item.get('headline', '')}. {item.get('summary', '')}"
                
                # VADER outputs a compound score between -1 (extreme negative) and +1 (extreme positive)
                compound_score = analyzer.polarity_scores(text)['compound']
                
                # Assign score to the symbols tagged in the article
                for sym in item.get('symbols', []):
                    if sym in SYMBOLS:
                        scores[sym] += compound_score
                        counts[sym] += 1
                        
            # Calculate the average sentiment for each symbol over the latest news window
            final_scores = {}
            for sym in SYMBOLS:
                if counts[sym] > 0:
                    final_scores[sym] = round(scores[sym] / counts[sym], 3)
                else:
                    final_scores[sym] = 0.0 # Neutral if no recent news
                    
            # Write out to the high-speed shared memory file (JSON)
            state = {
                "scores": final_scores,
                "updated_at": datetime.now().isoformat()
            }
            
            with open(STATE_FILE, 'w') as f:
                json.dump(state, f)
                
            print(f"[SUCCESS] VADER Scores Updated: {final_scores}")
            
        else:
            print(f"[ERROR] Alpaca API Error {response.status_code}: {response.text}")
            
    except Exception as e:
        print(f"[ERROR] Sentiment Engine fault: {e}")

if __name__ == "__main__":
    print("🦉 Sentiment Engine [VADER] Started.")
    print("Running on Core 2 - Writing to shared memory.")
    while True:
        if datetime.now().hour >= 14: # 14:00 MDT (4:00 PM EST) Market Close
            print("Market closed. Auto-shutting down sentiment engine.")
            sys.exit(0)
            
        fetch_and_score()
        time.sleep(POLL_INTERVAL)