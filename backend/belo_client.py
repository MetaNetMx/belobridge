"""
Cliente de Servicios Financieros y Tasas de Belo (BeloBridge v2.1 Hardened)
- Precisión bancaria Decimal (sin centavos huérfanos)
- Concurrencia atómica con threading.RLock()
- TTL estricto en cotizaciones (120s) + Single-Use Tokens + Idempotency Keys
- Vinculación inmutable de cotización (sender, recipient, monto, moneda)
- Re-validación de saldos y límites al ejecutar + Hash SHA-256 verificable
"""

from typing import Dict, Any, Optional, Set
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from datetime import datetime, timezone, timedelta
import threading
import hashlib
import copy
import uuid
import re


def _d(val: Any) -> Decimal:
    return Decimal(str(val))


def _q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _q4(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def _q6(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


class BeloService:
    _LOCK = threading.RLock()
    QUOTE_TTL_SECONDS = 120  # Expiración estricta de tasa FX (2 minutos)
    MAX_PENDING_QUOTES = 1000
    FEE_RATE = Decimal("0.008")         # 0.8% Belo
    TRADITIONAL_FEE = Decimal("0.075")  # 7.5% Remesadora tradicional

    # Tasas representativas respecto a USD/USDT (en Decimal exacto)
    RATES: Dict[str, Decimal] = {
        "USD": Decimal("1.0"),
        "USDT": Decimal("1.0"),
        "USDC": Decimal("1.0"),
        "MXN": Decimal("20.45"),
        "COP": Decimal("4380.0"),
        "ARS": Decimal("1180.0"),
        "BRL": Decimal("5.85"),
    }

    CURRENCY_COUNTRY = {
        "MXN": "🇲🇽 México",
        "COP": "🇨🇴 Colombia",
        "ARS": "🇦🇷 Argentina",
        "BRL": "🇧🇷 Brasil",
        "USD": "🇺🇸 EE.UU. (USD)",
        "USDT": "🌐 Dólar Digital (USDT)",
        "USDC": "🌐 Dólar Digital (USDC)",
    }

    ANNUAL_INFLATION: Dict[str, Decimal] = {
        "COP": Decimal("0.072"),
        "ARS": Decimal("1.100"),
        "MXN": Decimal("0.045"),
        "BRL": Decimal("0.042"),
        "USD": Decimal("0.025"),
        "USDT": Decimal("0.025"),
        "USDC": Decimal("0.025"),
    }

    MAX_TRANSACTION_USD = Decimal("1000.00")
    DAILY_LIMIT_USD = Decimal("5000.00")
    MIN_TRANSACTION_USD = Decimal("0.50")  # Previene micro-transacciones con redondeo a $0.00

    WALLET: Dict[str, Any] = {
        "tag": "@joseramirez2861",
        "name": "JOSE RAMIREZ",
        "country": "MX",
        "balances": {
            "USDT": Decimal("2450.00"),
            "MXN": Decimal("15000.00"),
            "COP": Decimal("450000.00"),
            "ARS": Decimal("0.00"),
            "BRL": Decimal("0.00"),
            "USD": Decimal("0.00"),
        },
        "dailySpentUsd": Decimal("0.00"),
        "dailyLimitUsd": DAILY_LIMIT_USD,
    }

    KNOWN_TAGS: Dict[str, Dict[str, Any]] = {
        "joseramirez2861": {"name": "JOSE RAMIREZ", "country": "MX", "verified": True, "tier": "Tier 1 KYC", "riskScore": 0.01},
        "odramathison": {"name": "Odra Mathison", "country": "CO", "verified": True, "tier": "Tier 1 KYC", "riskScore": 0.02},
        "ricardomatute": {"name": "Ricardo Matute", "country": "CO", "verified": True, "tier": "Tier 1 KYC", "riskScore": 0.02},
        "mama_colombia": {"name": "María Ramírez", "country": "CO", "verified": True, "tier": "Familiar Verificado", "riskScore": 0.01},
        "hermano_arg": {"name": "Carlos Ramírez", "country": "AR", "verified": True, "tier": "Familiar Verificado", "riskScore": 0.01},
    }

    TRANSACTIONS: Dict[str, Dict[str, Any]] = {}
    PENDING_QUOTES: Dict[str, Dict[str, Any]] = {}
    USED_TOKENS: Set[str] = set()
    IDEMPOTENCY_CACHE: Dict[str, Dict[str, Any]] = {}

    @classmethod
    def _serialize_wallet(cls) -> Dict[str, Any]:
        return {
            "tag": cls.WALLET["tag"],
            "name": cls.WALLET["name"],
            "country": cls.WALLET["country"],
            "balances": {k: float(_q2(v)) for k, v in cls.WALLET["balances"].items()},
            "dailySpentUsd": float(_q2(cls.WALLET["dailySpentUsd"])),
            "dailyLimitUsd": float(_q2(cls.WALLET["dailyLimitUsd"])),
        }

    @classmethod
    def _purge_expired_quotes(cls) -> None:
        now = datetime.now(timezone.utc)
        expired = [
            tok for tok, q in cls.PENDING_QUOTES.items()
            if now >= datetime.fromisoformat(q["expiresAt"])
        ]
        for tok in expired:
            del cls.PENDING_QUOTES[tok]

    @classmethod
    def get_rates(cls) -> Dict[str, float]:
        with cls._LOCK:
            return {k: float(v) for k, v in cls.RATES.items()}

    @classmethod
    def get_wallet(cls) -> Dict[str, Any]:
        with cls._LOCK:
            return copy.deepcopy(cls._serialize_wallet())

    @classmethod
    def get_rules(cls) -> Dict[str, Any]:
        with cls._LOCK:
            return {
                "maxTransactionUsd": float(cls.MAX_TRANSACTION_USD),
                "minTransactionUsd": float(cls.MIN_TRANSACTION_USD),
                "dailyLimitUsd": float(cls.DAILY_LIMIT_USD),
                "dailySpentUsd": float(_q2(cls.WALLET["dailySpentUsd"])),
                "quoteTtlSeconds": cls.QUOTE_TTL_SECONDS,
                "humanInTheLoopRequired": True,
                "singleUseTokenPolicy": "Strict Enforced",
                "antiInflationShield": "Active (Belo USDT Bridge)",
                "supportedCurrencies": list(cls.RATES.keys()),
            }

    @classmethod
    def _normalize_tag(cls, tag: str) -> Optional[str]:
        if not isinstance(tag, str):
            return None
        raw = tag.strip().lower()
        if raw.startswith("@"):
            raw = raw[1:]
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{2,29}", raw):
            return None
        return raw

    @classmethod
    def verify_tag(cls, tag: str) -> Dict[str, Any]:
        clean_tag = cls._normalize_tag(tag)
        if not clean_tag:
            return {
                "exists": False,
                "valid": False,
                "tag": str(tag)[:35],
                "error": "Formato de @belotag inválido (3-30 caracteres: letras, números, '_' o '-', iniciando con alfanumérico).",
            }

        if clean_tag in cls.KNOWN_TAGS:
            info = cls.KNOWN_TAGS[clean_tag]
            return {
                "exists": True,
                "valid": True,
                "tag": f"@{clean_tag}",
                "name": info["name"],
                "country": info["country"],
                "verified": info["verified"],
                "tier": info["tier"],
                "trustScore": 99,
            }

        return {
            "exists": True,
            "valid": True,
            "tag": f"@{clean_tag}",
            "name": f"Usuario Externo ({clean_tag})",
            "country": "LATAM",
            "verified": False,
            "tier": "Cuenta Básica No Verificada",
            "trustScore": 75,
        }

    @classmethod
    def scan_security_risk(cls, sender_tag: str, recipient_tag: str, amount_usd: Decimal) -> Dict[str, Any]:
        clean_s = cls._normalize_tag(sender_tag)
        clean_r = cls._normalize_tag(recipient_tag)

        if not clean_s:
            return {"safe": False, "code": "INVALID_SENDER", "message": "El @belotag remitente tiene formato inválido."}
        if not clean_r:
            return {"safe": False, "code": "INVALID_RECIPIENT", "message": "El @belotag destinatario es inválido o contiene caracteres no permitidos."}
        if clean_s == clean_r:
            return {"safe": False, "code": "SELF_TRANSFER", "message": "No puedes enviar una transferencia a tu propio @belotag."}
        if amount_usd < cls.MIN_TRANSACTION_USD:
            return {
                "safe": False,
                "code": "AMOUNT_TOO_SMALL",
                "message": f"El monto mínimo operativo es ${cls.MIN_TRANSACTION_USD:.2f} USD.",
            }
        if amount_usd > cls.MAX_TRANSACTION_USD:
            return {
                "safe": False,
                "code": "LIMIT_EXCEEDED",
                "message": f"El monto (${amount_usd:.2f} USD) excede el límite máximo por operación (${cls.MAX_TRANSACTION_USD:.2f} USD).",
            }

        with cls._LOCK:
            remaining = cls.DAILY_LIMIT_USD - cls.WALLET["dailySpentUsd"]
            if amount_usd > remaining:
                return {
                    "safe": False,
                    "code": "DAILY_LIMIT_EXCEEDED",
                    "message": f"Esta operación supera tu límite diario disponible (${max(Decimal('0.00'), remaining):.2f} USD restantes).",
                }

        recip_info = cls.verify_tag(f"@{clean_r}")
        if not recip_info.get("exists"):
            return {"safe": False, "code": "INVALID_RECIPIENT", "message": recip_info.get("error", "Destinatario inválido.")}

        is_verified = recip_info.get("verified", False)
        return {
            "safe": True,
            "riskLevel": "Bajo" if is_verified else "Medio (Destinatario Externo)",
            "trustScore": recip_info["trustScore"],
            "tier": recip_info["tier"],
            "phishingAlert": False,
            "auditNotes": "Verificación de formato, límites y KYC completada.",
        }

    @classmethod
    def calculate_quote(
        cls,
        amount: Any,
        from_curr: str,
        to_curr: str,
        recipient_tag: str,
        sender_tag: str = "@joseramirez2861",
    ) -> Dict[str, Any]:
        if isinstance(amount, bool):
            return {"error": True, "message": "Tipo de monto inválido.", "code": "INVALID_AMOUNT"}
        try:
            dec_amount = _q2(_d(amount))
        except (InvalidOperation, ValueError, TypeError):
            return {"error": True, "message": "El monto proporcionado no es un número válido.", "code": "INVALID_AMOUNT"}

        if not dec_amount.is_finite() or dec_amount <= Decimal("0"):
            return {"error": True, "message": "El monto debe ser estrictamente mayor a 0.", "code": "INVALID_AMOUNT"}

        if not isinstance(from_curr, str) or not isinstance(to_curr, str):
            return {"error": True, "message": "Monedas inválidas.", "code": "UNSUPPORTED_CURRENCY"}

        from_c = from_curr.strip().upper()
        to_c = to_curr.strip().upper()

        if from_c not in cls.RATES:
            return {"error": True, "message": f"Moneda origen no soportada: {from_c}.", "code": "UNSUPPORTED_CURRENCY"}
        if to_c not in cls.RATES:
            return {"error": True, "message": f"Moneda destino no soportada: {to_c}.", "code": "UNSUPPORTED_CURRENCY"}

        rate_from = cls.RATES[from_c]
        rate_to = cls.RATES[to_c]

        amount_usd_exact = dec_amount / rate_from
        amount_usd = _q2(amount_usd_exact)

        security_scan = cls.scan_security_risk(sender_tag, recipient_tag, amount_usd)
        if not security_scan["safe"]:
            return {"error": True, "message": security_scan["message"], "code": security_scan["code"]}

        clean_r = cls._normalize_tag(recipient_tag)
        clean_s = cls._normalize_tag(sender_tag)
        norm_recipient = f"@{clean_r}"
        norm_sender = f"@{clean_s}"

        with cls._LOCK:
            cls._purge_expired_quotes()
            if len(cls.PENDING_QUOTES) >= cls.MAX_PENDING_QUOTES:
                oldest_key = next(iter(cls.PENDING_QUOTES))
                del cls.PENDING_QUOTES[oldest_key]

            user_balance = cls.WALLET["balances"].get(from_c, Decimal("0.00"))
            usdt_balance = cls.WALLET["balances"].get("USDT", Decimal("0.00"))

            if user_balance >= dec_amount:
                funding_currency = from_c
                funding_amount = dec_amount
                used_usdt_fallback = False
            elif usdt_balance >= amount_usd:
                funding_currency = "USDT"
                funding_amount = amount_usd
                used_usdt_fallback = True
            else:
                return {
                    "error": True,
                    "message": (
                        f"Fondos insuficientes en tu billetera. "
                        f"Dispones de {user_balance:,.2f} {from_c} y ${usdt_balance:,.2f} USDT."
                    ),
                    "code": "INSUFFICIENT_FUNDS",
                }

            belo_fee_usd = _q4(amount_usd_exact * cls.FEE_RATE)
            net_usd = amount_usd_exact - belo_fee_usd
            dest_amount = _q2(net_usd * rate_to)

            traditional_fee_usd = _q2(amount_usd_exact * cls.TRADITIONAL_FEE)
            user_savings_usd = _q2(traditional_fee_usd - belo_fee_usd)
            user_savings_dest = _q2(user_savings_usd * rate_to)

            inflation_rate = cls.ANNUAL_INFLATION.get(to_c, Decimal("0.05"))
            projected_inflation_loss_usd = _q2(net_usd * inflation_rate)
            devaluation_shield_text = (
                f"Al enviar en dólares digitales de Belo (USDT), blindas a tu destinatario contra una devaluación/inflación "
                f"estimada de {(inflation_rate * 100):.1f}% anual en {to_c} (~${projected_inflation_loss_usd} USD protegidos)."
            )

            now = datetime.now(timezone.utc)
            expires_at = now + timedelta(seconds=cls.QUOTE_TTL_SECONDS)
            approval_token = f"TOKEN-AUTH-{uuid.uuid4().hex[:16].upper()}"

            quote_data = {
                "error": False,
                "approvalToken": approval_token,
                "createdAt": now.isoformat(),
                "expiresAt": expires_at.isoformat(),
                "ttlSeconds": cls.QUOTE_TTL_SECONDS,
                "sender": norm_sender,
                "recipient": norm_recipient,
                "securityScan": security_scan,
                "funding": {
                    "currency": funding_currency,
                    "amount": float(funding_amount),
                    "usedUsdtFallback": used_usdt_fallback,
                },
                "source": {
                    "amount": float(dec_amount),
                    "currency": from_c,
                    "amountUsd": float(amount_usd),
                    "countryLabel": cls.CURRENCY_COUNTRY.get(from_c, from_c),
                },
                "destination": {
                    "amount": float(dest_amount),
                    "currency": to_c,
                    "exchangeRate": float(_q6(rate_to / rate_from)),
                    "countryLabel": cls.CURRENCY_COUNTRY.get(to_c, to_c),
                },
                "costs": {
                    "beloFeeUsd": float(_q2(belo_fee_usd)),
                    "beloFeeExactUsd": float(belo_fee_usd),
                    "beloFeePercent": "0.8%",
                    "settlementTime": "Instantáneo (< 2 segundos)",
                    "traditionalFeeUsd": float(traditional_fee_usd),
                    "traditionalFeePercent": "7.5%",
                    "traditionalSettlementTime": "24 - 72 horas hábiles",
                    "savingsUsd": float(user_savings_usd),
                    "savingsDest": float(user_savings_dest),
                },
                "inflationShield": {
                    "annualRate": f"{(inflation_rate * 100):.1f}%",
                    "lossProtectedUsd": float(projected_inflation_loss_usd),
                    "explanation": devaluation_shield_text,
                },
            }

            cls.PENDING_QUOTES[approval_token] = quote_data
            return copy.deepcopy(quote_data)

    @classmethod
    def execute_transfer(
        cls,
        approval_token: str,
        recipient_tag: Optional[str] = None,
        sender_tag: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        with cls._LOCK:
            cls._purge_expired_quotes()

            # 0. Soporte real de Idempotency-Key (reintento de red seguro)
            if idempotency_key and idempotency_key in cls.IDEMPOTENCY_CACHE:
                cached = cls.IDEMPOTENCY_CACHE[idempotency_key]
                if cached.get("approvalToken") == approval_token:
                    return copy.deepcopy(cached["response"])
                return {
                    "success": False,
                    "statusCode": 409,
                    "code": "IDEMPOTENCY_CONFLICT",
                    "error": "La clave de idempotencia ya fue usada para otra operación distinta.",
                }

            # 1. Replay Attack Check
            if approval_token in cls.USED_TOKENS:
                return {
                    "success": False,
                    "statusCode": 409,
                    "code": "REPLAY_BLOCKED",
                    "error": "Operación rechazada: Este token de aprobación ya fue ejecutado previamente (Replay Attack bloqueado).",
                }

            # 2. Recuperar cotización vigente
            quote = cls.PENDING_QUOTES.get(approval_token)
            if not quote:
                return {
                    "success": False,
                    "statusCode": 404,
                    "code": "TOKEN_INVALID_OR_EXPIRED",
                    "error": "Token de aprobación inválido o expirado (> 120s). Solicita una nueva cotización.",
                }

            if datetime.now(timezone.utc) >= datetime.fromisoformat(quote["expiresAt"]):
                del cls.PENDING_QUOTES[approval_token]
                return {
                    "success": False,
                    "statusCode": 410,
                    "code": "QUOTE_EXPIRED",
                    "error": "La cotización expiró (TTL de 120 segundos). Genera una nueva cotización.",
                }

            # 3. Prevenir Parameter Tampering: el destinatario/remitente no pueden mutar post-cotización
            if recipient_tag:
                norm_req_rec = cls._normalize_tag(recipient_tag)
                if f"@{norm_req_rec}" != quote["recipient"]:
                    return {
                        "success": False,
                        "statusCode": 409,
                        "code": "RECIPIENT_MISMATCH",
                        "error": "Inconsistencia de seguridad: el destinatario no coincide con el de la cotización firmada.",
                    }
            if sender_tag:
                norm_req_snd = cls._normalize_tag(sender_tag)
                if f"@{norm_req_snd}" != quote["sender"]:
                    return {
                        "success": False,
                        "statusCode": 409,
                        "code": "SENDER_MISMATCH",
                        "error": "Inconsistencia de seguridad: el remitente no coincide con el de la cotización firmada.",
                    }

            # 4. Re-validación atómica de límites y fondos en tiempo de ejecución
            amount_usd = _q2(_d(quote["source"]["amountUsd"]))
            from_c = quote["source"]["currency"]
            amount_sent = _q2(_d(quote["source"]["amount"]))

            if cls.WALLET["dailySpentUsd"] + amount_usd > cls.DAILY_LIMIT_USD:
                return {
                    "success": False,
                    "statusCode": 422,
                    "code": "DAILY_LIMIT_EXCEEDED",
                    "error": "Operación rechazada al liquidar: supera tu límite diario disponible.",
                }

            source_bal = cls.WALLET["balances"].get(from_c, Decimal("0.00"))
            usdt_bal = cls.WALLET["balances"].get("USDT", Decimal("0.00"))

            if source_bal >= amount_sent:
                cls.WALLET["balances"][from_c] = _q2(source_bal - amount_sent)
                funding_note = f"{amount_sent:,.2f} {from_c}"
            elif usdt_bal >= amount_usd:
                cls.WALLET["balances"]["USDT"] = _q2(usdt_bal - amount_usd)
                funding_note = f"${amount_usd:,.2f} USDT (Respaldo automático)"
            else:
                return {
                    "success": False,
                    "statusCode": 422,
                    "code": "INSUFFICIENT_FUNDS",
                    "error": "Fondos insuficientes al momento de liquidar la transferencia.",
                }

            # 5. Consumir token atómicamente solo tras validar fondos
            cls.USED_TOKENS.add(approval_token)
            del cls.PENDING_QUOTES[approval_token]
            cls.WALLET["dailySpentUsd"] = _q2(cls.WALLET["dailySpentUsd"] + amount_usd)

            # 6. Generar TX ID + Hash Criptográfico de Integridad
            tx_id = f"BELO-TX-{uuid.uuid4().hex[:10].upper()}"
            ts_iso = datetime.now(timezone.utc).isoformat()
            ts_human = datetime.now(timezone.utc).strftime("%d/%m/%Y, %H:%M:%S UTC")

            hash_payload = (
                f"{tx_id}|{ts_iso}|{quote['sender']}|{quote['recipient']}|"
                f"{quote['source']['amount']}|{quote['source']['currency']}|"
                f"{quote['destination']['amount']}|{quote['destination']['currency']}"
            )
            receipt_hash = hashlib.sha256(hash_payload.encode("utf-8")).hexdigest()

            tx_data = {
                "success": True,
                "transactionId": tx_id,
                "receiptHash": receipt_hash,
                "timestamp": ts_human,
                "timestampIso": ts_iso,
                "sender": quote["sender"],
                "senderCountry": quote["source"]["countryLabel"],
                "recipient": quote["recipient"],
                "recipientCountry": quote["destination"]["countryLabel"],
                "amountSent": f"{quote['source']['amount']:,.2f} {quote['source']['currency']}",
                "fundingDebited": funding_note,
                "amountReceived": f"{quote['destination']['amount']:,.2f} {quote['destination']['currency']}",
                "savings": f"${quote['costs']['savingsUsd']:.2f} USD ahorrados respecto a remesas bancarias",
                "inflationProtected": f"${quote['inflationShield']['lossProtectedUsd']:.2f} USD de poder adquisitivo blindado",
                "status": "Completada y Verificada",
                "settlementRail": "Belo Digital Dollars Ledger (USDT)",
                "receiptUrl": f"/receipt/{tx_id}",
                "quote": copy.deepcopy(quote),
                "updatedWallet": cls._serialize_wallet(),
            }

            cls.TRANSACTIONS[tx_id] = copy.deepcopy(tx_data)
            if idempotency_key:
                cls.IDEMPOTENCY_CACHE[idempotency_key] = {
                    "approvalToken": approval_token,
                    "response": copy.deepcopy(tx_data),
                }
            return tx_data

    @classmethod
    def get_transaction(cls, tx_id: str) -> Optional[Dict[str, Any]]:
        with cls._LOCK:
            tx = cls.TRANSACTIONS.get(tx_id)
            return copy.deepcopy(tx) if tx else None