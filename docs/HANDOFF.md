# Handoff Técnico del Equipo · Águila (`hack-cchc-2026/1x100`)

**[Índice maestro de documentación](INDEX.md)** · **[Material oficial de entrega](entrega/README.md)** · **[Detalle técnico y API](README_TECNICO.md)**

> **Última actualización:** sábado 19-dic-2026 · **Congelamiento interno:** domingo 20-dic, 08:30 CLT · **Entrega oficial:** domingo 20-dic, 09:00 CLT  
> **Repo oficial:** `https://github.com/hack-cchc-2026/1x100` · **Rama base:** `main`  
> **URL pública 24/7 (Cloudflare + OCI ARM64):** **https://aguila.feliperiquel.me** *(Landing `/` · App `/app`)*

---

## 1. Estado verificado de `main`

- **Tests base verificados:**
  - Backend: `.\.venv\Scripts\pytest.exe -q` → **105 passed, 3 skipped** *(los 3 skipped son integración PostgreSQL cuando `AGUILA_TEST_POSTGRES_URL` no está definido; con PostgreSQL temporal activo pasan 108/108)*.
  - Frontend: `node --experimental-strip-types --test photoCheck.test.mjs audio.test.mjs normativeCheck.test.mjs offline.test.mjs planCache.test.mjs planLayout.test.mjs plans.test.mjs` → **33 pass, 0 fail** · `npx tsc --noEmit` OK · `npm run build` OK.
- **Capacidades clave ya integradas en `main`:**
  - **Motor normativo y planos (PR #46 `f2cdc74`):** **114 criterios locales** (`111` borradores SQL incl. 27 reglas `RIC-L01..L27` + `3` CDT 3ª ed. 2018) y `Plano_demo_Aguila_A101.pdf` (`DEPTO-302`, revisión `C`) con **5 recintos y 9 controles** (incluyendo zona húmeda de baño).
  - **Evidencia multimodal y acústica (PR #34, #42, #44):** validación de nitidez + blur direccional a `640 px`, hasta **4 fotos** por control y por turno del copiloto (`768 px` en VLM / `1280 px` en bóveda), guardrails visuales (`aguila/domain/visual_policy.py` + `aguila/backend/visual_evidence.py`) y prueba acústica de **5 s** (`250 ms` de descarte inicial, **3 a 5 golpes** (se usan los 3 más parejos), decisión del inspector en el informe, telemetría `tap_summary` enviada a Gemma).
  - **Copiloto y UX móvil (PR #36, #37, #40, #41):** sistema visual bloqueado en [`docs/BRAND.md`](BRAND.md) (Foreman Opción B: Basalto y Caliza + Field Instrument `/app`), flujo voice-first (**Hablar con Águila** + texto colapsable), indicador `"Águila pensando..."` con traza desplegable (`reasoning_steps`), `sw.js` (`aguila-shell-v22`) y `Cache-Control: no-cache, no-store, must-revalidate` en `/sw.js` e `/index.html`.
  - **Paquete oficial y banco de fotos (PR #47, #49):** [`docs/entrega/`](entrega/README.md) actualizado con presentación, manual MD/PDF, Excel y demo Los Boldos; `data/demo/fotos-muestra-fallas/` con 16 fotos de fallas Wikimedia Commons y su `ATRIBUCION.md`.
  - **Centralización documental (esta actualización):** [`docs/INDEX.md`](INDEX.md) como punto único de entrada, métricas unificadas contra [`docs/PROBLEMA_PITCH.md`](PROBLEMA_PITCH.md) en documentación y landing (`494` / `82%` / `28 a 33 d`), `docs/negocio/` marcado como archivo histórico y PRs documentales previos consolidados.

---

## 2. Infraestructura viva (24/7)

| Pieza | Dónde corre | URL / Acceso | Estado |
| :--- | :--- | :--- | :--- |
| **App completa (Landing + PWA + API)** | OCI ARM64 (`aguila_api`, Docker `mem_limit: 512m`, volumen persistente) detrás de `microtoodles_caddy` | **https://aguila.feliperiquel.me** *(respaldo: `https://pedropenedol.duckdns.org`)* | Activa (`/` · `/app` · `/api/v1/health` · `/sw.js` `aguila-shell-v22`) |
| **Inferencia IA (Ollama `gemma4:e2b` + `faster-whisper` CPU)** | PC escritorio GTX 1660 de Felipe (`C:\aguila-gpu`) | Conectado desde OCI vía variables de entorno privadas (pedir token a Felipe si hace falta) | Activa (`REMOTE_LLM` + modo visual cuando `VLM_DRY_RUN=false`) |
| **Respaldo sin conexión** | Generador HTML local + JSON Los Boldos + PPTX/PDF | [`docs/entrega/README.md`](entrega/README.md) | Listo para operar 100% local |

> [!CAUTION]
> **OCI es un servidor compartido** (`crafty`, `microtoodles_engine`, `microtoodles_caddy`, `jd_legacy_server`, `tooodles`). **No tocar ni detener ninguno de esos contenedores.** Para actualizar `aguila_api` tras un merge a `main`, ejecutar únicamente en `/home/ubuntu/aguila`:
> ```bash
> git pull origin main && docker compose -f docker-compose.oci.yml up -d --build
> ```
> Verificar luego `GET /api/v1/health` (`status: "ok"`) y `GET /sw.js` (`aguila-shell-v22`).

---

## 3. Estado de PRs abiertos para revisión del equipo

Tras consolidar y cerrar los PRs documentales #43 y #45 en la rama de centralización documental, los PRs funcionales abiertos por revisar en el repo son:

| PR | Enfoque | Qué validar antes de mergear |
| :---: | :--- | :--- |
| **#48** | Simplificar el flujo del inspector para la demo | Contrastar contra `main` tras los cambios de multi-foto/5 s (`PR #44`), correr `pytest`, pruebas Node (`33`), `tsc --noEmit` y `npm run build`, y verificar que no degrade el flujo offline ni el cierre humano obligatorio. |
| **#50** | Activar RLS en el esquema `normativa` (Supabase/PostgreSQL) | Revisar migración SQL, políticas de lectura/escritura y correr pruebas con `AGUILA_TEST_POSTGRES_URL` si aplica antes de mergear. |

---

## 4. Checklist final antes del domingo 20-dic 08:30 CLT

1. **Decisión de PRs funcionales (#48 y #50):** revisar y decidir antes del congelamiento de las 08:30; si se mergea código, re-desplegar `aguila_api` en OCI y comprobar `https://aguila.feliperiquel.me/api/v1/health`.
2. **Ensayo físico en celular (Android Chrome):**
   - Abrir `https://aguila.feliperiquel.me/app` con señal para precargar `aguila-shell-v22`.
   - Recorrer `DEPTO-302` (`Plano_demo_Aguila_A101.pdf`, revisión `C`, excluyendo terraza → 5 recintos, 9 controles).
   - Probar voz (**Hablar con Águila**), foto validada (`640 px`, multi-foto), prueba acústica de **5 s**, **Modo Avión**, sincronización y Bandeja del Encargado (**Proponer soluciones** + cierre **Antes vs. Después**).
   - Tener listo respaldo offline ([`docs/entrega/README.md`](entrega/README.md)) y video de 90 s por si falla el Wi-Fi del recinto.
3. **Verificación en plataforma `hack2026.communityos.io`:** confirmar que la ficha del proyecto, el enlace al repositorio y la declaración de trabajo previo / IA / datos sintéticos coinciden con [`README.md`](../README.md) y [`docs/entrega/02_Manual.md`](entrega/02_Manual.md).
