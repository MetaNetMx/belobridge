import html
import json
import time
import sys
import threading
from collections import defaultdict, deque
from pathlib import Path
from typing import Dict, Any, Optional, List

# Garantizar que el directorio backend siempre esté en sys.path (independientemente de cómo se invoque uvicorn)
_backend_dir = Path(__file__).resolve().parent
if str(_backend_dir) not in sys.path:
    sys.path.insert(0, str(_backend_dir))

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from belo_client import BeloService
from agent import BeloAgent
from voice_service import BuildSolVoiceService, VOICE_MAP
from security_utils import scrub_secrets, sanitize_dict

app = FastAPI(
    title="BeloBridge API & MCP Agent Server",
    description="Agente Autónomo y Motor de Remesas Transfronterizas con Dólares Digitales Belo (v3.1)",
    version="3.1.0"
)

# Middleware de Cabeceras de Seguridad HTTP (OWASP Hardening)
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), geolocation=()"
    return response

# CORS seguro
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Idempotency-Key"],
)

# Rate Limiter in-memory (Ventana deslizante por IP, compatible con Cloudflare/Railway) -> 429 Too Many Requests
_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: Dict[str, deque] = defaultdict(deque)

def enforce_rate_limit(request: Request, limit: int = 40, window_sec: int = 60):
    forwarded = request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for")
    if forwarded:
        ip = forwarded.split(",")[0].strip()
    else:
        ip = request.client.host if request.client else "unknown"

    key = f"{ip}:{request.url.path}"
    now = time.monotonic()
    with _RATE_LOCK:
        q = _RATE_BUCKETS[key]
        while q and now - q[0] > window_sec:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(
                status_code=429,
                detail="Demasiadas solicitudes. Por favor espera unos segundos antes de reintentar."
            )
        q.append(now)

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    sanitized_errors = []
    for err in exc.errors():
        clean_err = {
            "loc": err.get("loc"),
            "msg": err.get("msg"),
            "type": err.get("type")
        }
        sanitized_errors.append(clean_err)
    return JSONResponse(status_code=422, content={"error": "VALIDATION_ERROR", "detail": sanitized_errors})

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"error": "INTERNAL_SERVER_ERROR", "detail": "Error interno del servidor."})

agent = BeloAgent()

@app.on_event("startup")
def startup_event():
    BuildSolVoiceService.prewarm_cache()

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    history: Optional[List[Dict[str, str]]] = Field(default=None, max_length=20)

class TransferConfirmRequest(BaseModel):
    approvalToken: str = Field(..., min_length=10, max_length=64)
    recipientTag: Optional[str] = None
    senderTag: Optional[str] = "@joseramirez2861"
    idempotencyKey: Optional[str] = Field(default=None, max_length=64)
    otpCode: Optional[str] = Field(default=None, max_length=16)

class VoiceSynthesisRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000)
    countryOrCurrency: Optional[str] = Field(default="MX", max_length=10)
    speed: Optional[float] = Field(default=1.0, ge=0.5, le=2.0)

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "BeloBridge Agent",
        "version": "3.1.0",
        "architecture": "Hybrid MCP Core (Belo B2B + Bifrost OAuth) + BuildSol Sovereign Voice AI",
        "sponsors": {
            "banking": "Belo (Retos: Plata sin Fronteras & Banca Agéntica)",
            "voiceAI": "BuildSol / Sol AI (Voz Soberana Latinoamericana)"
        },
        "team": "BeloBridge Labs",
        "mcp": BeloService.get_mcp_health(),
        "voice": {
            "provider": "Sol AI (BuildSol)",
            "connected": bool(BuildSolVoiceService.get_api_key()),
            "voicesAvailable": len(VOICE_MAP)
        }
    }

@app.get("/api/mcp-status")
def mcp_status():
    mcp_info = BeloService.get_mcp_health()
    live_data = BeloService.get_live_balances_or_wallet()
    return {
        "status": "ok",
        "server": mcp_info.get("server", "belo-mcp (https://b2b.belo.app/mcp)"),
        "connected": bool(mcp_info.get("connected") or live_data.get("liveMcpConnected")),
        "mode": live_data.get("mcpMode") or mcp_info.get("mode", "DIGITAL_TWIN"),
        "reason": mcp_info.get("reason") or live_data.get("mcpReason"),
        "balanceSource": (live_data.get("wallet") or {}).get("balanceSource"),
        "tools": [
            "belo_get_balances",
            "belo_list_contacts",
            "belo_preview_transfer",
            "belo_confirm_transfer",
            "belo_preview_pix_payout"
        ],
        "live_yields": live_data.get("yields", {}),
        "mcp": mcp_info,
        "liveData": live_data
    }

