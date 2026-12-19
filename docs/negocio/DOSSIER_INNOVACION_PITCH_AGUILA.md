> [!NOTE]
> **ARCHIVO HISTÓRICO.** Borrador de innovación y pitch previo al cierre oficial. Algunas métricas tempranas fueron depuradas en [`docs/PROBLEMA_PITCH.md`](../PROBLEMA_PITCH.md). Para el guion y las cifras oficiales del jurado, consulta [`docs/entrega/README.md`](../entrega/README.md) y [`docs/INDEX.md`](../INDEX.md).

# Dossier de Innovación, Negocio y Pitch — Águila

> **Claim de marca:** *Águila · Visión de altura para la obra.*  
> **Posicionamiento:** Plataforma de inspección integral de obra con IA asistiva y validación humana.  
> **Alcance del MVP:** Obra fina y terminaciones (edificación residencial en altura), operando sin señal en los celulares estándar que la obra ya utiliza.

---

## 0. Decisiones Estratégicas Bloqueadas (`/grill-me`)

| Decisión | Elección acordada | Por qué gana |
| :--- | :--- | :--- |
| **Cliente ancla (primeras 5–10 obras)** | **Constructoras medianas residenciales (5–20 obras activas)** | Sufren el retrabajo directo en su margen, deciden más rápido que las gigantes y ya compran SaaS en UF. |
| **Modelo de cobro** | **Suscripción fija en UF por obra activa/mes** (**10 UF/obra/mes**, inspectores ilimitados) | Entra limpio en *Gastos Generales de Obra* sin fricción para sumar capataces o inspectores en terreno. |
| **Encaje competitivo** | **Doble carril:** *standalone* desde Día 1 frente a Excel/WhatsApp + **exportación/integración opcional hacia iConstruye / ERP** | Captura rápido a obras poco digitalizadas sin pelear de frente con el ERP financiero de las más maduras. |
| **Tesis #1 del pitch** | **Pérdida de dinero y tiempo por retrabajos/no-calidad + rotación laboral y de subcontratos** | Ataca directo el bolsillo y la pérdida de memoria de obra antes de que explote la postventa (Art. 18 LGUC). |
| **Financiamiento (18 meses)** | **Levantamiento mixto temprano:** subsidios públicos no dilutivos (**Start-Up Chile / CORFO**) + **ángel / CVC de constructora CChC desde el mes 3** | Aporta caja y **acceso puerta adentro a obras piloto**, acortando el ciclo de venta B2B de 9 meses a 30 días. |

---

## 1. Resumen Ejecutivo & Propuesta de Valor

Las constructoras medianas en Chile pierden dinero y plazo en el **último metro de terreno**. En subterráneos sin señal, con guantes, **50%–70% de subcontratación en obra fina** y **~50% de rotación laboral anual (INE)**, nadie llena formularios largos en el celular: la obra vuelve a fotos sueltas por WhatsApp y transcripción tardía a Excel (**85%** en planificación y **76%** en costos, Matrix/CChC). Cuando la falla reaparece meses después, el subcontratista ya cobró su Estado de Pago y el equipo rotó.

**Águila** resuelve esa pérdida de dinero, tiempo y memoria de obra:
- **Entrada natural desde planos PDF:** convierte una lámina en una pauta congelada de controles por recinto, sin subir el archivo original fuera del dispositivo.
- **Captura sin fricción y sin señal:** corre fluido en celulares estándar (gama baja/media-baja), con voz guiada, prueba acústica de 3 segundos y validación instantánea de nitidez y brillo de fotos.
- **Respaldo normativo y control humano:** conecta observaciones con criterios chilenos (**Manual de Tolerancias CDT 3ª ed. 2018**, más catálogo en borrador **OGUC / RIC / RIDAA**), pero **nunca auto-cierra** un hallazgo ni reemplaza la firma del Encargado de Obra.

---

## 2. Lean Canvas — Águila

