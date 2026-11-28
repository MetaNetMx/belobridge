# ⚡ BeloBridge: Agente Conversacional de Remesas y Pagos Transfronterizos

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com/)
[![Railway](https://img.shields.io/badge/Railway-Deploy-0B0D0E?style=for-the-badge&logo=railway)](https://railway.app/)
[![Belo](https://img.shields.io/badge/Sponsor-Belo-7928CA?style=for-the-badge)](https://www.belo.app/)
[![Hackathon](https://img.shields.io/badge/Hackathon-30X%20%26%20Makers-00DF8F?style=for-the-badge)](https://hackradar.30x.com/)

> **Proyecto Oficial del Equipo PasoCero**  
> **Reto:** Belo · Plata sin Fronteras  
> **Participantes:**  
> - **José Ramírez** (`@joseramirez2861` | Fullstack AI & Software Architect)  
> - **Odra Mathison** (`@odramathison` | Data & Business Strategy)  
> - **Ricardo Matute** (`@ricardomatute` | Product, Marketing & Developer)

---

## 📌 Contexto y Problema en América Latina

En América Latina, más de **$150,000 millones de dólares** se transfieren anualmente en remesas e intercambios transfronterizos entre familias, trabajadores remotos y comercios. Sin embargo, el sistema financiero tradicional sigue imponiendo barreras críticas:

1. **Comisiones abusivas:** Las remesadoras tradicionales (Western Union, MoneyGram, bancos) cobran entre **6% y 10% en comisiones explícitas y spreads cambiarios ocultos**.
2. **Lenta liquidación:** Las transferencias bancarias internacionales (red SWIFT) tardan de **24 a 72 horas hábiles** en acreditarse.
3. **Exclusión financiera:** Más del **45% de la población adulta en la región carece de cuenta bancaria formal**, forzando traslados físicos y trámites presenciales de cobro en efectivo.
4. **Fricción tecnológica:** Las billeteras cripto descentralizadas imponen conceptos intimidantes (gas fees, redes L1/L2, frases semilla, slips) que generan desconfianza y errores costosos en usuarios cotidianos.

---

## 🚀 La Solución: BeloBridge

**BeloBridge** es un agente financiero conversacional de inteligencia artificial que democratiza los pagos transfronterizos a través de la infraestructura de **dólares digitales (USDT/USDC)** de **Belo**:

- **💬 Interacción en Lenguaje Natural:** El usuario se comunica como si conversara con un contacto en WhatsApp:  
  *— "Manda 1,000 pesos mexicanos a Colombia a @odramathison"*
- **⚡ Cotización y Ruteo Óptimo en Tiempo Real:** El motor financiero consulta paridades en tiempo real y convierte moneda local a dólares digitales y de dólares digitales a moneda local, reduciendo el costo total a **menos del 1% (0.8% de fee Belo)**.
- **🛡️ Seguridad Estricta con *Human-in-the-Loop*:** Siguiendo las recomendaciones de seguridad para software financiero crítico, **el agente nunca ejecuta una transacción de forma autónoma sin confirmación explícita**. Se genera una tarjeta interactiva con desglose transparente y se exige aprobación humana antes de mover fondos.
- **⏱️ Acreditación Instantánea y Comprobante Verificado:** Los fondos llegan en segundos al `@belotag` del destinatario, generando un comprobante digital auditable con ID de transacción único.

---

## 📊 Comparativa Económica

| Parámetro | Remesadora Tradicional | BeloBridge (con Belo) | Beneficio |
| :--- | :---: | :---: | :---: |
| **Comisión promedio** | 7.5% - 10.0% | **0.8%** | **Ahorro de hasta 90%** |
| **Tiempo de entrega** | 24 a 72 horas | **Menor a 2 segundos** | **Liquidación instantánea** |
| **Requisitos del receptor** | Cuenta de banco tradicional o cobro en sucursal | **Cuenta Belo (`@belotag`)** | **Inclusión financiera 100% móvil** |
| **Experiencia de usuario** | Formulario bancario extenso | **Chat conversacional intuitivo** | **Cero tecnicismos** |

---

## 🏗️ Arquitectura del Sistema

```mermaid
flowchart TD
    User["👤 Usuario (Web / WhatsApp)"] -->|Lenguaje natural| UI["💻 Frontend Reactivo (Tailwind CSS)"]
    UI -->|REST API / JSON| API["⚡ Backend FastAPI (Python 3.12)"]
    
    subgraph "Core de Inteligencia & Seguridad"
        API --> NLP["🧠 Motor de Agente Conversacional"]
        NLP --> Entity["Extracción de Entidades (Monto, Origen, Destino, Belotag)"]
        Entity --> Guardrail{"🛡️ Guardrail Engine (Human-in-the-Loop)"}
        Guardrail -->|1. Genera Cotización + Token de Aprobación| Card["📋 Tarjeta Interactiva de Confirmación"]
    end
    
    Card -->|2. Aprobación Explícita del Usuario| Exec["🚀 Ejecutor de Transferencias"]
    
    subgraph "Riel Financiero Belo"
        Exec --> BeloService["🔗 Belo Service / Protocol Connector"]
        BeloService --> Ledger["🪙 Belo Digital Dollars (USDT/USDC)"]
        Ledger --> Recipient["📲 Acreditación Instantánea en @belotag"]
    end
```

---

## 🔌 API Endpoints & MCP (Model Context Protocol)

| Método | Endpoint | Protocolo | Descripción |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | REST | Verificación de salud y estado de arquitectura v2.1. |
| `GET` | `/api/rates` | REST | Tasas de cambio en vivo respecto a USDT (MXN, COP, ARS, BRL, USD). |
| `GET` | `/api/wallet` | REST | Consulta de saldo disponible de la billetera en memoria. |
| `GET` | `/api/rules` | REST | Políticas de límites y gobernanza de banca agéntica. |
| `POST` | `/api/chat` | REST | Procesa lenguaje natural con historial multi-turn y guardrails. |
| `POST` | `/api/confirm-transfer` | REST | Ejecuta la transferencia con token de aprobación firmado y clave de idempotencia. |
| `POST` | `/mcp` | JSON-RPC 2.0 | Servidor nativo MCP compatible con Claude Code, Goose y agentes de IA. |
| `GET` | `/api/mcp/tools` | REST / MCP | Especificación de esquemas JSON-Schema de las herramientas MCP. |
| `GET` | `/receipt/{tx_id}` | HTML | Comprobante digital oficial con hash SHA-256 e impresión PDF. |
| `GET` | `/receipt/{tx_id}/json` | JSON | Descarga del comprobante criptográfico verificado en JSON. |

---

## 🛡️ Políticas y Gobernanza de Banca Agéntica

1. **Human-in-the-Loop Obligatorio:** Ninguna transferencia se ejecuta sin aprobación expresa del usuario.
2. **Tokens Únicos con TTL de 120s:** Previene ataques de reproducción (Replay Attacks) y arbitraje de tasas obsoletas.
3. **Idempotencia Garantizada:** Soporte de `X-Idempotency-Key` para evitar dobles cobros ante reintentos de red.
4. **Límites de Seguridad:** Tope de **$1,000 USD** por operación y **$5,000 USD** acumulados por día.
5. **Aritmética Decimal Exacta:** Cero centavos huérfanos gracias a precisión de punto fijo con `Decimal`.
6. **Escudo Anti-Devaluación:** Cálculo transparente de poder adquisitivo blindado en dólares digitales Belo.

---

## 🛠️ Instalación y Ejecución Local

### Prerrequisitos
- Python 3.10 o superior
- Git

### 1. Clonar el repositorio
```bash
git clone https://github.com/MetaNetMx/belobridge.git
cd belobridge
```

### 2. Instalar dependencias
```bash
pip install -r requirements.txt
```

### 3. Ejecutar el servidor
```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8050 --reload
```

Abre tu navegador en: **`http://127.0.0.1:8050`**

---

## 🐳 Despliegue con Docker y Railway

### Dockerfile
El repositorio incluye un `Dockerfile` optimizado multi-arquitectura:
```bash
docker build -t belobridge .
docker run -p 8080:8080 -e PORT=8080 belobridge
```

### Despliegue en Railway
1. Vincula el repositorio a Railway o ejecuta:
   ```bash
   railway up --service belobridge
   ```
2. La configuración declarativa se encuentra en `railway.toml`.

---

## 📜 Licencia

Código abierto bajo términos permisivos de uso para el Hackathon 30X & Makers.

---

*Desarrollado con ❤️ para el **Hackathon 30X & Makers** · Reto Belo Plata sin Fronteras · Noviembre 2026*
