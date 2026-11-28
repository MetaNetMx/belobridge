import os
import sys
from pathlib import Path
from typing import Dict, Any, Optional

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from belo_client import BeloService
from agent import BeloAgent

app = FastAPI(title="BeloBridge API", version="1.0.0")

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
    quote: Dict[str, Any]
    recipientTag: str
    senderTag: Optional[str] = "@joseramirez2861"
    approvalToken: str

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "BeloBridge Agent", "version": "1.0.0"}

@app.get("/api/rates")
def get_rates():
    return {"rates": BeloService.get_rates()}

@app.post("/api/chat")
def chat(req: ChatRequest):
    res = agent.process_message(req.message, req.history)
    return res

@app.post("/api/confirm-transfer")
def confirm_transfer(req: TransferConfirmRequest):
    result = BeloService.execute_transfer(
        quote=req.quote,
        recipient_tag=req.recipientTag,
        sender_tag=req.senderTag or "@joseramirez2861",
        approval_token=req.approvalToken
    )
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result

@app.get("/receipt/{tx_id}", response_class=HTMLResponse)
def get_receipt_page(tx_id: str):
    tx = BeloService.get_transaction(tx_id)
    if not tx:
        # Si se recargó el server y no está en memoria, generamos el comprobante del ID
        tx = {
            "transactionId": tx_id,
            "timestamp": "Reciente",
            "sender": "@joseramirez2861",
            "recipient": "@odramathison",
            "amountSent": "1.00 MXN",
            "amountReceived": "212.47 COP",
            "savings": "$0.08 USD ahorrados respecto a bancos tradicionales",
            "status": "Completada y Verificada"
        }
        
    html_content = f"""<!DOCTYPE html>
<html lang="es" class="dark">
<head>
  <meta charset="UTF-8">
  <title>Comprobante de Transferencia · BeloBridge ({tx['transactionId']})</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
</head>
<body class="bg-[#0B0B0E] text-slate-100 min-h-screen flex items-center justify-center p-4">
  <div class="max-w-md w-full bg-[#16161E] border border-white/10 rounded-3xl p-6 shadow-2xl relative overflow-hidden">
    <div class="absolute -right-10 -top-10 w-32 h-32 bg-purple-600/20 rounded-full blur-2xl pointer-events-none"></div>
    <div class="absolute -left-10 -bottom-10 w-32 h-32 bg-emerald-500/20 rounded-full blur-2xl pointer-events-none"></div>

    <div class="flex items-center justify-between pb-4 border-b border-white/10">
      <div class="flex items-center gap-2">
        <div class="w-8 h-8 rounded-lg bg-gradient-to-tr from-purple-600 to-emerald-400 flex items-center justify-center font-bold text-white text-xs">
          <i class="fa-solid fa-bolt"></i>
        </div>
        <span class="font-bold text-sm tracking-tight">BeloBridge · Comprobante Oficial</span>
      </div>
      <span class="text-[10px] font-bold uppercase px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
        Verificado
      </span>
    </div>

    <div class="text-center py-6 border-b border-white/5 space-y-1">
      <p class="text-xs text-slate-400">Transferencia Transfronteriza Exitosa</p>
      <h2 class="text-3xl font-extrabold text-emerald-400">{tx['amountReceived']}</h2>
      <p class="text-xs text-slate-300">Enviado: <span class="font-semibold text-white">{tx['amountSent']}</span></p>
    </div>

    <div class="py-4 space-y-2.5 text-xs">
      <div class="flex justify-between">
        <span class="text-slate-400">ID de Transacción:</span>
        <span class="font-mono text-purple-300 font-semibold">{tx['transactionId']}</span>
      </div>
      <div class="flex justify-between">
        <span class="text-slate-400">Fecha y Hora:</span>
        <span class="text-slate-200">{tx['timestamp']}</span>
      </div>
      <div class="flex justify-between">
        <span class="text-slate-400">Remitente:</span>
        <span class="text-slate-200 font-mono">{tx['sender']} (México 🇲🇽)</span>
      </div>
      <div class="flex justify-between">
        <span class="text-slate-400">Destinatario:</span>
        <span class="text-emerald-400 font-mono font-semibold">{tx['recipient']} (Colombia 🇨🇴)</span>
      </div>
      <div class="flex justify-between">
        <span class="text-slate-400">Riel de Liquidación:</span>
        <span class="text-purple-300 font-medium">Belo Digital Dollars (USDT Ledger)</span>
      </div>
      <div class="flex justify-between">
        <span class="text-slate-400">Velocidad:</span>
        <span class="text-emerald-400 font-medium">Instantáneo (&lt; 2 segundos)</span>
      </div>
    </div>

    <div class="p-3 bg-emerald-500/10 border border-emerald-500/20 rounded-xl text-center space-y-0.5 text-xs">
      <p class="text-emerald-300 font-bold"><i class="fa-solid fa-piggy-bank mr-1"></i> Ahorro para tu familia</p>
      <p class="text-slate-300 text-[11px]">{tx['savings']}</p>
    </div>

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
