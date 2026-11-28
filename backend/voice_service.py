"""
BuildSol (Sol AI) Voice Service for BeloBridge
Latin American sovereign voice synthesis with localized regional accents.
"""
import os
import sys
import re
import base64
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional

_backend_dir = Path(__file__).resolve().parent
if str(_backend_dir) not in sys.path:
    sys.path.insert(0, str(_backend_dir))

try:
    from security_utils import scrub_secrets
except ImportError:
    from backend.security_utils import scrub_secrets

logger = logging.getLogger("buildsol_voice")

# Voice catalog mapped to Latin American remittance corridors
VOICE_MAP = {
    "MX": {"id": "v_388px7oworq2gt", "name": "México (Femenina Joven)", "country": "México"},
    "MXN": {"id": "v_388px7oworq2gt", "name": "México (Femenina Joven)", "country": "México"},
    "CO": {"id": "v_aaasbr3650tioh", "name": "Colombia (Femenina Joven)", "country": "Colombia"},
    "COP": {"id": "v_aaasbr3650tioh", "name": "Colombia (Femenina Joven)", "country": "Colombia"},
    "AR": {"id": "v_dkzut3dth2ll4c", "name": "Argentina (Femenina Joven)", "country": "Argentina"},
    "ARS": {"id": "v_dkzut3dth2ll4c", "name": "Argentina (Femenina Joven)", "country": "Argentina"},
    "VE": {"id": "v_zfm9s109d6naqd", "name": "Venezuela (Femenina Joven)", "country": "Venezuela"},
    "PE": {"id": "v_pckmx71rc38qog", "name": "Perú (Femenina Joven)", "country": "Perú"},
    "BRL": {"id": "v_388px7oworq2gt", "name": "América Latina (Regional)", "country": "Brasil (PIX)"},
    "USD": {"id": "v_388px7oworq2gt", "name": "Dólares Digitales (Latam)", "country": "Internacional"},
    "USDT": {"id": "v_388px7oworq2gt", "name": "Dólares Digitales (Latam)", "country": "Internacional"},
    "DEFAULT": {"id": "v_388px7oworq2gt", "name": "México (Femenina Joven)", "country": "América Latina"},
}

