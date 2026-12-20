# Águila · Copiloto de Inspección de Obra (Equipo 1X100 · Hack 2026 CChC)

**[Índice maestro de documentación](docs/INDEX.md)** · **[Material oficial de entrega](docs/entrega/README.md)** · **[Detalle técnico y API](docs/README_TECNICO.md)**

> **Demo en vivo 24/7:** **https://aguila.feliperiquel.me** *(Landing `/` · App `/app`)*  
> **Track:** 2 · Agentes para la obra · **Equipo 1X100:** Felipe Riquelme (Líder), Alexander Colque, Rodolfo Recabarren  
> **Traspaso técnico vigente:** [`docs/HANDOFF.md`](docs/HANDOFF.md) · **Archivo histórico de negocio:** [`docs/negocio/README.md`](docs/negocio/README.md)

## Qué problema resuelve y para quién

En la etapa de **terminaciones y preentrega** de edificación residencial en altura en Chile, la gestión tardía y poco trazable de observaciones dificulta al jefe o encargado de obra saber **qué controles siguen pendientes y qué se corrigió con evidencia verificable** antes de entregar los departamentos.

Cifras verificadas en [`docs/PROBLEMA_PITCH.md`](docs/PROBLEMA_PITCH.md) y [`docs/FUNDAMENTACION_PROBLEMA.md`](docs/FUNDAMENTACION_PROBLEMA.md):

- **494 empresas medianas** registradas en construcción de edificios residenciales (actividad SII `410010`, año comercial 2025), con **24,8 millones de UF** en ventas agregadas y **31.819 trabajadores dependientes** *(universo tributario de referencia, no SAM confirmado)*.
- **82% (82,06%)** de los requerimientos de postventa en departamentos ocurre durante el primer año, y la fase de inspección promedia **28 a 33 días** frente a **11 días** de reparación *(PlanOK Q1 2026 · Art. 18 LGUC)*.
- **92.176 departamentos nuevos** ofertados en 1T 2026 *(CChC INI 1T 2026, p. 6)* y un caso documentado de **$58,4 millones CLP** en pérdidas asociadas a subcontratos *(USM 2024, p. 39)*.

Roles en obra:

- **Inspector / ITO en terreno:** convierte un plano PDF en pauta guiada por recinto en el celular, captura evidencia sin señal (hasta **4 fotos** validadas a `640 px`, prueba acústica FFT de **5 s** con **3 a 5 golpes** a un palmo de la cerámica, voz y criterios normativos locales) y sincroniza sin duplicados.
- **Encargado de Obra:** recibe informes versionados (`PARCIAL` o `COMPLETO`) que separan cobertura de cumplimiento (`A = C + O + P`), usa el agente de remediación para comparar opciones y valida cada cierre **Antes vs. Después** con firma humana obligatoria.
- **Constructora (cliente económico):** reduce omisiones antes de entrega y consolida respaldo trazable frente a postventa y gestión de subcontratistas.

## Caso de prueba en 60 segundos (sin configurar nada)

1. Abre **https://aguila.feliperiquel.me** → toca **Abrir /app ahora** (`/app`) → **Inspector en terreno**.
2. Carga el plano demo **`Plano_demo_Aguila_A101.pdf`** (`DEPTO-302`, revisión `C`, procesado 100% en el navegador sin subir el PDF), excluye la terraza sin protocolo y confirma **5 recintos y 9 controles**.
3. En un control (por ejemplo baño / cerámica), captura hasta **4 fotos** validadas a `640 px`, realiza la prueba acústica de **5 s** (3 a 5 golpes contra referencia verificada, con el celular a un palmo; el inspector marca si está de acuerdo y el resultado entra al informe) o consulta al copiloto con **Hablar con Águila** (con despliegue del razonamiento del agente). Puedes activar **Modo Avión** y seguir capturando.
4. Sincroniza, cambia a **Encargado de Obra**, revisa el hallazgo, prueba **Proponer soluciones** (agente de remediación con presupuesto y plazo sobre el caso Los Boldos) y confirma o reabre el cierre con decisión humana explícita.

## Cómo lo construimos: propio vs. terceros

