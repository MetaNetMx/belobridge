# Conectar Belo MCP (hackathon Banca Agéntica)

Documentación oficial (solo con el **correo que te escribió Belo**):

https://app.notion.com/p/belo/belo-para-agentes-c-mo-conectar-el-MCP-hackathon-27-11-424b23cb6b46819cb3b9edbc2057bb49

## Requisitos

1. **Mismo correo** en Notion, en el login de Bifrost y en tu cuenta Belo del reto.
2. Tener la app Belo en el teléfono (las transferencias reales piden aprobación ahí).
3. Python 3.11+ y `pip install requests` en tu máquina.

## Pasos (una vez por cuenta / cuando expire el token)

### 1. OAuth en local

```bash
cd BeloBridge
pip install requests
python scripts/belo_oauth_connect.py
```

- Se abre `https://bifrost.belo.app/oauth/authorize…`
- Inicia sesión con el **correo del hackathon** (el del mail que recibiste).
- Acepta permisos; el script guarda `backend/belo_token.json`.
- Debe imprimir `MCP belo_get_balances: OK`.

### 2. Subir tokens a Railway

Opción A — CLI (recomendado):

```bash
railway login
railway link   # proyecto belobridge
python scripts/railway_sync_belo_tokens.py
```

Opción B — Panel Railway → servicio **belobridge** → Variables:

| Variable | Valor |
|----------|--------|
| `BELO_ACCESS_TOKEN` | `access_token` del JSON |
| `BELO_REFRESH_TOKEN` | `refresh_token` del JSON |

Opcional: `BELO_TOKEN_JSON` = el archivo JSON completo en una línea.

### 3. Verificar producción

- https://belobridge-production.up.railway.app/api/mcp-status → `"connected": true`, `"mode": "LIVE_BELO_MCP"`
- La app → badge **Belo conectado · en vivo** y tu saldo real en la franja superior.

## Si falla

| Síntoma | Qué hacer |
|---------|-----------|
| Notion no abre | Entrar con el correo del mail de Belo, no con Google personal distinto. |
| OAuth error | Mismo correo; reintenta `belo_oauth_connect.py`. |
| MCP 401 en Railway | Tokens viejos → repetir pasos 1–2. |
| Sigue “sin conexión MCP” | Espera el redeploy; recarga con Ctrl+F5. |

## Referencia técnica en el repo

- OAuth: `scripts/belo_oauth_connect.py` (PKCE, `redirect_uri=http://localhost:33418/callback`)
- Cliente: `backend/belo_client.py` → `BeloOAuthManager`, `BeloMCPConnector`
- MCP: `https://b2b.belo.app/mcp`, tools: `belo_get_balances`, `belo_preview_transfer`, etc.