# Guardas de evidencia visual y conformidad

## Tres decisiones distintas

1. Calidad técnica: resolución mínima de la escala de análisis (320 × 240), nitidez en escala de 640 px, exposición global y recortes extremos, desenfoque direccional. Cliente evalúa el JPEG que enviará; servidor recalcula. Los límites son heurísticos iniciales, no garantía de visibilidad; calibrarlos con las cámaras reales.
2. Validez semántica: si está habilitado el modelo multimodal, recibe los píxeles (JPEG sin EXIF), el paso y exclusivamente las reglas del catálogo local asociadas y aplicables al paso. El modelo devuelve `NOT_EVALUABLE`, `POSSIBLE_FINDING` o `VISIBLE_NO_FINDING`, con explicación e IDs de reglas. Fallo de conexión, ausencia de reglas o configuración y referencias inexistentes => no evaluable. No evalúa mediciones, defectos ocultos, certificaciones ni reglas no suministradas.
3. Conformidad: decisión personal del inspector, con evidencia técnica, mediciones aplicables sin pendientes/contradicciones, catálogo disponible y, si está habilitado, resultado semántico sin hallazgo visible. No es certificación normativa: las reglas de referencia continúan en borrador. La captura y la cola siguen disponibles offline; la interfaz evita contabilizar una conformidad hasta que el servidor valide.

Los resultados se conservan en la indicación del intento y en la respuesta de evaluación (`visual_assessment`, `conformity_blockers`). Un hallazgo humano no se elimina por una foto deficiente; debe permanecer pendiente de evidencia. La revisión de cierre sigue requiriendo decisión humana autorizada.

## Habilitación

Por defecto sigue `VLM_DRY_RUN=true`: no sale ninguna foto al nodo remoto; es una inspección manual asistida, no una evaluación visual IA. Para la demo con visión, el equipo debe autorizar el envío de imágenes a su nodo de inferencia y elegir un modelo multimodal compatible:

```dotenv
VLM_DRY_RUN=false
AGUILA_INFERENCE_URL=<URL del nodo autorizado>
AGUILA_INFERENCE_TOKEN=<token del nodo, si corresponde>
AGUILA_VLM_MODEL=gemma4:e2b
```

Reiniciar backend y nodo actualizado (`scripts/inference_node.py`). Comprobar `/api/v1/health`: `VISUAL_REMOTE_CONFIGURED` significa configuración, no que el modelo haya sido probado. Nunca presentar el modo manual como análisis con IA. No elegir proveedor ni modelo implícitamente. Usar datos ficticios y entorno autorizado para la prueba.

## Consulta del inspector

Captura entre 1 y 4 fotos nítidas (máximo 4 fotos por control y por turno). Pulsa **Consultar foto(s) con Gemma** o selecciona **Adjuntar foto(s) a mis consultas por voz o texto** antes de hablar o escribir. La selección se reinicia al cambiar de fotos o control. Las consultas normativas rápidas siguen siendo de texto.

La PWA envía los JPEG del control por multipart (`photos`, compatible también con `photo` único) a `/api/v1/agent/turn`. El servidor comprueba sesión, control, tope de 4 imágenes y calidad, elimina metadatos EXIF/GPS, reescala lotes multi-foto a un máximo de `768 px` (conservando `1280 px` en bóveda y en foto única) y adjunta las imágenes al mensaje de usuario. La etiqueta **Respuesta con foto** indica que el nodo respondió a esa petición. La consulta no registra hallazgos ni marca conformidad. Al guardar un hallazgo con evidencia válida y visión habilitada, la evaluación visual (incluidas fotos extra en `extra_photos`) se guarda por separado de la decisión humana. Si el modelo falla se conserva el hallazgo.

## Comprobación del nodo real

Con el backend y el nodo actualizados y las variables anteriores exportadas, ejecuta desde la raíz del repositorio:

```sh
python scripts/probar_gemma_visual.py
```

La prueba usa una base temporal y envía tres JPEG sintéticos al nodo configurado. Mantiene la pregunta y el nombre del archivo, cambia el color en orden aleatorio y exige tres aciertos sin acciones ni respuesta local. No carga fotos de obra. Si falla, comprueba el modelo instalado en Ollama, la URL, la autenticación y que el nodo actualizado reenvíe `messages[].images`. Repite con evidencia de ensayo autorizada para evaluar la pertinencia de la respuesta. Reconocer colores solo prueba que la respuesta depende de la imagen.

## Prueba de aceptación en la obra

| Caso | Resultado exigido |
|---|---|
| Foto borrosa, oscura, muy pequeña | Pendiente, solicitar repetir. |
| Foto nítida de objeto ajeno o encuadre incompleto | Modelo debe abstenerse; la salida no evaluable bloquea conformidad. |
| Medición faltante, fuera de rango, sin cotejo | Pendiente o hallazgo, nunca conforme. |
| Modelo sin conexión o sin reglas aplicables | Pendiente; no hay aprobación automática. |
| Foto pertinente, datos válidos y confirmación humana | Conformidad personal del inspector, no certificación. |
| Cierre con foto rechazada | Reintento permitido, hallazgo no cerrado automáticamente. |

Pruebas locales: `python -m pytest` y desde frontend `node --test photoCheck.test.mjs normativeCheck.test.mjs`. Pruebas de integración semántica usan respuestas simuladas; validar el modelo real con fotos buenas, malas, irrelevantes y límites antes del pitch. No se alteraron ni validaron nuevas reglas jurídicas.
