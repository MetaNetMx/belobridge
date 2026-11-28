# Modos de interfaz BeloBridge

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