| Bloque | Definición |
| :--- | :--- |
| **Problema** | 1. **22% de las partidas de terminaciones** requieren retrabajo (Matrix/CChC).<br>2. **90%–91% de los proyectos** presentan fallas críticas en los primeros 3 años post-entrega (PlanOK · Art. 18 LGUC).<br>3. Costo total de no-calidad estimado en **5%–12%** de la producción (Serpell & Alarcón, UC), agravado por **~50% de rotación anual (INE)** y **50%–70% de rotación/subcontratación** en obra fina. |
| **Segmentos de clientes** | **Cliente ancla (*Economic Buyer*):** Constructoras medianas de edificación residencial (5–20 obras activas; Gerencia de Construcción, Calidad o Administrador de Obra).<br>**Usuario final (*End User*):** Inspector de calidad / ITO y Encargado de Obra.<br>**Canal acelerador:** Inmobiliarias mandantes y oficinas independientes de ITO. |
| **Propuesta Única de Valor** | *"Recupera dinero, tiempo y memoria de obra: del plano PDF al cierre verificado sin señal, antes de que el defecto llegue al Estado de Pago o a postventa."* |
| **Solución (MVP)** | PWA offline-first con 2 roles separados: **Inspector** (planos PDF locales, voz guiada, prueba acústica 3 s, foto liviana validada, cola local sin duplicados) y **Encargado de Obra** (informes versionados, comparador Antes vs. Después, validación humana obligatoria y respaldo normativo). |
| **Canales** | Pilotos directos de 60 días en obras de constructoras medianas CChC (acelerados por socio ángel/CVC desde mes 3), alianzas con ITO independientes y ecosistema ConTech (**Construye2025**, **CTEC**, **CDT**). |
| **Flujos de ingreso** | Suscripción SaaS fija en **UF por obra activa/mes**: **Plan Obra 10 UF/obra/mes** (inspectores ilimitados), **Plan Constructora 8 UF/obra/mes** (desde 5 obras) y **Add-on Enterprise On-Premise** (*BYO Hardware*). |
| **Estructura de costos** | Nube en Chile (`southamerica-west1`, GPU compartida en horario de faena), almacenamiento comprimido, equipo fundador/ingeniería y onboarding comercial. **Cero CAPEX en hardware en faena.** |
| **Métricas clave** | **North Star:** Unidades/departamentos con recorrido completo e informe cerrado con evidencia trazable.<br>**Negocio:** obras activas (MRR en UF), tiempo medio de cierre de hallazgo, % defectos interceptados antes del EP, tasa de retención / expansión por constructora. |
| **Ventaja injusta** | Flujo **doble carril** diseñado para celulares estándar en subterráneos sin señal + **evidencia física (acústica + visual) trazable por subcontrato** + futuro **Scorecard histórico multi-obra ponderado por muestra (`N`)** que sobrevive a la rotación del equipo. |

---

## 3. Customer Journey Maps (*As-Is* vs. *To-Be*)

```mermaid
flowchart LR
    subgraph AsIs["Hoy (As-Is): Pérdida de dinero, tiempo y memoria"]
      A1["Plano impreso / Excel"] --> A2["Terreno sin señal (WhatsApp + papel)"]
      A2 --> A3["Transcripción manual tarde"]
      A3 --> A4["Equipo rotó y subcontrato ya cobró"]
      A4 --> A5["Retrabajo y postventa (Art. 18 LGUC)"]
    end

    subgraph ToBe["Con Águila (To-Be): Doble carril trazable"]
      B1["Plano PDF → alcance congelado"] --> B2["Terreno offline (voz + golpe + foto)"]
      B2 --> B3["Sincronización automática sin duplicados"]
      B3 --> B4["Encargado valida Antes vs. Después"]
      B4 --> B5["Standalone hoy / exportable a iConstruye"]
    end
```

### Perfil 1: Inspector de Calidad / ITO en terreno

| Etapa | Acciones | Hoy (*As-Is*) | Con Águila (*To-Be*) | Valor medible |
| :--- | :--- | :--- | :--- | :--- |
| **1. Preparación** | Definir qué recintos y controles revisar. | Imprime planos y arma planilla; riesgo de omitir piezas. | Carga plano PDF localmente, valida recintos y congela pauta en 1 minuto. | Cero omisiones de alcance. |
| **2. Recorrido sin señal** | Inspeccionar baños/subterráneos con guantes y poca luz. | Apps nube fallan; usa WhatsApp y cuaderno. | App offline, voz guiada, notas rápidas sin teclado y botones táctiles grandes. | Continuidad total sin red. |
| **3. Hallazgo en terreno** | Detectar cerámica soplada, sellos o terminación mala. | Fotos borrosas/oscuras; notas sueltas sin ubicación. | Prueba de golpe 3 s contra referencia + chequeo de nitidez/brillo + alerta proactiva del copiloto. | Evidencia válida al primer intento. |
| **4. Cierre de turno** | Reportar al Encargado de Obra. | Vuelve a oficina a renombrar fotos y llenar Excel. | Cola local sincroniza sola al volver la señal (sin duplicados) y emite informe versionado. | Menos tiempo administrativo. |

### Perfil 2: Encargado / Administrador de Obra

