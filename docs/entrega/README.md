# Águila · Material para la entrega

Equipo 1X100 · Hack CChC 2026 · Track 2 · 19 de diciembre de 2026 · [Código de referencia](https://github.com/hack-cchc-2026/1x100/tree/f2cdc74)

**[Leer el manual aquí](02_Manual.md)** · **[Abrir la demo](https://aguila.feliperiquel.me/app)** · **[Ver el QR](Demo/QR.png)**

| Para qué | Qué abrir |
| --- | --- |
| Ensayar el pitch de 75 a 90 segundos | [Presentación de 10 láminas y 3 anexos](01_Presentacion.pptx) y sección 1 del manual |
| Preparar la demo y responder si falla la conexión | [Manual en PDF](02_Manual.pdf), sección 2, [plano A101](../../data/demo/planos/Plano_demo_Aguila_A101.pdf) y [fotos de apoyo](../../data/demo/bano/) |
| Defender el diferenciador y las decisiones técnicas | Secciones 3 a 5 del [manual](02_Manual.md) e [investigación de mercado](../INVESTIGACION_MERCADO_TRACK_02.md) |
| Revisar costos, caja, punto de equilibrio y piloto de 60 días | [Planilla editable](03_Finanzas_y_piloto.xlsx) y secciones 6 y 7 del manual |
| Retomar el desarrollo | Sección 8 del manual, [PostgreSQL](../POSTGRES.md), [arquitectura](../ARQUITECTURA_STACK.md) y [traspaso del equipo](../HANDOFF.md) |

Para trabajar sin conexión, descarga el PPTX, el PDF, el plano y el Excel desde el botón de descarga de cada archivo en GitHub. El manual en Markdown se lee desde el celular sin instalar Office.

## Los Boldos en la demo

El [kit documental](../pitch/aguila/README.md) describe una obra ficticia de 12 departamentos en tres pisos. El plano A101, el guion y los archivos de ensayo corresponden al **DEPTO-302**.

| Pregunta del jurado | Recurso |
| --- | --- |
| ¿De qué obra hablamos? | [Ficha de obra](../pitch/aguila/01_Aguila_Ficha_Obra.pdf) · Anexo 11 |
| ¿Qué peso tienen las terminaciones? | [Presupuesto por capítulo](../pitch/aguila/03_Aguila_Presupuesto_Capitulos.png) · Anexo 12 |
| ¿Cómo se compara con el programa? | [Gantt y ruta crítica](../pitch/aguila/02_Aguila_Gantt_Ruta_Critica.png) · Anexo 13 |
| ¿Qué se entrega al encargado? | [Propuesta editable](../pitch/aguila/04_Aguila_Plantilla_Propuesta.docx) y [plan de corrección](../pitch/aguila/05_Aguila_Plantilla_Plan_Correccion.docx) |

### Ensayo sin conexión

La actividad 4.3.5 tiene cero días de holgura en el programa. La recepción interna está prevista para el 5 de noviembre de 2027. El margen de 30 minutos solo corresponde al plazo contractual de 48 horas. Para reproducir la fecha del ejemplo, usa los JSON o ejecuta `python scripts/demo_bano.py` desde `main`, que ya incluye el [PR #35](https://github.com/hack-cchc-2026/1x100/pull/35). La aplicación en vivo usa la hora real.

1. Descarga el [generador HTML](../pitch/aguila/06_Aguila_Generador_Documentos.html) y los dos JSON de ejemplo de [propuesta](Demo/Los_Boldos_propuesta.json) y [decisión simulada](Demo/Los_Boldos_decision.json). En GitHub usa **Download raw file**.
2. Abre el HTML en el navegador. Escribe **Los Boldos** y **DEPTO-302 · baño**. Carga la propuesta y pulsa **Generar documento**. Compara las opciones. La recomendación queda pendiente de elección humana.
3. Carga la decisión y vuelve a generar el documento. La reposición puntual cuesta $171.741 CLP. El plan termina el 4 de noviembre de 2027 a las 08:30, media hora antes del vencimiento. Imprime o guarda el PDF.
4. Explica que estos datos son sintéticos. El generador trabaja localmente. El registro de la decisión y la verificación posterior se hacen en Águila.

## Qué mostrar al jurado

🟢 **Recorrido preparado.** Precargar la visita, registrar evidencia y mostrar un caso de cierre autorizado. Identificar los datos simulados, incluidos los de desempeño de subcontratistas. Las fotos del baño sirven para ensayar la captura.

🟡 **Pendiente de validar.** La prueba acústica entrega un indicio que revisa el inspector. Gemma es el modelo elegido y Whisper transcribe la voz. Para afirmar que Gemma interpreta fotos hay que verificar el envío de la imagen y la respuesta del modelo en la versión que se muestra. Los precios y ahorros son hipótesis del piloto.

## Cómo mantener esta versión

Personas y agentes deben partir de este índice y del [manual editable](02_Manual.md). Para actualizar cifras, contrastar la planilla con el guion y las láminas. Si cambia la demo, verificarla contra el código y actualizar la fecha, el commit de referencia y el PDF en el mismo PR. Seguir la [guía de colaboración](../../AGENTS.md).

Los [materiales de negocio anteriores](../negocio/) conservan el historial de decisiones. Para presentar, usar los archivos de esta carpeta.
