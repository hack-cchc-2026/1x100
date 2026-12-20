# Águila · Detalle técnico y referencia operativa

Detalle operativo, contratos de API y guía de ejecución de la PWA y del backend. Para el resumen ejecutivo del producto ver [`README.md`](../README.md); para navegar toda la documentación del repositorio ver [`docs/INDEX.md`](INDEX.md).

## Desde plano PDF · Inspector en terreno

1. Carga la PWA compilada con señal una vez para precargar el lector, los protocolos y el shell (`aguila-shell-v22`, servido con `Cache-Control: no-cache, no-store, must-revalidate` en `/sw.js` e `/index.html`). Elige **Inspector en terreno → Nueva inspección → Desde plano PDF**. Usa una unidad por visita.
2. Selecciona el PDF (máximo 20 MB y 40 páginas). `pdfjs-dist` procesa las páginas en el navegador y calcula `SHA-256`. Revisa la vista previa y escribe la revisión que figura en la lámina.
3. Revisa los nombres y los pasos propuestos. La capa de texto permite reconocer baño, cocina, dormitorio/estar y tablero eléctrico. Cada dormitorio o baño cuenta por separado. Si se repite una etiqueta, distingue los recintos o quita las repeticiones de otras láminas. Para una página escaneada, dibujada con curvas o sin rótulos reconocibles, selecciona la página y agrega el recinto a mano. No hay OCR ni medición de superficies.
4. Verifica que el protocolo corresponda al recinto y a la obra. Una terraza o logia sin protocolo requiere revisión; si no corresponde a ninguno, exclúyela del alcance y registra la inspección pendiente por separado. La completitud solo cubre el alcance confirmado (máximo 100 recintos).
5. Confirma e inicia la visita para guardarla localmente. Al sincronizar, `POST /api/v1/sessions` acepta el campo opcional `plan` en lugar de `room_codes`. Incluye nombre del archivo, revisión, huella, versión de protocolo, confirmación y la lista ordenada de nombres, páginas y códigos de protocolo. El servidor reconstruye los controles desde YAML. La sesión y sus informes conservan ese alcance. Una nueva revisión requiere una nueva visita.

La variable `AGUILA_FRONTEND_DIST` indica dónde sirve FastAPI la compilación (predeterminado `frontend/dist`). Tras instalar dependencias ejecuta `npm ci` y `npm run build` en `frontend/`.

El PDF original nunca se transmite al backend. Se conserva la referencia a su contenido, no una copia documental. La extracción usa rótulos y puede omitir abreviaturas o incluir referencias de una leyenda. Cierra el alcance solo después de contrastarlo con el original. Salir antes de confirmar descarta el borrador.

Para probar, abre `data/demo/planos/Plano_demo_Aguila_A101.pdf`, usa la unidad `DEPTO-302`, indica revisión `C` y excluye la terraza sin protocolo. Se generan **nueve controles para cinco recintos** (incluyendo el control eléctrico de zona húmeda incorporado con las 27 reglas de iluminación `RIC-L01..L27`, para un total de **114 criterios normativos locales**). Ejecuta desde `frontend/` con Node 24:

```powershell
node --experimental-strip-types --test photoCheck.test.mjs audio.test.mjs normativeCheck.test.mjs offline.test.mjs planCache.test.mjs planLayout.test.mjs plans.test.mjs
```

## Captura de evidencia, multi-foto y copiloto IA

