#!/usr/bin/env python3
"""calendar_auth.py --setup — one-time Google Calendar OAuth bootstrap.

Headless: run_local_server binds a port on the VPS; from your laptop run
  ssh -L 8765:localhost:8765 <vps>
then open the printed URL locally to authorize. Token is written to
GOOGLE_TOKEN_PATH.
"""
import argparse
import os
import sys
from pathlib import Path

SCOPES = ["https://www.googleapis.com/auth/calendar"]


def setup():
    from google_auth_oauthlib.flow import InstalledAppFlow
    creds_path = os.environ["GOOGLE_CREDENTIALS_PATH"]
    token_path = os.environ["GOOGLE_TOKEN_PATH"]
    if not os.path.exists(creds_path):
        print(f"ERROR: client_secret not found at {creds_path}\n"
              "Download it from Google Cloud Console (OAuth Desktop client) and place it there.")
        return 1
    Path(token_path).parent.mkdir(parents=True, exist_ok=True)
    flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
    print("Authorize in a browser. If on the VPS, first run from your laptop:\n"
          "  ssh -L 8765:localhost:8765 <this-vps>\n"
          "then open the URL below on your laptop.\n")
    creds = flow.run_local_server(port=8765, open_browser=False)
    with open(token_path, "w") as f:
        f.write(creds.to_json())
    print(f"OK — token written to {token_path}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--setup", action="store_true", required=True)
    ap.parse_args()
    sys.exit(setup())