| Etapa | Acciones | Hoy (*As-Is*) | Con Águila (*To-Be*) | Valor medible |
| :--- | :--- | :--- | :--- | :--- |
| **1. Recepción** | Revisar avances y observaciones del día. | Chats dispersos en grupos de WhatsApp. | Bandeja ordenada con informes parciales/completos y avance real. | Visibilidad inmediata en faena. |
| **2. Revisión y cierre** | Confirmar reparación del subcontratista. | Busca la foto antigua en el chat para comparar "a ojo". | Comparador **Antes vs. Después** lado a lado + confirmación humana obligatoria con fundamento. | Cero cierres falsos. |
| **3. Estado de Pago / Legal** | Respaldar retenciones (5%–10%) y garantías. | Sin evidencia ordenada cuando rota el equipo o vence el plazo. | Evidencia inmutable con fecha, recinto y cita normativa (CDT/OGUC/RIC/RIDAA) — *standalone* o exportable a **iConstruye / ERP**. | Protege margen y Art. 18 LGUC. |

---

## 4. Modelo de Negocio, Pricing en UF y Doble Carril

> **Supuestos de referencia:** `1 UF ≈ \$38.500 CLP` · `1 USD ≈ \$950 CLP`.

| Plan | Precio mensual | Qué incluye | Cliente |
| :--- | :---: | :--- | :--- |
| **Plan Obra (Core)** | **10 UF / obra activa / mes** *(~\$385.000 CLP)* | **Inspectores ilimitados** en la obra, planos PDF locales, operación offline, Bandeja Encargado Antes/Después, informes versionados y respaldo normativo. Entra limpio en *Gastos Generales*. | Obras residenciales individuales. |
| **Plan Constructora** | **8 UF / obra activa / mes** *(desde 5 obras; ~\$308.000 CLP)* | Todo lo anterior + cruce contractual de subcontratistas + exportación/integración hacia **iConstruye / ERP** + Scorecard multi-obra con certeza `N`. | Constructoras medianas (5–20 obras). |
| **Add-on Enterprise** | Cotización por proyecto *(setup + licencia anual)* | Despliegue en infraestructura del cliente o partner TI (*BYO Hardware*). Cero soporte físico de fierro para Águila. | Faenas aisladas, minería o mandantes cero-nube. |

**ROI en una frase para cerrar venta:**  
Evitar picar, reponer y re-fraguar apenas **2–3 baños con cerámicas sopladas al mes** (o frenar una filtración antes de postventa) **paga la suscripción completa de 10 UF/mes** — sin contar ahorro de horas de ITO ni defensa legal bajo el Art. 18 LGUC.

---

## 5. Desglose de Costos, Punto de Equilibrio y Escenarios

### 5.1 Por qué nube en Chile y NO hardware propio
- En el mercado 2026 (con sobreprecio de RAM DDR4/DDR5 y VRAM por demanda HBM), armar un PC nuevo equivalente (RTX 3060 12 GB / RTX 4060 + 16 GB DDR4) cuesta **~\$750.000–\$1.050.000 CLP** (y en DDR5 **\$1.100.000–\$1.450.000+ CLP**). Repartir y mantener equipos en containers de faena destruye márgenes.
- En **GCP Santiago (`southamerica-west1`)**, una sola GPU NVIDIA T4/L4 (US\$360–\$720/mes 24/7) operando con apagado nocturno/autoescalado en horario de faena cuesta **~US\$150–\$250/mes** y atiende **20 a 50+ obras simultáneas** (ráfagas cortas de 2–4 s, no streaming continuo).
- La **GTX 1660 de 2019 (~US\$650 nueva)** demuestra empíricamente que Águila no depende de GPUs gigantes ni APIs costosas.

### 5.2 Costos Variables por Obra Activa / Mes (COGS)

| Concepto | Estimado (CLP/mes) | Detalle |
| :--- | :---: | :--- |
| Almacenamiento evidencia (`<150 KB`/foto + audios) | \$3.000 – \$5.000 | Compresión local + respaldo en nube Chile. |
| Cómputo de inferencia incremental | \$5.000 – \$8.000 | Ráfagas de voz/consulta normativa en GPU compartida. |
| Onboarding y soporte amortizado | \$10.000 – \$12.000 | Capacitación remota y mesa en horario de faena. |
| **Total COGS variable / obra / mes** | **~\$18.000 – \$25.000 CLP** | *(~0,5–0,65 UF/obra/mes → **Margen Bruto >80% conservador / ~93% teórico**)* |

### 5.3 Costos Fijos Mensuales y Punto de Equilibrio (*Breakeven*)

