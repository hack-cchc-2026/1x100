# Águila 2.0 · De un hallazgo detectado a una corrección verificada, antes de entregar

**[Águila · Material vigente del equipo](docs/entrega/README.md)** · Presentación, manual, demo y finanzas. Consultar antes de actualizar el pitch o preparar la entrega.

> **Demo en vivo:** **https://aguila.feliperiquel.me** *(portada `/` · aplicación `/app`)*  
> **Hack 2026 CChC · Track 2, Agentes para la obra** · **Equipo 1X100:** Felipe Riquelme (líder), Alexander Colque, Rodolfo Recabarren  
> Todo lo que muestra la demo es **modo demo con datos ficticios**.

## El problema

**Para quién:** constructoras medianas de edificación residencial en altura, en la etapa de **terminaciones y preentrega de departamentos**. El inspector registra, el jefe de obra coordina y la constructora paga el retrabajo y la postventa.

**Qué pasa hoy:** el inspector ve el defecto (una cerámica con sonido hueco, un sello cortado, una pileta que empoza). Lo difícil viene después: saber qué subcontratista ejecutó la partida y qué dice su contrato, avisarle con un plazo, comprobar la reparación y guardar un historial que sirva para decidir. Cuando eso vive en fotos de WhatsApp y planillas, **el jefe de obra pierde de vista qué defectos siguen pendientes, quién debe corregirlos y si se resolvieron antes de entregar.**

**Por qué importa:**

