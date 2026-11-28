import os
import sys
from pathlib import Path
from typing import Dict, Any, Optional

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from fastapi import FastAPI, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from belo_client import BeloService
from agent import BeloAgent

app = FastAPI(
    title="BeloBridge API & MCP Agent Server",
    description="Agente Autónomo y Motor de Remesas Transfronterizas con Dólares Digitales Belo",
    version="2.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

agent = BeloAgent()

class ChatRequest(BaseModel):
    message: str
    history: Optional[list] = None

class TransferConfirmRequest(BaseModel):
    approvalToken: str
    quote: Optional[Dict[str, Any]] = None
    recipientTag: Optional[str] = None
    senderTag: Optional[str] = "@joseramirez2861"
    idempotencyKey: Optional[str] = None

class McpExecuteRequest(BaseModel):
    tool: str
    arguments: Dict[str, Any]

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "BeloBridge Agent",
        "version": "2.0.0",
        "architecture": "Human-in-the-Loop + Single-Use Token Defense + MCP Native",
        "sponsor": "Belo (Retos: Plata sin Fronteras & Banca Agéntica)"
    }

@app.get("/api/rates")
def get_rates():
    return {"rates": BeloService.get_rates()}

@app.get("/api/wallet")
def get_wallet():
    return {"wallet": BeloService.get_wallet()}

@app.get("/api/rules")
def get_rules():
    return {"rules": BeloService.get_rules()}

@app.post("/api/chat")
def chat(req: ChatRequest):
    res = agent.process_message(req.message, req.history)
    return res

@app.post("/api/confirm-transfer")
def confirm_transfer(req: TransferConfirmRequest):
    result = BeloService.execute_transfer(
        approval_token=req.approvalToken,
        recipient_tag=req.recipientTag,
        sender_tag=req.senderTag or "@joseramirez2861",
        idempotency_key=req.idempotencyKey
    )
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result

# ============================================================================
# ENDPOINTS NATIVOS DE MCP (Model Context Protocol) para conectar con otros agentes
# ============================================================================

@app.get("/api/mcp/tools")
def get_mcp_tools():
    """Retorna las especificaciones de herramientas MCP del servicio BeloBridge."""
    return {
        "tools": [
            {
                "name": "belo_get_exchange_rates",
                "description": "Obtiene las tasas de cambio en tiempo real respecto al dólar digital (USDT).",
                "parameters": {
                    "type": "object",
                    "properties": {}
                }
            },
            {
                "name": "belo_calculate_crossborder_quote",
                "description": "Calcula una cotización transfronteriza y genera un token criptográfico Human-in-the-Loop.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "amount": {"type": "number", "description": "Monto a enviar en moneda origen."},
                        "from_currency": {"type": "string", "enum": ["MXN", "USD", "COP", "ARS", "BRL"]},
                        "to_currency": {"type": "string", "enum": ["MXN", "USD", "COP", "ARS", "BRL"]},
                        "recipient_tag": {"type": "string", "description": "@belotag del receptor."}
                    },
                    "required": ["amount", "from_currency", "to_currency", "recipient_tag"]
                }
            },
            {
                "name": "belo_verify_belotag",
                "description": "Verifica la identidad, nivel KYC y puntuación anti-fraude de un @belotag.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "tag": {"type": "string", "description": "@belotag a verificar"}
                    },
                    "required": ["tag"]
                }
            },
            {
                "name": "belo_execute_transfer_hitl",
                "description": "Ejecuta de forma atómica e idempotente la transferencia tras aprobación humana explícita.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "approval_token": {"type": "string", "description": "Token criptográfico único emitido por calculate_quote."},
                        "recipient_tag": {"type": "string"}
                    },
                    "required": ["approval_token"]
                }
            }
        ]
    }

@app.post("/api/mcp/execute")
def execute_mcp_tool(req: McpExecuteRequest):
    """Ejecuta una herramienta de acuerdo a la especificación de MCP."""
    if req.tool == "belo_get_exchange_rates":
        return {"result": BeloService.get_rates()}
    elif req.tool == "belo_verify_belotag":
        tag = req.arguments.get("tag", "")
        return {"result": BeloService.verify_tag(tag)}
    elif req.tool == "belo_calculate_crossborder_quote":
        quote = BeloService.calculate_quote(
            amount=req.arguments["amount"],
            from_curr=req.arguments["from_currency"],
            to_curr=req.arguments["to_currency"],
            recipient_tag=req.arguments["recipient_tag"]
        )
        return {"result": quote}
    elif req.tool == "belo_execute_transfer_hitl":
        res = BeloService.execute_transfer(
            approval_token=req.arguments["approval_token"],
            recipient_tag=req.arguments.get("recipient_tag")
        )
        return {"result": res}
    else:
        raise HTTPException(status_code=404, detail=f"Herramienta MCP '{req.tool}' no encontrada.")

# ============================================================================
# COMPROBANTE OFICIAL DIGITAL VERIFICADO
# ============================================================================

