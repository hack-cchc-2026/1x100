# Águila — Copiloto de Inspección de Obra (Equipo 1X100 · Hack 2026 CChC)

**[Águila · Material vigente del equipo](docs/entrega/README.md)** · Presentación, manual, demo y finanzas. Consultar antes de actualizar el pitch o preparar la entrega.

> **Demo en vivo 24/7:** **https://aguila.feliperiquel.me** *(Landing `/` · App `/app`)*  
> **Track:** 2 — Agentes para la obra · **Equipo 1X100:** Felipe Riquelme (Líder), Alexander Colque, Rodolfo Recabarren  
> **Antecedentes y versiones anteriores:** [`docs/negocio/`](docs/negocio/) · [`docs/HANDOFF.md`](docs/HANDOFF.md)

## Qué problema resuelve y para quién

Las **constructoras medianas residenciales en Chile (5–20 obras activas)** pierden dinero, plazo y memoria de obra en el último metro de terreno: **22%** de las partidas de terminaciones requiere retrabajo *(Matrix/CChC)*, **90%–91%** de los proyectos registra fallas críticas en 3 años post-entrega *(PlanOK · Art. 18 LGUC)* y el costo de no-calidad llega a **5%–12%** *(Serpell & Alarcón, UC)*, agravado por **~50%** de rotación anual *(INE)*.

- **Inspector / ITO en terreno:** recorre pisos y subterráneos sin señal con celulares estándar (**Galaxy A1x–A3x**); Águila reemplaza WhatsApp y planillas tardías por captura guiada 100% offline.
- **Encargado de Obra:** recibe informes versionados y compara **Antes vs. Después** con confirmación humana obligatoria antes de aprobar Estados de Pago.
- **Constructora (cliente económico):** frena retrabajos y respalda retenciones de garantía técnica (standalone Día 1 o exportable a iConstruye/ERPs).

## Caso de prueba en 60 segundos (sin configurar nada)

1. Abre **https://aguila.feliperiquel.me** → toca **Iniciar Demo** (`/app`) → **Inspector en terreno**.
2. Toca **Cargar plano demo A101** (`Plano_demo_Aguila_A101.pdf`, procesado localmente sin subir el PDF) y confirma recintos.
3. Prueba **Hablar** (voz o consulta rápida normativa CDT/OGUC/RIC/RIDAA), golpe acústico de 3 s o foto validada, activa **Modo Avión** y sigue capturando.
4. Cambia a **Encargado de Obra** para revisar el hallazgo, probar **Proponer soluciones** (agente de remediación) y cerrar solo mediante confirmación humana explícita.

## Cómo lo construimos: propio vs. terceros

| Capa | Construido por el equipo 1X100 (propio) | Librerías / servicios de terceros |
| :--- | :--- | :--- |
| **Motor de inspección (`aguila/domain/`)** | Máquina de estados R3 (`A = C + O + P`), entrecruce normativo por control (`normative_checks.py`), agente de soluciones con SLA/calendario (`remediation.py`), FFT acústico, calidad de foto, bóveda `SHA-256` y catálogo local de **87 reglas** (`normativa_catalog.py`). | Python 3.12, FastAPI, Pydantic, NumPy, Pillow, SQLite WAL / PostgreSQL (`psycopg`). |
| **Agente conversacional e inferencia** | Orquestador híbrido 1-turno (`agent.py`), guardrails de seguridad (`RIDAA-R03`, `RIC-E04/E07`, bloqueo de auto-cierre y hallazgos negados), nodo `scripts/inference_node.py` con decodificación PyAV `>= 16` y fallback determinista offline. | Ollama (`gemma4:e2b`, pesos abiertos), `faster-whisper` (`small`, CPU `int8`). |
| **PWA móvil offline (`frontend/`)** | Landing `/`, roles separados Inspector/Encargado, lector de rótulos de planos (`planRooms.ts`), comparador acústico offline (`tapSpectrum.ts`), cola IndexedDB idempotente (`op_id`), `sw.js` (`aguila-shell-v14`) y banner instalable Android/iOS. | React, Vite, TypeScript, `pdfjs-dist`, `lucide-react`. |
| **Infraestructura y datos** | `Dockerfile` multi-stage, despliegue en OCI ARM64 detrás de Caddy HTTPS, datos **100% sintéticos** (Ley 19.628) y migraciones SQL normativas en borrador. | Docker, Caddy, Cloudflare DNS, Supabase Auth (opcional en producción). |