@app.get("/api/rates")
def get_rates():
    return {"rates": BeloService.get_rates()}

@app.get("/api/wallet")
def get_wallet():
    """wallet + liveMcpConnected + yields (sin doble anidación)."""
    return BeloService.get_live_balances_or_wallet()

@app.get("/api/rules")
def get_rules():
    return {"rules": BeloService.get_rules()}

@app.post("/api/chat")
def chat(req: ChatRequest, request: Request):
    enforce_rate_limit(request, limit=40, window_sec=60)
    return agent.process_message(req.message, req.history)

@app.post("/api/confirm-transfer")
def confirm_transfer(req: TransferConfirmRequest, request: Request):
    enforce_rate_limit(request, limit=25, window_sec=60)
    result = BeloService.execute_transfer(
        approval_token=req.approvalToken,
        recipient_tag=req.recipientTag,
        sender_tag=req.senderTag or "@joseramirez2861",
        idempotency_key=req.idempotencyKey or request.headers.get("X-Idempotency-Key"),
        otp_code=req.otpCode,
    )
    if not result.get("success"):
        status_code = result.get("statusCode", 400)
        raise HTTPException(status_code=status_code, detail=scrub_secrets(result.get("error", result.get("message"))))
    return result

@app.post("/api/voice/speak")
def voice_speak(req: VoiceSynthesisRequest, request: Request):
    """Sintetiza audio con acento regional usando la IA soberana de BuildSol."""
    enforce_rate_limit(request, limit=30, window_sec=60)
    res = BuildSolVoiceService.synthesize_speech(
        text=req.text,
        country_or_currency=req.countryOrCurrency,
        speed=req.speed or 1.0,
    )
    if not res.get("ok"):
        status = 503 if res.get("code") == "NO_API_KEY" else 400
        raise HTTPException(status_code=status, detail=scrub_secrets(res.get("error", "Error en síntesis de voz")))
    return res

@app.get("/api/voice/stream")
def voice_stream(text: str, country: Optional[str] = "MX", region: Optional[str] = None, speed: Optional[float] = 1.0, request: Request = None):
    """Retorna directamente el stream de audio MP3 para reproducción nativa HTML5 inmediata."""
    if request:
        enforce_rate_limit(request, limit=50, window_sec=60)
    selected_region = region or country or "MX"
    raw_bytes, voice_info = BuildSolVoiceService.get_audio_bytes(
        text=text,
        country_or_currency=selected_region,
        speed=speed or 1.0
    )
    if not raw_bytes:
        raise HTTPException(status_code=500, detail="No se pudo sintetizar el flujo de audio.")
    return Response(
        content=raw_bytes,
        media_type="audio/mpeg",
        headers={
            "Cache-Control": "public, max-age=86400",
            "Accept-Ranges": "bytes",
            "X-Voice-Id": voice_info.get("id", ""),
            "X-Voice-Region": selected_region,
            "X-Voice-Provider": "BuildSol",
        }
    )

@app.get("/api/voice/welcome")
def voice_welcome(country: Optional[str] = "MX", region: Optional[str] = None, request: Request = None):
    """Audio MP3 instantáneo pre-calentado del mensaje de bienvenida."""
    if request:
        enforce_rate_limit(request, limit=50, window_sec=60)
    selected_region = region or country or "MX"
    raw_bytes, voice_info = BuildSolVoiceService.get_audio_bytes(
        text=BuildSolVoiceService.WELCOME_TEXT,
        country_or_currency=selected_region,
        speed=1.0
    )
    if not raw_bytes:
        raise HTTPException(status_code=500, detail="No se pudo obtener el audio de bienvenida.")
    return Response(
        content=raw_bytes,
        media_type="audio/mpeg",
        headers={
            "Cache-Control": "public, max-age=86400",
            "Accept-Ranges": "bytes",
            "X-Voice-Id": voice_info.get("id", ""),
            "X-Voice-Region": selected_region,
            "X-Voice-Provider": "BuildSol",
        }
    )

@app.get("/api/voice/status")
def voice_status():
    """Estado y catálogo de voces regionales de BuildSol."""
    has_key = bool(BuildSolVoiceService.get_api_key())
    return {
        "status": "ok",
        "provider": "Sol AI / BuildSol",
        "connected": has_key,
        "supportedVoices": VOICE_MAP
    }

