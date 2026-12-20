# Águila | Manual del equipo 1X100

Hack CChC 2026 · Track 2 · 19 de diciembre de 2026 · Fuente viva en Markdown *(versión PDF de apoyo: [`02_Manual.pdf`](02_Manual.pdf) · índice maestro: [`docs/INDEX.md`](../INDEX.md))*

**Objetivo del domingo.** Mostrar cómo el jefe de obra puede comprobar qué falta por inspeccionar, elegir una reparación y revisar el resultado antes de entregar un departamento. El lunes proponemos iniciar un piloto acompañado con datos de ejemplo.

[Probar la aplicación](https://aguila.feliperiquel.me/app) · [Presentación](01_Presentacion.pptx) · [Plan de pitch y demo (.docx)](../pitch/aguila/Aguila_Plan_Pitch_y_Demo_1X100.docx) · [Planilla de costos y piloto](03_Finanzas_y_piloto.xlsx) · [Plano A101](../../data/demo/planos/Plano_demo_Aguila_A101.pdf)

## 1. Guion oral y ficha del proyecto

### Pitch de 75 a 90 segundos

¿Puede una inspección tener un cien por ciento de cumplimiento y todavía quedar trabajo pendiente? Sí. Si de diez controles revisamos ocho y los ocho cumplen, faltan dos. Antes de entregar, el jefe de obra necesita saber cuáles son y quién va a volver.

Somos 1X100. Creamos Águila para constructoras medianas. Imaginemos una preentrega en Los Boldos, un condominio ficticio de doce departamentos. El inspector abre el plano en su celular, revisa los recintos que detecta la aplicación y confirma la pauta. Incluso sin señal puede recorrer el baño, guardar una foto y comparar el sonido de una cerámica con el de otra que ya verificó.

Cuando recupera la conexión, el encargado ve la evidencia. Si corresponde reparar, Águila propone opciones y estima cuánto tardaría cada una. En nuestro ejemplo, reponer la palmeta del 302 cuesta cerca de 172 mil pesos. Sobran 30 minutos del plazo contractual, pero la actividad está en ruta crítica y no tiene días de holgura. El encargado elige el plan. La observación sigue abierta hasta que una persona revisa el resultado y confirma el cierre.

En el mercado ya existen listas sin conexión y dictado por voz. Nuestra apuesta es que, desde la pauta del plano hasta la foto de la reparación, el equipo pueda responder dos preguntas. ¿Qué quedó sin revisar? ¿Qué se corrigió de verdad?

Buscamos dos constructoras para un piloto de 60 días. Queremos medir cuántos controles quedan pendientes, cuánto tarda el informe y si el beneficio justifica pagar por obra.

### Ficha breve para adaptar al formulario

**Usuario y cliente.** El inspector registra. El encargado o administrador coordina y valida. La constructora financia el servicio. La primera hipótesis comercial apunta a empresas residenciales medianas con 5 a 20 obras activas. Debemos contar cuántas atraviesan terminaciones al mismo tiempo.

**Alcance.** Una visita por unidad, con pauta confirmada, evidencias, informe parcial o completo y cierre verificable. Para la palmeta hueca existe un caso detallado de planificación. Las demás partidas pueden recibir alternativas genéricas.

**Equipo según el README.** Felipe Riquelme, líder, Alexander Colque y Rodolfo Recabarren. En la exposición cada integrante explica su contribución real. La autoría de GitHub por sí sola no mide el trabajo.

## 2. Demo y contingencias

**Preparación.** Abrir la aplicación con señal (`aguila-shell-v22`), aceptar permisos de cámara y micrófono, precargar la visita y tener el [PDF local](../../data/demo/planos/Plano_demo_Aguila_A101.pdf). Preparar una cerámica de referencia verificada y un caso previo de cierre autorizado con fotos distintas. Etiquetar las simulaciones. Las imágenes de apoyo del baño y las [16 fotos de muestra de fallas](../../data/demo/fotos-muestra-fallas/README.md) sirven para ensayar la captura, pero no acreditan una reparación real.

| Tiempo propuesto | Acción del equipo | Qué debe ver el jurado |
|---|---|---|
| 0–20 s | Inspector, DEPTO-302, A101, revisión C. Revisar los nombres y excluir la terraza sin protocolo. | Cinco recintos y nueve controles. La terraza se declara fuera de alcance. |
| 20–45 s | Consultar por voz con señal (`Hablar con Águila`). En modo avión, registrar hasta 4 fotos validadas a `640 px` y 3 a 5 golpes en 5 s sobre la palmeta con el celular a un palmo (mano abierta), con referencia ya preparada. Marcar **De acuerdo** o **No estoy de acuerdo** con la sugerencia. | El progreso queda local y se muestra el razonamiento del agente. Un indicio acústico requiere criterio del inspector. La app dice "Suena similar" o "Suena distinto" y la decisión del inspector entra al informe. |
| 45–60 s | Restablecer señal, sincronizar y mostrar los pendientes. | Distinguir cobertura de cumplimiento. Verificar que el registro no se duplica. |
| 60–75 s | Como encargado, abrir Proponer soluciones sobre el caso preparado, comparar costo y plazo y elegir una opción. | Queda un plan seleccionado y el hallazgo sigue abierto. |
| 75–90 s | Comparar antes y después en el caso de reparación preparado. Confirmar o reabrir con motivo. | Una persona toma la decisión final. Mostrar Desempeño si sobra tiempo. |

**Distinción para el relato.** Los diez controles de la diapositiva 2 son un ejemplo aritmético. El plano A101 demuestra nueve. Los 90 segundos son una propuesta de ensayo sujeta al horario oficial.

### Si falla la demo

- **Sin voz.** Usar el texto o los botones. Explicar si respondió el motor de reglas. No presentar una respuesta local como inferencia de Gemma.
- **Sin red.** Mantener la pestaña y el perfil abiertos. Registrar localmente. No borrar datos del navegador. Para mostrar el cierre, usar el caso sincronizado o una grabación identificada.
- **Sin referencia o con ruido.** Repetir en condiciones comparables o dejar el control pendiente. Si la app no acepta la grabación, explica el motivo (pocos golpes, golpe muy fuerte o golpes dispares) y conserva el golpe anterior. No asegurar desprendimiento por un sonido.
- **Sin conexión al servidor.** Mostrar la guía y la grabación de respaldo, si está lista. La grabación final no forma parte de este paquete.

## 2B. Los Boldos ante el jurado

**¿Qué obra estamos mostrando?** La [ficha de Los Boldos](../pitch/aguila/01_Aguila_Ficha_Obra.pdf) describe 12 departamentos en tres pisos. En el baño del DEPTO-302, la actividad 4.3.5 del tercer piso figura en ruta crítica. Al 29 de octubre de 2027 lleva un 56 % de avance frente al 70 % previsto.

**¿Cuánto cuesta corregir la palmeta?** El encargado compara las alternativas y elige la reposición puntual. El ejemplo usa un plazo simulado de 48 horas.

| Dato del plan | Resultado del ejercicio |
| --- | --- |
| Hallazgo | 2 de noviembre de 2027 a las 09:00 |
| Reposición puntual | $171.741 CLP, estimación del motor de Águila |
| Término previsto | 4 de noviembre a las 08:30 |
| Vencimiento | 4 de noviembre a las 09:00, con 30 minutos de margen contractual |
| Recepción interna | 5 de noviembre. La actividad tiene cero días de holgura en el Gantt. |

### Cómo reproducir la decisión

El ensayo local con `python scripts/demo_bano.py` usa la fecha simulada. La aplicación usa la hora real. Fuera del periodo de la actividad, muestra la línea base sin proyectar un atraso. El cálculo del Gantt cuenta lunes a viernes sin descontar feriados.

Descargar el [generador](../pitch/aguila/06_Aguila_Generador_Documentos.html), la [propuesta](Demo/Los_Boldos_propuesta.json) y la [decisión simulada](Demo/Los_Boldos_decision.json). Abrir el HTML, indicar Los Boldos y DEPTO-302 · baño. Cargar cada archivo por separado y pulsar **Generar documento**. Primero mostrar las opciones y luego el plan. La herramienta local permite imprimir. El encargado registra la elección en Águila y el inspector debe verificar la reparación.

### Qué cifras comparar

El [presupuesto](../pitch/aguila/03_Aguila_Presupuesto_Capitulos.png) asigna 6.600 UF a terminaciones sobre 17.764 UF de costo directo. El total con IVA es 26.001 UF. El servicio de Águila se cotiza por separado. La [carta Gantt](../pitch/aguila/02_Aguila_Gantt_Ruta_Critica.png) conserva el programa original, con 20 actividades e hitos críticos de 34. Los $55.965 por m² de la partida 4.4 son el precio contractual de la superficie. Los $171.741 cubren la reparación completa.

Usar las láminas 11 a 13 solo para preguntas. Las [plantillas editables](../pitch/aguila/README.md) sirven de respaldo si falla el generador.

## 3. Qué evalúa el jurado

Según las bases, páginas 9, 10 y 15 a 17, la preselección prioriza el avance construido durante las jornadas y la final prioriza la demostración. Ambas dimensiones pesan 30 % en su respectiva instancia. La pertinencia y las decisiones técnicas pesan 25 % cada una. El 20 % restante corresponde al uso y experiencia o a la claridad de la presentación y del uso previsto.

| Pregunta del Anexo 1 | Respuesta defendible |
|---|---|
| ¿Quién responde por el proceso? | El encargado o administrador con la jefatura de calidad. El inspector opera en terreno. |
| ¿Cuándo actúa? | Al preparar la visita, registrar un control y proponer una corrección para un hallazgo. |
| ¿Qué hace por sí sola? | Sugiere recintos, organiza evidencia, recupera criterios y compara alternativas. La persona confirma registros y cierres. |
| ¿Cómo se corrige? | El inspector ajusta la pauta y repite la captura. El encargado revisa la sugerencia, justifica la decisión o reabre el caso. |
| ¿Qué exige una obra real? | Roles y datos separados, evidencia persistente y restaurable, protocolos validados, costos propios de la obra y soporte identificado. |

**Evidencia de avance.** Comparar el estado declarado en el check-in con demostraciones y commits. Desde el corte de las 11:30, la historia principal muestra 15 fusiones. Los PR #14, #16–19 y #15 cubren agente, PWA, despliegue y base de datos. Los #20, #23 y #30 agregan criterios normativos y planificación. Los #22, #25–27, #29 y #31 documentan entrega, negocio y mercado. Las horas de fusión no establecen cuándo comenzó el desarrollo.

**Transparencia.** Verificar la declaración original, la ficha, el uso de asistentes, modelos y bibliotecas, la procedencia de fotos y permisos de marca. Usar solo material autorizado y datos sintéticos en la demo. Frente a cualquier diferencia con la ficha de ingreso, informar al equipo y al organizador antes de entregar.

## 4. Mercado, competencia y estado del arte

El problema aparece al reconstruir una observación dispersa entre chat, planilla y fotos. El responsable puede perder de vista qué control quedó pendiente o si la reparación ya se verificó. Para comprobarlo, pedir el último caso concreto y medir el tiempo de búsqueda, visitas repetidas y demora del informe.

**Mercado inicial.** El estudio del equipo identifica 494 empresas medianas en la actividad residencial 410010 del año comercial 2025, según su extracción de las [estadísticas del SII](https://www.sii.cl/sobre_el_sii/estadisticas_de_empresas.html). La categoría incluye empresas fuera de nuestro segmento. Falta filtrar por edificación en altura, obras en preentrega, ubicación y capacidad de compra. No extrapolar las ventas del sector al mercado de software.

| Alternativa | Clasificación | Qué debe demostrar Águila |
|---|---|---|
| [Calidad Cloud](https://www.calidadcloud.com/apps/calidad) | Directa. Listas personalizadas y captura sin conexión. | Cómo se pasa de los recintos del plano a una lista confirmada. |
| [Foco Calidad](https://focoenobra.com/foco-calidad/) | Directa. Protocolos, evidencia y niveles de aprobación. | Cómo se compara la señal de una palmeta y se conserva el control de origen. |
| [PlanRadar](https://help.planradar.com/es/rellene-los-campos-del-ticket-con-la-voz/) | Directa. Dictado para registrar incidencias. | Cómo se conserva la evidencia del impacto y se compara la reparación. |
| WhatsApp, Excel y papel | Indirecta. Seguimiento manual. | Tiempo real para encontrar la observación y preparar el informe. |
| [ICONSTRUYE](https://www.iconstruye.com/marketplace/informacion-de-pagos/) | Complementaria. Avances, subcontratos y estados de pago. | La evidencia puede respaldar una revisión. La integración automática sigue pendiente. |

**Diferenciación a validar.** Un control por recinto conserva el vínculo con la evidencia, la propuesta de solución y la revisión humana. El equipo distingue los controles que faltan de aquellos que ya cumplen. La ventaja comercial depende de reducir omisiones o tiempo de coordinación frente a la herramienta actual del cliente.

La [investigación de Buildings sobre impactos en cerámicas](https://www.mdpi.com/2075-5309/16/4/870) describe un método diferente. Sus cifras de precisión no son transferibles al prototipo. Registrar falsos positivos y negativos contra revisión técnica independiente.

## 5. Arquitectura, decisiones y límites

| Componente | Capacidad en el corte | Límite que se debe explicar |
|---|---|---|
| React, TypeScript, Vite, PDF.js | La PWA procesa rótulos de PDF y conserva el alcance de la visita. | Sin OCR ni medición de superficies. Corregir etiquetas manualmente. |
| IndexedDB y service worker | Mantienen pauta y operaciones pendientes después de precargar (`aguila-shell-v22` con `Cache-Control: no-cache`). | La voz remota y la bandeja compartida requieren conectividad. |
| Gemma 4 E2B, Ollama y faster-whisper | El nodo externo transcribe voz, procesa texto, telemetría acústica (`tap_summary`) y hasta 4 fotos (`768 px` en VLM) con guardrails (`AGENTE_VISUAL_VALIDACION.md`), trazas `reasoning_steps` y reglas de respaldo. | El chequeo visual remoto requiere `VLM_DRY_RUN=false` en servidor (`true` por defecto en el repo) y no certifica conformidad por sí solo. Florence queda fuera por decisión del equipo. |
| Comparación acústica local | Ventana de 5 s (descarta 250 ms iniciales en capturas `>= 4 s`), 3 a 5 golpes contra referencia (se usan los 3 más parejos), resumen DSP enviado al copiloto y golpe no enviado guardado en el equipo. El informe incluye la prueba de golpe con la decisión del inspector. | La prueba es experimental y solo sugiere. La decisión de conformidad corresponde al inspector. |
| Catálogo y entrecruce | 114 criterios locales, incluidos 111 borradores y tres referencias CDT. La sugerencia requiere revisión. | La regla OGUC-A21 conserva el diámetro pendiente de interpretación profesional. No certifica cumplimiento. |
| Planificador | Playbooks y cálculo determinista de recursos, costos y plazos. | Las cifras son ejemplos. En desarrollo se pueden simular días hábiles durante el fin de semana. |
| FastAPI y datos | SQLite por defecto y alternativa PostgreSQL por obra. Notificaciones simuladas en la demo. | Confirmar el motor desplegado. La migración no mueve fotografías ni audios al almacenamiento de objetos. |
| Desempeño | Puntaje, tamaño de muestra y certeza para el encargado. | Índice experimental. No decide pagos ni adjudicaciones. |

**Despliegue.** El traspaso describe Cloudflare y OCI ARM64 con Docker y un nodo de inferencia separado en el equipo de escritorio. El backend depende de ese nodo para la conversación remota. El acceso público permanente es un objetivo de servicio. No existe en este paquete evidencia de disponibilidad continua.

**Opción de nube.** La alternativa de [Gemma 4 26B administrado](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/maas/google/gemma-4-26b-a4b-it?hl=en) cambia de modelo y requiere adaptar la integración. La ficha consultada indica fase experimental, procesamiento en EE. UU. y ausencia de entrada de audio. Antes de probar con clientes, revisar permisos, región y tratamiento de datos. El PR #28 de Florence estaba abierto al corte y quedó excluido del alcance.

## 6. Finanzas y criterios para defender el precio

La [planilla editable](03_Finanzas_y_piloto.xlsx) usa pesos chilenos y una UF de referencia de $38.500. Los valores de AGY son supuestos. El modelo excluye financiamiento externo y supone cobros en el mismo mes. No incorpora impuestos, mora ni una reserva de emergencia.

| Indicador | Mezcla base | Volumen desde el mes 4 |
|---|---:|---:|
| Tarifa por obra en el mes 8 | 9 UF | 8 UF |
| Ingresos con 16 obras | $5.544.000 | $4.928.000 |
| Costo en el mes 8 | $5.170.000 | $5.170.000 |
| Resultado del mes 8 | +$374.000 | −$242.000 |
| Umbral en la etapa comercial | 15 obras | 17 obras |
| Primer mes con excedente | Mes 8, 16 obras | Mes 9, 20 obras |
| Mayor déficit con $2 millones de caja inicial | $9.582.500 en M7 | $11.172.000 en M8 |
| Saldo al término del año 1 | +$3.464.000 | −$1.772.000 |

**Cómo se concilió el costo.** Se eligió el flujo mensual de AGY de $5.170.000 para M8 sobre la tabla por etapa de $5.090.000. Los $80.000 de diferencia provienen de $20.000 variables por obra frente a $15.000. La estructura comercial usa $4.850.000 fijos. El equilibrio divide ese fijo por la tarifa en CLP menos $20.000 y redondea hacia arriba. El flujo salta de 13 a 16 obras, de ahí la diferencia entre el umbral de 15 y el primer mes positivo.

**Caja.** El escenario base requiere $11.582.500 iniciales en total para no cruzar cero. El de volumen requiere $13.172.000. Los meses sin cifra original se reconstruyeron mediante supuestos editables. Para M13–24 se adoptó el fijo implícito en M18 y M24. La trayectoria posterior a M12 puede diferir del archivo histórico. Un subsidio, una inversión o una venta futura requieren confirmación independiente.

**Unidades comparables.** A 8 UF, una obra aporta $288.000 mensuales antes de costos fijos. Ocho obras durante 14 meses darían $32.256.000 de contribución por cliente. Un costo de adquisición de $1,8 millones se recuperaría en 0,78 meses de facturación bajo esos supuestos. Falta validar la activación simultánea, la permanencia y el ciclo de venta. El estudio de mercado supone otro precio de $1,8 millones anuales por cuenta. El plan individual de 10 UF equivale a $4,62 millones por obra durante 12 meses. Deben recalcularse los tamaños de mercado antes de mezclar ambas bases.

**Alternativa de IA por consumo.** A 500 turnos, 450.000 tokens de entrada, 75.000 de salida y 67,2 minutos de audio mono, las [tarifas de texto](https://cloud.google.com/model-garden/pricing) y de [transcripción](https://cloud.google.com/speech-to-text/pricing) consultadas arrojan US$1,1877 por obra al mes, unos $1.128 a $950 por dólar. Con cinco veces el consumo serían $5.642 antes de redondeos por solicitud. Excluye imágenes, soporte, alojamiento y tráfico. No es un costo observado de la demo. Para probarlo hay que reemplazar las partidas de inferencia existentes y evitar sumarlas dos veces.

## 7. Piloto Lean de 60 días

**Hipótesis.** Frente al método actual, el equipo puede dejar menos controles pendientes y emitir el informe más rápido, sin aumentar las reaperturas. El segundo supuesto es comercial. Un responsable con presupuesto aceptaría pagar por el resultado.

| Plazo propuesto | Responsable | Acción y evidencia |
|---|---|---|
| Lunes | Líder de proyecto y jefe de obra | Elegir una unidad, acordar un indicador principal y documentar la última visita real. Ensayar con información sintética. |
| Días 2–5 | Responsable técnico y calidad | Confirmar usuarios, permisos, protocolos, almacenamiento, respaldo y recuperación. Ensayar sin red y sincronizar. |
| Días 6–30 | Inspectores y encargado | Alternar método actual y Águila en unidades comparables. Guardar cada visita en la hoja Piloto. Revisar pendientes y excepciones semanalmente. |
| Días 31–60 | Jefatura y comprador | Revisar resultados, costos de soporte y casos reabiertos. Presentar una oferta por escrito y registrar la decisión. |

### Cómo medir

En la hoja Piloto, registrar un código de par anónimo, método, controles aplicables, evaluados y conformes. Debe cumplirse que conformes ≤ evaluados ≤ aplicables. Registrar minutos hasta emitir informe, reaperturas y soporte. Usar cero solo cuando se midió un cero. Mantener en blanco datos desconocidos.

- **Cobertura:** evaluados sobre aplicables. **Cumplimiento:** conformes sobre evaluados. Si no hubo evaluaciones no se informa cumplimiento.
- **Tiempo:** comparar la mediana por método desde el término del recorrido hasta la emisión. Registrar aparte la demora por conectividad.
- **Calidad:** contrastar los controles pendientes de cada par y revisar los casos reabiertos durante una misma ventana de seguimiento. Validar el sonido por separado mediante inspección independiente.
- **Economía:** estimar horas liberadas por el costo laboral observado y agregar únicamente reparaciones evitadas documentadas. Restar integración, soporte y tarifa. Evitar duplicar ahorros.

**Decisión propuesta, sujeta a acuerdo previo.** Con al menos diez pares comparables, continuar si el tiempo mediano baja al menos 20 %, la cobertura se mantiene o mejora, no aumentan las reaperturas comparables y existe intención escrita de pagar. Si la muestra es menor, informar resultados exploratorios. Un incidente de acceso indebido o pérdida de evidencia exige pausar el piloto y corregirlo.

### Preguntas de entrevista

¿Cuándo fue la última vez que tuvieron que volver a una unidad por un registro incompleto? ¿Qué información faltaba? ¿Cuánto tiempo tomó el informe? ¿Quién pudo autorizar la reparación? ¿Cuántas obras están en terminaciones este mes? ¿Qué contrato o partida financiaría el piloto?

## 8. Entrega y continuidad técnica

**Corte de trabajo.** Pruebas locales verificadas sobre `main` (incluyendo los 114 criterios del PR #46, multi-foto + 5 s del PR #44, validación visual del PR #42 y banco de 16 fotos del PR #49). El documento de traspaso [`docs/HANDOFF.md`](../HANDOFF.md) está sincronizado con este corte. La decisión vigente del equipo es excluir Florence.

| Comprobación | Resultado y alcance |
|---|---|
| Pruebas locales de backend | `pytest -q`: **105 passed, 3 skipped** en SQLite local *(108/108 con PostgreSQL temporal habilitado vía `AGUILA_TEST_POSTGRES_URL`)*. El ensayo local verifica los importes y los dos plazos del 302. |
| Interfaz y build | **33 pruebas de Node aprobadas** (`0 fail`), `npx tsc --noEmit` y `npm run build` en verde. Se verificó además la generación local de ambos informes y el manejo de un JSON inválido. |
| Acceso público (corte anterior) | Portada, aplicación y salud respondieron HTTP 200. El plano de ejemplo respondió como PDF. El QR se decodificó como https://aguila.feliperiquel.me. |
| API publicada (corte anterior) | El esquema anuncia las rutas de conversación, revisión normativa, opciones, plan de reparación y desempeño. Falta confirmar la versión exacta desplegada y el recorrido completo. |
| Pendientes del piloto | Probar identidad Supabase real, aislamiento, persistencia y restauración de fotos y audio. Medir latencia, limitar cargas, validar el calendario de obra y revisar criterios con profesionales. |

### Checklist de salida

1. **Coordinación.** Confirmar hora y formatos en la plataforma. Las 08:30 de congelamiento y las 09:00 de entrega son referencias internas del domingo. Verificar ficha, declaración del trabajo previo y permisos.
2. **Operación.** Ensayar en un teléfono físico con un inspector y un encargado. Probar permiso de micrófono denegado, falta de señal, recarga, reconexión, informe, planificación y cierre. Preparar una segunda unidad por si el primer caso ya está cerrado.
3. **Respaldo.** Grabar un recorrido de 90 segundos sin datos personales ni claves. Guardar copia local junto al plano y la presentación. Comprobar el QR proyectado desde otro teléfono.
4. **Antes del turno.** A diez y tres minutos, probar un mensaje sintético y voz. Confirmar si hay respuesta remota o local. No reiniciar infraestructura compartida durante la exposición.

### Fuentes y material de apoyo

[Índice maestro](../INDEX.md) · [Detalle técnico](../README_TECNICO.md) · [Archivo histórico de negocio](../negocio/README.md) · [Guion editable](02_Manual.md)
