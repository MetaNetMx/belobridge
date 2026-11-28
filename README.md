# ⚡ BeloBridge: Agente de Banca Transfronteriza y Voz Soberana

[![Live Demo](https://img.shields.io/badge/Demo%20en%20Vivo-Railway%20200%20OK-00FFB2?style=for-the-badge&logo=railway)](https://belobridge-production.up.railway.app)
[![Sponsor Belo](https://img.shields.io/badge/Fintech%20Sponsor-Belo%20B2B%20MCP-6B00F9?style=for-the-badge)](https://www.belo.app)
[![Sponsor BuildSol](https://img.shields.io/badge/Voice%20AI%20Sponsor-Sol%20AI%20Plus-0EA5E9?style=for-the-badge)](https://www.buildsol.ai)
[![Hackathon](https://img.shields.io/badge/Hackathon-30X%20%26%20Makers-FF0080?style=for-the-badge)](https://hackradar.30x.com)
[![Version](https://img.shields.io/badge/Release-v3.1.0-blue?style=for-the-badge)](https://github.com/MetaNetMx/belobridge)

> **BeloBridge Labs · Hackathon 30X & Makers (Noviembre 2026)**  
> **Reto:** Belo · Plata sin Fronteras & Banca Agéntica  
> **Autor & Arquitecto:**  
> - **José Ramírez** (`@joseramirez2861` | Solo Founder, Software Architect & Fullstack AI)

---

## 💡 El Problema y la Oportunidad en América Latina

Cada año se transfieren más de **150,000 millones de dólares** en remesas hacia Latinoamérica. A pesar de este volumen, el sistema financiero tradicional impone tres dolores críticos:

1. **Comisiones excesivas:** Las remesadoras convencionales cobran entre **6% y 10%** entre costos explícitos y spreads cambiarios desfavorables.
2. **Lenta acreditación:** Las transferencias bancarias internacionales demoran de **24 a 72 horas hábiles**.
3. **Barrera tecnológica y exclusión:** Las personas mayores o sin bancarización formal se sienten excluidas por formularios complejos o tecnicismos de billeteras cripto.

---

## 🚀 La Solución: BeloBridge v3.1

**BeloBridge** es un agente autónomo conversacional y de voz que permite enviar, cotizar y liquidar dinero entre países de América Latina con:

- **0.0% de comisión garantizada:** Transferencias gratuitas e instantáneas entre cuentas Belo (`@belotag`) usando el worker interno de liquidación.
- **Voz Soberana Latinoamericana con Sol AI (BuildSol):** El usuario puede dictar sus órdenes por voz y escuchar las respuestas del agente con entonaciones regionales nativas (México, Colombia, Argentina y Brasil).
- **Riel Instantáneo PIX para Brasil:** Pagos a cuentas brasileñas con tipo de cambio en tiempo real para el par USDT/BRL.
- **Seguridad Human-in-the-Loop (HITL):** Ningún fondo se transfiere sin autorización humana explícita dentro de una ventana de cotización garantizada de 60 segundos.
- **Comprobantes Criptográficos SHA-256:** Recibos digitales inmutables con código de verificación para compartir por WhatsApp o descargar en formato JSON y PDF.

---

## 🏛️ Arquitectura del Sistema

```mermaid
flowchart TD
    User["👤 Usuario (Voz o Texto)"] -->|Audio / Dictado| VoiceIn["🎙️ Web Speech API"]
    VoiceIn --> UI["💻 Interfaz Web Reactiva (Tailwind CSS)"]
    UI -->|REST API / JSON| API["⚡ Backend FastAPI (v3.1.0)"]

    subgraph "Inteligencia y Políticas"
        API --> Agent["🧠 Motor de Agente Conversacional"]
        Agent --> Guardrail["🛡️ Guardrail Human-in-the-Loop (TTL 60s)"]
        Guardrail --> Card["📋 Tarjeta Interactiva de Confirmación"]
    end

    subgraph "Ecosistema de Patrocinadores Oficiales"
        Card -->|Aprobación con OTP| BeloCore["💳 Servidor Belo B2B MCP (b2b.belo.app)"]
        BeloCore --> BeloOAuth["🔑 OAuth 2.0 PKCE (bifrost.belo.app)"]
        BeloCore --> BelotagSettlement["⚡ Liquidación @belotag (0% Comisión)"]
        BeloCore --> PixSettlement["🇧🇷 Riel PIX Brasil (USDT/BRL)"]
        
        Agent --> BuildSolTTS["🎙️ BuildSol SDK (Sol AI Plus)"]
        BuildSolTTS --> RegionalVoices["🔊 Acentos Nativos: MX, CO, AR, BR"]
    end

    BelotagSettlement --> Receipt["🧾 Comprobante Criptográfico SHA-256"]
    RegionalVoices --> AudioOut["🎧 Reproducción de Audio en Navegador"]
```

---

## 🛠️ Herramientas Oficiales MCP de Belo Integradas

| Herramienta MCP | Endpoint Conectado | Función en BeloBridge |
| :--- | :--- | :--- |
| `belo_get_balances` | `https://b2b.belo.app/mcp` | Consulta saldos y rendimientos de alcancías en vivo (USDT 3.32%, BRL 17.3%, ARS 19%). |
| `belo_list_contacts` | `https://b2b.belo.app/mcp` | Validación en tiempo real del directorio de destinatarios autorizados. |
| `belo_preview_transfer` | `https://b2b.belo.app/mcp` | Generación de cotización con 60s de vigencia y 0.0% fee en `@belotag`. |
| `belo_confirm_transfer` | `https://b2b.belo.app/mcp` | Ejecución atómica tras confirmación humana e Idempotency-Key. |
| `belo_preview_pix_payout` | `https://b2b.belo.app/mcp` | Cotización y ruteo hacia el sistema PIX de Brasil en reales brasileños. |
| `buildsol_speak` | `https://api.buildsol.ai` | Síntesis de voz regional soberana para inclusión financiera de accesibilidad. |

---

## 🎯 Guía Rápida de Evaluación para Jueces (2 Minutos)

1. **Abre la Demo en Producción:** [https://belobridge-production.up.railway.app](https://belobridge-production.up.railway.app).
2. **Escucha la Presentación con Voz Sol AI:** Haz clic en el botón `[ 🔊 Escuchar Bienvenida (Voz Sol AI) ]` en el mensaje inicial.
3. **Envía una Orden por Voz o Texto:**
   - Haz clic en `[ 🎙️ Hablar por Micrófono ]` o pulsa el chip `🇲🇽 1,000 MXN a 🇨🇴 @odramathison`.
   - Observa la cotización interactiva con cuenta regresiva de **60 segundos** y **0% de comisión**.
4. **Prueba el Pago a Brasil:** Pulsa el chip `🇧🇷 25 USDT a Brasil (PIX)` para cotizar en tiempo real el par USDT/BRL con la tasa de Belo.
5. **Aprobación Human-in-the-Loop:** Pulsa `Aprobar y Transferir en Belo` para ver la animación de confeti, la liquidación en ledger y el recibo criptográfico SHA-256.
6. **Abre el Inspector MCP:** Pulsa el botón `Inspector MCP` en la barra superior para auditar la traza JSON-RPC 2.0 y el estado de la conexión con Bifrost.

---

## 🔒 Auditoría de Seguridad y Cumplimiento OWASP

- **Cero Fuga de Credenciales:** Las variables sensibles (`BELO_ACCESS_TOKEN`, `BELO_REFRESH_TOKEN`, `SOL_API_KEY`) residen en variables de entorno privadas en Railway.
- **Filtro Automático de Ofuscación:** Módulo `security_utils.py` con censura proactiva de tokens JWT, llaves API y correos personales.
- **Rate Limiting Compatible con Proxy:** Detección de IP mediante cabeceras `cf-connecting-ip` y `x-forwarded-for` para evitar bloqueos cruzados.
- **Cabeceras HTTP de Seguridad:** Inyección de `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, y `Referrer-Policy`.

---

## 🚀 Instalación y Ejecución Local

### Prerrequisitos
- Python 3.11 o 3.12
- Git

### Pasos
```bash
# 1. Clonar el repositorio
git clone https://github.com/MetaNetMx/belobridge.git
cd belobridge

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Ejecutar suite de pruebas
python backend/test_e2e_v3.py

# 4. Iniciar el servidor local
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8050 --reload
```
Abre tu navegador en: `http://127.0.0.1:8050`

### Design System (marca belo)

Tokens y componentes en `frontend/design-system/` (colores oficiales **#6B00F9**, **#0D1E44**, **#00FFB2**, fuente **Inter**). Ver `frontend/design-system/DESIGN_SYSTEM.md` y auditoría en `AUDITORIA.md`.

---

*Desarrollado con dedicación para el **Hackathon 30X & Makers** · Reto Belo Plata sin Fronteras · Noviembre 2026*
