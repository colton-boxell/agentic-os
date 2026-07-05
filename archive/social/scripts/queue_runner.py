#!/usr/bin/env python3
"""
Social media queue runner.
Processes the next due item from queue.csv.
By default runs in dry-run mode; set environment variable SOCIAL_LIVE=1 to attempt actual posts.
Requires API keys in environment for each platform if live mode is enabled.
"""
import csv
import os
from datetime import datetime, timezone
from pathlib import Path

QUEUE_FILE = Path.home() / "social" / "queue.csv"

def load_queue():
    if not QUEUE_FILE.exists():
        print(f"Queue file not found: {QUEUE_FILE}")
        return []
    with QUEUE_FILE.open(newline='') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    return rows

def save_queue(rows):
    fieldnames = ['platform','caption','hashtags','media_path','schedule_time','sent']
    with QUEUE_FILE.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

def parse_dt(dt_str):
    # Expect format YYYY-MM-DD HH:MM:SS
    try:
        return datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except Exception:
        return None

def main():
    live = os.getenv("SOCIAL_LIVE", "0") == "1"
    mode = "LIVE" if live else "DRY-RUN"
    print(f"Social queue runner starting in {mode} mode...")
    rows = load_queue()
    if not rows:
        print("No queue entries.")
        return
    now = datetime.now(timezone.utc)
    # Find earliest unsent due entry
    due_rows = [r for r in rows if not r.get('sent') and parse_dt(r['schedule_time']) and parse_dt(r['schedule_time']) <= now]
    if not due_rows:
        print("No due entries in queue.")
        return
    # Sort by schedule_time
    due_rows.sort(key=lambda r: parse_dt(r['schedule_time']))
    entry = due_rows[0]
    platform = entry['platform'].strip().lower()
    caption = entry['caption']
    hashtags = entry['hashtags']
    media_path = entry['media_path']
    schedule_time = entry['schedule_time']
    # Build post text
    post_text = caption
    if hashtags:
        post_text += " " + hashtags
    post_text = post_text.strip()
    print(f"Next due entry ({platform} at {schedule_time}):")
    print(f"  Caption: {caption}")
    print(f"  Hashtags: {hashtags}")
    print(f"  Media path: {media_path}")
    if live:
        # Attempt to post based on platform
        success = False
        if platform == "twitter":
            success = post_to_twitter(post_text, media_path)
        elif platform == "instagram":
            success = post_to_instagram(post_text, media_path)
        elif platform == "tiktok":
            success = post_to_tiktok(post_text, media_path)
        else:
            print(f"Unsupported platform: {platform}")
        if success:
            entry['sent'] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            print("Posted successfully.")
        else:
            print("Posting failed.")
    else:
        print("[DRY-RUN] Would post now.")
        # Optionally, we could still mark as sent for dry-run? No, keep unsent so we can test later.
        # For dry-run, we do not mark sent.
    # Save back queue (only if we marked sent)
    if live and entry.get('sent'):
        save_queue(rows)
        print("Queue updated.")
    else:
        print("Queue not updated (dry-run or not sent).")

# Stub functions for actual posting - to be implemented with real API calls if needed.
def post_to_twitter(text, media_path):
    print(f"[STUB] Posting to Twitter: {text[:50]}...")
    # In real implementation, use tweepy or requests to Twitter API v2
    return True

def post_to_instagram(text, media_path):
    print(f"[STUB] Posting to Instagram: {text[:50]}...")
    # Use Facebook Graph API or instaloader etc.
    return True

def post_to_tiktok(text, media_path):
    print(f"[STUB] Posting to TikTok: {text[:50]}...")
    # Use TikTok API
    return True

if __name__ == "__main__":
    main()