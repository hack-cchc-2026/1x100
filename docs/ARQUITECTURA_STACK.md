# Arquitectura y stack tecnológico implementado · Águila 2.0

> Actualización: 19-12-2026 · Sincronizado con el código real en `main`.  
> Ver también: [Índice maestro](INDEX.md) · [Detalle técnico y endpoints](README_TECNICO.md) · [Sistema visual](BRAND.md) · [Guardas visuales](AGENTE_VISUAL_VALIDACION.md).

---

## 1. Stack real implementado en `main`

| Componente | Tecnología real | Rol en el sistema | Estado |
| :--- | :--- | :--- | :--- |
| **Frontend PWA** | React 19 + TypeScript + Vite 6 | Portada `/` (Opción B: Basalto y Caliza) y app móvil `/app` con roles separados (Inspector / Encargado) | Implementado |
| **Estilos y diseño** | CSS nativo con tokens en `frontend/src/theme.css` (`docs/BRAND.md`) | Alto contraste bajo sol directo, `Space Grotesk` + `Inter` + `JetBrains Mono`, radios técnicos `6px`/`8px`/`10px` | Implementado |
| **Planos en navegador** | `pdfjs-dist` (`PlanImport.tsx`, `planRooms.ts`) | Lectura local de rótulos PDF (máx. 20 MB / 40 págs., SHA-256) sin subir el PDF al servidor | Implementado |
| **Offline-first** | IndexedDB (`idb.ts`) + Service Worker (`sw.js`, `Cache-Control: no-cache`) | Precarga de protocolos/plano demo y cola idempotente (`op_id` + `SHA-256`) | Implementado |
| **Percepción en el celular** | Web Speech API + Laplaciano 2D a `640 px` + desenfoque direccional (`photoCheck.ts`) + FFT 12 bandas (`tapSpectrum.ts`, `audioTap.ts`) | Guía por voz, hasta 4 fotos validadas `<150 KB`, golpe acústico de 5 s (3 a 6 impactos, descarte inicial `250 ms`) | Implementado |
| **Backend API** | Python 3.12 + FastAPI + Pydantic | Máquina de estados R3 (`A = C + O + P`), entrecruce normativo, remediación, bóveda `SHA-256`, reportes versionados | Implementado |
| **Persistencia** | SQLite WAL (por defecto) + PostgreSQL opcional (`psycopg`, `docs/POSTGRES.md`) | Sesiones, controles, observaciones, outbox y decisiones humanas | Implementado |
| **Catálogo normativo local** | 114 criterios locales (`111` SQL borrador OGUC/RIC/RIDAA/DS 50 + `3` CDT 3ª ed. 2018) | Búsqueda offline instantánea + entrecruce por control (incluye baño accesible OGUC-A21 y zona húmeda RIC-L17) | Implementado |
| **Agente conversacional y visión** | Orquestador híbrido 1-turno (`agent.py` + `visual_evidence.py`) -> nodo `scripts/inference_node.py` -> Ollama `gemma4:e2b` (`think: false`) + `faster-whisper` (`small`, CPU `int8`, PyAV) | Voz a texto, cruce normativo + telemetría DSP (`tap_summary`), consulta visual multi-foto (hasta 4 fotos, `768 px` en lote), traza de razonamiento (`reasoning_steps`) y fallback determinista offline | Implementado |
| **Agente de soluciones** | `remediation_agent.py` + `remediation.py` + `obra_contexto.py` | Propone 2-3 soluciones; el encargado elige y se calcula presupuesto, recursos y cruce con Gantt (`config/obra_demo.yaml`) | Implementado |
| **Identidad y acceso** | Simulador local (`development`) + Supabase Auth opcional (`AGUILA_ENV=production`, cookie `HttpOnly`) | Aislamiento por obra (`site_id`) y rol (`INSPECTOR`, `SITE_MANAGER`, `QUALITY_LEAD`) | Implementado |
| **Despliegue 24/7** | Docker multi-stage en OCI ARM64 (`aguila_api`, `mem_limit: 512m`) detrás de Caddy HTTPS + Cloudflare DNS | Sirve API + PWA compilada en `https://aguila.feliperiquel.me` | Desplegado |

---

## 2. Flujo de arquitectura de extremo a extremo

```text
Celular del Inspector (PWA React + Vite + IndexedDB + sw.js)
  |-- Plano PDF local (PDF.js) -> confirma recintos y 9 controles (DEPTO-302)
  |-- Evidencia offline: hasta 4 fotos (640 px + movimiento) + golpe 5 s (FFT 12 bandas)
  |-- Voz / Copiloto: Push-to-Talk + acciones rápidas + respaldo Escribir
  '-- Cola offline (op_id idempotente) -> sincroniza al recuperar señal
          |
          v
Backend FastAPI (OCI ARM64 · aguila/backend/)
  |-- Motor R3 (session_engine.py), 114 criterios locales y entrecruce por control
  |-- Bóveda de evidencias JPEG/WAV con SHA-256 (sin EXIF/GPS)
  |-- Agente conversacional (agent.py) + Guardas visuales (visual_evidence.py)
  |       '--> Nodo GPU remoto (scripts/inference_node.py: Whisper CPU + Ollama gemma4:e2b)
  |            Fallback determinista local si no hay señal o nodo
  |-- Agente de soluciones y cruce Gantt/presupuesto (remediation_agent.py + obra_contexto.py)
  '-- SQLite WAL (default) o PostgreSQL por obra (postgres.py)
```

---

## 3. Decisiones cerradas y límites vigentes

1. **Modelo principal (`gemma4:e2b` vía Ollama):** elegido por baja latencia (`think: false`), soporte multimodal nativo (`images`) y cero costo variable por token en demo. **Florence-2 (PR #28)** quedó excluido del alcance por consumo de RAM en servidor.
2. **Visión apagada por defecto en código (`VLM_DRY_RUN=true`):** nunca se envían imágenes a un nodo remoto sin habilitación explícita (`VLM_DRY_RUN=false` + `AGUILA_INFERENCE_URL` + `AGUILA_VLM_MODEL`). En la demo desplegada está configurada y verificable en `/api/v1/health` (`VISUAL_REMOTE_CONFIGURED`).
3. **DSP determinista para acústica + LLM para interpretación:** Ollama no recibe audio crudo de golpes; el DSP local (`tapSpectrum.ts` + `acoustic.py`) extrae distancia espectral, ratio de baja frecuencia y centroide, y pasa `tap_summary` al agente para cruzarlo con `CDT-CER-01`.
4. **Supervisión humana inviolable:** ninguna foto, audio o salida del agente cierra hallazgos ni certifica cumplimiento normativo. Las 111 reglas SQL son borradores referenciales sujetos a validación profesional.
5. **Pendientes para producción con cliente real:** almacenamiento de objetos persistente para fotos/audios (GCS `southamerica-west1` o Supabase Storage), paridad de tablas de entrecruce/remediación en `postgres.py`, pruebas con usuarios reales en Supabase Auth y revisión jurídica de los criterios en borrador.
6. **Fase 2 (fuera del MVP):** drones DAN 151 y termografía para obra gruesa y fachadas sobre el mismo motor contractual.
