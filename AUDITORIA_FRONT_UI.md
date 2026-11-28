# Auto-auditoría frontend · 28 nov 2026

## Hallazgo P0 (saldo en blanco)

**Causa:** `/api/wallet` devolvía `{ wallet: { wallet: { balances }, liveMcpConnected } }` (doble anidación). El frontend leía `data.wallet.balances` → `undefined` → UI mostraba `—` / vacío.

**Corrección:** `main.py` devuelve el payload plano de `get_live_balances_or_wallet()`. Frontend lee `data.wallet.balances`.

**UX:** Franja `walletStrip` bajo la barra de confianza (visible en móvil).

## Hallazgo P1 (etiqueta “modo demostración”)

**Causa:** UI trataba `mcp-status.connected === false` como “demostración”, lo que parecía error.

**Corrección:** Copy **“Belo conectado · en vivo”** vs **“Cuenta de práctica”** + texto que explica Digital Twin y HITL.

## Saldo en tiempo real (nov 2025)
- Franja `walletStrip` arriba del todo: pill **En tiempo real**, `@tag`, moneda principal (no solo USDT), chips de otros saldos, auto-refresh 45 s.

## Hallazgo P0 (MCP “en vivo” pero saldo falso)

**Causa:** `get_live_balances_or_wallet()` marcaba `liveMcpConnected: true` pero devolvía **solo** `get_wallet()` (twin local 2450 USDT), sin parsear `available` de `belo_get_balances`.

**Corrección:** `_wallet_from_mcp_items()` fusiona saldos MCP (MEXt→MXN, etc.). OAuth reintenta con `force_refresh` en HTTP 401.

## Pendiente antes de push

- [ ] Probar en Railway: badge en vivo + saldo distinto al twin si la cuenta real difiere
- [ ] Renovar tokens si `reason` = Token expirado