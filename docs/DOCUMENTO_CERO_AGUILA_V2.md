> [!NOTE]
> **DOCUMENTO HISTÓRICO DE PIVOTE.** Conserva el origen del pivote Águila 2.0 y los textos iniciales del viernes 18 de diciembre. Para el estado técnico actual y el paquete oficial de entrega, consulta [`docs/INDEX.md`](INDEX.md), [`docs/entrega/README.md`](entrega/README.md) y [`README.md`](../README.md).

# Documento Cero — Águila 2.0 (Pivote Oficial Hack 2026 CChC)

> **Equipo:** **1X100** — Felipe Riquelme (Líder · Contacto principal), Alexander Colque, Rodolfo Recabarren  
> **Competencia:** Hack 2026 CChC · Track 2: *Agentes para la Obra*  
> **Repositorio Oficial:** `https://github.com/hack-cchc-2026/1x100`  
> **Actualización:** 19 de diciembre de 2026 · Fundamentación de mercado y evidencia: [FUNDAMENTACION_PROBLEMA.md](FUNDAMENTACION_PROBLEMA.md)

---

## 1. Por Qué Pivoteamos (Aprendizaje de Terreno)

En la primera versión (cámaras CCTV + drones para seguridad), detectamos junto al mentoring un supuesto frágil: muchas cámaras de obra son perimetrales mirando hacia afuera o de baja resolución para visión computacional continua.

El pivote **Águila 2.0** elimina toda fricción de hardware: usa un dispositivo habitual en terreno —el celular del inspector— y se enfoca en el **eslabón roto** entre terreno, calidad, Estados de Pago y recontratación de subcontratistas.

### 1.1 Alcance acotado (18-12-2026)

La versión completa quedó demasiado grande para demostrarse bien en el hackathon. El problema se fija en **la gestión tardía y poco trazable de los hallazgos de terminaciones**, y la demo se limita a **un flujo completo en un baño**: hallazgo → responsable y cláusula → plazo → cierre con foto antes/después → índice del subcontratista. VLM, retención automática de Estado de Pago, otros recintos y drones pasan al roadmap.

- Problema para el pitch: [PROBLEMA_PITCH.md](PROBLEMA_PITCH.md)
- Fundamentación detallada, evidencia y supuestos: [FUNDAMENTACION_PROBLEMA.md](FUNDAMENTACION_PROBLEMA.md)

---

## 2. Problema, segmento y evidencia

**Problema central:** la gestión tardía y poco trazable de las observaciones de terminaciones dificulta al jefe de obra coordinar y verificar correcciones antes de entregar departamentos, con riesgo de retrabajo, atrasos y postventa.

**Segmento inicial:** constructoras medianas dedicadas a edificación residencial en altura en Chile, que subcontratan terminaciones y tienen inspector de calidad más encargado de obra. El tamaño mediano es una hipótesis comercial, no una afirmación de que sea el tramo con más defectos.