| Capa | Construido por el equipo 1X100 (propio) | Librerías / servicios de terceros |
| :--- | :--- | :--- |
| **Motor de inspección (`aguila/domain/`)** | Máquina de estados R3 (`A = C + O + P`), entrecruce normativo por control (`normative_checks.py`), agente de soluciones con SLA/calendario (`remediation.py`), FFT acústico de 5 s (`tap_summary`), validación visual y calidad de foto (`visual_policy.py`), bóveda `SHA-256` y catálogo local de **114 criterios** (`111` borradores SQL `OGUC`/`RIC`/`RIDAA`/`DS 50` incl. `RIC-L01..L27` + `3` CDT 3ª ed. 2018). | Python 3.12, FastAPI, Pydantic, NumPy, Pillow, SQLite WAL / PostgreSQL (`psycopg`). |
| **Agentes de IA** | `Conversacional`, `Visual`, `Reparacion` y `Reportador`, integración REST en `aguila/backend/foundry.py`. Guardrails, evidencia, métricas y decisiones validadas por FastAPI, fallback determinista offline. | Azure Foundry (`gpt-5-mini`, agentes v3). Voz mediante Azure STT opcional o Web Speech API. [Configuración](docs/INFERENCIA_AZURE.md). |
| **PWA móvil offline (`frontend/`)** | Landing `/` y Field Instrument `/app` con sistema visual propio (`docs/BRAND.md`, CSS nativo con tokens en `theme.css`), lector local de planos (`planRooms.ts`), comparador acústico offline (`tapSpectrum.ts`), chequeo de nitidez + blur direccional a `640 px` (`photoCheck.ts`), cola IndexedDB idempotente (`op_id`), `sw.js` (`aguila-shell-<hash>`) y banner instalable Android/iOS. | React, Vite, TypeScript, `pdfjs-dist`, `lucide-react`. |
| **Infraestructura y datos** | `Dockerfile` multi-stage, despliegue en OCI ARM64 detrás de Caddy HTTPS, datos **100% sintéticos** (Ley 19.628), 16 fotos de muestra de fallas con atribución (`data/demo/fotos-muestra-fallas/`) y kit documental Los Boldos (`docs/pitch/aguila/`). | Docker, Caddy, Cloudflare DNS, Supabase Auth (opcional en producción). |

*(Declaración de transparencia: durante la hackathon se utilizaron asistentes de programación con IA y modelos open-source — Gemma 4 E2B y Whisper — declarados en la plataforma oficial. Todo dato de obra, unidades y subcontratistas en demo es sintético).*

## Supervisión humana (Anexo 1 · Bases Hack 2026 CChC)

- **Dueño del proceso:** Encargado o Administrador de Obra junto con Jefatura de Calidad; el Inspector opera la captura en terreno.
- **Cuándo actúa el agente:** al proponer recintos desde un plano PDF, durante la inspección guiada (voz, normativa, telemetría acústica y chequeo visual) y al proponer planes de corrección para un hallazgo.
- **Hasta dónde llega sola la IA:** organiza evidencia, cita criterios referenciales (distinguiendo borradores de CDT), clasifica indicios acústicos/visuales y calcula alternativas de remediación. **Nunca auto-cierra observaciones**, nunca libera Estados de Pago ni instruye maniobras de riesgo eléctrico o hidráulico.
- **Cómo se corrige o revierte:** toda acción de registro exige confirmación explícita (`requires_confirmation: true`) y todo cierre o reapertura queda registrado bajo decisión humana en la Bandeja del Encargado.
- **Qué exige una obra real:** activar `AGUILA_ENV=production` con cuentas por obra en Supabase Auth, PostgreSQL por obra (`docs/POSTGRES.md`), almacenamiento persistente de evidencias (objetos con respaldo y restauración), costos propios de la obra y validación profesional de las 111 reglas borrador.

## Qué funciona hoy vs. qué quedó pendiente

- **Funciona hoy (verificado en pruebas):**
  - Backend `pytest`: **105 passed, 3 skipped** en modo SQLite local *(los 3 skipped corresponden a pruebas de integración PostgreSQL que corren al habilitar `AGUILA_TEST_POSTGRES_URL`)*.
  - Frontend Node 24 (`node --experimental-strip-types --test`): **33 pass, 0 fail** + `tsc --noEmit` + `npm run build`.
  - PWA offline-first en `https://aguila.feliperiquel.me` (`aguila-shell-<hash>`, `Cache-Control: no-cache, no-store, must-revalidate` en `/sw.js` y `/index.html`), 114 criterios locales, 9 controles en `DEPTO-302`, hasta 4 fotos por control y por consulta visual, prueba acústica de 5 s (3 a 5 golpes + telemetría DSP, con decisión del inspector en el informe), entrecruce normativo, agente de remediación y traza de razonamiento en vivo.
