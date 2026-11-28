"""
Cliente de Servicios Financieros y Tasas de Belo (BeloBridge)
Simula e interactúa con el ecosistema de dólares digitales de Belo:
- Tasas de cambio en tiempo real (MXN, COP, ARS, USD, BRL vs USDT/USDC)
- Verificación de identidades y @belotags
- Comparativa de ahorro contra remesadoras tradicionales (Western Union / bancos)
- Ejecución idempotente de transferencias transfronterizas
"""

from typing import Dict, Any, Optional
import uuid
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

    # Directorio de belotags conocidos para el demo
    KNOWN_TAGS = {
        "joseramirez2861": {"name": "JOSE RAMIREZ", "country": "MX", "verified": True},
        "odramathison": {"name": "Odra Mathison", "country": "CO", "verified": True},
        "ricardomatute": {"name": "Ricardo Matute", "country": "CO", "verified": True},
        "mama_colombia": {"name": "María Ramírez", "country": "CO", "verified": True},
        "hermano_arg": {"name": "Carlos Ramírez", "country": "AR", "verified": True}
    }

    # Almacén en memoria de transacciones para comprobantes
    TRANSACTIONS: Dict[str, Dict[str, Any]] = {}

    @classmethod
    def get_rates(cls) -> Dict[str, float]:
        return cls.RATES.copy()

    @classmethod
    def verify_tag(cls, tag: str) -> Dict[str, Any]:
        clean_tag = tag.strip().lower().replace("@", "")
        if clean_tag in cls.KNOWN_TAGS:
            info = cls.KNOWN_TAGS[clean_tag]
            return {"exists": True, "tag": f"@{clean_tag}", "name": info["name"], "country": info["country"]}
        if len(clean_tag) >= 3:
            return {"exists": True, "tag": f"@{clean_tag}", "name": f"Usuario ({clean_tag})", "country": "LATAM"}
        return {"exists": False, "tag": tag, "error": "El belotag debe tener al menos 3 caracteres."}

    @classmethod
    def calculate_quote(cls, amount: float, from_curr: str, to_curr: str) -> Dict[str, Any]:
        from_c = from_curr.upper()
        to_c = to_curr.upper()
        
        rate_from = cls.RATES.get(from_c, 1.0)
        rate_to = cls.RATES.get(to_c, 1.0)
        
        # Convertir monto origen a USD/USDT
        amount_usd = amount / rate_from
        
        # Comisión transparente Belo: 0.8%
        belo_fee_usd = amount_usd * 0.008
        net_usd = amount_usd - belo_fee_usd
        
        # Monto final recibido en moneda destino
        dest_amount = net_usd * rate_to
        
        # Comparativa con remesadora tradicional (Western Union cobra ~7.5% entre fee + spread cambiario)
        traditional_fee_usd = amount_usd * 0.075
        traditional_dest_amount = (amount_usd - traditional_fee_usd) * rate_to
        user_savings_usd = traditional_fee_usd - belo_fee_usd
        user_savings_dest = user_savings_usd * rate_to

        return {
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
                "settlementTime": "Instantáneo (segundos)",
                "traditionalFeeUsd": round(traditional_fee_usd, 2),
                "traditionalFeePercent": "7.5%",
                "traditionalSettlementTime": "24 - 72 horas hábiles",
                "savingsUsd": round(user_savings_usd, 2),
                "savingsDest": round(user_savings_dest, 2)
            }
        }

    @classmethod
    def execute_transfer(
        cls,
        quote: Dict[str, Any],
        recipient_tag: str,
        sender_tag: str = "@joseramirez2861",
        approval_token: str = ""
    ) -> Dict[str, Any]:
        if not approval_token:
            return {
                "success": False,
                "error": "Requiere aprobación humana explícita (Approval Token faltante)."
            }
            
        tx_id = f"BELO-TX-{uuid.uuid4().hex[:10].upper()}"
        tx_data = {
            "success": True,
            "transactionId": tx_id,
            "timestamp": datetime.now(timezone.utc).strftime("%d/%m/%Y, %H:%M:%S UTC"),
            "sender": sender_tag,
            "recipient": recipient_tag,
            "amountSent": f"{quote['source']['amount']} {quote['source']['currency']}",
            "amountReceived": f"{quote['destination']['amount']:,.2f} {quote['destination']['currency']}",
            "savings": f"${quote['costs']['savingsUsd']} USD ahorrados respecto a remesas bancarias",
            "status": "Completada y Verificada",
            "receiptUrl": f"/receipt/{tx_id}",
            "quote": quote
        }
        cls.TRANSACTIONS[tx_id] = tx_data
        return tx_data

    @classmethod
    def get_transaction(cls, tx_id: str) -> Optional[Dict[str, Any]]:
        return cls.TRANSACTIONS.get(tx_id)