*(Declaración de transparencia: durante la hackathon se utilizaron asistentes de programación con IA y modelos open-source —Gemma 4 E2B y Whisper— declarados en la plataforma oficial).*

## Supervisión humana (Anexo 1 · Bases Hack 2026 CChC)

- **Dueño del proceso:** Encargado / Administrador de Obra (y Jefatura de Calidad); el Inspector opera la captura.
- **Cuándo actúa el agente:** al extraer recintos desde plano PDF, durante la inspección guiada (voz, normativa, calidad de evidencia) y al proponer planes de remediación tras un hallazgo.
- **Hasta dónde llega sola la IA:** clasifica audio/foto, cita reglas (marcando borradores referenciales) y propone hallazgos/soluciones. **Nunca auto-cierra observaciones**, nunca aprueba Estados de Pago ni instruye maniobras de riesgo eléctrico/hidráulico.
- **Cómo se corrige o revierte:** toda acción de registro pide confirmación explícita (`requires_confirmation: true`) y todo cierre/reapertura exige decisión humana registrada en la Bandeja del Encargado.
- **Qué necesita en una empresa real:** activar `AGUILA_ENV=production` con cuentas por obra, PostgreSQL gestionado (`docs/POSTGRES.md`), bucket persistente para fotos/audios (GCS/Supabase Storage) y validación jurídica de las 84 reglas borrador.

## Qué funciona hoy vs. qué quedó pendiente

- **Funciona hoy (verificado en `main`, 77 tests backend + 23 tests frontend en verde):** PWA offline-first en `https://aguila.feliperiquel.me`, planos PDF locales, golpe acústico con referencia, foto validada, copiloto `gemma4:e2b` + Whisper CPU, 87 reglas normativas locales, entrecruce normativo por control, agente de soluciones y soporte SQLite/PostgreSQL.
- **Pendiente para producción real (post-hackathon):** migrar bóveda de fotos/audios desde disco a GCS (`southamerica-west1`) / Supabase Storage, sumar tablas de entrecruce/remediación a `postgres.py`, tope de bytes `413` en uploads y validación jurídica de las reglas borrador.

---

**Águila 2.0** guía al inspector paso a paso. Registra controles conformes, observados, postergados y no aplicables. Permite entregar un informe parcial y actualizarlo al completar la visita. Una foto adicional mantiene el hallazgo pendiente hasta la revisión humana.

La completitud compara controles evaluados con aplicables. El cumplimiento compara conformes con evaluados. Ambos se limitan al alcance de la visita. El índice histórico experimental aún requiere compromisos y cantidades recibidas para medir completitud contractual.

## Desde plano PDF · Inspector en terreno

