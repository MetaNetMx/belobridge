# Auditoría · BeloBridge y workspace `30x portal`

**Fecha:** 28 nov 2026  
**Repositorio:** [MetaNetMx/belobridge](https://github.com/MetaNetMx/belobridge)  
**Copia local:** `BeloBridge/`

---

## 1. Resumen ejecutivo

| Área | Estado | Notas |
|------|--------|--------|
| Arquitectura | ✅ Sólida | FastAPI + agente + MCP Belo + voz BuildSol |
| Frontend | ⚠️ Monolito | Un solo `index.html` (~1.2k líneas HTML+JS) |
| Marca visual | ⚠️ Desalineada | Usaba colores tipo Vercel (#7928CA) — corregido con design system |
| Seguridad | ✅ Buena base | OWASP headers, rate limit, scrub secrets |
| CI/CD | ✅ | GitHub Actions 3.11/3.12 + e2e |
| Secretos locales | ⚠️ Riesgo | Tokens/keys en disco fuera de git; carpeta padre con duplicados |
| Repo GitHub | ℹ️ | 0 stars/forks; README rico en local |

---

## 2. Estructura del proyecto

```
BeloBridge/
├── backend/          # FastAPI, agent, belo_client, voice_service, security_utils
├── frontend/         # index.html + design-system/
├── .github/workflows/ci.yml
├── Dockerfile, railway.toml
└── requirements.txt
```

**Backend:** `main.py` expone `/api/chat`, wallet, MCP, voz, confirm-transfer; sirve `/` y `/static/*`.

**Frontend:** SPA conversacional sin bundler; Tailwind CDN + Font Awesome.

**Workspace padre (`30x portal`):** scripts de hackathon, scratch, tokens JSON duplicados, entregables — no forman parte del repo limpio; conviene no mezclar despliegue con esa carpeta.

---

## 3. Hallazgos de seguridad

1. **`.gitignore`** excluye `*token*.json`, `*key*.json` — correcto.
2. **En disco local** existen `backend/belo_token.json`, `backend/buildsol_key.json` — no deben commitearse ni subirse a Railway en logs.
3. **`CORS allow_origins=["*"]`** — aceptable para demo pública; en producción restringir dominios.
4. **`security_utils.py`** — ofuscación de secretos en respuestas (verificar en rutas de error).
5. **`voice_cache/*.mp3`** — archivos binarios en tree; considerar `.gitignore` o LFS para no inflar el repo.

---

## 4. Calidad y mantenibilidad

| Tema | Recomendación |
|------|----------------|
| Frontend monolítico | Extraer JS a `app.js` y plantillas de tarjetas |
| Tests | `test_e2e_v3.py` en CI; añadir tests unitarios agent/parser |
| Tokens de diseño | Centralizados en `frontend/design-system/` |
| Versión | README y API en 3.1.0 — alinear badges y tags en GitHub |

---

## 5. Alineación con belo.app/mx

- Mensaje producto: remesas, multimoneda, tarjeta, SPEI — coherente con el agente BeloBridge.
- Marca: púrpura **#6B00F9**, navy **#0D1E44**, verde **#00FFB2**, fuente **Inter**.
- Design system aplicado en `frontend/design-system/` e integrado en `index.html`.

---

## 6. Próximos pasos sugeridos

1. Push del design system al repo remoto.
2. Eliminar o mover secretos de la carpeta padre del hackathon.
3. Favicon y logo SVG oficial belo en header.
4. Modo claro opcional (belo marketing es mayormente dark).