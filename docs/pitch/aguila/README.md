# Águila · Kit documental para el pitch

> **Índice general:** [docs/INDEX.md](../../INDEX.md) · **Entrega oficial:** [docs/entrega/README.md](../../entrega/README.md)

Material del caso de demostración **Condominio Parque Los Boldos** (`DEPTO-302`), con la identidad visual del proyecto. Los datos del caso son ficticios; no son válidos para construcción.

## Plan de pitch y demostración

- [Plan de pitch y demo (DOCX)](Aguila_Plan_Pitch_y_Demo_1X100.docx): secuencia de ensayo de 180 segundos, roles y guía de coordinación para la exposición ante el jurado.

## Material de presentación

- [Ficha de obra (PNG)](01_Aguila_Ficha_Obra.png) y [PDF](01_Aguila_Ficha_Obra.pdf): ficha ejecutiva de una página.
- [Gantt y ruta crítica (PNG)](02_Aguila_Gantt_Ruta_Critica.png): 34 actividades e hitos; 20 críticos según la línea base. El asterisco también identifica tareas críticas. No es una reprogramación.
- [Presupuesto por capítulo (PNG)](03_Aguila_Presupuesto_Capitulos.png): distribución del costo directo (17.764 UF); el total con IVA (26.001 UF) se presenta por separado. Valores redondeados.

Las piezas gráficas son estáticas y no sustituyen los archivos de planificación originales.

## Plantillas de decisión y corrección

- [Propuesta de soluciones (DOCX)](04_Aguila_Plantilla_Propuesta.docx): opciones, costos estimados, plazo, riesgos, recomendación y elección humana.
- [Plan de corrección (DOCX)](05_Aguila_Plantilla_Plan_Correccion.docx): recursos, presupuesto, programación, dependencias y verificación posterior.

Las plantillas permiten edición; la recomendación del agente no autoriza por sí sola una alternativa y el plan no cierra el hallazgo ni libera una unidad.

## Generador HTML local

Descarga [06_Aguila_Generador_Documentos.html](06_Aguila_Generador_Documentos.html) y ábrelo en el navegador. Introduce el proyecto y sector opcionales, pega o carga el JSON del agente y selecciona **Generar documento**. Puedes imprimir o guardar el informe como PDF desde el navegador.

Acepta la propuesta obtenida con GET `/api/v1/observations/{id}/remediation/options` (envoltura `proposal`) y la decisión/plan obtenida con GET o POST al endpoint `/api/v1/observations/{id}/remediation/plan` (envoltura `decision`). El HTML no llama a la API, no persiste datos y no registra decisiones. No hay dependencias externas.

Verificación: se inspeccionaron los PNG y las páginas DOCX renderizadas, se comprobó la sintaxis JavaScript y se probaron los dos tipos de informe con datos sintéticos. El generador aún no está integrado ni validado contra la API en producción. La accesibilidad formal de los documentos no ha sido certificada.