- **Hasta 4 fotos por control y por turno del copiloto:** el inspector puede adjuntar hasta 4 fotografías (`photo` + `extra_photos`, o lista `photos` en `/api/v1/agent/turn`). En el teléfono, cada foto pasa por chequeo local de nitidez (Laplaciano 2D) y blur direccional a `640 px` (`frontend/src/lib/photoCheck.ts`), se guarda comprimida a `<= 1280 px` (`< 150 KB`, sin EXIF) para la bóveda y se escala a `<= 768 px` cuando se envían varias fotos al VLM (`aguila/backend/visual_evidence.py`, política en [`docs/AGENTE_VISUAL_VALIDACION.md`](AGENTE_VISUAL_VALIDACION.md)).
- **Prueba acústica de 5 segundos (3 a 5 golpes):** en cerámica (`CDT-CER-01`), la captura dura **5 s** con cuenta regresiva en vivo, descarta los primeros `250 ms` (ruido del toque del botón) en capturas `>= 4 s`, detecta los impactos y usa los **3 más parejos** (de hasta 10; con menos de 3, saturación o golpes dispares explica el motivo y conserva el golpe anterior) mediante FFT en 12 bandas normalizadas (`frontend/src/lib/tapSpectrum.ts`) y adjunta telemetría `tap_summary` tanto al control como al turno del copiloto. El golpe no enviado se guarda en IndexedDB para sobrevivir a una recarga. El inspector marca **De acuerdo** o **No estoy de acuerdo** (`tap_decision`) y el resultado queda en `acoustic_check` del control y en `acoustic_exam` del informe.
- **Copiloto voice-first con traza de razonamiento:** interfaz centrada en **Hablar con Águila** (con campo de texto colapsable bajo **Escribir / Cerrar** para entornos ruidosos). Cada respuesta devuelve `reasoning_steps` y `latency_ms` sin llamadas extra al LLM, mostrados en un indicador de estado (`Águila pensando...`) y un panel desplegable **Razonamiento del agente**.

## Recorrido y entrega

La PWA React/Vite conserva capturas y operaciones en IndexedDB. Precarga protocolos con señal y mantén la pestaña de trabajo para continuar sin red. El backend FastAPI usa SQLite WAL por defecto y admite [PostgreSQL por obra](POSTGRES.md). Cada solicitud de informe lleva un `op_id` estable. Reintentar la misma operación devuelve la versión previa (`200`), cambiar sus parámetros genera un conflicto (`409`) y una entrega intencional nueva usa otra clave (`201`). Clientes anteriores sin clave se deduplican por contenido.

La bandeja se consulta por obra. `LOCAL_ONLY` significa persistido sin entrega externa. `PENDING_RECIPIENT` indica que falta asignación. Una simulación de Telegram no acredita envío. El informe queda disponible en la bandeja interna.

## Acceso

- **Demo local:** el script PowerShell usa `development` en `127.0.0.1` cuando la variable no existe. El selector de roles es una simulación para datos ficticios. No expongas esta modalidad a redes externas sin control de acceso.
- **Despliegue autenticado:** exporta en el proceso `AGUILA_ENV=production`, `AGUILA_SITE_ID`, `SUPABASE_URL` y `SUPABASE_PUBLISHABLE_KEY`. Sirve la aplicación y API en el mismo origen HTTPS. El script no carga archivos `.env` automáticamente. Sin configuración de identidad el acceso queda bloqueado.
- Configura en Supabase Auth los campos de administrador `app_metadata.site_id` y `app_metadata.aguila_role` (`INSPECTOR`, `SITE_MANAGER` o `QUALITY_LEAD`). El inspector registra y entrega; Calidad o el encargado revisan y gestionan asignaciones. La API verifica el usuario contra Auth en cada solicitud con cookie segura `HttpOnly`. Al expirar, vuelve a iniciar sesión con el mismo usuario y sincroniza. Utiliza dispositivos de confianza: los datos locales por usuario persisten al salir.
- Cada despliegue autenticado atiende una obra y usa una base y evidencias separadas por obra, sin datos de demo. Configura YAML propios de esa obra. Los registros de desarrollo no se migran. Supabase se usa para identidad; los datos se guardan en el motor configurado. WebSocket queda limitado a desarrollo mientras no exista autorización por suscripción.

## Estructura del repositorio