- En Chile hay **494 empresas medianas** en construcción de edificios residenciales, con **24,8 millones de UF en ventas en 2025** ([SII](https://www.sii.cl/sobre_el_sii/estadisticas_de_empresas.html)). Es un universo de referencia, no clientes confirmados.
- **82% de los requerimientos de postventa** de departamentos llega en el primer año, y allí la inspección toma **28 a 33 días** frente a **11 días** de reparación ([PlanOK, Q1 2026](https://www.planok.com/blog/reporte-de-industria-de-postventa-inmobiliaria-q1-2026)).

Queremos intervenir **antes** de la entrega. Relato completo y fuentes: [PROBLEMA_PITCH.md](docs/PROBLEMA_PITCH.md) y [FUNDAMENTACION_PROBLEMA.md](docs/FUNDAMENTACION_PROBLEMA.md).

## La solución

Águila es una app para el celular (funciona sin señal) con un agente que acompaña cada hallazgo hasta su cierre. El caso de la demo es **un baño del DEPTO-302** de la obra ficticia **Condominio Parque Los Boldos**.

1. **Hallazgo.** El inspector sigue la pauta del recinto y registra el defecto con hasta 4 fotos validadas y un golpe acústico de 5 segundos.
2. **Cruce normativo.** Águila contrasta el control con reglas de referencia (OGUC, CDT, RIC, RIDAA), incluido **baño accesible** (OGUC A.21). Sugiere *cumple, no cumple o requiere revisión*; nunca certifica.
3. **Propuesta de soluciones.** El agente propone 2 o 3 formas de reparar, con costo, horas y plazo.
4. **Elección humana.** El encargado de obra elige una. El agente no decide por él.
5. **Plan de recursos, presupuesto y plazos.** Con la opción elegida, el agente arma recursos, presupuesto y programación, y los cruza con el Gantt y el presupuesto de la obra (holgura, ruta crítica, precio de la partida).
6. **Responsable y plazo.** El hallazgo queda ligado al subcontratista, su cláusula y el plazo contractual de corrección.
7. **Cierre con foto antes y después.** La foto de la reparación no cierra nada sola: el encargado aprueba o reabre.
8. **Índice de recontratación.** El historial de cada subcontratista alimenta un índice auditable con su nivel de certeza, como apoyo a la decisión.

## Capacidades: qué hace hoy la app

Verificado contra el código en `main` el 19-12-2026 (98 pruebas backend en verde, 3 omitidas que requieren PostgreSQL).

| Capacidad | Dónde está |
| :--- | :--- |
| Pauta guiada por recinto (baño, cocina, dormitorio/estar y tablero eléctrico) y alcance de la visita desde un plano PDF, procesado en el teléfono | `config/inspection_protocols.yaml`, `frontend/src/components/PlanImport.tsx` |
| Captura sin señal: cola local que sincroniza sin duplicados al volver la red | PWA en `frontend/`, `op_id` idempotente |
| Hasta **4 fotos por control**, con control de calidad (resolución, nitidez, exposición) en el teléfono y de nuevo en el servidor | `frontend/src/App.tsx`, `aguila/backend/visual_evidence.py` |
| Golpe acústico de cerámica de **5 segundos** (3 a 5 golpes), comparado por FFT con una baldosa de referencia, como indicio | `frontend/src/lib/audioTap.ts`, `aguila/domain/acoustic.py` |
| **Consulta de foto con Gemma**: el inspector pregunta por las fotos del control y la evaluación visual se guarda aparte de su decisión. Si no es evaluable, bloquea la conformidad. **Apagada por defecto** (`VLM_DRY_RUN=true`): sin el nodo activo, la revisión es manual | `aguila/backend/visual_evidence.py`, [guía](docs/AGENTE_VISUAL_VALIDACION.md) |
| Copiloto por voz o texto: Gemma (`gemma4:e2b`, vía Ollama) y Whisper; sin modelo responde en modo determinista | `aguila/backend/agent.py`, `scripts/inference_node.py` |
| Catálogo local de **87 reglas** normativas en borrador y cruce en **8 controles** (4 del baño, incluido baño accesible) con 17 reglas | `aguila/domain/normativa_catalog.py`, `config/normative_checks.yaml` |
| Agente de soluciones: opciones, elección humana, plan con recursos, presupuesto y programación frente al plazo contractual | `aguila/domain/remediation.py`, `aguila/backend/remediation_agent.py` |
| Contexto de la obra Los Boldos: Gantt (holgura, ruta crítica, avance) y presupuesto por partida | `aguila/domain/obra_contexto.py`, `config/obra_demo.yaml` |
| Bandeja del encargado: informes versionados, foto antes y después, aprobar o reabrir con decisión registrada | `aguila/backend/app.py`, `frontend/src/components/ManagerWorkspace.tsx` |
| Índice de recontratación con nivel de certeza y retención **sugerida** | `aguila/domain/scoring.py` |
| Roles inspector y encargado; acceso autenticado con Supabase Auth en producción | `aguila/backend/access.py` |

**Límites que decimos en voz alta:** las reglas normativas están en borrador y sin validación jurídica; costos y plazos son estimados con datos de ejemplo; la IA nunca cierra un hallazgo ni aprueba un Estado de Pago.

## Roadmap

- **Visión en la demo en vivo:** la consulta de foto con Gemma ya está en el código, pero apagada por defecto. Falta activar el nodo y validarla con fotos reales antes de mostrarla como análisis con IA.
- **Retención automática de Estados de Pago** según el plazo y el cierre verificado (hoy solo se sugiere).
- **Otros recintos y etapas:** logia, terraza, fachadas y obra gruesa. Cocina y dormitorio ya tienen pauta; falta ampliar su cruce normativo.
- **Drones** (DGAC DAN 151) para avance de obra gruesa e inspección exterior en altura.
- **Normas técnicas MINVU:** ampliar el cruce normativo más allá de las reglas actuales.

## Cómo arrancar la demo

**En línea (sin instalar nada):** abre https://aguila.feliperiquel.me → **Iniciar Demo** → **Inspector en terreno**. Carga el plano demo, registra un hallazgo en el baño y cambia a **Encargado de Obra** para tocar **Proponer soluciones** y cerrar con revisión humana. Guion paso a paso: [manual de la entrega](docs/entrega/02_Manual.md).

**Guion de consola** (en memoria, sin servidor): recorre el hallazgo del DEPTO-302 hasta el cierre y el plan de solución.

```bash
pip install -r requirements-core.txt
python scripts/demo_bano.py
```

**Local con la app** (API + PWA en el puerto 8000):

```bash
cp .env.example .env          # servicios externos en *_DRY_RUN=true
docker compose up --build     # o: scripts/run_local.ps1 en Windows
```

Abre `http://localhost:8000` (salud: `/api/v1/health`). Para compilar la PWA a mano: `cd frontend && npm ci && npm run build`.

**Pruebas:** `python -m pytest`.

## Más información

- [Detalle técnico](docs/README_TECNICO.md): importación de planos, acceso, endpoints, estructura del repo y prueba acústica.
- [Agente de soluciones](docs/AGENTE_SOLUCIONES.md) · [Arquitectura y stack](docs/ARQUITECTURA_STACK.md) · [PostgreSQL](docs/POSTGRES.md)
- [Guía para personas y agentes](AGENTS.md) · [Antecedentes](docs/negocio/) · [Traspaso](docs/HANDOFF.md)

*Durante la hackathon usamos asistentes de programación con IA y modelos de pesos abiertos (Gemma y Whisper), declarados en la plataforma oficial.*
