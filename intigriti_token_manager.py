#!/usr/bin/env python3
"""
Intigriti OAuth2 — One-click token manager.
Tokens are saved to ~/.intigriti_tokens.json
"""

import json
import sys
import time
import webbrowser
import requests
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, urlencode

# ── Configuration ────────────────────────────────────────────────────────────
CLIENT_ID = "your-client-id-here"
CLIENT_SECRET = "your-client-secret-here"

AUTH_URL = "https://login.intigriti.com/connect/authorize"
TOKEN_URL = "https://login.intigriti.com/connect/token"
REDIRECT_URI = "http://localhost:8913/callback"
SCOPES = "company_external_api core_platform:read offline_access"

TOKEN_FILE = Path.home() / ".intigriti_tokens.json"
LISTEN_PORT = 8913


# ── Token persistence ───────────────────────────────────────────────────────
def save_tokens(tokens: dict):
    tokens["saved_at"] = int(time.time())
    TOKEN_FILE.write_text(json.dumps(tokens, indent=2))
    TOKEN_FILE.chmod(0o600)  # owner-only read/write
    print(f"[✓] Tokens saved to {TOKEN_FILE}")


def load_tokens() -> dict | None:
    if not TOKEN_FILE.exists():
        return None
    return json.loads(TOKEN_FILE.read_text())


# ── OAuth callback server ───────────────────────────────────────────────────
class CallbackHandler(BaseHTTPRequestHandler):
    auth_code = None

    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)

        if "code" in params:
            CallbackHandler.auth_code = params["code"][0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(
                b"<html><body style='font-family:system-ui;text-align:center;padding:60px'>"
                b"<h1>&#9989; Got it!</h1>"
                b"<p>Authorization code received. You can close this tab.</p>"
                b"</body></html>"
            )
        elif "error" in params:
            error = params.get("error", ["unknown"])[0]
            desc = params.get("error_description", [""])[0]
            self.send_response(400)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(
                f"<html><body><h1>Error: {error}</h1><p>{desc}</p></body></html>".encode()
            )
            print(f"[✗] OAuth error: {error} — {desc}")
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass  # silence request logs


def catch_auth_code() -> str:
    """Start a temporary local server, open the browser, wait for the callback."""
    params = urlencode({
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": SCOPES,
    })
    authorize_url = f"{AUTH_URL}?{params}"

    server = HTTPServer(("127.0.0.1", LISTEN_PORT), CallbackHandler)
    print(f"[…] Listening on http://localhost:{LISTEN_PORT}/callback")
    print("[…] Opening browser for Intigriti login…")
    webbrowser.open(authorize_url)

    # Wait for the single callback request
    while CallbackHandler.auth_code is None:
        server.handle_request()

    server.server_close()
    return CallbackHandler.auth_code


# ── Token exchange ───────────────────────────────────────────────────────────
def exchange_code(code: str) -> dict:
    print("[…] Exchanging authorization code for tokens…")
    resp = requests.post(TOKEN_URL, data={
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": REDIRECT_URI,
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
    })
    resp.raise_for_status()
    tokens = resp.json()
    print(f"[✓] Access token: {tokens['access_token'][:40]}…")
    return tokens


def refresh_tokens(refresh_token: str) -> dict:
    print("[…] Refreshing tokens…")
    resp = requests.post(TOKEN_URL, data={
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
    })
    resp.raise_for_status()
    tokens = resp.json()
    print(f"[✓] New access token: {tokens['access_token'][:40]}…")
    return tokens


def do_login() -> dict:
    """Full login flow: open browser, catch callback, exchange code."""
    code = catch_auth_code()
    tokens = exchange_code(code)
    save_tokens(tokens)
    return tokens


def get_valid_token() -> str:
    """Return a valid access token. Refreshes or re-logins automatically."""
    tokens = load_tokens()
    if not tokens:
        print("[…] No saved tokens — starting login…")
        tokens = do_login()
        return tokens["access_token"]

    expires_in = tokens.get("expires_in", 3600)
    saved_at = tokens.get("saved_at", 0)
    age = int(time.time()) - saved_at

    if age < (expires_in - 60):  # 60s safety margin
        return tokens["access_token"]

    # Token expired — try refresh, fall back to login
    if "refresh_token" in tokens:
        try:
            print("[…] Token expired, refreshing…")
            new_tokens = refresh_tokens(tokens["refresh_token"])
            save_tokens(new_tokens)
            return new_tokens["access_token"]
        except Exception as e:
            print(f"[!] Refresh failed ({e}), falling back to login…")

    print("[…] Token expired, no refresh token — opening browser login…")
    new_tokens = do_login()
    return new_tokens["access_token"]


# ── CLI ──────────────────────────────────────────────────────────────────────
def main():
    if CLIENT_SECRET == "your-client-secret-here" or not CLIENT_SECRET:
        print("[✗] Set CLIENT_ID and CLIENT_SECRET in the script first!")
        sys.exit(1)

    cmd = sys.argv[1] if len(sys.argv) > 1 else None

    if cmd == "login":
        do_login()

    elif cmd == "refresh":
        tokens = load_tokens()
        if tokens and "refresh_token" in tokens:
            try:
                new_tokens = refresh_tokens(tokens["refresh_token"])
                save_tokens(new_tokens)
            except Exception as e:
                print(f"[!] Refresh failed ({e}), falling back to login…")
                do_login()
        else:
            print("[…] No refresh token available — opening browser login instead…")
            do_login()

    elif cmd == "token":
        token = get_valid_token()
        print(token)

    else:
        print("""
╔══════════════════════════════════════════════════════════════╗
║              Intigriti OAuth2 Token Manager                 ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  COMMANDS:                                                   ║
║                                                              ║
║  login    Opens your browser, you log in to Intigriti,       ║
║           and tokens are saved automatically.                ║
║           ➜  python intigriti_token_manager.py login          ║
║                                                              ║
║  token    Prints a valid access token. If expired, it        ║
║           refreshes automatically (or re-logins if needed).  ║
║           ➜  python intigriti_token_manager.py token          ║
║                                                              ║
║  refresh  Force-refresh tokens using the saved refresh       ║
║           token. Falls back to login if unavailable.         ║
║           ➜  python intigriti_token_manager.py refresh        ║
║                                                              ║
╠══════════════════════════════════════════════════════════════╣
║  Tokens saved to: ~/.intigriti_tokens.json                   ║
╚══════════════════════════════════════════════════════════════╝
""")


if __name__ == "__main__":
    main()