```text
1x100/
├── config/
│   ├── inspection_protocols.yaml      # Protocolos guiados por recinto (Manual CChC / RIC)
│   ├── subcontractor_contracts.yaml   # Contratos activos, cláusulas, SLA y % retención
│   └── remediation_playbooks.yaml     # Soluciones, recursos y tareas de ejemplo del agente
├── data/
│   ├── demo/planos/                   # Plano_demo_Aguila_A101.pdf (DEPTO-302)
│   ├── demo/fotos-muestra-fallas/     # 16 fotos de muestra Wikimedia Commons + ATRIBUCION.md
│   ├── fixtures/seed_inspections.json # Datos sintéticos iniciales
│   └── evidence/                      # Fotos antes/después (<150 KB) y WAV (gitignored)
├── aguila/
│   ├── domain/                        # Modelos, YAML, FFT acústico, política visual, normativa, remediación, scoring
│   └── backend/                       # FastAPI, agent.py, visual_evidence.py, SQLite/PostgreSQL, outbox y reportes
├── frontend/
│   ├── public/sw.js                   # Service Worker offline-first (aguila-shell-v22)
│   └── src/                           # LandingPage, InspectorWorkspace, ManagerWorkspace, theme.css, lib/*.ts
├── docs/
│   ├── INDEX.md                       # Índice maestro de toda la documentación
│   ├── entrega/                       # Paquete oficial de entrega (PPTX, Manual MD/PDF, Excel, Demo JSON/QR)
│   ├── README_TECNICO.md              # Este documento (API, PWA, acceso)
│   ├── ARQUITECTURA_STACK.md          # Arquitectura real del stack
│   ├── BRAND.md                       # Sistema visual Foreman Opción B (tokens y UI móvil)
│   ├── AGENTE_SOLUCIONES.md           # Agente de remediación y planificación
│   ├── AGENTE_VISUAL_VALIDACION.md    # Política y límites del chequeo visual multimodal
│   ├── PROBLEMA_PITCH.md              # Cifras canónicas verificadas del problema
│   ├── FUNDAMENTACION_PROBLEMA.md     # Evidencia detallada, fuentes y supuestos
│   ├── HANDOFF.md                     # Traspaso técnico vigente del equipo
│   ├── POSTGRES.md                    # Migración y operación en PostgreSQL por obra
│   ├── pitch/aguila/                  # Kit documental Los Boldos + Plan de Pitch y Demo (.docx)
│   └── negocio/                       # Archivo histórico de análisis de negocio y finanzas
├── supabase/migrations/               # Migraciones SQL normativas borrador (111 reglas)
├── tests/                             # Suite pytest (105 passed, 3 skipped en SQLite)
└── scripts/                           # run_local.ps1, inference_node.py, demo_bano.py
```

## Endpoints principales (Revisión 3 · P0 + P1 + Agente)

- `GET /api/v1/health` · Estado del servicio, versiones de YAML, estado del motor de inferencia/visual y `notified_channel_default` (`Bandeja_Encargado_Obra`).
- `GET /api/v1/protocols` · Protocolos guiados CDT/CChC/RIC por recinto (con `order` y `required_evidence`).
- `GET /api/v1/sites/{site_id}/assignment` · `PUT` / `DELETE` · Encargado de obra asignado (si falta: `"Falta asignar encargado"`).
- `POST /api/v1/sessions` · `GET /api/v1/sessions` · `GET /api/v1/sessions/{session_id}` · Sesiones con alcance congelado (`A = C + O + P`).
- `POST /api/v1/sessions/{session_id}/pause` · `resume` · Pausa y reanudación preservando estado confirmado.
- `POST /api/v1/sessions/{session_id}/controls/{instance_id}/evaluate` · Evaluación idempotente (`op_id` + `SHA-256`, `409 Conflict` ante discrepancia), soporte multi-foto (`photo` + `extra_photos` hasta 4 fotos), `tap_summary` y hallazgos sin perder audio previo.
- `POST /api/v1/sessions/{session_id}/controls/{instance_id}/normative-checks` · Entrecruce normativo por control (`cumple` / `no cumple` / `requiere revisión`).
- `POST /api/v1/sessions/{session_id}/reports` · Informe versionado (`v1 PARCIAL`, `v2 COMPLETO`) dirigido al encargado de obra.
- `GET /api/v1/manager/inbox` · Bandeja del encargado (informes y hallazgos `PENDING_REVIEW`).
- `POST /api/v1/observations/{observation_id}/remediation/propose` · `select` · Propuestas de corrección y plan de recursos/presupuesto/plazo con confirmación humana.
- `POST /api/v1/observations/{observation_id}/close` · Adjunta foto posterior (**NO cierra automáticamente**).
- `POST /api/v1/observations/{observation_id}/review` · Decisión humana autorizada (`QUALITY_LEAD` / `SITE_MANAGER`).
- `POST /api/v1/agent/turn` · `GET /api/v1/agent/status` · Copiloto 1-turno (hasta 4 `photos`, `tap_summary` y contexto del control; devuelve `reasoning_steps` y `latency_ms`). Azure Foundry o fallback determinista con búsqueda en el catálogo local. Voz mediante Azure STT opcional o reconocimiento del navegador.
- `GET /api/v1/contracts` · Contratos P1 (sin exponer montos al rol `INSPECTOR`).
- `POST /api/v1/inspections/analyze-tap` · Análisis acústico FFT (WAV PCM 16-bit con detección de saturación/clipping).
- `GET /api/v1/evidence/{file_id}.{ext}` · Evidencia segura JPEG (`< 150 KB`, sin EXIF) o WAV sin *path traversal*.
- `GET /api/v1/units` · `GET /api/v1/subcontractors/scorecard` · `POST /api/v1/reports/reception` · Módulos complementarios conservados fuera del recorrido P0.
- `WS /ws/live` · Actualizaciones en tiempo real (limitado a desarrollo).

