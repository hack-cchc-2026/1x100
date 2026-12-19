# Índice maestro de documentación · Águila (Equipo 1X100)

Punto de entrada único para toda la documentación, presentaciones, material de apoyo, guiones y especificaciones del repositorio `hack-cchc-2026/1x100`.

> **Regla de fuente única:** para presentar ante jurado, preparar la demo o citar cifras de mercado y finanzas, usar siempre la **Sección 1 (Entrega oficial)** y la **Sección 3 (Fuente única de cifras)**. La **Sección 5 (Archivo histórico)** se conserva por trazabilidad sin romper enlaces, pero no reemplaza a los documentos vigentes.

---

## 1. Entrega oficial y pitch (fuente vigente única)

- [Índice de entrega oficial](entrega/README.md): guía de entrada para el domingo, guion de demo y ensayo sin conexión del caso **Condominio Parque Los Boldos · DEPTO-302**.
- [Presentación oficial (PPTX, 10 láminas + 3 anexos)](entrega/01_Presentacion.pptx).
- [Manual editable del equipo (Markdown)](entrega/02_Manual.md) y [Manual en PDF](entrega/02_Manual.pdf): guion de 75 a 90 s, contingencias, respuestas Anexo 1, arquitectura, finanzas y piloto de 60 días.
- [Planilla financiera y piloto (XLSX)](entrega/03_Finanzas_y_piloto.xlsx).
- [Código QR de la demo en vivo](entrega/Demo/QR.png) (`https://aguila.feliperiquel.me`).
- [JSON de propuesta simulada (DEPTO-302)](entrega/Demo/Los_Boldos_propuesta.json) y [JSON de decisión simulada (DEPTO-302)](entrega/Demo/Los_Boldos_decision.json).

---

## 2. Kit documental Los Boldos y plan de ensayo

- [Índice del kit documental](pitch/aguila/README.md): piezas estáticas y plantillas del caso ficticio Condominio Parque Los Boldos.
- [Plan de pitch y demo (DOCX)](pitch/aguila/Aguila_Plan_Pitch_y_Demo_1X100.docx): propuesta de ensayo de 180 segundos, roles y secuencia de pantallas.
- [Ficha de obra (PDF)](pitch/aguila/01_Aguila_Ficha_Obra.pdf) y [PNG](pitch/aguila/01_Aguila_Ficha_Obra.png).
- [Gantt y ruta crítica (PNG)](pitch/aguila/02_Aguila_Gantt_Ruta_Critica.png).
- [Presupuesto por capítulo (PNG)](pitch/aguila/03_Aguila_Presupuesto_Capitulos.png).
- [Plantilla editable de propuesta (DOCX)](pitch/aguila/04_Aguila_Plantilla_Propuesta.docx) y [Plantilla editable de plan de corrección (DOCX)](pitch/aguila/05_Aguila_Plantilla_Plan_Correccion.docx).
- [Generador HTML local de informes](pitch/aguila/06_Aguila_Generador_Documentos.html).

---

## 3. Problema, mercado y cifras autorizadas (fuente única)

- [Problema en una página para el pitch](PROBLEMA_PITCH.md): guion y tabla de cifras aprobadas.
- [Fundamentación detallada del problema](FUNDAMENTACION_PROBLEMA.md): alcance, evidencia, fuentes primarias y límites.
- [Investigación de mercado Track 2](INVESTIGACION_MERCADO_TRACK_02.md): extracción SII 2025, panorama competitivo y supuestos.

**Cifras vigentes aprobadas (no mezclar con estimaciones retiradas):**
- **SII (actividad residencial 410010, año comercial 2025):** `494` empresas medianas, `24,8 millones de UF` en ventas agregadas, `31.819` trabajadores dependientes.
- **PlanOK (Q1 2026):** `82%` (`82,06%`) de requerimientos de departamentos en el primer año de postventa; `28 a 33 días` en inspección frente a `11 días` de reparación.
- **CChC INI (1T 2026, p. 6):** `92.176` departamentos nuevos ofertados.
- **USM (2024, p. 39):** `$58,4 millones CLP` en pérdidas asociadas a subcontratos en un caso de estudio (no media nacional ni ahorro prometido).
- **Retiradas (no usar como cifras vigentes):** "22% requiere retrabajo", "90% fallas críticas", "5%-12% costo de no-calidad", "~50% rotación", "70% subcontratación" y "2%-5% postventa".

---

## 4. Documentación técnica vigente (sincronizada con `main`)

- [README principal del repositorio](../README.md): visión ejecutiva, capacidades verificadas en `main`, caso de prueba de 60 s y supervisión humana (Anexo 1).
- [Detalle técnico operativo y API](README_TECNICO.md): importación de planos PDF, acceso, estructura, endpoints, PWA offline y comparación acústica de 5 s.
- [Arquitectura y stack implementado](ARQUITECTURA_STACK.md): stack real en producción (React 19 + Vite + FastAPI + SQLite/PostgreSQL + Ollama `gemma4:e2b` + `faster-whisper` + OCI ARM64).
- [Sistema visual y UX bloqueado (BRAND.md)](BRAND.md): Opción B (Basalto y Caliza Alternado) en `/` e Instrumento de Terreno en `/app`.
- [Guardas de evidencia visual y conformidad](AGENTE_VISUAL_VALIDACION.md): validación técnica a `640 px`, evaluación multimodal con Gemma 4 (hasta 4 fotos) y bloqueo de conformidad.
- [Agente de soluciones y planificación](AGENTE_SOLUCIONES.md): propuestas, elección humana, recursos, presupuesto y cruce con Gantt.
- [Soporte PostgreSQL por obra](POSTGRES.md): configuración y migración desde SQLite.
- [Handoff técnico del equipo](HANDOFF.md): estado actual de `main`, despliegue OCI ARM64 y PRs pendientes.
- [Fotos de muestra de fallas de terceros](../data/demo/fotos-muestra-fallas/README.md) y [Atribuciones y licencias](../data/demo/fotos-muestra-fallas/ATRIBUCION.md): 16 fotos de Wikimedia Commons para ensayos manuales (no pertenecen a la obra ficticia).
- [Guía de colaboración y reglas del repositorio](../AGENTS.md).

---

## 5. Archivo histórico (no usar para presentar)

Se conservan por trazabilidad de decisiones tomadas durante la hackathon sin romper enlaces previos:

- [Archivo de negocio y análisis previo](negocio/README.md): contiene `PLAN_MAESTRO_DEFINITIVO_AGUILA.md`, `DOSSIER_INNOVACION_PITCH_AGUILA.md`, `DESGLOSE_COSTES_Y_UNIT_ECONOMICS_AGUILA.md` y la presentación anterior `Pitch_Aguila_2026.pptx`.
- [Documento Cero del pivote (18-19 dic)](DOCUMENTO_CERO_AGUILA_V2.md): contexto del pivote desde CCTV/drones hacia inspección móvil.
- `docs/fuentes/`: documentos de trabajo originales (`.docx` y `.md`).
