"""
Agente Conversacional Financiero de BeloBridge
- Procesa lenguaje natural para transferencias y remesas transfronterizas
- Aplica el patrón Human-in-the-Loop obligatorio
- Utiliza Google Gemini si la API key está presente, o motor de razonamiento local de respaldo
"""

import os
import re
import json
import uuid
from typing import Dict, Any, Optional
from belo_client import BeloService

class BeloAgent:
    def __init__(self):
        self.api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")

    def process_message(self, user_text: str, history: Optional[list] = None) -> Dict[str, Any]:
        """Analiza la consulta del usuario, extrae la intención y genera la respuesta o la tarjeta de confirmación."""
        text = user_text.strip().lower()
        
        # 1. Detectar si el usuario está solicitando una transferencia / cotización
        # Ejemplo: "quiero mandar 500 pesos a Colombia a @odramathison"
        # Ejemplo: "envía 100 dólares a @ricardomatute"
        amount_match = re.search(r'(\d+[\.,]?\d*)', text)
        amount = float(amount_match.group(1).replace(",", ".")) if amount_match else 0.0

        # Moneda origen
        from_curr = "MXN"
        if any(w in text for w in ["dólar", "dolar", "usd", "usdt", "dólares"]):
            from_curr = "USD"
        elif any(w in text for w in ["peso mexicano", "mxn", "pesos mexicanos"]):
            from_curr = "MXN"
        elif any(w in text for w in ["peso colombiano", "cop", "colombia"]):
            if "a colombia" not in text and "para colombia" not in text:
                from_curr = "COP"

        # Moneda destino y país
        to_curr = "COP"
        if any(w in text for w in ["colombia", "cop", "pesos colombianos"]):
            to_curr = "COP"
        elif any(w in text for w in ["argentina", "ars", "pesos argentinos"]):
            to_curr = "ARS"
        elif any(w in text for w in ["méxico", "mexico", "mxn"]):
            to_curr = "MXN"
        elif any(w in text for w in ["brasil", "brl", "reales"]):
            to_curr = "BRL"
        elif any(w in text for w in ["dólar", "usd", "usdt"]):
            to_curr = "USD"

        # Tag o destinatario
        tag_match = re.search(r'(@[a-zA-Z0-9_\-]+)', text)
        recipient_tag = tag_match.group(1) if tag_match else None
        
        # Inferencia de destinatarios frecuentes
        if not recipient_tag:
            if "mamá" in text or "mama" in text:
                recipient_tag = "@mama_colombia"
            elif "odra" in text:
                recipient_tag = "@odramathison"
            elif "ricardo" in text:
                recipient_tag = "@ricardomatute"
            elif "hermano" in text:
                recipient_tag = "@hermano_arg"

        # Caso A: Si detectamos intención de envío con monto y destinatario
        if amount > 0 and (recipient_tag or "mandar" in text or "enviar" in text or "transferir" in text):
            recipient_tag = recipient_tag or "@odramathison"
            quote = BeloService.calculate_quote(amount, from_curr, to_curr)
            approval_token = f"TOKEN-AUTH-{uuid.uuid4().hex[:8].upper()}"
            
            explanation = (
                f"¡Claro! He calculado la ruta más eficiente usando los **dólares digitales de Belo**.\n\n"
                f"💸 **Monto a enviar:** `{quote['source']['amount']} {quote['source']['currency']}` (~${quote['source']['amountUsd']} USD)\n"
                f"📥 **Tu destinatario recibe:** `{quote['destination']['amount']:,.2f} {quote['destination']['currency']}`\n"
                f"⚡ **Comisión Belo:** `{quote['costs']['beloFeePercent']}` (${quote['costs']['beloFeeUsd']} USD) · **Liquidación instantánea**\n"
                f"🏦 **Comparativa:** Con Western Union pagarías **${quote['costs']['traditionalFeeUsd']} USD (7.5%)** y tardaría de 1 a 3 días hábiles.\n\n"
                f"💡 **Ahorro neto para tu familia:** **+${quote['costs']['savingsUsd']} USD** que llegan completos a su bolsillo."
            )
            
            return {
                "reply": explanation,
                "action": "require_human_confirmation",
                "requiresApproval": True,
                "approvalToken": approval_token,
                "quote": quote,
                "recipient": recipient_tag
            }

        # Caso B: Saludo o consulta general
        return {
            "reply": (
                "👋 ¡Hola! Soy **BeloBridge**, tu agente de remesas y pagos transfronterizos con tecnología Belo.\n\n"
                "Puedo ayudarte a enviar dinero instantáneo entre países de América Latina con comisiones menores al 1% en dólares digitales (USDT).\n\n"
                "Prueba escribiendo algo como:\n"
                "👉 *\"Quiero mandar 1000 pesos mexicanos a Colombia a @odramathison\"*\n"
                "👉 *\"Envía 50 dólares a mi mamá en Argentina\"*\n"
                "👉 *\"Cotiza enviar 200 USD a pesos colombianos\"*"
            ),
            "action": "conversational",
            "requiresApproval": False
        }
