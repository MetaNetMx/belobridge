#!/usr/bin/env python3
"""
Copia access/refresh desde belo_token.json local a variables de Railway (vía CLI).

Requisito: `railway login` y estar enlazado al proyecto belobridge, O definir
RAILWAY_TOKEN con permisos de escritura.

  cd BeloBridge
  python scripts/railway_sync_belo_tokens.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = [
    ROOT / "backend" / "belo_token.json",
    ROOT.parent / "belo_token.json",
]


def load_token() -> dict:
    for p in CANDIDATES:
        if p.exists():
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
            if data.get("access_token"):
                print(f"Usando {p}")
                return data
    print("No encontré belo_token.json. Corre primero: python scripts/belo_oauth_connect.py")
    sys.exit(1)


def main() -> int:
    if not shutil.which("railway"):
        print("Instala Railway CLI: https://docs.railway.com/guides/cli")
        print("\nAlternativa manual en Railway → Variables:")
        print("  BELO_ACCESS_TOKEN")
        print("  BELO_REFRESH_TOKEN")
        data = load_token()
        print("(Valores en tu belo_token.json local — no los pegues en chats públicos.)")
        return 1

    data = load_token()
    access = data["access_token"]
    refresh = data.get("refresh_token", "")
    if not refresh:
        print("Falta refresh_token — vuelve a autorizar con scope offline_access.")
        return 1

    cmd = [
        "railway",
        "variables",
        "--set",
        f"BELO_ACCESS_TOKEN={access}",
        "--set",
        f"BELO_REFRESH_TOKEN={refresh}",
    ]
    print("Actualizando variables en Railway (redeploy automático)…")
    r = subprocess.run(cmd, cwd=str(ROOT), shell=os.name == "nt")
    if r.returncode != 0:
        print("Falló railway CLI. ¿Estás en el directorio vinculado al servicio belobridge?")
        return r.returncode

    print("OK. Espera ~1 min y revisa:")
    print("  https://belobridge-production.up.railway.app/api/mcp-status")
    return 0


if __name__ == "__main__":
    sys.exit(main())