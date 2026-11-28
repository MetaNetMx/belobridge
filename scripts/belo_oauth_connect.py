#!/usr/bin/env python3
"""
Conexión OAuth PKCE a Belo (Bifrost) para el MCP del hackathon.
Usa el MISMO correo con el que Belo te dio acceso al Notion y al reto.

Uso:
  python scripts/belo_oauth_connect.py

Guarda belo_token.json en backend/ y rutas del proyecto. Luego sube tokens a Railway
con: python scripts/railway_sync_belo_tokens.py
"""
from __future__ import annotations

import hashlib
import base64
import http.server
import json
import os
import socketserver
import sys
import time
import urllib.parse
import webbrowser
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
CLIENT_ID = os.environ.get("BELO_CLIENT_ID", "dyn_4NqNcBtTXclITNI2Uxp8RJJO")
REDIRECT_URI = "http://localhost:33418/callback"
PORT = 33418
TOKEN_ENDPOINT = "https://bifrost.belo.app/oauth/token"
MCP_URL = "https://b2b.belo.app/mcp"

TOKEN_PATHS = [
    ROOT / "backend" / "belo_token.json",
    Path(os.environ.get("USERPROFILE", "")) / ".gemini" / "belo_token.json",
    ROOT.parent / "belo_token.json",
]


def base64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("utf-8").replace("=", "")


def save_token(token_data: dict) -> None:
    now_ts = int(time.time())
    if "expires_at" not in token_data:
        token_data["expires_at"] = now_ts + int(token_data.get("expires_in", 3600))
    for tp in TOKEN_PATHS:
        try:
            tp.parent.mkdir(parents=True, exist_ok=True)
            with open(tp, "w", encoding="utf-8") as f:
                json.dump(token_data, f, indent=2)
            print(f"  Guardado: {tp}")
        except OSError as e:
            print(f"  Aviso al guardar en {tp}: {e}")


def probe_mcp(access_token: str) -> bool:
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "belo_get_balances", "arguments": {}},
    }
    try:
        r = requests.post(MCP_URL, json=payload, headers=headers, timeout=15)
        if r.status_code == 401:
            print("  MCP belo_get_balances: 401 (revisa que iniciaste sesión con el correo del hackathon)")
            return False
        if r.status_code != 200:
            print(f"  MCP belo_get_balances: HTTP {r.status_code}")
            return False
        if "data:" in r.text:
            print("  MCP belo_get_balances: OK (conexión en vivo)")
            return True
        print("  MCP: respuesta inesperada (pero HTTP 200)")
        return True
    except requests.RequestException as e:
        print(f"  MCP: error de red: {e}")
        return False


def run() -> int:
    code_verifier = base64url_encode(os.urandom(32))
    code_challenge = base64url_encode(hashlib.sha256(code_verifier.encode("utf-8")).digest())
    expected_state = base64url_encode(os.urandom(16))
    token_result: dict = {}

    class CallbackHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, _format, *_args):
            pass

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/callback":
                self.send_response(404)
                self.end_headers()
                return

            params = urllib.parse.parse_qs(parsed.query)
            code = params.get("code", [None])[0]
            state = params.get("state", [None])[0]
            error = params.get("error", [None])[0]

            if state != expected_state:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"Error: state mismatch")
                return

            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()

            if not code:
                self.wfile.write(f"<h1>Error OAuth: {error or 'sin code'}</h1>".encode("utf-8"))
                return

            r = requests.post(
                TOKEN_ENDPOINT,
                json={
                    "grant_type": "authorization_code",
                    "client_id": CLIENT_ID,
                    "code": code,
                    "redirect_uri": REDIRECT_URI,
                    "code_verifier": code_verifier,
                },
                headers={"Content-Type": "application/json"},
                timeout=12,
            )
            if not r.ok:
                self.wfile.write(f"<h1>Error canjeando token</h1><pre>{r.text[:500]}</pre>".encode("utf-8"))
                return

            token_data = r.json()
            token_result["token"] = token_data
            save_token(token_data)
            html = """
            <html><body style="font-family:sans-serif;background:#0d1e44;color:#00ffb2;text-align:center;padding:3rem;">
              <h1>Belo conectado</h1>
              <p style="color:#e2e8f0">Cierra esta pestaña y vuelve a la terminal.</p>
              <p style="color:#94a3b8;font-size:14px">Siguiente paso: python scripts/railway_sync_belo_tokens.py</p>
            </body></html>
            """
            self.wfile.write(html.encode("utf-8"))

    auth_url = (
        f"https://bifrost.belo.app/oauth/authorize?"
        f"client_id={CLIENT_ID}&"
        f"redirect_uri={urllib.parse.quote(REDIRECT_URI)}&"
        f"response_type=code&"
        f"code_challenge={code_challenge}&"
        f"code_challenge_method=S256&"
        f"scope=offline_access&"
        f"state={expected_state}"
    )

    url_file = ROOT / "auth_url_belo.txt"
    url_file.write_text(auth_url, encoding="utf-8")

    print("=" * 60)
    print("BELo MCP — OAuth (usa el correo del mail del hackathon)")
    print("=" * 60)
    print("\n1. En el navegador inicia sesión con ESE correo (no otro).")
    print("2. Autoriza el acceso offline (refresh token).")
    print(f"\nURL (también en {url_file}):\n{auth_url}\n")
    webbrowser.open(auth_url)

    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("localhost", PORT), CallbackHandler) as server:
        server.timeout = 5
        start = time.time()
        print(f"Esperando callback en http://localhost:{PORT}/callback (máx. 15 min)…")
        while "token" not in token_result and (time.time() - start) < 900:
            server.handle_request()

    if "token" not in token_result:
        print("\nNo se recibió token. ¿Completaste el login en el navegador?")
        return 1

    access = token_result["token"].get("access_token", "")
    if access and probe_mcp(access):
        print("\nListo. Sincroniza Railway:")
        print("  python scripts/railway_sync_belo_tokens.py")
        return 0

    print("\nToken guardado pero MCP no respondió OK. Verifica correo del hackathon.")
    return 2


if __name__ == "__main__":
    sys.exit(run())