"""
BeloBridge Security Utilities & Data Protection Module
Provides redactors, sanitizers, and security headers to protect PII, tokens, and credentials.
"""
import re
from typing import Any, Dict

def scrub_secrets(text: Any) -> str:
    """Elimina proactivamente cualquier rastro de tokens JWT, API keys, emails y cabeceras de autorización."""
    if not isinstance(text, str):
        text = str(text) if text is not None else ""
    if not text:
        return ""

    # 1. Redact JWT tokens (Belo access / refresh tokens)
    t = re.sub(r'eyJ[a-zA-Z0-9_\-]+\.[a-zA-Z0-9_\-]+\.[a-zA-Z0-9_\-]+', '[REDACTED_JWT]', text)
    # 2. Redact Sol AI / BuildSol API keys (sol_...)
    t = re.sub(r'sol_[a-zA-Z0-9]{16,}', '[REDACTED_SOL_KEY]', t)
    # 3. Redact Bearer Authorization headers
    t = re.sub(r'Bearer\s+[a-zA-Z0-9_\-\.]+', 'Bearer [REDACTED_TOKEN]', t, flags=re.IGNORECASE)
    # 4. Redact dynamic client IDs
    t = re.sub(r'dyn_[a-zA-Z0-9]{16,}', '[REDACTED_CLIENT_ID]', t)
    # 5. Redact personal emails
    t = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[REDACTED_EMAIL]', t)
    return t

def sanitize_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    """Recorre recursivamente un diccionario para ofuscar campos sensibles."""
    if not isinstance(data, dict):
        return data

    sanitized = {}
    sensitive_keys = {"token", "access_token", "refresh_token", "api_key", "password", "secret", "private_key", "authorization"}

    for k, v in data.items():
        if any(sk in k.lower() for sk in sensitive_keys):
            sanitized[k] = "[REDACTED]"
        elif isinstance(v, dict):
            sanitized[k] = sanitize_dict(v)
        elif isinstance(v, list):
            sanitized[k] = [sanitize_dict(item) if isinstance(item, dict) else (scrub_secrets(item) if isinstance(item, str) else item) for item in v]
        elif isinstance(v, str):
            sanitized[k] = scrub_secrets(v)
        else:
            sanitized[k] = v

    return sanitized