# ============================================================================
# ENDPOINT MCP NATIVO CONFORME A JSON-RPC 2.0 (POST /mcp)
# ============================================================================
MCP_TOOLS_SPEC = [
    {
        "name": "belo_get_exchange_rates",
        "description": "Obtiene tasas de cambio vigentes respecto al dólar digital (USDT/USDC vs MXN, COP, ARS, BRL).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "belo_verify_belotag",
        "description": "Verifica identidad, formato, nivel KYC y puntuación de confianza de un @belotag.",
        "inputSchema": {
            "type": "object",
            "properties": {"tag": {"type": "string"}},
            "required": ["tag"],
            "additionalProperties": False,
        },
    },
    {
        "name": "belo_calculate_crossborder_quote",
        "description": "Calcula cotización transfronteriza y genera token Human-in-the-Loop con TTL de 60s (0% comisión en @belotag).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "amount": {"type": "number", "exclusiveMinimum": 0},
                "from_currency": {"type": "string", "enum": ["MXN", "USD", "USDT", "USDC", "COP", "ARS", "BRL"]},
                "to_currency": {"type": "string", "enum": ["MXN", "USD", "USDT", "USDC", "COP", "ARS", "BRL"]},
                "recipient_tag": {"type": "string"},
            },
            "required": ["amount", "from_currency", "to_currency", "recipient_tag"],
            "additionalProperties": False,
        },
    },
    {
        "name": "belo_execute_transfer_hitl",
        "description": "Ejecuta transferencia tras confirmación humana explícita (requiere humanConfirmed=true y approval_token).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "approval_token": {"type": "string"},
                "recipient_tag": {"type": "string"},
                "humanConfirmed": {"type": "boolean", "description": "Debe ser confirmado por el usuario humano."},
            },
            "required": ["approval_token", "humanConfirmed"],
            "additionalProperties": False,
        },
    },
    {
        "name": "buildsol_speak",
        "description": "Sintetiza voz soberana latinoamericana con acentos regionales auténticos mediante BuildSol AI (Sol AI Plus).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Texto en español a convertir a voz natural."},
                "country_or_currency": {"type": "string", "description": "Código de país o moneda (MX, CO, AR, VE, COP, MXN, ARS)", "default": "MX"},
                "speed": {"type": "number", "description": "Velocidad de reproducción (0.5 - 2.0)", "default": 1.0}
            },
            "required": ["text"],
            "additionalProperties": False,
        },
    },
]

@app.post("/mcp")
def mcp_jsonrpc(payload: Dict[str, Any], request: Request):
    enforce_rate_limit(request, limit=60, window_sec=60)
    req_id = payload.get("id")
    if payload.get("jsonrpc") != "2.0" or "method" not in payload:
        return JSONResponse(status_code=400, content={"jsonrpc": "2.0", "id": req_id, "error": {"code": -32600, "message": "Invalid Request"}})

    method = payload["method"]
    params = payload.get("params") or {}

    if method == "initialize":
        return {"jsonrpc": "2.0", "id": req_id, "result": {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "BeloBridge MCP Server", "version": "2.1.0"},
        }}
    if method == "notifications/initialized":
        return JSONResponse(status_code=202, content={})
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS_SPEC}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if not isinstance(args, dict):
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": "arguments must be an object"}}

        if name == "belo_get_exchange_rates":
            res, is_err = BeloService.get_rates(), False
        elif name == "belo_verify_belotag":
            if "tag" not in args:
                return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": "Missing required parameter: tag"}}
            res = BeloService.verify_tag(args["tag"])
            is_err = not res.get("exists", False)
        elif name == "belo_calculate_crossborder_quote":
            missing = [k for k in ("amount", "from_currency", "to_currency", "recipient_tag") if k not in args]
            if missing:
                return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Missing parameters: {missing}"}}
            res = BeloService.calculate_quote(args["amount"], args["from_currency"], args["to_currency"], args["recipient_tag"])
            is_err = bool(res.get("error"))
        elif name == "belo_execute_transfer_hitl":
            if args.get("humanConfirmed") is not True:
                return {"jsonrpc": "2.0", "id": req_id, "result": {
                    "content": [{"type": "text", "text": json.dumps({"success": False, "error": "HITL requerido: humanConfirmed debe ser True tras consentimiento explícito del usuario."})}],
                    "isError": True,
                }}
            if "approval_token" not in args:
                return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": "Missing parameter: approval_token"}}
            res = BeloService.execute_transfer(args["approval_token"], recipient_tag=args.get("recipient_tag"))
            is_err = not res.get("success", False)
        elif name == "buildsol_speak":
            if "text" not in args:
                return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": "Missing required parameter: text"}}
            res = BuildSolVoiceService.synthesize_speech(
                text=args["text"],
                country_or_currency=args.get("country_or_currency", "MX"),
                speed=float(args.get("speed", 1.0))
            )
            is_err = not res.get("ok", False)
        else:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Tool not found: {name}"}}

        return {"jsonrpc": "2.0", "id": req_id, "result": {
            "content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False)}],
            "isError": is_err,
        }}

    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}