1. Carga la PWA compilada con señal una vez para precargar el lector y los protocolos. Elige **Inspector en terreno → Nueva inspección → Desde plano PDF**. Usa una unidad por visita.
2. Selecciona el PDF (máximo 20 MB y 40 páginas). PDF.js procesa las páginas en el navegador y calcula SHA-256. Revisa la vista previa y escribe la revisión que figura en la lámina.
3. Revisa los nombres y los pasos propuestos. La capa de texto permite reconocer baño, cocina, dormitorio/estar y tablero eléctrico. Cada dormitorio o baño cuenta por separado. Si se repite una etiqueta, distingue los recintos o quita las repeticiones de otras láminas. Para una página escaneada, dibujada con curvas o sin rótulos reconocibles, selecciona la página y agrega el recinto a mano. No hay OCR ni medición de superficies.
4. Verifica que el protocolo corresponda al recinto y a la obra. Una terraza o logia sin protocolo requiere revisión. Si no corresponde a ninguno, exclúyela del alcance y registra la inspección pendiente por separado. La completitud solo cubre el alcance confirmado. Máximo 100 recintos.
5. Confirma e inicia la visita para guardarla localmente. Al sincronizar, `POST /api/v1/sessions` acepta el campo opcional `plan` en lugar de `room_codes`. Incluye nombre del archivo, revisión, huella, versión de protocolo, confirmación y la lista ordenada de nombres, páginas y códigos de protocolo. El servidor reconstruye los controles desde YAML. La sesión y sus informes conservan ese alcance. Una nueva revisión requiere una nueva visita.

La variable `AGUILA_FRONTEND_DIST` indica dónde sirve FastAPI la compilación (predeterminado `frontend/dist`). Tras instalar PDF.js ejecuta `npm ci` y `npm run build` en `frontend`.

El PDF original nunca se transmite al backend. Se conserva la referencia a su contenido, no una copia documental. La extracción usa rótulos y puede omitir abreviaturas o incluir referencias de una leyenda. Cierra el alcance solo después de contrastarlo con el original. Salir antes de confirmar descarta el borrador.

Para probar, abre `data/demo/planos/Plano_demo_Aguila_A101.pdf`, usa la unidad `DEPTO-302`, indica revisión C y excluye la terraza sin protocolo. Se generan nueve controles para cinco recintos. Ejecuta desde `frontend` con Node 24 `node --experimental-strip-types --test *.test.mjs`.

## Recorrido y entrega

La PWA React/Vite conserva capturas y operaciones en IndexedDB. Precarga protocolos con señal y mantén la pestaña de trabajo para continuar sin red. El backend FastAPI usa SQLite WAL por defecto y admite [PostgreSQL por obra](docs/POSTGRES.md). Cada solicitud de informe lleva un `op_id` estable. Reintentar la misma operación devuelve la versión previa (200), cambiar sus parámetros genera un conflicto (409) y una entrega intencional nueva usa otra clave (201). Clientes anteriores sin clave se deduplican por contenido.

La bandeja se consulta por obra. `LOCAL_ONLY` significa persistido sin entrega externa. `PENDING_RECIPIENT` indica que falta asignación. Una simulación de Telegram no acredita envío. El informe queda disponible en la bandeja interna.

## Acceso

- **Demo local**. El script PowerShell usa `development` en 127.0.0.1 cuando la variable no existe. El selector de roles es una simulación para datos ficticios. No expongas esta modalidad a redes externas.
- **Despliegue autenticado**. Exporta en el proceso `AGUILA_ENV=production`, `AGUILA_SITE_ID`, `SUPABASE_URL` y `SUPABASE_PUBLISHABLE_KEY`. Sirve la aplicación y API en el mismo origen HTTPS. El script no carga archivos .env automáticamente. Sin configuración de identidad el acceso queda bloqueado.
- Configura en Supabase Auth los campos de administrador `app_metadata.site_id` y `app_metadata.aguila_role` (INSPECTOR, SITE_MANAGER o QUALITY_LEAD). El inspector registra y entrega. Calidad o el encargado revisan y gestionan asignaciones. La API verifica el usuario contra Auth en cada solicitud. Cookie segura HttpOnly. Al expirar, vuelve a iniciar sesión con el mismo usuario y sincroniza. Utiliza dispositivos de confianza, los datos locales por usuario persisten al salir.
- Cada despliegue autenticado atiende una obra y usa una base y evidencias separadas por obra, sin datos de demo. Configura YAML propios de esa obra. Los registros de desarrollo no se migran. Supabase se usa para identidad. Los datos se guardan en el motor configurado. WebSocket queda limitado a desarrollo mientras no exista autorización por suscripción.

