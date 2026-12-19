# Handoff — Ramas, PRs e Infraestructura · Águila (`hack-cchc-2026/1x100`)

> **Corte:** sábado 19-dic-2026, 13:42 CLT (actualizado: PR #15 mergeado, nuevos PR #20, #21, #23, cambios en `sw.js`) · **Entrega final:** domingo 20-dic, 09:00 CLT (congelar 08:30)  
> **Repo:** https://github.com/hack-cchc-2026/1x100 · **Rama base:** `main` @ **`09dd1ed`**  
> **Antes de tocar nada:** lee `AGENTS.md` del repo (reglas abajo en §6).

---

## 1. Estado de `main` (lo que ya está en producción de la demo)

`main` @ `09dd1ed` está **verde**: `pytest -v` → **44 passed, 1 skipped** (el skip es `test_integracion_postgres`, requiere Postgres) · frontend `npx tsc --noEmit` OK · `node --experimental-strip-types --test` → **19 pass** · `npm run build` OK.

| PR | Rama | Qué aportó | Merge |
| :---: | :--- | :--- | :---: |
| #18 | `chore/vercel-frontend-config` | `frontend/vercel.json`: rewrites SPA `/app`, proxy `/api/*` → backend, `no-cache` en `/sw.js` | `09dd1ed` |
| #17 | `feat/pwa-install-banner` | `InstallPromptBanner.tsx` (Android 1 toque / guía iOS), `sw.js` → `aguila-shell-v14` | `08a743e` |
| #16 | `fix/pwa-offline-galaxy-a56` | Precarga `/app` + PDF demo, íconos PNG 192/512, `AccessGate` en `localStorage` + timeout 4 s, timeout 16 s en `/agent/turn`, cleanup de micrófono | `127a86a` |
| #14 | `feat/agente-conversacional` | Agente híbrido (`agent.py`), catálogo de 87 reglas (`normativa_catalog.py`), `scripts/inference_node.py` (Ollama `gemma4:e2b` + `faster-whisper`), guardrails de seguridad | `f1756d3` |
| #13 y anteriores | varias | Marca Cordillera & Obra, landing `/`, roles Inspector/Encargado, R3, planos PDF, migraciones normativas | — |

---

## 2. PRs abiertos y recientes

> **Actualización 13:42:** PR #15 ya está mergeado. Confirmar en GitHub si PR #19 sigue en Draft o si ya entró a `main`; el handoff original decía que no debía entrar antes de que OCI estuviera vivo.

| PR | Qué es | Estado al corte |
| :---: | :--- | :--- |
| #20 | Aviso del modo demo como "examen normativo de referencia"; RIC N° 11 y N° 04 con fecha de vigencia 12-07-2021 (Res. Ex. SEC 33.877 en RIC 11); OGUC-A21 con mínimo 3,5 cm sin máximo | Aprobado, pendiente de fusión |
| #21 | Cruce normativo en los controles de inspección (sugerencia cumple / no cumple / requiere revisión; el encargado confirma) y control "Baño accesible" | Revisión de Felipe pedida; va después de #20 |
| #23 | Agente de soluciones y planificación (propone 2–3 opciones, el encargado elige, arma recursos, presupuesto y plazos; cifras como estimados de referencia). En modo demo, los días cuentan como hábiles | Revisión de Felipe pedida; va después de #21. Rama base: `claude/project-thread-df8thv`, no #21 |
| #15 | PostgreSQL opcional | **Mergeado** |

**Cambio en `sw.js`:** según el dueño, hubo cambios en `frontend/public/sw.js` en #20/#21/#23 o en otra rama. Regla del repo: si se toca `sw.js`, subir `CACHE_NAME` (hoy `aguila-shell-v14`). **Confirmar el valor final de `CACHE_NAME` en `main` antes de la demo** y probar una actualización en el Galaxy A56.

**Riesgo de la demo:** el proxy de `frontend/vercel.json` apunta a OCI (`pedropenedol.duckdns.org`), que aún no está desplegado. Si #19 está en `main`, revertir el proxy al quick tunnel hasta que OCI responda, o la demo pierde el backend.

### PR #19 · `fix/docker-multistage-and-oci-proxy` (`40989a6`) — https://github.com/hack-cchc-2026/1x100/pull/19

### PR #19 · `fix/docker-multistage-and-oci-proxy` (`40989a6`) — https://github.com/hack-cchc-2026/1x100/pull/19
- **Qué hace:**
  - `Dockerfile` multi-stage: compila `frontend/dist` (`node:22-slim`), instala `requirements-core.txt`, **copia `supabase/migrations`** (sin eso el contenedor cargaba solo 3 reglas en vez de 87) y arranca con `--port ${PORT:-8000} --proxy-headers`.
  - `.dockerignore`: agrega `**/node_modules/` y `.scratch/`.
  - `frontend/vercel.json`: cambia el proxy `/api/*` de `patient-bacterial-currently-proven.trycloudflare.com` → **`https://pedropenedol.duckdns.org`** (OCI).
- **Verificado:** `pytest -v` 44 passed / 1 skipped, JSON válido.
- **No verificado:** `docker build` todavía **no se ha ejecutado** (ni local ni en OCI).
- > [!WARNING]
  > **No mergear hasta que el backend esté vivo en OCI.** Si se mergea antes, Vercel redeploya apuntando `/api/*` a un host que aún no responde y la app pierde el backend.

### PR #15 · `feat/postgres-storage` (`64b7534`, de Codex) — **Mergeado**
- Postgres por obra (`aguila/backend/postgres.py`), `scripts/migrate_sqlite.py`, migración `20261219133000_aguila_storage.sql`, `docs/POSTGRES.md`.
- **Auditado:** `git merge-tree` contra `main` = **0 conflictos** (solo comparte `.env.example` y `app.py` en zonas disjuntas). No afecta las 87 reglas.
- **Revisión del 19-dic (~15:59 UTC):** sin bugs, con 45 pruebas en SQLite y 48 con PG. Riesgo: si alguien hace `db push` al proyecto Supabase Aguila, quedan ahí las tablas de operación. Las fotos/audios (`EvidenceVault`) **siguen en disco local**: este PR no los mueve a storage persistente.
- **Worktree local de Felipe:** `C:\Users\Mike\Documents\ChatGPT\águila\1x100-pg`.
- **Decisión acordada:** queda **fuera de la demo**, es para el despliegue del lunes. Ya está en `main`.

---

## 3. Limpieza de ramas (opcional, sin riesgo)

- **Locales obsoletas** (en la máquina de Felipe, ya mergeadas o cerradas): `feat/r3-guided-inspection-pwa`, `fix/audio-referencia-offline`, `fix/obra-acceso-informes`.
- **Refs remotas desactualizadas:** `origin/chore/vercel-frontend-config`, `origin/feat/agente-conversacional`, `origin/feat/pwa-install-banner`, `origin/fix/pwa-offline-galaxy-a56` y `origin/claude/project-thread-*` corresponden a PRs ya mergeados. Ejecuta `git fetch --prune` antes de asumir que existen.

---

## 4. Infraestructura viva (importante: hoy depende del notebook de Felipe)

| Pieza | Dónde corre | URL / acceso | Estado |
| :--- | :--- | :--- | :--- |
| Backend FastAPI + PWA (`uvicorn`, `gemma4:e2b`) | Notebook de Felipe | `https://patient-bacterial-currently-proven.trycloudflare.com` (quick tunnel `cloudflared`) | **Vivo**, la URL muere si se cierra `cloudflared` |
| Nodo de inferencia (Ollama `gemma4:e2b` + `faster-whisper` CPU) | PC de escritorio de Felipe, **GTX 1660** (`C:\aguila-gpu`) | `https://boulder-alice-grill-skilled.trycloudflare.com` (`/health`, `/chat`, `/transcribe`, token Bearer) | **Vivo**: `/chat` ~0,5 s directo con `think: false`, Whisper 34 ms en caliente |
| Frontend en Vercel | Vercel (`Root Directory: frontend`, preset Vite) | URL `.vercel.app` (pídesela a Felipe) | Configurado con `main`; el proxy apunta al quick tunnel o a OCI según el estado de #19 (verificar) |
| Backend 24/7 en OCI ARM64 | `ubuntu@pedropenedol.duckdns.org` (4 OCPU / 24 GB, Ubuntu 22.04, Docker) | `https://pedropenedol.duckdns.org` (vía `microtoodles_caddy` existente) | **NO desplegado todavía**: plan listo en §5 |

> [!CAUTION]
> **OCI es un servidor compartido.** Ahí corren `crafty` (4 servers de Minecraft), `microtoodles_engine`, `microtoodles_caddy`, `jd_legacy_server` y `tooodles`. Hay ~3,3 GB de RAM libre y **0 swap**. No detengas ni reconfigures nada de eso. En el `Caddyfile` (`/home/ubuntu/microtoodles/Caddyfile`) solo se **agrega** un bloque nuevo, con respaldo + `caddy validate` antes de `caddy reload`.

**Secretos:** la llave SSH de OCI, el token del nodo de inferencia y las credenciales de Vercel **se le piden a Felipe**; no se commitean ni van en este documento.

---

## 5. Próximos pasos priorizados

### P0 · Para la demo (hoy y mañana antes de las 08:30)
0. **Fusionar en orden:** #20 → #21 → #23, cada uno con revisión de Felipe (Pipin333). Antes de fusionar #19, confirmar que OCI responde.
0b. **Actualizar `CACHE_NAME` en `sw.js`** si cambió el archivo y verificar que el Galaxy A56 recibe la versión nueva.
1. **Ensayo físico en el Galaxy A56** (pendiente de verificación física): recargar una vez con señal (instala `aguila-shell-v14`), abrir el plano demo A101, probar voz real, pasar a Modo Avión, reconectar y revisar Antes/Después en el rol Encargado.
2. **Precalentar el modelo antes del pitch**: Ollama tiene `keep_alive: 15m`; llamar `/chat` y `/transcribe` en T-10 y T-3 min (un arranque en frío tarda ~13 s y cae a `DETERMINISTIC_FALLBACK`).
3. **QR en la Slide 10** de `Pitch_Aguila_2026.pptx` con la URL final (Vercel u OCI) + video de respaldo de 90 s.
4. **Docs para la rúbrica** (+20% según Anexo 1 de `Bases-CChC-2026.pdf`): responder las 5 preguntas obligatorias (quién es dueño, cuándo actúa, hasta dónde llega sola, cómo se corrige, qué necesita en una empresa real) en `README.md`, Ficha y Pitch. Además, `docs/ARQUITECTURA_STACK.md` todavía menciona Tailwind, OpenAI Agents SDK y Supabase Realtime (no se usan), y `docs/DOCUMENTO_CERO_AGUILA_V2.md §6` está desactualizado. El detalle está en `.scratch/research/AUDITORIA_BASES_DOCS_ERP_Y_DEMO_2026-12-19.md` (solo en la máquina de Felipe).
5. **Cumplimiento:** declarar el uso de asistentes de IA y modelos open-source, y que los datos son 100% sintéticos (Ley 19.628). Verificar que la PPTX no use logos CChC sin autorización.

### P1 · Despliegue OCI (opcional hoy, deseable para no depender del notebook)
1. En OCI: `git clone` del repo en `/home/ubuntu/aguila` y checkout de `fix/docker-multistage-and-oci-proxy`.
2. Crear `.env` (`chmod 600`, sin commitear) con `AGUILA_ENV=development`, `AGUILA_OFFLINE_MODE=true`, `AGUILA_INFERENCE_URL=<nodo GTX>`, `AGUILA_INFERENCE_TOKEN=<pedir a Felipe>` y `AGUILA_LLM_MODEL=gemma4:e2b`.
3. Crear `docker-compose.oci.yml` (sin commitear) con el servicio `aguila_api`, `mem_limit: 512m`, puerto `127.0.0.1:8010:8000`, volumen `aguila_oci_data:/app/data` y la red externa `microtoodles_default`. Luego `docker compose -f docker-compose.oci.yml up -d --build` (build nativo ARM64, entre 1 y 3 min; vigilar OOM porque no hay swap).
4. Agregar al Caddyfile el bloque `pedropenedol.duckdns.org { encode zstd gzip; reverse_proxy aguila_api:8000 }` y luego validar y recargar.
5. Verificar `https://pedropenedol.duckdns.org/api/v1/agent/status` → `rules_loaded: 87`. **Recién ahí** sacar #19 de draft y mergearlo (Vercel redeploya solo).

### P2 · Lunes (producción con datos reales, hoy en NO-GO)
- Mergear #15 (Postgres) tras actualizarlo con `main`.
- Mover `EvidenceVault` a un storage persistente (GCS `southamerica-west1` o Supabase Storage), usando la costura `Protocol EvidenceStore` ya diseñada.
- Poner tope de bytes con respuesta `413` en las subidas: hoy `await file.read()` no tiene límite.
- `AGUILA_ENV=production`, rotar el token de inferencia, URL fija y re-login guiado cuando expira la cookie de Supabase.
- Validación profesional de las 84 reglas que siguen en borrador.

El diseño completo de estos puntos está en `.scratch/research/AUDITORIA_CODEBASE_PRS_Y_PROD_2026-12-19.md` (máquina de Felipe).

---

## 5b. Extensiones de la app (desde el corte original)

- **Cruce normativo (#21):** en cada control de inspección hay un panel "Verificación normativa". El inspector mide, la app sugiere cumple / no cumple / requiere revisión, y el encargado confirma o descarta. Todo va marcado como "examen normativo de referencia".
- **Agente de soluciones (#23):** tras un hallazgo "no cumple", el encargado pide propuestas, elige una y el agente arma el plan. Elegir no cierra el hallazgo.
- **Roadmap del agente:** `docs/AGENTE_SOLUCIONES.md` (en #23).

## 6. Reglas del repo (de `AGENTS.md` y del equipo)

- **Nunca push directo a `main`.** Siempre rama `feat|fix|chore/<slug>`, PR y merge.
- Conventional Commits con encabezado de 72 caracteres como máximo.
- Correr `pytest -v` (y los tests del frontend si se toca `frontend/`) antes de mergear. **No debilitar ni borrar tests.**
- Cero secretos en git. Mantener `AGUILA_OFFLINE_MODE=true` y `*_DRY_RUN=true` por defecto.
- **Invariantes de producto:**
  - La IA o una foto **nunca cierran** un hallazgo: cerrar requiere decisión humana del Encargado de Obra.
  - El agente nunca instruye presurizar instalaciones (`RIDAA-R03`) ni abrir tableros energizados (`RIC-E04`, `RIC-E07`).
  - La landing `/` y `/app` no mencionan hackathon, track ni equipo.
- Si cambias `frontend/public/sw.js` o assets, **sube `CACHE_NAME`** (hoy `aguila-shell-v14`; confirmar el valor final en `main`).

---

## 7. Comandos útiles para retomar

```bash
git clone https://github.com/hack-cchc-2026/1x100.git && cd 1x100
git fetch --prune
python -m venv .venv && .venv/Scripts/pip install -r requirements-core.txt   # Windows
.venv/Scripts/python -m pytest -v                                            # esperado: 44 passed, 1 skipped
cd frontend && npm ci && npx tsc --noEmit && npm run build
gh pr view 19 && gh pr view 15
```

**Documentos de contexto** (en la máquina de Felipe, carpeta de artefactos de la conversación): `DOSSIER_INNOVACION_PITCH_AGUILA.md`, `DESGLOSE_COSTES_Y_UNIT_ECONOMICS_AGUILA.md`, `INFORME_MIKE_RESEARCHER_AGUILA.md` y `Pitch_Aguila_2026.pptx`.