## PWA Mobile-First en Android Chrome (ej. Samsung Galaxy A56)

El backend sirve automáticamente la PWA compilada desde `frontend/dist/` en el puerto `8000`:

```powershell
# 1. Compilar la PWA
Set-Location frontend
npm ci
npm run build

# 2. Levantar API + PWA en un solo proceso
Set-Location ..
.\scripts\run_local.ps1
```

**Para habilitar micrófono (`getUserMedia`), Service Worker e IndexedDB en Android Chrome:**
Chrome exige contexto seguro (`https://` o `http://localhost`):
1. **Demo pública HTTPS:** abrir directamente `https://aguila.feliperiquel.me/app`.
2. **Desarrollo local por cable USB (sin red externa):** con depuración USB activa en el teléfono, ejecuta:
   ```powershell
   adb reverse tcp:8000 tcp:8000
   ```
   y abre `http://localhost:8000` en Chrome del teléfono.

## Comparación acústica experimental sin conexión

En el control de cerámica (`CDT-CER-01`), confirma que la baldosa de referencia tiene una instalación verificada de manera independiente. Usa el mismo material, soporte, posición, instrumento, teléfono y distancia. Pulsa **Calibrar** y da entre **3 y 6 golpes firmes y separados en 5 segundos**. Repite sobre el punto a inspeccionar. Recalibra si cambias de condiciones. La referencia se limita al control de esta visita, usuario y dispositivo; solo se guarda localmente su perfil espectral, no la grabación de calibración.

La PWA calcula una FFT de 2048 muestras por impacto a la frecuencia de captura, descarta los primeros `250 ms` iniciales en grabaciones `>= 4 s` para ignorar el toque del botón y compara la distribución de energía normalizada en 12 bandas de 3 a 6 impactos con la referencia. El límite de distancia de `0,25` es experimental. Los resultados `similar`, `distinto` o `sin referencia` son indicios; una grabación ambigua pide repetir. Ningún resultado determina la conformidad por sí solo. El WAV de inspección, el identificador de referencia y el resumen DSP (`tap_summary`) se sincronizan con la API y alimentan al copiloto.

Prueba sintética en Node 24 desde `frontend/` con `node --experimental-strip-types --test audio.test.mjs`. Verifica procesamiento de señales, no precisión diagnóstica.

## Validación pendiente antes de piloto real

Ensayar en teléfono físico la captura multi-foto y de audio de 5 s, permisos denegados, modo avión, recarga, sincronización y revisión por el encargado. Probar también el acceso con usuarios de una instancia Supabase real y la restauración de respaldos de evidencias antes del piloto.
