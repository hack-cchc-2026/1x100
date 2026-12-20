# Arquitectura y stack tecnológico implementado · Águila 2.0

> Actualización: integración Azure Foundry en `feat/azure-foundry-agents`, basada en `dev-pre`.
> Ver también: [Índice maestro](INDEX.md) · [Detalle técnico y endpoints](README_TECNICO.md) · [Sistema visual](BRAND.md) · [Guardas visuales](AGENTE_VISUAL_VALIDACION.md).

---

## 1. Stack implementado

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
| **Agentes de IA** | Azure Foundry `Conversacional`, `Visual`, `Reparacion` y `Reportador` v3, modelo `gpt-5-mini`, cliente REST con Entra en `foundry.py` | Consulta normativa, visión multi-foto, justificación de reparación y orden de informes. Fallback local. | Integrado en rama de trabajo |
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
  |       '--> Azure Foundry (4 agentes v3, gpt-5-mini)
  |            Fallback determinista local si no hay conexión o credencial
  |-- Agente de soluciones y cruce Gantt/presupuesto (remediation_agent.py + obra_contexto.py)
  '-- SQLite WAL (default) o PostgreSQL por obra (postgres.py)
```

---

## 3. Decisiones cerradas y límites vigentes

1. **Proveedor seleccionado (`foundry`):** cuatro agentes con un modelo GPT-5 Mini, contratos JSON estrictos y herramientas externas deshabilitadas. El nodo Ollama permanece como compatibilidad explícita (`legacy`). Ver [Integración Azure](INFERENCIA_AZURE.md).
2. **Visión apagada por defecto (`VLM_DRY_RUN=true`):** se habilita explícitamente con `VLM_DRY_RUN=false` y proveedor configurado. La configuración de agentes es verificable desde `/api/v1/agent/status`.
3. **DSP determinista para acústica + LLM para interpretación:** El modelo no recibe audio crudo de golpes; el DSP local (`tapSpectrum.ts` + `acoustic.py`) extrae distancia espectral, ratio de baja frecuencia y centroide, y pasa `tap_summary` al agente para cruzarlo con `CDT-CER-01`.
4. **Supervisión humana inviolable:** ninguna foto, audio o salida del agente cierra hallazgos ni certifica cumplimiento normativo. Las 111 reglas SQL son borradores referenciales sujetos a validación profesional.
5. **Pendientes para producción con cliente real:** almacenamiento de objetos persistente para fotos/audios (GCS `southamerica-west1` o Supabase Storage), paridad de tablas de entrecruce/remediación en `postgres.py`, pruebas con usuarios reales en Supabase Auth y revisión jurídica de los criterios en borrador.
6. **Fase 2 (fuera del MVP):** drones DAN 151 y termografía para obra gruesa y fachadas sobre el mismo motor contractual.