| Evidencia | Resultado | Fuente |
|---|---|---|
| Universo tributario de referencia | 494 empresas medianas; ventas agregadas 24,8 millones UF; 31.819 trabajadores dependientes informados. | [SII, actividad 410010, año comercial 2025, octubre 2026](https://www.sii.cl/sobre_el_sii/estadisticas_de_empresas.html) · [tabla descargable](https://www.sii.cl/sobre_el_sii/empresas/PUB_TRAM5_ACT.xlsb). |
| Actividad inmobiliaria | 45.400 viviendas vendidas durante 2025; 92.176 departamentos nuevos en oferta en 1T 2026. | [CChC Memoria 2025–2026, p. 25](https://contenido-api.cchc.cl/api/portal/files/documents/transparencia/informacion-consolidada/memoria-CChC-2025-2026.pdf#page=25) · [Informe Nacional Inmobiliario 1T 2026, p. 6](https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/informe-ventas-inmobiliarias/d3d8069b-2325-40c9-8663-61ecd5818243/informe-nacional-inmobiliario-ini-1er-trimestre-2026.pdf#page=6). |
| Postventa | 82,06% de requerimientos de departamentos ocurre en el primer año; fase de inspección 28–33 días frente a 11 días de ejecución. | [PlanOK Q1 2026](https://www.planok.com/blog/reporte-de-industria-de-postventa-inmobiliaria-q1-2026). Muestra de proveedor y fase posterior a entrega. |
| Caso económico | $58,4 millones de pérdidas por subcontratos, 9,03% de la pérdida total de un proyecto estudiado, no del presupuesto. | [USM 2024, p. 39](https://repositorio.usm.cl/server/api/core/bitstreams/23ad1a98-7978-4f49-87f2-2d07e71f6ebe/content#page=39). |
| Antecedente histórico de calidad | 21,7% de actividades controladas de terminaciones con observaciones; 14,8 puntos porcentuales sin solución registrada. | [Matrix/CChC 2020, lámina 10](https://old.cchc.cl/assets/landings/2020/informe-productividad/pdf/MatrixConsulting-Presentacion-CCHC-Viernes.pdf#page=10). No estimación actual ni prueba de falta de reparación física. |

**Roles:** inspector = usuario primario; jefe/encargado de obra = usuario gestor y principal afectado operativo; constructora = afectado económico; gerencia de construcción/operaciones = comprador; propietario = beneficiario final. Los 494 RUT no son el SAM efectivo: faltan altura, proyectos activos, subcontratos y necesidad de compra. Ventas de constructoras no son ventas potenciales de software.

**KPI principal:** porcentaje de observaciones cerradas y verificadas antes de la entrega. Secundarios: tiempos de derivación/cierre y trazabilidad. Cierre y liberación dependen del profesional responsable.

Marco legal: [Art. 18 LGUC / BCN](https://www.bcn.cl/portal/leyfacil/recurso/calidad-de-la-construccion), primer vendedor responsable frente al comprador; plazo de terminaciones de tres años desde la inscripción. Las reglas de pagos y las responsabilidades entre empresas dependen de contrato y ley; no se promete retención automática.

Ver metodología, fuentes, preguntas al mentor y supuestos en [FUNDAMENTACION_PROBLEMA.md](FUNDAMENTACION_PROBLEMA.md). No afirmar que 22% requiere retrabajo, ni 2–5% de costo directo en postventa; no hay respaldo suficiente. Las deficiencias de registros, avisos y atribución son hipótesis de terreno por validar.

---

## 3. Posicionamiento Competitivo Honesto (Complementario, No Reemplazo)

**Hipótesis de posicionamiento competitivo (capacidades y precios de terceros pendientes de verificación actualizada):**

**Águila 2.0 NO busca reemplazar a iConstruye, Calidad Cloud ni Foco en Obra.** Se posiciona como la **capa inteligente de terreno *offline-first* que alimenta a iConstruye / ERP**:

| Actor en Chile | Qué SÍ cubre bien hoy | Brecha real que resuelve Águila 2.0 |
| :--- | :--- | :--- |
| **Calidad Cloud** *(líder chileno)* | App móvil offline, pines planos/BIM, checklists, R0/R1/RF, no conformidades y postventa. | Checklist/formulario pasivo: sin copiloto activo por voz paso a paso, sin análisis acústico/multimodal ni scorecard estadístico con certeza `N`. |
| **Foco en Obra** *(incumbente chileno)* | Amarra protocolos de calidad al Estado de Pago, retenciones (5%–10%) y control laboral F30-1. | Flujo de campo basado en formularios manuales; sin guía por voz/acústica FFT ni cruce automático por cláusula específica de multa ni certeza `N`. |
| **iConstruye** *(estándar CChC)* | Portal de Subcontratos y Estados de Pago + módulo de evaluación de proveedores. | Evaluación manual/subjetiva desconectada de la evidencia partida por partida en terreno. **Águila 2.0 alimenta/exporta hacia iConstruye.** |
| **PlanRadar** | Pines en planos, notas de voz pasivas y búsqueda IA sobre registros históricos. | Dictado pasivo; no guía activamente protocolos CDT ni calcula retenciones contractuales ni certeza `N`. |
| **Procore** | Retenciones (`Project Financials`), precalificación e IA *enterprise* de oficina técnica. | Precio/complejidad fuera de medianas/PyMEs chilenas; sin criterios CDT/LGUC ni diagnóstico acústico en terminaciones. |
| **PlanOK** | Fuerte en postventa *después* de la entrega al propietario. | Actúa cuando el subcontratista ya cobró; Águila 2.0 intercepta fallas **antes** de liberar el Estado de Pago. |

---

## 4. Ficha de Producto e Innovación

- **Dolor en 3 fugas (no solo “WhatsApp y Excel”):**
  1. **Inspección desigual en terreno:** detectar una falla depende del ojo, experiencia y rotación del inspector; llenar formularios en terreno genera alta fricción.
  2. **Calidad desconectada de la cláusula contractual:** los defectos no se atan automáticamente a la cláusula incumplida antes de liberar la unidad.
  3. **Pérdida de historial entre obras (hipótesis):** sin evidencia auditable consolidada, Compras decide recontrataciones con evaluaciones subjetivas de fin de obra.
- **Cliente Objetivo (ICP):** constructoras medianas de edificación residencial en altura en terminaciones y preentrega. Usuario primario: inspector de calidad; usuario gestor y principal afectado operativo: jefe/encargado de obra; comprador: gerencia de construcción/operaciones; subcontratistas: responsables de corrección.
- **Separación legal y tributaria en Estados de Pago (crítico en Chile):**
  - La retención sugerida por Águila 2.0 corresponde exclusivamente a la **retención de garantía técnica contractual (5%–10%) y descuentos/multas por calidad**.
  - **No se confunde ni duplica** con la **retención laboral de la Ley Nº 20.123** (certificados **F30 / F30-1** de la Dirección del Trabajo).
  - Respeta la regla tributaria **SII**: la factura se emite por el **avance bruto aprobado + IVA**; la retención técnica se descuenta del **flujo líquido a pagar**, sin rebajar la base imponible de IVA.
- **Índice de Recontratación con Certeza (`N`):** fórmula auditable (`0.45 * FTR + 0.30 * SLA + 0.25 * (1 - Reincidencia)`) con certeza `BAJA` (`N < 5`, sin veto injusto), `MEDIA` (`5..14`) y `ALTA` (`>= 15`). La decisión final siempre es humana y entrega respaldo probatorio para el **derecho a repetir (Art. 18 LGUC)**.
- **Visión Fase 2 (Drones — DGAC DAN 151):** sobre el mismo motor contractual se enchufan vuelos periódicos para avance diario/semanal de **obra gruesa** e **inspección exterior final** (fachadas, techumbres, sellos en altura).

---

## 5. Arquitectura Técnica de 2 Capas (Sin Servidor Central en Obra)

1. **Capa 1 — Offline-First (Celular gama media-baja):** guía por voz nativa (`Web Speech API`), validación de nitidez/brillo on-device (Laplaciano 2D a `640 px`), análisis acústico FFT de 5 s (3 a 5 golpes) sobre cerámica y cola offline. Funciona en subterráneo -3 o piso 24 sin señal.
2. **Capa 2 — Backend Modular FastAPI + SQLite WAL + Outbox:** cruza contratos activos YAML, comprime evidencia JPEG (`< 150 KB`), gestiona notificaciones con TTL anti-ráfaga (`120 s`), bloquea/libera unidades y genera el Acta de Recepción exportable a iConstruye/ERP. *(VLM externo desactivado por defecto con `VLM_DRY_RUN=true`.)*

---

## 6. Textos Listos para Copiar en `hack2026.communityos.io` (Ficha de Proyecto)

### Nombre del proyecto
```text
Águila — Copiloto de Inspección de Terminaciones y Control Contractual
```

### Problema
```text
Las constructoras medianas de edificación residencial en altura enfrentan dificultades para coordinar y verificar el cierre de observaciones de terminaciones antes de la entrega. Registros dispersos, avisos manuales y evidencia incompleta (hipótesis por validar en terreno) dificultan al jefe de obra conocer y gestionar pendientes, elevando el riesgo de retrabajo, atraso y postventa.

En Chile existen 494 empresas medianas clasificadas en construcción de edificios residenciales, con 24,8 millones UF en ventas de 2025 (SII, octubre 2026). Es el universo tributario de referencia, no el número de clientes confirmados. PlanOK Q1 2026 informa que 82,06% de los requerimientos en departamentos ocurre durante el primer año, y que en postventa la fase de inspección promedia 28–33 días frente a 11 días de ejecución. Inspector y jefe de obra son los usuarios; la constructora es el afectado económico y cliente.
```

### Solución
```text
Águila asiste al inspector desde el celular: guía controles de calidad, recopila evidencia fotográfica y complementaria, estructura las observaciones y propone su derivación al responsable de la partida cuando la configuración lo permite. El encargado de obra revisa y gestiona pendientes; la reparación queda respaldada y el cierre exige validación humana. Así buscamos elevar el porcentaje de hallazgos cerrados con evidencia antes de entrega.

El piloto se limita a un flujo real de terminaciones en un baño. La operación sin señal requiere precarga y sincronización posterior. Una foto o señal acústica no certifica cumplimiento por sí sola. Retenciones, integraciones ERP, VLM ampliado e índice de recontratación son funcionalidades futuras o experimentales; no representan resultados verificados del piloto.
```

### Avance histórico registrado el viernes 18 (consultar README para estado vigente)
```text
Qué tenemos hecho (viernes 18 — publicado en github.com/hack-cchc-2026/1x100):
- Pivote validado con mentoring hacia 0% fricción de hardware (100% operable desde celular gama media-baja) e investigación empírica chilena (CChC/CDT/Matrix/PlanOK/INE/LGUC Art. 18) con análisis honesto de incumbentes (Calidad Cloud, Foco en Obra, iConstruye).
- Backend modular FastAPI + SQLite WAL operativo: protocolos guiados CDT (4 recintos), contratos activos (4 subcontratistas), análisis acústico FFT de cerámica hueca, control de nitidez/brillo de fotos, compresión segura (<150 KB), outbox offline-first con TTL, bloqueo/liberación de unidades, retención técnica sugerida, Scorecard de Recontratación con certeza N y Acta de Recepción.
- Suite automatizada de 7 pruebas en verde verificando el corte vertical completo.

Qué nos falta por completar:
- Interfaz web mobile-first (PWA React) conectada a la API para demo en vivo desde el celular (voz guiada, captura audio/foto, cierre antes/después y Scorecard gerencial).
- Conexión opcional con VLM serverless bajo autorización y ensayos de pitch + demo en vivo.
```
