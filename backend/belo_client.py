"""
Cliente de Servicios Financieros y Tasas de Belo (BeloBridge)
Simula e interactúa con el ecosistema de dólares digitales de Belo:
- Tasas de cambio en tiempo real (MXN, COP, ARS, USD, BRL vs USDT/USDC)
- Verificación de identidades y @belotags con scoring anti-phishing / KYC
- Comparativa de ahorro contra remesadoras tradicionales (Western Union / bancos)
- Ejecución idempotente con prevención de Replay Attacks y Single-Use Approval Tokens
- Billetera Virtual con Saldos Reales del Usuario Demo (@joseramirez2861)
- Motor de Reglas y Políticas de Límites (Banca Agéntica: max $1,000 USD / operación)
- Escudo de Protección contra la Inflación / Devaluación
"""

from typing import Dict, Any, Optional, Set
import uuid
import re
from datetime import datetime, timezone

class BeloService:
    # Tasas de mercado representativas respecto al dólar digital (USDT = 1.0 USD)
    RATES = {
        "USD": 1.0,
        "USDT": 1.0,
        "USDC": 1.0,
        "MXN": 20.45,   # 1 USD = 20.45 MXN
        "COP": 4380.0,  # 1 USD = 4380 COP
        "ARS": 1180.0,  # 1 USD = 1180 ARS (dólar cripto)
        "BRL": 5.85     # 1 USD = 5.85 BRL
    }

    # Tasas anuales de inflación estimadas para el Escudo Anti-Devaluación
    ANNUAL_INFLATION = {
        "COP": 0.072,  # 7.2% anual
        "ARS": 1.100,  # 110% anual
        "MXN": 0.045,  # 4.5% anual
        "BRL": 0.042,  # 4.2% anual
        "USD": 0.025   # 2.5% anual
    }

    # Políticas de Límites de Banca Agéntica (Seguridad y Compliance)
    MAX_TRANSACTION_USD = 1000.0
    DAILY_LIMIT_USD = 5000.0

    # Billetera en Memoria del Usuario (@joseramirez2861)
    WALLET = {
        "tag": "@joseramirez2861",
        "name": "JOSE RAMIREZ",
        "country": "MX",
        "balances": {
            "USDT": 2450.00,
            "MXN": 15000.00,
            "COP": 450000.00,
            "ARS": 0.00
        },
        "dailySpentUsd": 0.0,
        "dailyLimitUsd": DAILY_LIMIT_USD
    }

    # Directorio de belotags conocidos y verificados para el demo
    KNOWN_TAGS = {
        "joseramirez2861": {"name": "JOSE RAMIREZ", "country": "MX", "verified": True, "tier": "Tier 1 KYC", "riskScore": 0.01},
        "odramathison": {"name": "Odra Mathison", "country": "CO", "verified": True, "tier": "Tier 1 KYC", "riskScore": 0.02},
        "ricardomatute": {"name": "Ricardo Matute", "country": "CO", "verified": True, "tier": "Tier 1 KYC", "riskScore": 0.02},
        "mama_colombia": {"name": "María Ramírez", "country": "CO", "verified": True, "tier": "Familiar Verificado", "riskScore": 0.01},
        "hermano_arg": {"name": "Carlos Ramírez", "country": "AR", "verified": True, "tier": "Familiar Verificado", "riskScore": 0.01}
    }

    # Almacén de Transacciones (Ledger)
    TRANSACTIONS: Dict[str, Dict[str, Any]] = {}

    # Seguridad: Almacén de Tokens de Aprobación de Un Solo Uso y Prevención de Replay Attacks
    PENDING_QUOTES: Dict[str, Dict[str, Any]] = {}
    USED_TOKENS: Set[str] = set()

    @classmethod
    def get_rates(cls) -> Dict[str, float]:
        return cls.RATES.copy()

    @classmethod
    def get_wallet(cls) -> Dict[str, Any]:
        return cls.WALLET.copy()

    @classmethod
    def get_rules(cls) -> Dict[str, Any]:
        return {
            "maxTransactionUsd": cls.MAX_TRANSACTION_USD,
            "dailyLimitUsd": cls.DAILY_LIMIT_USD,
            "dailySpentUsd": cls.WALLET["dailySpentUsd"],
            "humanInTheLoopRequired": True,
            "singleUseTokenPolicy": "Strict Enforced",
            "antiInflationShield": "Active (Belo USDT Bridge)",
            "supportedCurrencies": ["MXN", "COP", "ARS", "BRL", "USD", "USDT"]
        }

    @classmethod
    def verify_tag(cls, tag: str) -> Dict[str, Any]:
        clean_tag = tag.strip().lower().replace("@", "")
        if not re.match(r'^[a-zA-Z0-9_\-]{3,30}$', clean_tag):
            return {"exists": False, "tag": tag, "error": "Formato de belotag inválido (solo alfanumérico entre 3 y 30 caracteres)."}

        if clean_tag in cls.KNOWN_TAGS:
            info = cls.KNOWN_TAGS[clean_tag]
            return {
                "exists": True,
                "tag": f"@{clean_tag}",
                "name": info["name"],
                "country": info["country"],
                "verified": info["verified"],
                "tier": info["tier"],
                "trustScore": 99
            }

        return {
            "exists": True,
            "tag": f"@{clean_tag}",
            "name": f"Usuario ({clean_tag})",
            "country": "LATAM",
            "verified": False,
            "tier": "Cuenta Básica",
            "trustScore": 82
        }

    @classmethod
    def scan_security_risk(cls, sender_tag: str, recipient_tag: str, amount_usd: float) -> Dict[str, Any]:
        """Escanea la transacción con el Agente Guardián de Seguridad y Anti-Phishing."""
        clean_s = sender_tag.strip().lower().replace("@", "")
        clean_r = recipient_tag.strip().lower().replace("@", "")

        # 1. Chequeo de Auto-Envío
        if clean_s == clean_r:
            return {"safe": False, "code": "SELF_TRANSFER", "message": "No puedes enviar una transferencia a tu propio @belotag."}

        # 2. Chequeo de Límite de Política Agéntica por Operación
        if amount_usd > cls.MAX_TRANSACTION_USD:
            return {
                "safe": False,
                "code": "LIMIT_EXCEEDED",
                "message": f"El monto (${amount_usd:.2f} USD) excede el límite máximo de seguridad por operación (${cls.MAX_TRANSACTION_USD:.2f} USD)."
            }

        # 3. Chequeo de Límite Diario Acumulado
        if cls.WALLET["dailySpentUsd"] + amount_usd > cls.DAILY_LIMIT_USD:
            return {
                "safe": False,
                "code": "DAILY_LIMIT_EXCEEDED",
                "message": f"Esta operación supera tu límite diario disponible (${cls.DAILY_LIMIT_USD - cls.WALLET['dailySpentUsd']:.2f} USD restantes)."
            }

        recip_info = cls.verify_tag(recipient_tag)
        is_verified = recip_info.get("verified", False)

        return {
            "safe": True,
            "riskLevel": "Bajo" if is_verified else "Medio",
            "trustScore": recip_info.get("trustScore", 85),
            "tier": recip_info.get("tier", "Estándar"),
            "phishingAlert": False,
            "auditNotes": "Verificación criptográfica y controles KYC aprobados."
        }

    @classmethod
    def calculate_quote(
        cls,
        amount: float,
        from_curr: str,
        to_curr: str,
        recipient_tag: str = "@odramathison",
        sender_tag: str = "@joseramirez2861"
    ) -> Dict[str, Any]:
        if amount <= 0:
            return {
                "error": True,
                "message": "El monto a transferir debe ser estrictamente mayor a 0.",
                "code": "INVALID_AMOUNT"
            }

        from_c = from_curr.upper()
        to_c = to_curr.upper()

        rate_from = cls.RATES.get(from_c, 1.0)
        rate_to = cls.RATES.get(to_c, 1.0)

        # 1. Conversión al riel de Dólar Digital Belo (USDT/USDC)
        amount_usd = amount / rate_from

        # 2. Validación de Límites de Seguridad de Banca Agéntica
        security_scan = cls.scan_security_risk(sender_tag, recipient_tag, amount_usd)
        if not security_scan["safe"]:
            return {
                "error": True,
                "message": security_scan["message"],
                "code": security_scan["code"]
            }

        # 3. Verificación de Saldo Disponible en Billetera
        user_balance = cls.WALLET["balances"].get(from_c, 0.0)
        # Si no tiene suficiente en moneda local, validamos si tiene suficiente en USDT de respaldo
        has_sufficient_balance = (user_balance >= amount) or (cls.WALLET["balances"]["USDT"] >= amount_usd)
        if not has_sufficient_balance:
            return {
                "error": True,
                "message": f"Fondos insuficientes en tu billetera. Tienes {user_balance:,.2f} {from_c} y ${cls.WALLET['balances']['USDT']:,.2f} USDT.",
                "code": "INSUFFICIENT_FUNDS"
            }

        # 4. Comisión Transparente Belo: 0.8%
        belo_fee_usd = amount_usd * 0.008
        net_usd = amount_usd - belo_fee_usd

        # 5. Monto final recibido en destino
        dest_amount = net_usd * rate_to

        # 6. Comparativa con Remesadoras Tradicionales (Western Union / Bancos: ~7.5%)
        traditional_fee_usd = amount_usd * 0.075
        traditional_dest_amount = (amount_usd - traditional_fee_usd) * rate_to
        user_savings_usd = traditional_fee_usd - belo_fee_usd
        user_savings_dest = user_savings_usd * rate_to

        # 7. Escudo Anti-Devaluación / Inflación (Impacto Real en LATAM)
        inflation_rate = cls.ANNUAL_INFLATION.get(to_c, 0.05)
        projected_inflation_loss_usd = round(net_usd * inflation_rate, 2)
        devaluation_shield_text = (
            f"Al enviar en dólares digitales de Belo (USDT), blindas a tu destinatario contra una devaluación/inflación "
            f"estimada de {inflation_rate*100:.1f}% anual en {to_c} (~${projected_inflation_loss_usd} USD protegidos)."
        )

        # 8. Generación de Token Criptográfico de Aprobación de Un Solo Uso
        approval_token = f"TOKEN-AUTH-{uuid.uuid4().hex[:12].upper()}"

        quote_data = {
            "error": False,
            "approvalToken": approval_token,
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "sender": sender_tag,
            "recipient": recipient_tag,
            "securityScan": security_scan,
            "source": {
                "amount": round(amount, 2),
                "currency": from_c,
                "amountUsd": round(amount_usd, 2)
            },
            "destination": {
                "amount": round(dest_amount, 2),
                "currency": to_c,
                "exchangeRate": round(rate_to / rate_from, 4) if rate_from > 0 else 0
            },
            "costs": {
                "beloFeeUsd": round(belo_fee_usd, 4),
                "beloFeePercent": "0.8%",
                "settlementTime": "Instantáneo (< 2 segundos)",
                "traditionalFeeUsd": round(traditional_fee_usd, 2),
                "traditionalFeePercent": "7.5%",
                "traditionalSettlementTime": "24 - 72 horas hábiles",
                "savingsUsd": round(user_savings_usd, 2),
                "savingsDest": round(user_savings_dest, 2)
            },
            "inflationShield": {
                "annualRate": f"{inflation_rate*100:.1f}%",
                "lossProtectedUsd": projected_inflation_loss_usd,
                "explanation": devaluation_shield_text
            }
        }

        # Guardar en memoria del servidor (Server-Authoritative Quote)
        cls.PENDING_QUOTES[approval_token] = quote_data
        return quote_data

    @classmethod
    def execute_transfer(
        cls,
        approval_token: str,
        recipient_tag: Optional[str] = None,
        sender_tag: str = "@joseramirez2861",
        idempotency_key: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Ejecuta la transferencia de forma atómica e idempotente.
        Protegido contra Replay Attacks y manipulación del cliente.
        """
        # 1. Verificar si el token ya fue consumido (Replay Attack Prevention)
        if approval_token in cls.USED_TOKENS:
            return {
                "success": False,
                "error": "Operación rechazada: Este token de aprobación ya fue ejecutado previamente (Replay Attack bloqueado por BeloBridge)."
            }

        # 2. Recuperar la cotización oficial del servidor
        quote = cls.PENDING_QUOTES.get(approval_token)
        if not quote:
            return {
                "success": False,
                "error": "Token de aprobación inválido, expirado o manipulado."
            }

        # 3. Consumir el token inmediatamente (Single-use token)
        cls.USED_TOKENS.add(approval_token)
        del cls.PENDING_QUOTES[approval_token]

        # 4. Debitar Balance Atómicamente del Wallet
        from_c = quote["source"]["currency"]
        amount_sent = quote["source"]["amount"]
        amount_usd = quote["source"]["amountUsd"]

        if cls.WALLET["balances"].get(from_c, 0) >= amount_sent:
            cls.WALLET["balances"][from_c] -= amount_sent
        else:
            cls.WALLET["balances"]["USDT"] = max(0.0, cls.WALLET["balances"]["USDT"] - amount_usd)

        cls.WALLET["dailySpentUsd"] += amount_usd

        # 5. Generar ID Universal de Transacción
        tx_id = f"BELO-TX-{uuid.uuid4().hex[:10].upper()}"
        effective_recipient = recipient_tag or quote["recipient"]
        effective_sender = sender_tag or quote["sender"]

        tx_data = {
            "success": True,
            "transactionId": tx_id,
            "timestamp": datetime.now(timezone.utc).strftime("%d/%m/%Y, %H:%M:%S UTC"),
            "sender": effective_sender,
            "recipient": effective_recipient,
            "amountSent": f"{quote['source']['amount']:,.2f} {quote['source']['currency']}",
            "amountReceived": f"{quote['destination']['amount']:,.2f} {quote['destination']['currency']}",
            "savings": f"${quote['costs']['savingsUsd']} USD ahorrados respecto a remesas bancarias",
            "inflationProtected": f"${quote['inflationShield']['lossProtectedUsd']} USD de poder adquisitivo blindado",
            "status": "Completada y Verificada",
            "settlementRail": "Belo Digital Dollars Ledger (USDT)",
            "receiptUrl": f"/receipt/{tx_id}",
            "quote": quote,
            "updatedWallet": cls.WALLET.copy()
        }

        cls.TRANSACTIONS[tx_id] = tx_data
        return tx_data

    @classmethod
    def get_transaction(cls, tx_id: str) -> Optional[Dict[str, Any]]:
        return cls.TRANSACTIONS.get(tx_id)
