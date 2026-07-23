#!/usr/bin/env python3
"""calendar_auth.py --setup — one-time Google Calendar OAuth bootstrap.

Headless: run_local_server binds port 8765 on this container's interface only;
from your laptop run
  ssh -L 8765:<container-ip>:8765 <vps>
then open the printed URL locally to authorize. Token is written to
GOOGLE_TOKEN_PATH.
"""
import argparse
import os
import socket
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
    # Security: bind only this container's own interface, never 0.0.0.0.
    # The tunnel must target the container IP: ssh -L 8765:<container-ip>:8765 <vps>
    bind_addr = os.environ.get("OAUTH_BIND_ADDR")
    if not bind_addr:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))  # no traffic sent; just picks the egress interface
        bind_addr = s.getsockname()[0]
        s.close()
    print("Authorize in a browser. If on the VPS, first run from your laptop:\n"
          f"  ssh -L 8765:{bind_addr}:8765 <this-vps>\n"
          "then open the URL below on your laptop.\n")
    creds = flow.run_local_server(port=8765, bind_addr=bind_addr, open_browser=False)
    fd = os.open(token_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(creds.to_json())
    print(f"OK — token written to {token_path}")
    return 0


def setup_manual():
    """No-tunnel flow: authorize on any browser, paste the redirect URL back."""
    from google_auth_oauthlib.flow import InstalledAppFlow
    creds_path = os.environ["GOOGLE_CREDENTIALS_PATH"]
    token_path = os.environ["GOOGLE_TOKEN_PATH"]
    if not os.path.exists(creds_path):
        print(f"ERROR: client_secret not found at {creds_path}")
        return 1
    Path(token_path).parent.mkdir(parents=True, exist_ok=True)
    flow = InstalledAppFlow.from_client_secrets_file(
        creds_path, SCOPES, redirect_uri="http://localhost:8765/")
    url, _ = flow.authorization_url(access_type="offline", prompt="consent")
    print("1. Open this URL in ANY browser and authorize:\n\n" + url + "\n")
    print("2. The browser will fail to load http://localhost:8765/... — that is EXPECTED.")
    print("3. Copy the ENTIRE failed URL from the address bar and paste it here.\n")
    pasted = input("Paste redirect URL (or just the code= value): ").strip()
    from urllib.parse import urlparse, parse_qs
    if pasted.startswith("http"):
        q = parse_qs(urlparse(pasted).query)
        if "error" in q:
            print(f"Google returned an error: {q['error'][0]} — fix that and re-run.")
            return 1
        if "code" not in q:
            print("No ?code= in that URL. Copy the FULL address-bar URL after the "
                  "'site can't be reached' page, or paste just the code value.")
            return 1
        code = q["code"][0]
    else:
        code = pasted
    flow.fetch_token(code=code)
    fd = os.open(token_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(flow.credentials.to_json())
    print(f"OK — token written to {token_path}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--setup", action="store_true", required=True)
    ap.add_argument("--manual", action="store_true", help="no-tunnel copy/paste flow")
    args = ap.parse_args()
    sys.exit(setup_manual() if args.manual else setup())