class BuildSolVoiceService:
    _CACHE: Dict[str, str] = {}
    _BYTES_CACHE: Dict[str, bytes] = {}
    CACHE_DIR = Path(__file__).resolve().parent / "voice_cache"
    KEY_PATHS = [
        Path(__file__).resolve().parent / "buildsol_key.json",
        Path(__file__).resolve().parent.parent / "buildsol_key.json",
    ]

    WELCOME_TEXT = (
        "Hola, soy BeloBridge, tu agente de remesas transfronterizas con tecnología de Belo "
        "y la voz soberana de Sol AI. Transfiero al instante entre México, Colombia, Argentina y Brasil "
        "con cero por ciento de comisión. ¿A quién deseas enviar hoy?"
    )

    @classmethod
    def get_api_key(cls) -> Optional[str]:
        # 1. Environment variable
        env_key = os.environ.get("SOL_API_KEY")
        if env_key and env_key.strip():
            return env_key.strip()

        # 2. Local config file
        for p in cls.KEY_PATHS:
            if p.exists():
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    k = data.get("api_key")
                    if k:
                        return k.strip()
                except Exception:
                    pass
        return None

    @classmethod
    def clean_text_for_speech(cls, text: str) -> str:
        """Remueve markdown, asteriscos, corchetes, links y emojis para dicción limpia."""
        if not text:
            return ""
        # Reemplazar tags como @odramathison por Odra Mathison
        t = re.sub(r"@([a-zA-Z0-9_-]+)", r"\1", text)
        # Quitar negritas e itálicas
        t = re.sub(r"\*\*([^*]+)\*\*", r"\1", t)
        t = re.sub(r"\*([^*]+)\*", r"\1", t)
        t = re.sub(r"`([^`]+)`", r"\1", t)
        # Quitar links markdown
        t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
        # Quitar viñetas y títulos
        t = re.sub(r"^[#\-\*]\s*", "", t, flags=re.MULTILINE)
        # Limpiar emojis comunes y caracteres decorativos
        t = re.sub(r"[\U00010000-\U0010ffff]", "", t)
        t = re.sub(r"\s+", " ", t).strip()
        # Limitar longitud para síntesis ágil (máximo 450 caracteres por turno)
        if len(t) > 450:
            t = t[:447] + "..."
        return t

    @classmethod
    def get_voice_for_country_or_currency(cls, code: Optional[str] = None) -> Dict[str, str]:
        if not code:
            return VOICE_MAP["DEFAULT"]
        norm = code.strip().upper()
        return VOICE_MAP.get(norm, VOICE_MAP["DEFAULT"])

    @classmethod
    def _get_cache_path(cls, voice_id: str, clean_text: str, speed: float) -> Path:
        import hashlib
        cls.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        key_str = f"{voice_id}:{clean_text}:{speed}"
        fname = hashlib.sha256(key_str.encode("utf-8")).hexdigest() + ".mp3"
        return cls.CACHE_DIR / fname

    @classmethod
    def get_audio_bytes(
        cls,
        text: str,
        country_or_currency: Optional[str] = "MX",
        speed: float = 1.0,
    ) -> tuple[Optional[bytes], Dict[str, str]]:
        """Obtiene los bytes crudos del audio MP3, usando caché en memoria, disco o síntesis API."""
        voice_info = cls.get_voice_for_country_or_currency(country_or_currency)
        voice_id = voice_info["id"]
        clean_text = cls.clean_text_for_speech(text)
        if not clean_text:
            return None, voice_info

        mem_key = f"{voice_id}:{clean_text}:{speed}"
        if mem_key in cls._BYTES_CACHE:
            return cls._BYTES_CACHE[mem_key], voice_info

        # Revisar caché en disco
        cache_path = cls._get_cache_path(voice_id, clean_text, speed)
        if cache_path.exists():
            try:
                audio_bytes = cache_path.read_bytes()
                if len(audio_bytes) > 100:
                    cls._BYTES_CACHE[mem_key] = audio_bytes
                    return audio_bytes, voice_info
            except Exception as e:
                logger.warning(f"Error leyendo caché de audio en disco: {e}")

        # Sintetizar con Sol AI
        api_key = cls.get_api_key()
        if not api_key:
            return None, voice_info

        try:
            import buildsol
            os.environ["SOL_API_KEY"] = api_key
            sol = buildsol.Sol()
            audio = sol.speech.create(text=clean_text, voice_id=voice_id, speed=speed)
            raw_bytes = audio.content

            # Guardar en memoria y disco
            if len(cls._BYTES_CACHE) < 50:
                cls._BYTES_CACHE[mem_key] = raw_bytes
            try:
                cache_path.write_bytes(raw_bytes)
            except Exception:
                pass

            return raw_bytes, voice_info
        except Exception as e:
            safe_err = scrub_secrets(str(e))
            logger.error(f"Error en BuildSol get_audio_bytes: {safe_err}")
            return None, voice_info

    @classmethod
    def synthesize_speech(
        cls,
        text: str,
        country_or_currency: Optional[str] = "MX",
        speed: float = 1.0,
    ) -> Dict[str, Any]:
        """Sintetiza texto a voz usando el SDK oficial de Sol AI / BuildSol."""
        api_key = cls.get_api_key()
        if not api_key:
            return {
                "ok": False,
                "error": "No se encontró SOL_API_KEY configurada.",
                "code": "NO_API_KEY"
            }

        clean_text = cls.clean_text_for_speech(text)
        if not clean_text:
            return {
                "ok": False,
                "error": "El texto proporcionado está vacío.",
                "code": "EMPTY_TEXT"
            }

        voice_info = cls.get_voice_for_country_or_currency(country_or_currency)
        voice_id = voice_info["id"]
        cache_key = f"{voice_id}:{clean_text}:{speed}"

        if cache_key in cls._CACHE:
            return {
                "ok": True,
                "audioBase64": cls._CACHE[cache_key],
                "format": "audio/mpeg",
                "voiceId": voice_id,
                "voiceName": voice_info["name"],
                "country": voice_info["country"],
                "cached": True
            }

        raw_bytes, _ = cls.get_audio_bytes(text, country_or_currency, speed)
        if raw_bytes:
            b64_audio = base64.b64encode(raw_bytes).decode("utf-8")
            if len(cls._CACHE) < 50:
                cls._CACHE[cache_key] = b64_audio
            return {
                "ok": True,
                "audioBase64": b64_audio,
                "format": "audio/mpeg",
                "voiceId": voice_id,
                "voiceName": voice_info["name"],
                "country": voice_info["country"],
                "characters": len(clean_text),
                "cached": False
            }

        return {
            "ok": False,
            "error": "Error interno al procesar la síntesis de voz.",
            "code": "SYNTHESIS_FAILED"
        }

    @classmethod
    def prewarm_cache(cls):
        """Pre-calienta en segundo plano el audio de bienvenida para México, Colombia y Argentina."""
        import threading
        def _worker():
            logger.info("Iniciando precalentamiento de voz soberana Sol AI...")
            for c in ["MX", "CO", "AR"]:
                try:
                    cls.get_audio_bytes(cls.WELCOME_TEXT, country_or_currency=c, speed=1.0)
                    logger.info(f"Voz precalentada exitosamente para {c}")
                except Exception as e:
                    logger.warning(f"Precalentamiento de voz falló para {c}: {e}")

        t = threading.Thread(target=_worker, daemon=True, name="BuildSolVoicePrewarm")
        t.start()