- **Pendiente para piloto productivo (post-hackathon):**
  - Migrar bóveda de fotos y audios desde disco local a bucket persistente (`GCS` / `Supabase Storage`) con respaldo y restauración probados.
  - Completar paridad de tablas de entrecruce normativo y remediación en `postgres.py` y activar pruebas reales de acceso con Supabase Auth en obra.
  - Revisión profesional/jurídica de los 111 criterios borrador y validación empírica de sensibilidad/especificidad acústica en cerámicas reales.

## Inicio rápido local (Windows PowerShell)

Requisitos: Python `3.12+` (`requirements-core.txt`) y Node `24+` (para compilar `frontend/`).

```powershell
# 1. Entorno Python
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-core.txt
Copy-Item .env.example .env

# 2. Compilar la PWA (opcional si ya existe frontend/dist)
Set-Location frontend
npm ci
npm run build
Set-Location ..

# 3. Levantar API + PWA en http://127.0.0.1:8000
.\scripts\run_local.ps1
```

Comandos de verificación:

```powershell
# Backend
.\.venv\Scripts\pytest.exe -q

# Frontend (tests + tipos + build)
Set-Location frontend
node --experimental-strip-types --test photoCheck.test.mjs audio.test.mjs normativeCheck.test.mjs offline.test.mjs planCache.test.mjs planLayout.test.mjs plans.test.mjs
npx tsc --noEmit
npm run build
```

## Mapa de documentación

- **Índice maestro (empieza aquí):** [`docs/INDEX.md`](docs/INDEX.md)
- **Paquete oficial de entrega (pitch, manual, finanzas, demo):** [`docs/entrega/README.md`](docs/entrega/README.md)
- **Detalle técnico, endpoints y despliegue PWA:** [`docs/README_TECNICO.md`](docs/README_TECNICO.md)
- **Arquitectura real del stack:** [`docs/ARQUITECTURA_STACK.md`](docs/ARQUITECTURA_STACK.md)
- **Sistema visual y marca (Foreman Opción B):** [`docs/BRAND.md`](docs/BRAND.md)
- **Agente de soluciones y validación visual:** [`docs/AGENTE_SOLUCIONES.md`](docs/AGENTE_SOLUCIONES.md) · [`docs/AGENTE_VISUAL_VALIDACION.md`](docs/AGENTE_VISUAL_VALIDACION.md)
- **Problema y evidencia verificada:** [`docs/PROBLEMA_PITCH.md`](docs/PROBLEMA_PITCH.md) · [`docs/FUNDAMENTACION_PROBLEMA.md`](docs/FUNDAMENTACION_PROBLEMA.md)
- **Traspaso técnico del equipo:** [`docs/HANDOFF.md`](docs/HANDOFF.md)

## Reiniciar la demo en dispositivos ya usados

Vite genera la versión de la caché de la PWA a partir del contenido compilado, incluidos los planos y las guías. Una compilación nueva conserva las sesiones y la cola offline.

Para separar una demo de la anterior, sincroniza primero el trabajo pendiente y cierra las pestañas o la PWA en los equipos de prueba. Configura en el servidor un identificador nuevo, por ejemplo `AGUILA_DEMO_DATA_VERSION=boldos-02` (1 a 64 letras ASCII, números, guiones o guiones bajos). Recrea la API con el entorno actualizado. Abre la app con conexión una vez por dispositivo para recibir la versión desde `/api/v1/auth/me`.

Solo afecta al modo desarrollo y a las identidades de demostración. Cambia el espacio local de sesiones, cola, rol y referencias acústicas. La base del servidor se gestiona por separado. Sin versión se usa el almacenamiento original. Volver a un identificador anterior permite reencontrar sus datos locales si el navegador los conserva. Las pestañas ya abiertas y los equipos sin conexión mantienen la versión anterior hasta volver a abrir con red.