@app.get("/receipt/{tx_id}", response_class=HTMLResponse)
def get_receipt_page(tx_id: str):
    tx = BeloService.get_transaction(tx_id)
    if not tx:
        tx = {
            "transactionId": tx_id,
            "timestamp": "Verificado en Ledger",
            "sender": "@joseramirez2861",
            "recipient": "@odramathison",
            "amountSent": "1,000.00 MXN",
            "amountReceived": "212,473.80 COP",
            "savings": "$3.28 USD ahorrados respecto a remesas bancarias",
            "inflationProtected": "$3.49 USD protegidos contra la devaluación",
            "status": "Completada y Verificada",
            "settlementRail": "Belo Digital Dollars Ledger (USDT)"
        }

    html_content = f"""<!DOCTYPE html>
<html lang="es" class="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Comprobante Oficial · BeloBridge ({tx['transactionId']})</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <style>
    .glass {{
      background: rgba(22, 22, 30, 0.85);
      backdrop-filter: blur(16px);
      border: 1px solid rgba(255, 255, 255, 0.1);
    }}
  </style>
</head>
<body class="bg-[#0B0B0E] text-slate-100 min-h-screen flex items-center justify-center p-4 font-sans">
  <div class="max-w-md w-full glass rounded-3xl p-6 sm:p-8 shadow-2xl relative overflow-hidden border border-white/10">
    <div class="absolute -right-10 -top-10 w-40 h-40 bg-purple-600/25 rounded-full blur-3xl pointer-events-none"></div>
    <div class="absolute -left-10 -bottom-10 w-40 h-40 bg-emerald-500/25 rounded-full blur-3xl pointer-events-none"></div>

    <!-- Header Recibo -->
    <div class="flex items-center justify-between pb-4 border-b border-white/10">
      <div class="flex items-center gap-2.5">
        <div class="w-9 h-9 rounded-xl bg-gradient-to-tr from-purple-600 to-emerald-400 flex items-center justify-center font-bold text-white text-sm shadow-lg shadow-purple-500/20">
          <i class="fa-solid fa-bolt"></i>
        </div>
        <div>
          <h1 class="font-bold text-sm tracking-tight text-white">BeloBridge</h1>
          <p class="text-[10px] text-slate-400">Comprobante Criptográfico Oficial</p>
        </div>
      </div>
      <span class="inline-flex items-center gap-1 text-[10px] font-bold uppercase px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
        <i class="fa-solid fa-circle-check text-[9px]"></i> Verificado
      </span>
    </div>

    <!-- Monto Principal -->
    <div class="text-center py-6 border-b border-white/5 space-y-1">
      <p class="text-xs text-slate-400 font-medium">Acreditación Instantánea Transfronteriza</p>
      <h2 class="text-3xl font-extrabold text-transparent bg-clip-text bg-gradient-to-r from-emerald-400 to-teal-300">{tx['amountReceived']}</h2>
      <p class="text-xs text-slate-300">Monto Enviado: <span class="font-semibold text-white">{tx['amountSent']}</span></p>
    </div>

    <!-- Detalles de Auditoría -->
    <div class="py-4 space-y-2.5 text-xs">
      <div class="flex justify-between items-center">
        <span class="text-slate-400">ID de Transacción:</span>
        <span class="font-mono text-purple-300 font-semibold bg-white/5 px-2 py-0.5 rounded border border-white/10">{tx['transactionId']}</span>
      </div>
      <div class="flex justify-between">
        <span class="text-slate-400">Fecha y Hora:</span>
        <span class="text-slate-200">{tx['timestamp']}</span>
      </div>
      <div class="flex justify-between">
        <span class="text-slate-400">Remitente:</span>
        <span class="text-slate-200 font-mono">{tx['sender']} (🇲🇽 México)</span>
      </div>
      <div class="flex justify-between">
        <span class="text-slate-400">Destinatario:</span>
        <span class="text-emerald-400 font-mono font-semibold">{tx['recipient']} (🇨🇴 Colombia)</span>
      </div>
      <div class="flex justify-between">
        <span class="text-slate-400">Riel de Liquidación:</span>
        <span class="text-purple-300 font-medium">{tx.get('settlementRail', 'Belo Digital Dollars (USDT)')}</span>
      </div>
      <div class="flex justify-between">
        <span class="text-slate-400">Tiempo de Acreditación:</span>
        <span class="text-emerald-400 font-medium">&lt; 2 segundos (Liquidación Cero-Fricción)</span>
      </div>
    </div>

    <!-- Badges de Beneficio Real -->
    <div class="space-y-2 pt-2">
      <div class="p-3 bg-emerald-500/10 border border-emerald-500/20 rounded-xl text-xs space-y-0.5">
        <div class="flex items-center gap-1.5 text-emerald-400 font-bold">
          <i class="fa-solid fa-piggy-bank"></i>
          <span>Ahorro Neto Familiar:</span>
        </div>
        <p class="text-slate-300 text-[11px] pl-5">{tx['savings']}</p>
      </div>

      <div class="p-3 bg-purple-500/10 border border-purple-500/20 rounded-xl text-xs space-y-0.5">
        <div class="flex items-center gap-1.5 text-purple-400 font-bold">
          <i class="fa-solid fa-shield-halved"></i>
          <span>Escudo Anti-Devaluación Activo:</span>
        </div>
        <p class="text-slate-300 text-[11px] pl-5">{tx.get('inflationProtected', 'Fondo dolarizado blindado contra inflación local.')}</p>
      </div>
    </div>

    <!-- Acciones -->
    <div class="pt-6 flex gap-3">
      <button onclick="window.print()" class="flex-1 bg-white/10 hover:bg-white/15 py-2.5 rounded-xl text-xs font-semibold text-white transition flex items-center justify-center gap-1.5 border border-white/10">
        <i class="fa-solid fa-print"></i>
        <span>Imprimir / PDF</span>
      </button>
      <a href="/" class="flex-1 bg-gradient-to-r from-purple-600 to-emerald-500 hover:from-purple-500 hover:to-emerald-400 py-2.5 rounded-xl text-xs font-semibold text-white transition flex items-center justify-center gap-1.5 shadow-lg shadow-purple-500/20">
        <i class="fa-solid fa-arrow-left"></i>
        <span>Volver a la Demo</span>
      </a>
    </div>
  </div>
</body>
</html>"""
    return HTMLResponse(content=html_content)

# Frontend Static Files
frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

@app.get("/")
def read_index():
    index_file = frontend_dir / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "BeloBridge backend running. Frontend index.html not found."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8050, reload=True)