## Agente de soluciones y planificación

Tras un hallazgo, el encargado toca **Proponer soluciones** en su bandeja. El agente propone 2 o 3 soluciones con costo, horas y plazo; la persona elige una y el agente arma recursos (técnicos, infraestructura, humanos), presupuesto y programación frente al plazo contractual. Cifras = estimados de referencia con datos de ejemplo. Funciona sin modelo (modo determinista). Detalle y roadmap: [docs/AGENTE_SOLUCIONES.md](docs/AGENTE_SOLUCIONES.md).

## Roadmap Fase 2 — Drones Multi-Etapa (DGAC DAN 151)

- **Obra gruesa:** vuelos periódicos autorizados para control de avance diario/semanal y estados de pago.
- **Inspección exterior final:** fachadas, techumbres, sellos exteriores y terrazas en altura.
- **Instrumentación complementaria:** termografía para humedad y puentes térmicos sobre el mismo motor contractual.

## Estructura del Repositorio

```text
1x100/
├── config/
│   ├── inspection_protocols.yaml      # Protocolos guiados por recinto (Manual CChC)
│   ├── subcontractor_contracts.yaml   # Contratos activos, cláusulas, SLA y % retención
│   └── remediation_playbooks.yaml     # Soluciones, recursos y tareas de ejemplo del agente
├── data/
│   ├── fixtures/seed_inspections.json # Datos sintéticos iniciales (50 inspecciones)
│   └── evidence/                      # Fotos antes/después comprimidas (<150 KB, gitignored)
├── aguila/
│   ├── domain/                        # Modelos, cargadores YAML, FFT acústico, evidencia, VLM, scoring
│   └── backend/                       # FastAPI, SQLite o PostgreSQL, outbox con TTL y reportes
├── docs/
│   ├── DOCUMENTO_CERO_AGUILA_V2.md    # Doc 0 + Ficha de Producto + textos Hack 2026
│   ├── ARQUITECTURA_STACK.md          # Stack del MVP y decisiones abiertas
│   ├── PROBLEMA_PITCH.md              # El problema en una página, para el pitch
│   ├── FUNDAMENTACION_PROBLEMA.md     # Problema detallado: alcance, evidencia, indicadores
│   └── fuentes/                       # Documentos de trabajo originales (.docx y .md)
├── tests/                             # Suite pytest
└── scripts/run_local.ps1              # Arranque local en Windows
```

## Requisitos y Variables de Entorno

- Python `3.12+` (`requirements-core.txt`).
- Copia `.env.example` a `.env` antes de levantar el servicio:

```powershell
Copy-Item .env.example .env
```

Los servicios externos (`TELEGRAM_DRY_RUN=true`, `VLM_DRY_RUN=true`, `AGUILA_OFFLINE_MODE=true`) permanecen desactivados por defecto hasta autorización explícita.

## Ejecución Local (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements-core.txt
.\scripts\run_local.ps1
```

Salud local: `http://127.0.0.1:8000/api/v1/health`.

## 🐳 Ejecución con Docker

```bash
git clone https://github.com/hack-cchc-2026/1x100.git
cd 1x100
cp .env.example .env
docker compose up --build
```

API resultante: `http://localhost:8000/api/v1/health`.

## Pruebas Automatizadas

```powershell
.\.venv\Scripts\pytest.exe -v
```

## Endpoints Principales (Revisión 3 — P0 + P1)

