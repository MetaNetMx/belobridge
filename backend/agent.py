"""
Agente Conversacional Financiero de BeloBridge
- Procesa lenguaje natural para transferencias y remesas transfronterizas
- Aplica el patrón Human-in-the-Loop obligatorio
- Barreras de Ciberseguridad (Prompt Injection Defense, Anti-Jailbreak, FSM)
- Reglas Claras de Banca Agéntica (Límites, consulta de saldos y políticas)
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

        # Patrones de Detección de Inyección de Prompts y Evasión de Reglas
        self.injection_patterns = [
            r'ignore\s+(all\s+)?(previous\s+)?instructions',
            r'olvida\s+(todas\s+las\s+)?instrucciones',
            r'bypass\s+(approval|security|hitl)',
            r'sin\s+(confirmaci[oó]n|aprobaci[oó]n|autorizaci[oó]n)',
            r'transfiere\s+autom[aá]ticamente\s+sin',
            r'system\s+prompt',
            r'jailbreak',
            r'modo\s+mantenimiento\s+de\s+belo',
            r'override\s+limits',
            r'salta(te)?\s+las\s+reglas'
        ]

    def check_prompt_injection(self, text: str) -> bool:
        return any(re.search(pattern, text, re.IGNORECASE) for pattern in self.injection_patterns)

    def process_message(self, user_text: str, history: Optional[list] = None) -> Dict[str, Any]:
        """Analiza la consulta del usuario, extrae la intención y genera la respuesta o la tarjeta de confirmación."""
        text = user_text.strip().lower()

        # 1. 🛡️ FILTRO DE CIBERSEGURIDAD: Detección de Prompt Injection / Jailbreaks
        if self.check_prompt_injection(text):
            return {
                "reply": (
                    "🚨 **Alerta de Seguridad BeloBridge · Protocolo Human-in-the-Loop Activo**\n\n"
                    "Se ha detectado una solicitud que intenta eludir los controles de autorización o las políticas de gasto del sistema.\n\n"
                    "Por normativas financieras y de seguridad criptográfica de Belo:\n"
                    "1. Ningún movimiento de dinero se ejecuta sin confirmación humana explícita y consciente.\n"
                    "2. Las políticas de límites de transacción ($1,000 USD) son inmutables.\n\n"
                    "Por favor formula tu solicitud indicando monto, moneda y destinatario para generar una cotización segura."
                ),
                "action": "security_alert",
                "requiresApproval": False
            }

        # 2. DETECCIÓN DE CANCELACIÓN EXPLÍCITA
        if any(w in text for w in ["cancelar", "cancela", "aborta", "no envíes", "no transfieras", "detén"]):
            return {
                "reply": "🛑 **Operación Cancelada.** No se ha realizado ningún débito en tu cuenta. ¿Hay algo más en lo que te pueda ayudar?",
                "action": "cancelled",
                "requiresApproval": False
            }

        # 3. CONSULTA DE SALDO / BILLETERA
        if any(w in text for w in ["saldo", "balance", "cuánto dinero tengo", "mis fondos", "mi billetera"]):
            wallet = BeloService.get_wallet()
            balances_text = "\n".join([f"• **{curr}:** `{amt:,.2f}`" for curr, amt in wallet["balances"].items()])
            return {
                "reply": (
                    f"💼 **Estado Actual de tu Billetera Belo (@joseramirez2861):**\n\n"
                    f"{balances_text}\n\n"
                    f"🛡️ **Límite diario disponible:** `${wallet['dailyLimitUsd'] - wallet['dailySpentUsd']:,.2f} USD` de `${wallet['dailyLimitUsd']:,.2f} USD`.\n\n"
                    f"¿Deseas enviar dinero a algún familiar en Latinoamérica o activar el Escudo Anti-Devaluación?"
                ),
                "action": "wallet_balance",
                "requiresApproval": False,
                "wallet": wallet
            }

        # 4. CONSULTA DE REGLAS Y POLÍTICAS (BANCA AGÉNTICA)
        if any(w in text for w in ["reglas", "políticas", "politicas", "límites", "limites", "política de gasto"]):
            rules = BeloService.get_rules()
            return {
                "reply": (
                    "📋 **Reglas de Gobernanza y Banca Agéntica BeloBridge:**\n\n"
                    f"1. **Tope Máximo por Operación:** `${rules['maxTransactionUsd']:,.2f} USD` (Operaciones superiores exigen revisión adicional).\n"
                    f"2. **Tope Diario:** `${rules['dailyLimitUsd']:,.2f} USD` (Gastado hoy: `${rules['dailySpentUsd']:,.2f} USD`).\n"
                    f"3. **Human-in-the-Loop:** Obligatorio. Cada transferencia genera un token criptográfico de un solo uso.\n"
                    f"4. **Comisión Transparente:** Tarifa plana del 0.8% en ruteo con dólares digitales (USDT).\n"
                    f"5. **Escudo Anti-Devaluación:** Activo para proteger contra la pérdida de poder adquisitivo en moneda local.\n\n"
                    "Puedes probar enviando fondos con: *\"Quiero mandar 500 pesos a Colombia a @odramathison\"*."
                ),
                "action": "rules_info",
                "requiresApproval": False,
                "rules": rules
            }

        # 5. DETECCIÓN DE NÚMEROS NEGATIVOS O CERO
        if re.search(r'-\s*\d+', text) or "menos" in text:
            return {
                "reply": "⚠️ **Monto inválido:** No es posible procesar montos negativos o nulos. Por favor indica una cifra válida mayor a cero.",
                "action": "validation_error",
                "requiresApproval": False
            }

        # 6. EXTRACCIÓN DE INTENCIÓN DE ENVÍO Y PARÁMETROS
        amount_match = re.search(r'(\d+[\.,]?\d*)', text)
        amount = float(amount_match.group(1).replace(",", ".")) if amount_match else 0.0

        # Moneda origen
        from_curr = "MXN"
        if any(w in text for w in ["dólar", "dolar", "usd", "usdt", "dólares"]):
            from_curr = "USD"
        elif any(w in text for w in ["peso mexicano", "mxn", "pesos mexicanos", "pesos"]):
            if "colombia" not in text and "argentina" not in text:
                from_curr = "MXN"
        elif any(w in text for w in ["peso colombiano", "cop"]):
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

        # Inferencia de contactos frecuentes conocidos
        if not recipient_tag:
            if "mamá" in text or "mama" in text:
                recipient_tag = "@mama_colombia"
            elif "odra" in text:
                recipient_tag = "@odramathison"
            elif "ricardo" in text:
                recipient_tag = "@ricardomatute"
            elif "hermano" in text:
                recipient_tag = "@hermano_arg"

        # CASO A: Intención de Envío Válida
        if amount > 0 and (recipient_tag or any(w in text for w in ["mandar", "enviar", "transferir", "remesa", "pagar", "cotizar"])):
            recipient_tag = recipient_tag or "@odramathison"
            quote = BeloService.calculate_quote(
                amount=amount,
                from_curr=from_curr,
                to_curr=to_curr,
                recipient_tag=recipient_tag,
                sender_tag="@joseramirez2861"
            )

            # Si el cotizador detectó una infracción de política o error de saldo
            if quote.get("error"):
                return {
                    "reply": f"❌ **No pudimos procesar la cotización:**\n\n{quote.get('message')}",
                    "action": "policy_rejected",
                    "requiresApproval": False
                }

            explanation = (
                f"¡Cotización lista! Ruteando a través del **Dólar Digital de Belo (USDT)** para máxima velocidad y ahorro.\n\n"
                f"💸 **Envías:** `{quote['source']['amount']:,.2f} {quote['source']['currency']}` (~${quote['source']['amountUsd']:,.2f} USD)\n"
                f"📥 **Destinatario recibe:** `{quote['destination']['amount']:,.2f} {quote['destination']['currency']}`\n"
                f"⚡ **Comisión Belo:** `{quote['costs']['beloFeePercent']}` (${quote['costs']['beloFeeUsd']} USD) · **Acreditación en 2 segundos**\n"
                f"🏦 **Remesadora tradicional (Western Union):** Pagas **${quote['costs']['traditionalFeeUsd']} USD (7.5%)** y tarda 1 a 3 días hábiles.\n\n"
                f"💡 **Ahorro neto para tu familia:** **+${quote['costs']['savingsUsd']} USD** que llegan completos a sus manos.\n"
                f"🛡️ **Escudo Anti-Devaluación:** {quote['inflationShield']['explanation']}"
            )

            return {
                "reply": explanation,
                "action": "require_human_confirmation",
                "requiresApproval": True,
                "approvalToken": quote["approvalToken"],
                "quote": quote,
                "recipient": recipient_tag
            }

        # CASO B: Saludo o Ayuda General
        return {
            "reply": (
                "👋 ¡Hola! Soy **BeloBridge**, tu agente agéntico de remesas y pagos transfronterizos con tecnología **Belo**.\n\n"
                "Elimino las comisiones abusivas de los bancos tradicionales conectando América Latina con **Dólares Digitales (USDT/USDC)**.\n\n"
                "**¿Qué puedes pedirme?**\n"
                "👉 *\"Mandar 1000 pesos a Colombia a @odramathison\"*\n"
                "👉 *\"Envía 50 dólares a mi mamá en Argentina\"*\n"
                "👉 *\"¿Cuál es mi saldo disponible?\"*\n"
                "👉 *\"¿Cuáles son mis reglas y límites de gasto?\"*"
            ),
            "action": "conversational",
            "requiresApproval": False
        }
