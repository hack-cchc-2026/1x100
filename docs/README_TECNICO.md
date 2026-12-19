# Águila · Detalle técnico

Detalle operativo y de API que antes estaba en el [README](../README.md). Para el relato del producto y cómo arrancar la demo, ver el README.

## Desde plano PDF · Inspector en terreno

1. Carga la PWA compilada con señal una vez para precargar el lector y los protocolos. Elige **Inspector en terreno → Nueva inspección → Desde plano PDF**. Usa una unidad por visita.
2. Selecciona el PDF (máximo 20 MB y 40 páginas). PDF.js procesa las páginas en el navegador y calcula SHA-256. Revisa la vista previa y escribe la revisión que figura en la lámina.
3. Revisa los nombres y los pasos propuestos. La capa de texto permite reconocer baño, cocina, dormitorio/estar y tablero eléctrico. Cada dormitorio o baño cuenta por separado. Si se repite una etiqueta, distingue los recintos o quita las repeticiones de otras láminas. Para una página escaneada, dibujada con curvas o sin rótulos reconocibles, selecciona la página y agrega el recinto a mano. No hay OCR ni medición de superficies.
4. Verifica que el protocolo corresponda al recinto y a la obra. Una terraza o logia sin protocolo requiere revisión. Si no corresponde a ninguno, exclúyela del alcance y registra la inspección pendiente por separado. La completitud solo cubre el alcance confirmado. Máximo 100 recintos.
5. Confirma e inicia la visita para guardarla localmente. Al sincronizar, `POST /api/v1/sessions` acepta el campo opcional `plan` en lugar de `room_codes`. Incluye nombre del archivo, revisión, huella, versión de protocolo, confirmación y la lista ordenada de nombres, páginas y códigos de protocolo. El servidor reconstruye los controles desde YAML. La sesión y sus informes conservan ese alcance. Una nueva revisión requiere una nueva visita.

La variable `AGUILA_FRONTEND_DIST` indica dónde sirve FastAPI la compilación (predeterminado `frontend/dist`). Tras instalar PDF.js ejecuta `npm ci` y `npm run build` en `frontend`.

El PDF original nunca se transmite al backend. Se conserva la referencia a su contenido, no una copia documental. La extracción usa rótulos y puede omitir abreviaturas o incluir referencias de una leyenda. Cierra el alcance solo después de contrastarlo con el original. Salir antes de confirmar descarta el borrador.

Para probar, abre `data/demo/planos/Plano_demo_Aguila_A101.pdf`, usa la unidad `DEPTO-302`, indica revisión C y excluye la terraza sin protocolo. Se generan ocho controles para cinco recintos. Ejecuta desde `frontend` con Node 24 `node --experimental-strip-types --test *.test.mjs`.

## Recorrido y entrega

La PWA React/Vite conserva capturas y operaciones en IndexedDB. Precarga protocolos con señal y mantén la pestaña de trabajo para continuar sin red. El backend FastAPI usa SQLite WAL por defecto y admite [PostgreSQL por obra](POSTGRES.md). Cada solicitud de informe lleva un `op_id` estable. Reintentar la misma operación devuelve la versión previa (200), cambiar sus parámetros genera un conflicto (409) y una entrega intencional nueva usa otra clave (201). Clientes anteriores sin clave se deduplican por contenido.

La bandeja se consulta por obra. `LOCAL_ONLY` significa persistido sin entrega externa. `PENDING_RECIPIENT` indica que falta asignación. Una simulación de Telegram no acredita envío. El informe queda disponible en la bandeja interna.

## Acceso

- **Demo local**. El script PowerShell usa `development` en 127.0.0.1 cuando la variable no existe. El selector de roles es una simulación para datos ficticios. No expongas esta modalidad a redes externas.
- **Despliegue autenticado**. Exporta en el proceso `AGUILA_ENV=production`, `AGUILA_SITE_ID`, `SUPABASE_URL` y `SUPABASE_PUBLISHABLE_KEY`. Sirve la aplicación y API en el mismo origen HTTPS. El script no carga archivos .env automáticamente. Sin configuración de identidad el acceso queda bloqueado.
- Configura en Supabase Auth los campos de administrador `app_metadata.site_id` y `app_metadata.aguila_role` (INSPECTOR, SITE_MANAGER o QUALITY_LEAD). El inspector registra y entrega. Calidad o el encargado revisan y gestionan asignaciones. La API verifica el usuario contra Auth en cada solicitud. Cookie segura HttpOnly. Al expirar, vuelve a iniciar sesión con el mismo usuario y sincroniza. Utiliza dispositivos de confianza, los datos locales por usuario persisten al salir.
- Cada despliegue autenticado atiende una obra y usa una base y evidencias separadas por obra, sin datos de demo. Configura YAML propios de esa obra. Los registros de desarrollo no se migran. Supabase se usa para identidad. Los datos se guardan en el motor configurado. WebSocket queda limitado a desarrollo mientras no exista autorización por suscripción.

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

En el control de cerámica, confirma que la baldosa de referencia tiene una instalación verificada de manera independiente. Usa el mismo material, soporte, posición, instrumento, teléfono y distancia. Pulsa Calibrar y da entre 3 y 5 golpes firmes y separados en 5 segundos. Repite sobre el punto a inspeccionar. Recalibra si cambias de condiciones. La referencia se limita al control de esta visita, usuario y dispositivo. Solo se guarda localmente su perfil, no la grabación de calibración.

La PWA calcula una FFT de 2048 muestras por impacto a la frecuencia de captura. Compara la distribución de energía normalizada de tres impactos con la referencia. El límite de distancia de 0,25 es experimental. Los resultados similar, distinto o sin referencia son indicios. Una grabación ambigua pide repetir. Ningún resultado determina la conformidad. El WAV de inspección, identificador de referencia y comparación se sincronizan con la API. El análisis anterior por umbral absoluto se conserva para clientes antiguos.

Prueba sintética en Node 24 desde frontend con `node --experimental-strip-types --test audio.test.mjs`. Verifica procesamiento de señales, no precisión diagnóstica.

## Validación pendiente

Ensayar en teléfono físico la captura, permisos denegados, modo avión, recarga, sincronización y revisión por el encargado. Probar también el acceso con usuarios de una instancia Supabase real antes del piloto.