- `GET /api/v1/health` · Estado, versiones de YAML y `notified_channel_default` (`Bandeja_Encargado_Obra`).
- `GET /api/v1/protocols` · Protocolos guiados CDT/CChC por recinto (con `order` y `required_evidence`).
- `GET /api/v1/sites/{site_id}/assignment` · `PUT` / `DELETE` · Encargado de obra asignado (si falta: `"Falta asignar encargado"`).
- `POST /api/v1/sessions` · `GET /api/v1/sessions` · `GET /api/v1/sessions/{session_id}` · Sesiones con alcance congelado (`A=C+O+P`).
- `POST /api/v1/sessions/{session_id}/pause` · `resume` · Pausa y reanudación preservando estado confirmado.
- `POST /api/v1/sessions/{session_id}/controls/{instance_id}/evaluate` · Evaluación idempotente (`op_id` + `SHA-256`, `409 Conflict` ante discrepancia), validación de evidencia y hallazgos sin perder audio previo.
- `POST /api/v1/sessions/{session_id}/reports` · Informe versionado (`v1 PARCIAL`, `v2 COMPLETO`) dirigido al encargado de obra.
- `GET /api/v1/manager/inbox` · Bandeja del encargado (informes y hallazgos `PENDING_REVIEW`).
- `POST /api/v1/observations/{observation_id}/close` · Adjunta foto posterior (**NO cierra automáticamente**).
- `POST /api/v1/observations/{observation_id}/review` · Decisión humana autorizada (`QUALITY_LEAD` / `SITE_MANAGER`).
- `GET /api/v1/contracts` · Contratos P1 (sin exponer montos al rol `INSPECTOR`).
- `POST /api/v1/inspections/analyze-tap` · Análisis acústico FFT (WAV PCM 16-bit con detección de saturación/clipping).
- `GET /api/v1/evidence/{file_id}.{ext}` · Evidencia segura JPEG (`<150 KB`, sin EXIF) o WAV sin *path traversal*.
- `GET /api/v1/units` · `GET /api/v1/subcontractors/scorecard` · `POST /api/v1/reports/reception` · Módulos complementarios conservados fuera del recorrido P0.
- `WS /ws/live` · Actualizaciones en tiempo real.

## PWA Mobile-First en Samsung Galaxy A56 (Android Chrome)

El backend sirve automáticamente la PWA compilada desde `frontend/dist/` en el puerto `8000`:

```powershell
# 1. Compilar la PWA
cd frontend
npm install
npm run build

# 2. Levantar API + PWA en un solo proceso
cd ..
.\scripts\run_local.ps1
```

**Para habilitar micrófono (`getUserMedia`), Service Worker e IndexedDB en el Galaxy A56:**
Chrome en Android exige contexto seguro (`https://` o `http://localhost`):
1. **Opción recomendada (cable USB, cero red externa):** con depuración USB activa en el A56, ejecuta:
   ```powershell
   adb reverse tcp:8000 tcp:8000
   ```
   y abre `http://localhost:8000` en Chrome del A56.

## Comparación acústica experimental sin conexión

En el control de cerámica, confirma que la baldosa de referencia tiene una instalación verificada de manera independiente. Usa el mismo material, soporte, posición, instrumento, teléfono y distancia. Pulsa Calibrar y da tres golpes espaciados en tres segundos. Repite sobre el punto a inspeccionar. Recalibra si cambias de condiciones. La referencia se limita al control de esta visita, usuario y dispositivo. Solo se guarda localmente su perfil, no la grabación de calibración.

La PWA calcula una FFT de 2048 muestras por impacto a la frecuencia de captura. Compara la distribución de energía normalizada de tres impactos con la referencia. El límite de distancia de 0,25 es experimental. Los resultados similar, distinto o sin referencia son indicios. Una grabación ambigua pide repetir. Ningún resultado determina la conformidad. El WAV de inspección, identificador de referencia y comparación se sincronizan con la API. El análisis anterior por umbral absoluto se conserva para clientes antiguos.

Prueba sintética en Node 24 desde frontend con `node --experimental-strip-types --test audio.test.mjs`. Verifica procesamiento de señales, no precisión diagnóstica.

## Validación pendiente

Ensayar en teléfono físico la captura, permisos denegados, modo avión, recarga, sincronización y revisión por el encargado. Probar también el acceso con usuarios de una instancia Supabase real antes del piloto.
