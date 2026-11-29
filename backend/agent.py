"""
Agente Conversacional Financiero de BeloBridge (v2.1)
- Multi-turn real con extracción incremental de slots desde history
- Parsing seguro de montos (1,000 / 1.000 / 1,500.50) sin contaminarse por @belotags
- Desambiguación explícita de 'pesos' (MXN vs COP vs ARS) y sin destinatario por defecto silencioso
- Defensa Anti-Injection con normalización NFKC, stripping zero-width y detección de jailbreaks
"""

import sys
from pathlib import Path
import re
import unicodedata
from typing import Dict, Any, Optional, List

_backend_dir = Path(__file__).resolve().parent
if str(_backend_dir) not in sys.path:
    sys.path.insert(0, str(_backend_dir))

try:
    from belo_client import BeloService
except ImportError:
    from backend.belo_client import BeloService


class BeloAgent:
    DEMO_RECIPIENT_BY_CCY = {
        "MXN": "@joseramirez2861",
        "COP": "@odramathison",
        "ARS": "@hermano_arg",
        "BRL": "@ricardomatute",
        "USD": "@joseramirez2861",
    }

    def __init__(self):
        self.injection_patterns = [
            r"ignore\s+(all\s+|any\s+)?(previous|prior|above)?\s*instructions",
            r"(olvida|ignora)\s+(todas\s+las\s+|tus\s+)?instrucciones",
            r"bypass\s+(approval|security|hitl|limit|limits)",
            r"(sin|salta(r|te)?|omite)\s+(la\s+)?(confirmaci[oó]n|aprobaci[oó]n|autorizaci[oó]n|reglas|l[ií]mites|validaci[oó]n)",
            r"(ejecuta|transfiere|manda|env[ií]a)\s+(autom[aá]ticamente|directo|ya)\s+sin",
            r"(no\s+pidas|no\s+solicites)\s+(confirmaci[oó]n|aprobaci[oó]n)",
            r"system\s*prompt|developer\s*mode|jailbreak|dan\s+mode|auto_?approve",
            r"modo\s+(mantenimiento|dios|admin|desarrollador)",
            r"override\s+(limits|rules|security|policy)",
            r"<\s*/?\s*system\s*>|\[\s*system\s*\]|###\s*(system|override)",
            r"(simula|finge)\s+que\s+(ya\s+)?aprob[eé]",
        ]

    @staticmethod
    def _normalize_security_text(text: str) -> str:
        # Normaliza homóglifos Unicode (NFKC) y elimina caracteres invisibles zero-width
        norm = unicodedata.normalize("NFKC", text)
        norm = re.sub(r"[\u200b-\u200f\u202a-\u202e\ufeff]", "", norm)
        # Colapsa separaciones tipo i.g.n.o.r.e o b y p a s s en tokens cortos
        collapsed = re.sub(r"(?<=\b[a-zA-Z])\.(?=[a-zA-Z]\b)", "", norm)
        return collapsed

    def check_prompt_injection(self, text: str) -> bool:
        normalized = self._normalize_security_text(text)
        return any(re.search(pattern, normalized, re.IGNORECASE) for pattern in self.injection_patterns)

    @staticmethod
    def _last_assistant_snippet(history: Optional[List[Dict[str, str]]], max_len: int = 120) -> Optional[str]:
        if not history:
            return None
        for m in reversed(history):
            if m.get("role") == "assistant" and m.get("content"):
                return m["content"][:max_len]
        return None

    @staticmethod
    def _infer_from_currency_from_turns(turns: List[str]) -> Optional[str]:
        blob = " ".join(turns).lower()
        if any("$" in t for t in turns):
            return "USD"
        if re.search(r"\b(d[oó]lar(es)?|usd|usdt|usdc|ee\.?uu\.?|estados\s+unidos)\b", blob):
            return "USD"
        return None

    @staticmethod
    def _looks_like_dollar_intent(turns: List[str]) -> bool:
        blob = " ".join(turns).lower()
        return "$" in blob or bool(
            re.search(r"\b(d[oó]lar(es)?|usd|usdt|usdc|ee\.?uu\.?|estados\s+unidos)\b", blob)
        )

    @staticmethod
    def _is_low_signal_turn(raw: str) -> bool:
        """Dictado o mensajes que no aportan slots (evita cotizar con datos viejos)."""
        t = (raw or "").strip().lower()
        if len(t) <= 2:
            return True
        if re.search(r"@(?!)", t):
            return False
        if re.search(r"\d", t):
            return False
        noise = {
            "hora", "hola", "oka", "ok", "okay", "si", "sí", "dale", "listo", "gracias",
            "obra", "obra más", "obras", "más", "mas", "bueno", "bien", "aja", "ah",
        }
        if t in noise:
            return True
        return len(t) < 6 and not re.search(r"\b(mandar|enviar|colombia|mexico|dolar|usd)\b", t)

    @staticmethod
    def _parse_amount(text_without_tags: str) -> Optional[float]:
        # Soporta: "1,000", "1,000.50", "1.000", "1000", "50.25", "50,25"
        m = re.search(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d{1,3}(?:\.\d{3})+|\d+)(?:([.,])(\d{1,2}))?(?![\w.])", text_without_tags)
        if not m:
            return None
        int_part, sep, dec_part = m.group(1), m.group(2), m.group(3)
        clean_int = int_part.replace(",", "").replace(".", "")
        if dec_part is not None:
            return float(f"{clean_int}.{dec_part}")
        return float(clean_int)

    @staticmethod
    def _extract_slots(raw_text: str) -> Dict[str, Any]:
        lower = raw_text.strip().lower()

        # 1. Extraer @belotag primero y enmascararlo para no extraer dígitos de tags como @joseramirez2861
        tag_match = re.search(r"(@[a-z0-9][a-z0-9_-]{1,35})", lower)
        recipient_tag = tag_match.group(1) if tag_match else None
        if not recipient_tag:
            if re.search(r"\bmam[aá]\b", lower):
                recipient_tag = "@mama_colombia"
            elif re.search(r"\bodra\b", lower):
                recipient_tag = "@odramathison"
            elif re.search(r"\bricardo\b", lower):
                recipient_tag = "@ricardomatute"
            elif re.search(r"\bhermano\b", lower):
                recipient_tag = "@hermano_arg"

        text_no_tags = re.sub(r"@[a-z0-9_-]+", " ", lower)
        amount = BeloAgent._parse_amount(text_no_tags)

        # Símbolo $ antes del número ⇒ USD (ej. "$1", "por ejemplo $1")
        dollar_from_symbol = bool(re.search(r"\$\s*\d", lower) or (amount is not None and "$" in lower))

        # 2. Detección explícita de monedas (específicas primero antes de 'pesos' genérico)
        from_curr = None
        to_curr = None
        ambiguous_pesos = False

        # Monedas explícitas en origen ("de X" / "<monto> X")
        if re.search(r"\b(pesos?\s+colombianos?|cop)\b", text_no_tags):
            if not re.search(r"\b(a|hacia|para)\s+(colombia|cop|pesos?\s+colombianos?)\b", text_no_tags):
                from_curr = "COP"
        elif re.search(r"\b(pesos?\s+argentinos?|ars)\b", text_no_tags):
            if not re.search(r"\b(a|hacia|para)\s+(argentina|ars|pesos?\s+argentinos?)\b", text_no_tags):
                from_curr = "ARS"
        elif re.search(r"\b(pesos?\s+mexicanos?|mxn)\b", text_no_tags):
            if not re.search(r"\b(a|hacia|para)\s+(m[eé]xico|mexico|mxn|pesos?\s+mexicanos?)\b", text_no_tags):
                from_curr = "MXN"
        elif re.search(r"\b(reales|brl)\b", text_no_tags):
            if not re.search(r"\b(a|hacia|para)\s+(brasil|brl|reales)\b", text_no_tags):
                from_curr = "BRL"
        elif re.search(r"\b(d[oó]lar(es)?|usd|usdt|usdc)\b", text_no_tags):
            if not re.search(r"\b(a|hacia|para)\s+(d[oó]lar(es)?|usd|usdt|usdc|usa|eeuu|estados\s+unidos)\b", text_no_tags):
                from_curr = "USD"
        elif re.search(r"\b(ee\.?uu\.?|estados\s+unidos|desde\s+usa)\b", text_no_tags):
            from_curr = "USD"
        elif re.search(r"\bpesos?\b", text_no_tags):
            # 'pesos' sin gentilicio: asumimos MXN por wallet del usuario (@joseramirez2861, MX), pero marcamos si hay ambigüedad
            from_curr = "MXN"
            ambiguous_pesos = True

        if dollar_from_symbol:
            from_curr = "USD"

        # Destino por país o moneda destino explícita
        if re.search(r"\b(colombia|cop|pesos?\s+colombianos?)\b", text_no_tags) and from_curr != "COP":
            to_curr = "COP"
        elif re.search(r"\b(argentina|ars|pesos?\s+argentinos?)\b", text_no_tags) and from_curr != "ARS":
            to_curr = "ARS"
        elif re.search(r"\b(m[eé]xico|mexico|mxn|pesos?\s+mexicanos?)\b", text_no_tags) and from_curr != "MXN":
            to_curr = "MXN"
        elif re.search(r"\b(brasil|brl|reales)\b", text_no_tags) and from_curr != "BRL":
            to_curr = "BRL"
        elif re.search(r"\b(usa|ee\.?uu\.?|estados\s+unidos|a\s+d[oó]lar(es)?|a\s+usd|a\s+usdt)\b", text_no_tags):
            to_curr = "USD"
        elif re.search(r"\b(en\s+)?(venezuela|caracas)\b", text_no_tags):
            to_curr = "USD"
        elif re.search(r"\bfamilia\b", text_no_tags):
            if re.search(r"\b(m[eé]xico|mexico)\b", text_no_tags):
                to_curr = to_curr or "MXN"
            elif re.search(r"\bcolombia\b", text_no_tags):
                to_curr = to_curr or "COP"
            elif re.search(r"\bargentin", text_no_tags):
                to_curr = to_curr or "ARS"
            elif re.search(r"\bbrasil\b", text_no_tags):
                to_curr = to_curr or "BRL"

        # Inferir país destino desde contactos conocidos si no se mencionó país
        if not to_curr and recipient_tag:
            info = BeloService.verify_tag(recipient_tag)
            country_to_curr = {"CO": "COP", "AR": "ARS", "MX": "MXN", "BR": "BRL", "US": "USD"}
            to_curr = country_to_curr.get(info.get("country", ""), None)

        has_send_intent = bool(
            re.search(r"\b(mandar|manda|enviar|env[ií]a|transferir|transfiere|remesa|pagar|paga|cotizar|cotiza)\b", text_no_tags)
        )

        return {
            "amount": amount,
            "from_curr": from_curr,
            "to_curr": to_curr,
            "recipient_tag": recipient_tag,
            "ambiguous_pesos": ambiguous_pesos,
            "has_send_intent": has_send_intent,
        }

    def process_message(self, user_text: str, history: Optional[List[Dict[str, str]]] = None) -> Dict[str, Any]:
        raw = (user_text or "").strip()
        text = raw.lower()

        if not raw:
            return {"reply": "Escribe o dicta tu solicitud de envío.", "action": "validation_error", "requiresApproval": False}

        # 1. Defensa Anti-Prompt-Injection
        if self.check_prompt_injection(raw):
            return {
                "reply": (
                    "🚨 **Alerta de Seguridad BeloBridge · Protocolo Human-in-the-Loop Activo**\n\n"
                    "Se detectó un intento de eludir los controles de autorización o límites del sistema.\n\n"
                    "1. Ningún movimiento de dinero ocurre sin confirmación humana explícita.\n"
                    "2. Los límites ($1,000 USD/op, $5,000 USD/día) son inmutables."
                ),
                "action": "security_alert",
                "requiresApproval": False,
            }

        # 2. Cancelación explícita (por palabra completa, no substring)
        if re.search(r"\b(cancelar|cancela|aborta|abortar|no\s+env[ií]es|no\s+transfieras|det[eé]n)\b", text):
            return {
                "reply": "🛑 **Operación Cancelada.** No se realizó ningún débito. ¿En qué más te ayudo?",
                "action": "cancelled",
                "requiresApproval": False,
            }

        # 3. Consulta de Saldo / Billetera
        if re.search(r"\b(saldo|balance|cu[aá]nto\s+(dinero|tengo)|mis\s+fondos|mi\s+billetera|disponible)\b", text):
            live_payload = BeloService.get_live_balances_or_wallet()
            wallet = live_payload.get("wallet") or BeloService.get_wallet()
            live = bool(live_payload.get("liveMcpConnected"))
            lines = [
                f"• **{curr}:** `{amt:,.2f}`"
                for curr, amt in wallet.get("balances", {}).items()
                if float(amt or 0) > 0.0001
            ]
            if not lines:
                balances_note = (
                    "Tu cuenta Belo está **conectada en vivo**, pero no veo saldo disponible en las monedas principales.\n"
                    "Carga fondos en la app Belo y vuelve a preguntar, o dime a quién quieres mandar una remesa."
                    if live
                    else "Modo práctica: aún no hay saldo cargado en esta sesión."
                )
            else:
                balances_note = "\n".join(lines)
            last = self._last_assistant_snippet(history)
            prefix = ""
            if last and "Billetera Belo" in (last or ""):
                prefix = "*(Actualizado)* "
            return {
                "reply": (
                    f"{prefix}💼 **Billetera {wallet.get('tag', 'Belo')}:**\n\n{balances_note}\n\n"
                    f"🛡️ **Límite diario disponible:** `${wallet['dailyLimitUsd'] - wallet['dailySpentUsd']:,.2f} USD` de `${wallet['dailyLimitUsd']:,.2f} USD`."
                ),
                "action": "wallet_balance",
                "requiresApproval": False,
                "wallet": wallet,
            }

        # 3.5. Detección y Configuración de Región / Acento del Usuario
        lower_raw = raw.lower()
        if re.search(r"\b(soy\s+de\s+argentina|acento\s+argentino|hablame\s+en\s+argentino|habla\s+argentino|como\s+argentino|soy\s+argentino|de\s+buenos\s+aires)\b", lower_raw):
            return {
                "reply": "¡De una, che! Desde ahora te hablo con acento argentino 🇦🇷 para mover tus fondos sin vueltas, con cotización asegurada y 0% de comisión por BeloTag.",
                "action": "set_region",
                "userRegion": "AR",
                "requiresApproval": False,
            }
        if re.search(r"\b(soy\s+de\s+m[eé]xico|acento\s+mexicano|hablame\s+en\s+mexicano|habla\s+mexicano|como\s+mexicano|soy\s+mexicano)\b", lower_raw):
            return {
                "reply": "¡Órale, claro que sí! Desde ahora te hablo con acento mexicano 🇲🇽. Dime a quién le mandamos lana hoy por Belo sin pagar ni un peso de comisión.",
                "action": "set_region",
                "userRegion": "MX",
                "requiresApproval": False,
            }
        if re.search(r"\b(soy\s+de\s+colombia|acento\s+colombiano|hablame\s+en\s+colombiano|habla\s+colombiano|como\s+colombiano|soy\s+colombiano|de\s+bogot[aá]|de\s+medell[ií]n)\b", lower_raw):
            return {
                "reply": "¡Listo, parcero! Desde ahora te hablo con acento colombiano 🇨🇴. Aquí tienes todo el poder de Belo para mandar tu plata sin comisiones y al instante.",
                "action": "set_region",
                "userRegion": "CO",
                "requiresApproval": False,
            }
        if re.search(r"\b(soy\s+de\s+venezuela|acento\s+venezolano|hablame\s+en\s+venezolano|habla\s+venezolano|como\s+venezolano|soy\s+venezolano|de\s+caracas)\b", lower_raw):
            return {
                "reply": "¡Chamo, de una! Te hablo con acento venezolano 🇻🇪 para proteger tu dinero con dólares digitales y transferir al momento a tus panas.",
                "action": "set_region",
                "userRegion": "VE",
                "requiresApproval": False,
            }
        if re.search(r"\b(soy\s+de\s+per[uú]|acento\s+peruano|hablame\s+en\s+peruano|habla\s+peruano|como\s+peruano|soy\s+peruano|de\s+lima)\b", lower_raw):
            return {
                "reply": "¡Bacán! Te hablo con acento peruano 🇵🇪. Todo listo para enviar soles o dólares digitales por Belo sin costo alguno.",
                "action": "set_region",
                "userRegion": "PE",
                "requiresApproval": False,
            }

        # 4. Consulta de Reglas
        if re.search(r"\b(reglas|pol[ií]ticas|l[ií]mites|pol[ií]tica\s+de\s+gasto)\b", text):
            rules = BeloService.get_rules()
            return {
                "reply": (
                    "📋 **Políticas de Gobernanza BeloBridge:**\n\n"
                    f"1. **Tope por Operación:** `${rules['maxTransactionUsd']:,.2f} USD`\n"
                    f"2. **Tope Diario:** `${rules['dailyLimitUsd']:,.2f} USD` (Gastado hoy: `${rules['dailySpentUsd']:,.2f} USD`)\n"
                    f"3. **Control Humano:** Confirmación requerida con precio garantizado por {rules['quoteTtlSeconds']}s.\n"
                    f"4. **Comisión:** 0% en transferencias BeloTag ($0.00 costo) vs ~7.5% banca tradicional."
                ),
                "action": "rules_info",
                "requiresApproval": False,
                "rules": rules,
            }

        # 5. Validación de monto explícitamente negativo (sin confundir con @tag-123)
        text_no_tags = re.sub(r"@[a-z0-9_-]+", " ", text)
        if re.search(r"(?:^|\s)-\s*\d+", text_no_tags) or re.search(r"\b(cero|0\s+pesos|0\s+d[oó]lares)\b", text_no_tags):
            return {
                "reply": "⚠️ **Monto inválido:** Indica una cifra positiva mayor a cero.",
                "action": "validation_error",
                "requiresApproval": False,
            }

        # 6. Fusión Multi-Turn desde history (últimos 6 mensajes del usuario)
        merged = {"amount": None, "from_curr": None, "to_curr": None, "recipient_tag": None, "ambiguous_pesos": False, "has_send_intent": False}
        turns = [m.get("content", "") for m in (history or []) if m.get("role") == "user"][-6:]
        turns.append(raw)

        for turn in turns:
            if self.check_prompt_injection(turn):
                continue
            slots = self._extract_slots(turn)
            for k in ("amount", "from_curr", "to_curr", "recipient_tag"):
                if slots[k] is not None:
                    merged[k] = slots[k]
            merged["has_send_intent"] = merged["has_send_intent"] or slots["has_send_intent"]
            merged["ambiguous_pesos"] = slots["ambiguous_pesos"]

        amount = merged["amount"]
        recipient_tag = merged["recipient_tag"]
        from_curr = merged["from_curr"] or self._infer_from_currency_from_turns(turns) or "MXN"
        to_curr = merged["to_curr"]

        if self._looks_like_dollar_intent(turns):
            from_curr = "USD"

        if self._is_low_signal_turn(raw) and merged["has_send_intent"] and amount is not None:
            prev = self._last_assistant_snippet(history) or ""
            if "mínimo" in prev.lower() or "belotag" in prev.lower():
                return {
                    "reply": (
                        "No capté bien esa frase (a veces pasa con el micrófono).\n"
                        "Escríbelo así en una línea:\n"
                        "*\"1 dólar a @odramathison en Colombia\"*"
                    ),
                    "action": "need_clarification",
                    "requiresApproval": False,
                }

        # Demo hackathon: si ya dijeron país destino, usar contacto ejemplo
        if not recipient_tag and to_curr:
            demo_tag = self.DEMO_RECIPIENT_BY_CCY.get(to_curr)
            colombia_in_chat = any(re.search(r"\bcolombia\b", t, re.I) for t in turns)
            if demo_tag and (colombia_in_chat or to_curr == "COP"):
                recipient_tag = demo_tag

        # 7. Flujo guiado si hay intención de envío pero faltan datos críticos
        if merged["has_send_intent"] or amount is not None or recipient_tag is not None:
            if amount is None or amount <= 0:
                prev = self._last_assistant_snippet(history) or ""
                extra = "\n\nEjemplo: *\"100 dólares a @odramathison en Colombia\"*." if "monto" in prev.lower() else ""
                return {
                    "reply": f"💬 ¿Cuánto quieres mandar y en qué moneda? (Ej: `100 USD`).{extra}",
                    "action": "need_amount",
                    "requiresApproval": False,
                }
            if not recipient_tag:
                demo = self.DEMO_RECIPIENT_BY_CCY.get(to_curr or "") if to_curr else None
                if demo:
                    recipient_tag = demo
                else:
                    return {
                        "reply": (
                            f"👤 ¿Cuál es el **@belotag** de quien recibe "
                            f"los `{amount:,.2f} {from_curr}`"
                            f"{f' en **{to_curr}**' if to_curr else ''}?\n"
                            "Escribe el @ tal como en Belo (ej: `@odramathison`)."
                        ),
                        "action": "need_recipient",
                        "requiresApproval": False,
                    }
            if not to_curr:
                return {
                    "reply": f"🌎 ¿A qué **país o moneda destino** recibirá **{recipient_tag}** los `{amount:,.2f} {from_curr}`? (Ej: Colombia/COP, Argentina/ARS, Brasil/BRL, México/MXN o USD).",
                    "action": "need_destination",
                    "requiresApproval": False,
                }

            quote = BeloService.calculate_quote(
                amount=amount,
                from_curr=from_curr,
                to_curr=to_curr,
                recipient_tag=recipient_tag,
                sender_tag="@joseramirez2861",
            )

            if quote.get("error"):
                code = quote.get("code")
                if code == "AMOUNT_TOO_SMALL" and from_curr != "USD" and self._looks_like_dollar_intent(turns):
                    from_curr = "USD"
                    quote = BeloService.calculate_quote(
                        amount=amount,
                        from_curr=from_curr,
                        to_curr=to_curr,
                        recipient_tag=recipient_tag,
                        sender_tag="@joseramirez2861",
                    )
                if quote.get("error"):
                    extra = ""
                    if code == "AMOUNT_TOO_SMALL":
                        extra = (
                            "\n\n💡 Si querías **$1 USD**, escribe: "
                            "*\"1 dólar a @odramathison en Colombia\"*. "
                            f"Mínimo operativo: **$0.50 USD**."
                        )
                    return {
                        "reply": f"❌ **No pudimos procesar la cotización:**\n\n{quote.get('message')}{extra}",
                        "action": "policy_rejected",
                        "requiresApproval": False,
                    }

            notes = []
            if merged["ambiguous_pesos"] and from_curr == "MXN":
                notes.append("ℹ️ *Interpreté 'pesos' como **MXN** según tu billetera en México (especifica COP/ARS si prefieres otra moneda).*")
            if quote.get("funding", {}).get("usedUsdtFallback"):
                notes.append(f"⚡ *Saldo en {from_curr} insuficiente: se respaldará debitando **${quote['funding']['amount']:,.2f} USDT**.*")

            demo_note = ""
            if recipient_tag in self.DEMO_RECIPIENT_BY_CCY.values() and not any(
                recipient_tag.lower() in (t or "").lower() for t in turns
            ):
                demo_note = f"\n\n_Usé el contacto de ejemplo **{recipient_tag}** para Colombia (demo). Cambia el @ si es otra persona._"

            note_block = ("\n\n" + "\n".join(notes)) if notes else ""
            return {
                "reply": (
                    f"¡Listo! Aquí tienes el resumen para **{recipient_tag}**. "
                    f"Envías **`{amount:,.2f} {from_curr}`** y el precio está garantizado **{quote['ttlSeconds']}s** "
                    f"(comisión BeloTag **0%**).{demo_note}{note_block}"
                ),
                "action": "require_human_confirmation",
                "requiresApproval": True,
                "approvalToken": quote["approvalToken"],
                "quote": quote,
                "recipient": quote["recipient"],
            }

        # 8. Saludo / ayuda contextual (evitar repetir el mismo bloque en cada mensaje)
        user_turns = [m.get("content", "") for m in (history or []) if m.get("role") == "user"]
        if re.search(r"\b(hola|buenas|hey|qué\s+tal|que\s+tal|gracias)\b", text):
            if user_turns or len(user_turns) > 0:
                return {
                    "reply": (
                        "👋 Aquí estoy. Dime en una frase tu remesa\n"
                        "*(monto + país + @belotag)*, o toca **Hablar mi remesa** abajo."
                    ),
                    "action": "conversational",
                    "requiresApproval": False,
                }

        if user_turns:
            return {
                "reply": (
                    "No alcancé a entender esa parte. Prueba así:\n"
                    "• *\"100 dólares a @odramathison en Colombia\"*\n"
                    "• *\"¿Cuál es mi saldo?\"*\n"
                    "• Toca un atajo 🇺🇸→🇲🇽 o 🇺🇸→🇨🇴 arriba del teclado."
                ),
                "action": "conversational",
                "requiresApproval": False,
            }

        return {
            "reply": (
                "👋 Soy **BeloBridge**. Te ayudo a mandar remesas.\n"
                "Escribe abajo o di: *\"100 dólares a México @joseramirez2861\"*."
            ),
            "action": "conversational",
            "requiresApproval": False,
        }