@app.get("/api/mcp/tools")
def get_mcp_tools():
    """Retorna las especificaciones de herramientas MCP para compatibilidad REST."""
    return {"tools": MCP_TOOLS_SPEC}

# ============================================================================
# COMPROBANTE OFICIAL DIGITAL VERIFICADO (404 estricto + Hash SHA-256 + JSON)
# ============================================================================

@app.get("/receipt/{tx_id}/json")
def get_receipt_json(tx_id: str):
    tx = BeloService.get_transaction(tx_id)
    if not tx:
        raise HTTPException(status_code=404, detail="Comprobante no encontrado en el ledger de BeloBridge.")
    safe_name = html.escape(tx["transactionId"])
    return JSONResponse(
        content=tx,
        headers={"Content-Disposition": f'attachment; filename="{safe_name}-receipt.json"'},
    )

@app.get("/receipt/{tx_id}", response_class=HTMLResponse)
def get_receipt_page(tx_id: str):
    tx = BeloService.get_transaction(tx_id)
    if not tx:
        safe_id = html.escape(tx_id[:40])
        return HTMLResponse(
            status_code=404,
            content=f"""<!DOCTYPE html>
<html lang="es" class="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Comprobante No Encontrado · BeloBridge</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
</head>
<body class="bg-[#0B0B0E] text-slate-100 min-h-[100dvh] flex items-center justify-center p-4 font-sans">
  <div class="max-w-md w-full bg-[#16161E] border border-rose-500/30 rounded-3xl p-8 text-center space-y-4 shadow-2xl">
    <div class="w-14 h-14 rounded-2xl bg-rose-500/10 text-rose-400 mx-auto flex items-center justify-center text-2xl border border-rose-500/20">
      <i class="fa-solid fa-triangle-exclamation"></i>
    </div>
    <h1 class="text-xl font-bold text-white">404 · Transacción No Encontrada</h1>
    <p class="text-xs text-slate-400 leading-relaxed">
      El identificador <code class="font-mono text-rose-300 bg-rose-500/10 px-2 py-0.5 rounded">{safe_id}</code> no existe en el ledger verificado de BeloBridge ni en la red Belo.
    </p>
    <a href="/" class="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-white/10 hover:bg-white/15 text-xs font-semibold text-white transition">
      <i class="fa-solid fa-arrow-left"></i>
      <span>Volver a la Terminal</span>
    </a>
  </div>
</body>
</html>"""
        )

    esc = html.escape
    tx_id_esc = esc(tx["transactionId"])
    tx_hash_esc = esc(tx.get("receiptHash", "N/A"))
    timestamp_esc = esc(tx["timestamp"])
    sender_esc = esc(tx["sender"])
    sender_country_esc = esc(tx.get("senderCountry", "🇲🇽 México"))
    recipient_esc = esc(tx["recipient"])
    recipient_country_esc = esc(tx.get("recipientCountry", "🇨🇴 Colombia"))
    amount_sent_esc = esc(tx["amountSent"])
    amount_recv_esc = esc(tx["amountReceived"])
    funding_debited_esc = esc(tx.get("fundingDebited", tx["amountSent"]))
    savings_esc = esc(tx["savings"])
    inflation_esc = esc(tx.get("inflationProtected", "Blindaje contra devaluación"))
    rail_esc = esc(tx.get("settlementRail", "Belo Digital Dollars Ledger (USDT)"))

    html_content = f"""<!DOCTYPE html>
<html lang="es" class="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
  <title>Comprobante Oficial Criptográfico · BeloBridge ({tx_id_esc})</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <style>
    .glass {{
      background: rgba(22, 22, 30, 0.90);
      backdrop-filter: blur(16px);
      border: 1px solid rgba(255, 255, 255, 0.1);
    }}
    @media print {{
      body {{ background: #ffffff !important; color: #111827 !important; }}
      .glass {{ background: #ffffff !important; border: 1px solid #e5e7eb !important; box-shadow: none !important; }}
      .no-print {{ display: none !important; }}
      .text-slate-400 {{ color: #6b7280 !important; }}
      .text-slate-200, .text-white {{ color: #111827 !important; }}
      .text-emerald-400 {{ color: #059669 !important; }}
      .text-purple-300 {{ color: #6d28d9 !important; }}
      .bg-white\\/5, .bg-black\\/30 {{ background: #f3f4f6 !important; border: 1px solid #e5e7eb !important; }}
    }}
  </style>
</head>
<body class="bg-[#0B0B0E] text-slate-100 min-h-[100dvh] flex items-center justify-center p-3 sm:p-6 font-sans">
  <div class="max-w-lg w-full glass rounded-3xl p-6 sm:p-8 shadow-2xl relative overflow-hidden border border-white/10 my-4">
    <div class="absolute -right-10 -top-10 w-40 h-40 bg-purple-600/25 rounded-full blur-3xl pointer-events-none no-print"></div>
    <div class="absolute -left-10 -bottom-10 w-40 h-40 bg-emerald-500/25 rounded-full blur-3xl pointer-events-none no-print"></div>

    <!-- Header Recibo -->
    <div class="flex items-center justify-between pb-4 border-b border-white/10">
      <div class="flex items-center gap-2.5">
        <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-purple-600 to-emerald-400 flex items-center justify-center font-bold text-white text-base shadow-lg shadow-purple-500/20">
          <i class="fa-solid fa-bolt"></i>
        </div>
        <div>
          <h1 class="font-bold text-base tracking-tight text-white">BeloBridge</h1>
          <p class="text-[10px] text-slate-400">Comprobante Criptográfico Oficial · SHA-256</p>
        </div>
      </div>
      <span class="inline-flex items-center gap-1.5 text-[10px] font-bold uppercase px-3 py-1 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
        <i class="fa-solid fa-circle-check text-[10px]"></i> Verificado en Ledger
      </span>
    </div>

    <!-- Monto Principal -->
    <div class="text-center py-6 border-b border-white/5 space-y-1">
      <p class="text-xs text-slate-400 font-medium">Acreditación Instantánea Transfronteriza</p>
      <h2 class="text-3xl sm:text-4xl font-extrabold text-transparent bg-clip-text bg-gradient-to-r from-emerald-400 to-teal-300">{amount_recv_esc}</h2>
      <p class="text-xs text-slate-300 pt-1">Monto Enviado: <span class="font-semibold text-white">{amount_sent_esc}</span> <span class="text-[11px] text-slate-400">({funding_debited_esc})</span></p>
    </div>

    <!-- Detalles de Auditoría -->
    <div class="py-4 space-y-2.5 text-xs">
      <div class="flex justify-between items-center flex-wrap gap-1">
        <span class="text-slate-400">ID de Transacción:</span>
        <div class="flex items-center gap-1.5">
          <span class="font-mono text-purple-300 font-semibold bg-white/5 px-2 py-0.5 rounded border border-white/10">{tx_id_esc}</span>
          <button onclick="copyText('{tx_id_esc}', this)" title="Copiar ID" class="text-slate-400 hover:text-white transition p-1 no-print">
            <i class="fa-regular fa-copy"></i>
          </button>
        </div>
      </div>

      <div class="flex justify-between">
        <span class="text-slate-400">Fecha y Hora:</span>
        <span class="text-slate-200">{timestamp_esc}</span>
      </div>

      <div class="flex justify-between">
        <span class="text-slate-400">Remitente:</span>
        <span class="text-slate-200 font-mono">{sender_esc} <span class="text-slate-400 text-[11px]">({sender_country_esc})</span></span>
      </div>

      <div class="flex justify-between">
        <span class="text-slate-400">Destinatario:</span>
        <span class="text-emerald-400 font-mono font-semibold">{recipient_esc} <span class="text-slate-400 text-[11px]">({recipient_country_esc})</span></span>
      </div>

      <div class="flex justify-between">
        <span class="text-slate-400">Riel de Liquidación:</span>
        <span class="text-purple-300 font-medium">{rail_esc}</span>
      </div>

      <div class="flex justify-between">
        <span class="text-slate-400">Tiempo de Acreditación:</span>
        <span class="text-emerald-400 font-medium">&lt; 2 segundos (Liquidación Cero-Fricción)</span>
      </div>

      <!-- Hash Criptográfico SHA-256 -->
      <div class="pt-2">
        <div class="p-2.5 bg-black/40 rounded-xl border border-white/5 space-y-1">
          <div class="flex justify-between items-center text-[10px] text-slate-400">
            <span class="flex items-center gap-1 font-semibold text-slate-300">
              <i class="fa-solid fa-fingerprint text-purple-400"></i> Hash SHA-256 Inmutable:
            </span>
            <button onclick="copyText('{tx_hash_esc}', this)" class="text-purple-300 hover:text-white transition no-print text-[11px] flex items-center gap-1">
              <i class="fa-regular fa-copy"></i> Copiar Hash
            </button>
          </div>
          <p class="font-mono text-[9px] text-slate-400 break-all leading-tight select-all">{tx_hash_esc}</p>
        </div>
      </div>
    </div>

    <!-- Badges de Beneficio Real -->
    <div class="space-y-2 pt-1">
      <div class="p-3 bg-emerald-500/10 border border-emerald-500/20 rounded-xl text-xs space-y-0.5">
        <div class="flex items-center gap-1.5 text-emerald-400 font-bold">
          <i class="fa-solid fa-piggy-bank"></i>
          <span>Ahorro Neto Familiar:</span>
        </div>
        <p class="text-slate-300 text-[11px] pl-5">{savings_esc}</p>
      </div>

      <div class="p-3 bg-purple-500/10 border border-purple-500/20 rounded-xl text-xs space-y-0.5">
        <div class="flex items-center gap-1.5 text-purple-400 font-bold">
          <i class="fa-solid fa-shield-halved"></i>
          <span>Escudo Anti-Devaluación Activo:</span>
        </div>
        <p class="text-slate-300 text-[11px] pl-5">{inflation_esc}</p>
      </div>
    </div>

    <!-- Acciones -->
    <div class="pt-6 flex gap-2.5 flex-wrap no-print">
      <button onclick="window.print()" class="flex-1 min-w-[120px] bg-white/10 hover:bg-white/15 py-2.5 rounded-xl text-xs font-semibold text-white transition flex items-center justify-center gap-1.5 border border-white/10">
        <i class="fa-solid fa-print"></i>
        <span>Imprimir / PDF</span>
      </button>

      <a href="/receipt/{tx_id_esc}/json" download class="flex-1 min-w-[120px] bg-white/10 hover:bg-white/15 py-2.5 rounded-xl text-xs font-semibold text-purple-300 transition flex items-center justify-center gap-1.5 border border-purple-500/20">
        <i class="fa-solid fa-file-code"></i>
        <span>Descargar JSON</span>
      </a>

      <a href="/" class="w-full bg-gradient-to-r from-purple-600 to-emerald-500 hover:from-purple-500 hover:to-emerald-400 py-2.5 rounded-xl text-xs font-semibold text-white transition flex items-center justify-center gap-1.5 shadow-lg shadow-purple-500/20">
        <i class="fa-solid fa-arrow-left"></i>
        <span>Volver a la Terminal Demo</span>
      </a>
    </div>
  </div>

  <script>
    function copyText(text, btn) {{
      navigator.clipboard.writeText(text).then(() => {{
        const original = btn.innerHTML;
        btn.innerHTML = '<i class="fa-solid fa-check text-emerald-400"></i> Copiado';
        setTimeout(() => {{ btn.innerHTML = original; }}, 2000);
      }}).catch(() => {{
        alert('Copiado: ' + text);
      }});
    }}
  </script>
</body>
</html>"""
    return HTMLResponse(content=html_content)

# Frontend Static Files
frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

def _no_cache_html(path: Path):
    if path.exists():
        return FileResponse(
            str(path),
            headers={
                "Cache-Control": "no-cache, no-store, must-revalidate",
                "Pragma": "no-cache",
                "Expires": "0",
            },
        )
    return None


@app.get("/")
def read_index():
    """Landing marketing (Belo Light Trust)."""
    page = _no_cache_html(frontend_dir / "index.html")
    if page:
        return page
    return {"message": "BeloBridge backend running. Frontend index.html not found."}


@app.get("/app")
def read_app():
    """Agente / chat (UI operativa)."""
    page = _no_cache_html(frontend_dir / "app.html")
    if page:
        return page
    # Fallback al index legacy si app.html aún no existe
    page = _no_cache_html(frontend_dir / "index.html")
    if page:
        return page
    return {"message": "BeloBridge app UI not found."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8050, reload=True)