| Ítem | Etapa Piloto (CLP/mes) | Etapa Comercial Año 1 (CLP/mes) |
| :--- | :---: | :---: |
| Infraestructura nube Chile (API, BD, backups, dominio) | \$120.000 – \$180.000 | \$250.000 – \$400.000 |
| GPU inferencia compartida (horario laboral) | \$150.000 – \$240.000 | \$350.000 – \$650.000 |
| Herramientas dev, seguridad y contabilidad (SpA) | \$180.000 – \$220.000 | \$320.000 – \$480.000 |
| Equipo fundador (3) + operación comercial | *Cubierto por subsidio / caja semilla* | \$3.500.000 – \$4.500.000 |
| **Total Fijo Mensual** | **~\$450.000 – \$640.000 CLP** | **~\$4.420.000 – \$6.030.000 CLP** |

| Hito | Obras activas | MRR aprox. | Resultado |
| :--- | :---: | :---: | :--- |
| **Breakeven infraestructura nube** | **2 obras** | ~20 UF *(~\$770.000 CLP)* | Cubre 100% servidores y operación técnica. |
| **Breakeven operativo (equipo completo)** | **13 – 17 obras** | ~130–170 UF *(~\$5,0M–\$6,5M CLP)* | Solo **1 a 2 constructoras medianas** (5–20 obras c/u). |
| **Meta Mes 12** | **30 obras** | ~260–300 UF *(~\$10,0M–\$11,5M CLP)* | **ARR ≈ 3.120–3.600 UF** *(~\$120M–\$138M CLP/año)*. |

---

## 6. Hoja de Ruta de Financiamiento Mixto Temprano (18 meses)

En lugar de elegir entre "solo subsidio" o "solo VC", combinamos **fondos públicos no dilutivos** con **capital inteligente (*smart money*) del propio sector construcción desde el mes 3** para acortar radicalmente el ciclo de venta B2B:

| Fase | Horizonte | Fuentes de financiamiento | Monto referencial | Objetivo clave |
| :--- | :---: | :--- | :--- | :--- |
| **Fase 0 · Piloto y arranque** | Meses 0–3 | **Start-Up Chile Build** o **CORFO Semilla Inicia** + **1–2 pilotos pagados** | • Build: hasta **\$15M CLP** (**90%** *equity-free*, 4 meses).<br>• Semilla Inicia: hasta **\$15M CLP** (**75%** NR; **\$17M / 85%** liderazgo femenino). | Validar en obra real con constructoras medianas, cerrar caso de ahorro medido y completar agente conversacional + BC normativa validada. |
| **Fase 1 · Tracción acelerada** | Meses 3–9 | **Ángel / CVC de constructora CChC** (SAFE/nota convertible desde mes 3) + **Start-Up Chile Ignite** o **CORFO Semilla Expande** | • Smart money ángel/CVC: **US\$50K–\$100K** *(acceso puerta adentro a obras)*.<br>• Ignite: **\$30M–\$50M CLP** (**80%** *equity-free*, 6 meses).<br>• Semilla Expande: hasta **\$45M CLP** en 2 etapas (**75%** NR). | Escalar a **13–17 obras** (breakeven operativo), activar exportación hacia **iConstruye / ERPs** y consolidar equipo comercial. |
| **Fase 2 · Expansión integral** | Meses 10–18 | **Flujo propio + Pre-Seed opcional** con métricas probadas | 30+ obras pagando (**ARR >3.100 UF**). | Expandir protocolos desde obra fina hacia obra gruesa e instalaciones, más entrada a Perú/Colombia. |

> **Nota tributaria CORFO:** los subsidios cubren valores netos; el IVA inicial se financia y recupera como crédito fiscal en la SpA.

---

## 7. Matriz Competitiva — Estrategia Doble Carril

| Plataforma | Fortaleza actual | Brecha frente a Águila | Cómo convivimos / ganamos |
| :--- | :--- | :--- | :--- |
| **Excel + WhatsApp** | Cero costo inicial, ubicuo en medianas (**85%** planif. / **76%** costos). | Sin estructura, fotos perdidas, cero respaldo ante rotación o postventa. | **Carril 1 (*Standalone*):** reemplazo inmediato el Día 1. |
| **iConstruye** | Estándar en compras, subcontratos, F30-1 y Estados de Pago. | No inspecciona terreno; evaluación de proveedores subjetiva. | **Carril 2 (*Integración*):** exportamos evidencia auditable para EP, no competimos. |
| **Calidad Cloud** | Checklists digitales offline y postventa. | Formulario pasivo manual; sin voz activa ni análisis acústico/visual. | Superamos en fricción de terreno y evidencia física. |
| **Foco en Obra** | Calidad vinculada a EP y F30-1 / DS 76. | Checklists tradicionales; sin copiloto manos-libres ni tap-test. | Diferenciamos en experiencia de captura y respaldo normativo. |
| **PlanRadar / PlanOK** | Pines 2D/BIM (PlanRadar) y postventa post-entrega (PlanOK). | Dictado pasivo o acción tardía (cuando el subcontratista ya cobró). | Interceptamos el defecto **antes** del Estado de Pago. |

