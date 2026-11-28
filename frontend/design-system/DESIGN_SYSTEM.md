# Belo Design System · BeloBridge

Sistema visual derivado de [belo.app/mx](https://www.belo.app/mx) y la guía de marca pública de belo.

## Paleta

| Token | Hex | Uso |
|-------|-----|-----|
| `belo-purple` | `#6B00F9` | CTAs, acentos, gradientes |
| `belo-navy` | `#0D1E44` | Fondos profundos, hero |
| `belo-green` | `#00FFB2` | Éxito, “live”, comisión 0% |
| `belo-ink` | `#0A0E1A` | Fondo app |
| `belo-surface` | `#121A2E` | Inputs, paneles |

## Tipografía

- **Sans:** Inter (400, 500, 600, 700)
- **Mono:** paridades, MCP, wallets
- **Base app:** 17px (`--belo-text-base-size`), cuerpo amplio tipo landing belo
- **Morado en dark:** usar `--belo-purple-text` (#E8D5FF) o `--belo-purple-soft` (#C4A8FF); evitar `#6B00F9` solo en texto pequeño
- **Archivo:** `typography.css` — clases `belo-heading-lg`, `belo-body`, `belo-text-purple`, `belo-text-gradient`

## Componentes

- `.belo-glass` — paneles flotantes
- `.belo-btn-primary` / `.belo-btn-secondary` — acciones
- `.belo-chip` / `.belo-chip--accent` — quick actions
- `.belo-badge-live` — estado en vivo
- `.belo-gradient-brand-h` — gradiente marca

## Integración Tailwind

En `index.html`, `theme.extend.colors.belo` refleja estos tokens para clases `bg-belo-purple`, `text-belo-green-dim`, etc.

## Archivos

- `tokens.css` — variables CSS
- `components.css` — utilidades y componentes

Servidos vía FastAPI: `/static/design-system/*.css`