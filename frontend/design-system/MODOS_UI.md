# Modos de interfaz BeloBridge

## Belo en vivo vs cuenta de práctica (no es “demo rota”)

| Estado en UI | Significado |
|--------------|-------------|
| **Belo conectado · en vivo** | OAuth + MCP respondiendo: saldos/paridades desde Belo B2B. Las remesas siguen requiriendo **tu autorización** (HITL). |
| **Cuenta de práctica** | *Digital Twin*: la app muestra saldos y cotizaciones del motor local cuando no hay token MCP en el servidor (p. ej. Railway sin `BELO_ACCESS_TOKEN`). **No mueve dinero real** hasta conectar credenciales del reto. |

El reto Belo / hackathon espera integración **MCP real** en el entorno del equipo; en producción pública suele usarse práctica hasta configurar variables en Railway.

---

## Dispositivo (móvil vs computadora)

Al cargar, `device-layout.js` marca `<html class="belo-device-mobile|desktop">` según ancho, touch y hover (teléfonos grandes incluidos).

| | Móvil | Escritorio |
|---|--------|------------|
| Texto / botones | Más grande, mín. ~48px de alto en acciones | Escala estándar Belo |
| Saldo | Franja colapsable (una línea + “Ver detalle”) | Saldo completo visible |
| Chat | Scroll central + entrada fija abajo | Misma estructura, más aire horizontal |

## Modo normal (sin parámetros en la URL)

Pensado para familias y usuarios como “la abuelita”:

- Chat y botón grande **Hablar mi remesa**
- Atajos **🇺🇸 → país** (México, Colombia, Venezuela, Argentina, Brasil PIX)
- Tabla de tipos de cambio en modal
- Sin IDs de voz, sin Inspector MCP, sin GitHub

## Modo avanzado

URL: `?modo=avanzado`

Para alguien técnico-curioso que prueba la demo:

- Enlaces a GitHub y botón **Técnico** (Inspector MCP resumido)
- La experiencia principal sigue siendo el chat

## Modo juez (hackathon / evaluación)

URL: `?modo=juez`

Para jurados del reto Belo / 30X:

- Todo lo de avanzado
- Inspector MCP visible en la barra superior
- Atajo oculto “Probar voz (jueces)”
- Prueba de integración Belo B2B y MCP en pantalla

## Modo desarrollador

URL: `?dev=1` (combinable con otros)

- Muestra referencias internas de voz (`voiceId`) junto al texto amigable
- Solo para debugging; nunca en demo pública

Ejemplos:

- Producción abuelita: `https://belobridge-production.up.railway.app/`
- Pitch jueces: `https://belobridge-production.up.railway.app/?modo=juez`