---

## 8. Guión del Pitch Deck (`Pitch_Aguila_2026.pptx` · 10 slides · 4 minutos)

1. **Portada (10 s):** Foto hero fotorrealista — *Águila: inspección de obra con visión de altura, incluso sin señal.*
2. **El dolor en dinero, tiempo y rotación (25 s):** `22%` retrabajo obra fina · `90%` fallas críticas a 3 años · `5%–12%` costo no-calidad + `~50%` rotación anual (INE) y `50%–70%` subcontratación.
3. **Customer Journey As-Is vs. To-Be (20 s):** De WhatsApp y planillas al cierre trazable (Inspector + Encargado).
4. **La solución (25 s):** Avatar del Copiloto Águila + 3 pilares (Plano PDF local, terreno offline, validación humana obligatoria). *MVP en obra fina; visión de obra integral.*
5. **Demo en vivo (90 s):** Galaxy A56 (Plano PDF A101 → recorrido offline → audio/foto + copiloto proactivo → Bandeja Encargado Antes/Después + confirmación humana).
6. **Doble carril competitivo (15 s):** Standalone frente a Excel/WhatsApp hoy; exportable a iConstruye/ERP cuando la obra ya lo usa.
7. **Cliente ancla y pricing en UF (20 s):** Constructoras medianas (5–20 obras) · **10 UF/obra/mes** fijo (inspectores ilimitados, Gastos Generales) · ROI en 2–3 baños salvados.
8. **Costos y breakeven (15 s):** Nube en Chile (no comprar hardware en alza de RAM/GPU 2026) · Margen bruto **>80%** · Breakeven **2 obras (nube) / 13–17 (equipo)** · Meta Mes 12: **30 obras (~3.120–3.600 UF ARR)**.
9. **Financiamiento mixto y roadmap (15 s):** Build/Semilla Inicia + Ángel/CVC CChC (mes 3) → Ignite/Expande → 30+ obras y expansión integral.
10. **Cierre (10 s):** Buscamos **2 constructoras medianas** para piloto de 60 días + espacio para QR de la landing.

---

## 9. Preguntas Trampa del Jurado CChC (Q&A)

1. **"¿No existen ya Foco en Obra, Calidad Cloud o iConstruye?"**  
   *"Sí. Aplicamos doble carril: en obras que aún usan Excel/WhatsApp entramos standalone el Día 1; y donde ya operan con iConstruye o ERP, exportamos la evidencia auditable antes del Estado de Pago sin competirle a su sistema financiero."*
2. **"¿Por qué no corre la IA en el celular?"**  
   *"Porque la flota real en obra chilena son Galaxy A1x–A3x de 4–6 GB RAM. Allí corre solo lógica liviana 100% offline; la inferencia se comparte en nube en Chile (y on-premise solo como add-on Enterprise en hardware del cliente)."*
3. **"¿No confunden retención técnica con Ley 20.123 (F30-1)?"**  
   *"No. La retención laboral F30-1 sigue en iConstruye/Foco Acredita. Águila respalda la retención contractual de garantía técnica (5%–10% del flujo neto, respetando que tributariamente la factura se emite por el monto bruto aprobado + IVA según criterio SII)."*
4. **"¿Puede la IA cerrar mal un hallazgo?"**  
   *"Nunca: por diseño, ni fotos ni salidas de IA auto-cierran observaciones. Siempre exige decisión humana registrada del Encargado de Obra."*
5. **"¿Por qué buscar un ángel/CVC CChC desde el mes 3?"**  
   *"No solo por capital: nos da acceso puerta adentro a obras piloto, acorta el ciclo comercial B2B y complementa los subsidios no dilutivos (Build/Semilla Inicia → Ignite/Expande) con baja dilución."*
6. **"¿Qué pasa con la privacidad de los planos PDF?"**  
   *"El archivo PDF original permanece en el celular del inspector; al servidor solo viajan metadatos, huella y los recintos confirmados."*
