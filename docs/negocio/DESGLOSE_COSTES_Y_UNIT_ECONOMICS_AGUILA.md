> [!NOTE]
> **ARCHIVO HISTÓRICO.** Modelo financiero de trabajo previo a la consolidación oficial. La planilla viva conciliada para defensa ante el jurado está en [`docs/entrega/03_Finanzas_y_piloto.xlsx`](../entrega/03_Finanzas_y_piloto.xlsx) y explicada en la sección 6 de [`docs/entrega/02_Manual.md`](../entrega/02_Manual.md). Ver [`docs/INDEX.md`](../INDEX.md).

# Desglose Detallado de Costes, Inferencia IA y Unit Economics — Águila

> **Fecha base:** Diciembre 2026 · **Mercado objetivo:** Edificación residencial en altura en Chile  
> **Documento complementario a:** [DOSSIER_INNOVACION_PITCH_AGUILA.md](./DOSSIER_INNOVACION_PITCH_AGUILA.md)

---

## 1. Supuestos Base y Unidad de Carga Operativa

Todas las cifras de este modelo están en **valores netos** (en Chile las empresas recuperan el IVA de compras como crédito fiscal; se anota explícitamente cuando una tarifa está exenta, como `.cl` en NIC Chile).

| Parámetro | Valor base | Comentario |
| :--- | :---: | :--- |
| **Tipo de cambio UF** | **1 UF = \$38.500 CLP** | Referencia usada en Dossier y Pitch Deck |
| **Tipo de cambio USD** | **1 USD = \$950 CLP** | Referencia conservadora para nube/APIs |
| **Plan Obra (Core)** | **10 UF / obra / mes** (\$385.000 CLP) | Inspectores ilimitados; cabe en *Gastos Generales* |
| **Plan Constructora** | **8 UF / obra / mes** (\$308.000 CLP) | Desde 5+ obras activas (incluye exportación ERP) |
| **ARPU mezclado por etapa** | 10 UF (1–4 obras) · **9,0 UF** (5–29) · **8,5 UF** (30+) | Refleja mix realista de obras individuales y multi-obra |
| **Carga IA por obra/mes** | **500 turnos** de voz/normativa | ~8 s audio/turno (**67 min ≈ 1,12 h/mes**) · ~900 tok in / ~150 tok out = **450K in / 75K out** |
| **Evidencia por obra/mes** | **1.500 fotos** comprimidas (`<150 KB`) | ≈ **0,3 GB/mes** (~3,6 GB/año por obra; retención 5–10 años por Art. 18 LGUC) |

---

## 2. Capa 0: Dominios, Correo y Puesta en Marcha Legal en Chile (SpA)

### 2.1 Comparativa de dominios (`.cl` vs `.com` vs `.io` vs `.ai`)

| Extensión | Registrador de referencia | Pago inicial (Año 1) | Renovación anual | En CLP/año aprox. | Ventajas / Riesgos |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **`.cl`** *(Recomendado Día 1)* | **NIC Chile** (oficial) | **\$9.990 CLP** *(exento IVA)* | **\$9.990 CLP** *(exento IVA)* | **\$9.990 CLP** | Confianza máxima ante constructoras chilenas y CChC; costo plano hasta 10 años (\$99.900 CLP). |
| **`.com`** | Cloudflare Registrar (al costo) | ~US\$10,44 | ~US\$10,44 | **~\$9.920 CLP** | Útil para expansión regional (Perú/Colombia) y respaldo de marca. |
| **`.io`** | Cloudflare / Namecheap | US\$50 (CF) · US\$30 promo (NC) | US\$50 (CF) · **US\$76 (NC)** | **\$47.500 – \$72.200 CLP** | Estética *dev/SaaS*; riesgo geopolítico/marca si el foco es construcción tradicional. |
| **`.ai`** | Cloudflare / Namecheap | **US\$160 min. 2 años** (CF) · US\$180+ (NC) | US\$80 (CF) · **US\$115 (NC)** | **\$76.000 – \$109.250 CLP** | Señal fuerte ante fondos VC/AI, pero **10× más caro** que `.cl` y exige pago mínimo de 2 años. |

> [!TIP]
> **Estrategia de dominio recomendada:** compra hoy **`.cl`** (\$9.990) + **`.com`** (~US\$10,44) en Cloudflare DNS gratis (SSL + protección + túneles incluidos) → **~\$20.000 CLP/año total**. Reserva `.ai` recién después de cerrar piloto pagado o subsidio CORFO/Build.

### 2.2 Constitución SpA, operación SII y gastos fijos mínimos

| Ítem | Tipo | Costo estimado (CLP) | Detalle |
| :--- | :---: | :---: | :--- |
| Registro SpA (*Tu Empresa en un Día*) | Único | **\$0** | Trámite estatal gratuito en línea |
| Firma Electrónica Avanzada (FEA) 1 uso × 3 socios | Único | **\$3.000 – \$10.500** | \$1.000–\$3.500 por socio (o \$15K–\$30K anual reutilizable) |
| Revisión legal de estatutos *(opcional)* | Único | **\$0 – \$120.000** | Recomendado antes de ingresar ángel/SAFE (pacto de accionistas) |
| Certificado Digital SII (facturación electrónica) | Anual | **\$15.000 – \$25.000** | Obligatorio para emitir facturas afectas en UF |
| Oficina Virtual (domicilio tributario SII) | Anual | **\$50.000 – \$100.000** | ~\$6.500–\$15.000/mes o plan anual rebajado |
| Patente comercial municipal (mínima ~2 UTM/año) | Anual | **~\$134.000** | Según comuna (mínimo legal ~1 UTM semestral) |
| Correo corporativo (Google Workspace Starter / Zoho) | Mensual | **\$0 – \$18.000** | Zoho gratis (hasta 5 usuarios) o Google Workspace ~US\$6/usuario × 3 |
| Contabilidad Pro-Pyme (sin nómina / etapa piloto) | Mensual | **\$50.000 – \$80.000** | Declaración mensual F29 y conciliación básica |
| Contabilidad Pro-Pyme + 3 remuneraciones | Mensual | **\$110.000 – \$150.000** | Incluye liquidaciones y Previred (se activa al contratar/pagar sueldos) |
| Operación Renta anual (F22 y Balance) | Anual | **\$120.000 – \$250.000** | Cobro aparte habitual en abril |

**Resumen Capa 0 para salir legal y facturando el Día 1:** **~\$250.000 CLP de arranque único** (incluyendo primer año de `.cl`, cert. digital, oficina virtual y FEA) + **~\$70.000–\$100.000 CLP/mes** en etapa piloto (**~\$150.000–\$230.000 CLP/mes** con nómina de 3 personas).

---

## 3. Capa 1: Infraestructura Base Sin IA (Web, API, BD y Respaldo Legal)

| Componente | Etapa Piloto (1–5 obras) | Etapa Comercial (10–30 obras) | Notas técnicas |
| :--- | :---: | :---: | :--- |
| Backend FastAPI (Cloud Run / VPS Chile) | \$25.000 – \$45.000 | \$65.000 – \$110.000 | Escala a cero fuera de horario |
| Base de datos Postgres + Auth (Supabase Pro / Cloud SQL) | \$25.000 | \$50.000 – \$95.000 | Respaldos automáticos + RLS por obra |
| Object Storage evidencia + egress (S3/R2/GCS) | \$5.000 – \$10.000 | \$15.000 – \$40.000 | Retención larga (Art. 18 LGUC: 3–10 años) |
| Monitoreo, errores, backups y CI/CD (Sentry/GitHub) | \$0 – \$15.000 | \$25.000 – \$50.000 | Free tiers cubren bien hasta 10 obras |
| **Subtotal Infraestructura Base (sin GPU)** | **~\$55.000 – \$95.000/mes** | **~\$155.000 – \$295.000/mes** | *(Conservador en el modelo: \$150K piloto / \$250K comercial)* |

---

## 4. Capa 2: Inferencia IA — SaaS API vs. IaaS GPU Chile vs. On-Premise Modesto

Esta es la decisión técnica-financiera más sensible del proyecto. Comparamos **5 arquitecturas reales** a precios 2026 para la misma carga por obra (**500 turnos/mes**, 1,12 h de audio, 450K tokens entrada / 75K salida):

1. **SaaS API Lean (API pago por uso liviana):** `Gemini 2.5 Flash-Lite` (\$0,10/1M in · \$0,40/1M out) + `Groq Whisper Large v3 Turbo` (\$0,04/h).
   - *Costo puro:* `0,45 × \$0,10 + 0,075 × \$0,40 + 1,12 × \$0,04` = **~US\$0,12/obra/mes (~\$115 CLP)**.
   - *Presupuesto prudente en el gráfico (factor seguridad 5× + reintentos + overhead):* **\$2.500 CLP/obra/mes**.
2. **SaaS API Enterprise + VLM fotos:** LLM intermedio + `OpenAI Whisper` (\$0,006/min ≈ US\$0,40/obra) + 300 evaluaciones visuales VLM/mes ≈ **US\$6/obra/mes (\$5.700 CLP/obra/mes)**.
3. **IaaS GPU Santiago (`southamerica-west1`) · Horario Faena (260 h/mes):** 1× **NVIDIA L4** (`g2-standard-4`, 24 GB VRAM, ~US\$0,88/h on-demand) con apagado nocturno/domingos (`lun–sáb ~10 h/día`).
   - **\$217.500 CLP/mes por bloque de hasta 50 obras** *(soporta `gemma4:e2b` o modelos 8B–14B + Whisper local en Chile)*.
   - *Alternativa más económica:* 1× **NVIDIA T4** (~US\$0,60/h × 260 h) ≈ **\$148.200 CLP/mes**.
4. **IaaS GPU Santiago · 24/7 con compromiso 1 año (CUD, 730 h/mes):** 1× NVIDIA L4 (~US\$0,58/h) ≈ **\$402.000 CLP/mes por cada 50 obras**.
5. **On-Premise Modesto (1 PC por obra, pagado por Águila):** PC nuevo 2026 con RTX 3060 12 GB / RTX 4060 + 16 GB RAM (sobreprecio de RAM/VRAM actual: **~\$950.000 CLP CAPEX**) + amortización 24 m (**\$39.600**) + electricidad 24/7 (~110 W × 730 h × \$220/kWh = **\$17.600**) + provisión fallas/mantención (**\$8.000**) = **\$65.200 CLP/obra/mes** (**\$1,56M CLP TCO a 24 meses por obra**).
6. **On-Premise Central Enterprise (*BYO Hardware*):** 1 PC/servidor **comprado por la constructora** para atender ~10 obras internas → **\$0 CAPEX para Águila** (referencia costo cliente: ~\$6.520/obra/mes).

![Comparativa de Inferencia IA: SaaS API vs IaaS GPU Chile vs On-Premise Modesto](./assets/chart_2_inferencia_iaas_saas_onprem.png)

### Matriz numérica de costo mensual total (CLP/mes) y efectivo por obra

| Modelo de Inferencia | 1 obra | 5 obras | 10 obras | 25 obras | 50 obras | 100 obras | Costo/obra @50 | Soberanía datos en Chile |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **SaaS API Lean** *(Flash-Lite + Groq, c/ margen 5×)* | **\$2.500** | **\$12.500** | **\$25.000** | **\$62.500** | **\$125.000** | **\$250.000** | **\$2.500** | Baja (API externa) |
| **SaaS API Enterprise + VLM** *(~US\$6/obra)* | \$5.700 | \$28.500 | \$57.000 | \$142.500 | \$285.000 | \$570.000 | \$5.700 | Baja (API externa) |
| **IaaS GPU Santiago · L4 Faena (260 h)** | \$217.500 | \$217.500 | \$217.500 | \$217.500 | \$217.500 | **\$435.000** | **\$4.350** | **Alta (Santiago)** |
| **IaaS GPU Santiago · L4 24/7 (CUD 1 año)** | \$402.000 | \$402.000 | \$402.000 | \$402.000 | \$402.000 | \$804.000 | \$8.040 | **Alta (Santiago)** |
| **On-Premise 1 PC/obra** *(CAPEX Águila)* | \$65.200 | \$326.000 | \$652.000 | \$1.630.000 | \$3.260.000 | **\$6.520.000** | **\$65.200** | Total (en faena) |
| **On-Premise Central *BYO*** *(paga cliente, 1 PC/10 obras)* | *\$65.200* | *\$65.200* | *\$65.200* | *\$195.600* | *\$326.000* | *\$652.000* | *\$6.520* | Total (cliente) |

> [!IMPORTANT]
> **Conclusión de arquitectura híbrida (la más inteligente en caja):**
> - **Obras 1–10 (Piloto):** usa **SaaS API Lean** (costo ridículo: ~\$2.500–\$25.000/mes) y deja la GTX 1660 solo como **prueba de eficiencia** y demo aislada.
> - **Obras 15–100+ (Comercial):** migra a **IaaS GPU Santiago Horario Faena (L4 o T4)**. El cruce contra *SaaS Enterprise* ocurre cerca de las **38 obras**, pero desde las **16 obras** el costo por obra ya baja a **\$13.600** (solo 3,9% del Plan Obra), **cumple soberanía total de planos/contratos en Chile** y elimina el riesgo de alza de precios de APIs.
> - **Nunca compres PCs para faena:** a 100 obras, poner 1 PC/obra costaría **\$6,52M/mes** (**15× más caro** que IaaS L4 horario faena), además de robos, polvo, cortes de luz y soporte físico. Ofrece On-Premise solo como **add-on Enterprise *BYO Hardware***.

---

## 5. Capa 3: Estructura Completa por Etapa y Unit Economics por Obra

### 5.1 Evolución de costos mensuales vs. MRR (4 etapas)

![Estructura Mensual de Costos por Etapa vs MRR](./assets/chart_3_estructura_costes_etapas.png)

| Partida mensual (CLP/mes) | Piloto *(3 obras)* | Break-Even *(16 obras)* | Meta Año 1 *(30 obras)* | Escala Año 2 *(60 obras)* |
| :--- | :---: | :---: | :---: | :---: |
| Dominio, Legal y SpA | \$100.000 | \$230.000 | \$250.000 | \$350.000 |
| Infraestructura base nube (API/BD/Storage) | \$150.000 | \$250.000 | \$320.000 | \$550.000 |
| Inferencia IA *(híbrida: SaaS → GPU L4)* | \$20.000 | \$220.000 | \$220.000 | \$440.000 |
| COGS variable *(Soporte + Storage + Pago)* | \$50.000 | \$240.000 | \$450.000 | \$900.000 |
| Equipo y operación comercial | \$1.600.000 *(lean)* | \$4.150.000 *(3 fund.)* | \$4.150.000 *(3 fund.)* | \$6.200.000 *(+com./sop.)* |
| **Costo Total Mensual** | **\$1.920.000** | **\$5.090.000** | **\$5.390.000** | **\$8.440.000** |
| **MRR proyectado** | **\$1.155.000** *(30 UF)* | **\$5.544.000** *(144 UF)* | **\$9.817.500** *(255 UF)* | **\$19.635.000** *(510 UF)* |
| **Margen Bruto Técnico (MB)** | **81%** | **87%** | **90%** | **90%** |

### 5.2 Unit Economics por obra activa / mes (Plan Obra · 10 UF)

![Unit Economics por Obra Activa — Plan Obra 10 UF](./assets/chart_4_unit_economics_obra.png)

**Métricas B2B SaaS derivadas (por constructora mediana promedio = 8 obras activas):**
- **Ticket mensual por constructora:** 8 obras × 8 UF = **64 UF/mes** (**~\$2,46M CLP/mes**).
- **Duración típica de obra residencial en altura (etapa terminaciones/uso):** **14–18 meses**.
- **LTV por obra (14 m × margen directo \$357,7K / conservador \$315K):** **~\$4,4M – \$5,0M CLP/obra** (**~\$35M – \$40M CLP** por constructora mediana de 8 obras).
- **CAC estimado (piloto directo + acceso CChC):** **\$600K – \$1,8M CLP** por constructora → **Payback < 1 mes** y **LTV / CAC > 15×** *(incluso en escenario conservador con ciclo comercial de 3 meses: > 6×)*.

---

## 6. Capa 4: Valle de la Muerte (*Death Valley*) y Punto de Equilibrio a 24 Meses

Modelamos mes a mes desde `M0` (constitución SpA + dominio) hasta `M24` (80 obras activas), comparando dos caminos financieros partiendo ambos con **\$2.000.000 CLP** de caja propia inicial:

- **Bootstrap Puro:** sin subsidios ni inversión externa.
- **Financiamiento Mixto Águila:** **+\$7,5M CLP** (M1) y **+\$7,5M CLP** (M3) de fondos públicos no dilutivos (**Start-Up Chile Build / CORFO Semilla Inicia**) + **+\$47,5M CLP** (US\$50K en M4) de **Ángel / CVC constructora CChC** (SAFE temprano para acceso puerta adentro a obras).

![Valle de la Muerte (Death Valley) y Punto de Equilibrio a 24 Meses](./assets/chart_1_death_valley_breakeven.png)

### Hitos exactos del modelo (24 meses)

| Mes | Obras | MRR (CLP/mes) | Costo Total (CLP/mes) | Resultado Mes | Caja Bootstrap | Caja Mixto Águila |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **M0** | 0 | \$0 | \$250.000 | -\$250.000 | \$1.750.000 | \$1.750.000 |
| **M1** | 1 | \$385.000 | \$1.870.000 | -\$1.485.000 | \$265.000 | \$7.765.000 |
| **M3** | 3 | \$1.155.000 | \$1.910.000 | -\$755.000 | -\$1.610.000 | \$13.390.000 |
| **M4** | 5 | \$1.732.500 | \$4.950.000 | -\$3.217.500 | -\$4.827.500 | \$57.672.500 |
| **M6** | 10 | \$3.465.000 | \$5.050.000 | -\$1.585.000 | -\$8.977.000 | \$53.523.000 |
| **M7** *(Fondo Valle)* | 13 | \$4.504.500 | \$5.110.000 | -\$605.500 | **-\$9.582.500** | \$52.917.500 |
| **M8** *(Break-Even)* | **16** | **\$5.544.000** | **\$5.170.000** | **+\$374.000** | -\$9.208.500 | \$53.291.500 |
| **M9** | 20 | \$6.930.000 | \$5.250.000 | +\$1.680.000 | -\$7.528.500 | \$54.971.500 |
| **M12** *(Meta Año 1)* | **30** | **\$9.817.500** | **\$5.450.000** | **+\$4.367.500** | **+\$3.464.000** | **\$65.964.000** |
| **M18** | 54 | \$17.671.500 | \$8.397.500 | +\$9.274.000 | +\$41.760.500 | +\$104.260.500 |
| **M24** | **80** | **\$26.180.000** | **\$8.917.500** | **+\$17.262.500** | **+\$124.135.250** | **+\$186.635.250** |

> [!NOTE]
> **Resumen de puntos críticos:**
> - **Break-Even infraestructura nube:** **2 obras activas** (~20 UF/mes).
> - **Break-Even operativo (equipo completo):** **M8 · 16 obras activas** (MRR **\$5,54M/mes**, equivalente a **2 constructoras medianas**).
> - **Fondo del Valle de la Muerte (Bootstrap puro):** **M7 · -\$9,58M CLP** (recupera caja acumulada positiva en **M12**).
> - **Con Financiamiento Mixto:** **nunca pisa terreno negativo**; conserva un colchón mínimo de **\$52,9M CLP** (M7) y cierra el Año 1 con **ARR ≈ \$117,8M CLP (3.060 UF)** y **\$66,0M CLP en caja** (sin depender de una ronda Pre-Seed desesperada).

---

## 7. Tres Reglas de Oro Financieras (para Jurado e Inversionistas)

1. **Disciplina radical de arranque:** `.cl` (\$9.990) + SpA (*Tu Empresa en un Día*) + SaaS API Lean = **menos de \$300.000 CLP** para estar operando legalmente con factura en UF y pilotos reales.
2. **Cero CAPEX en fierro de obra:** en el mercado 2026 de RAM/GPU caras, comprar 1 PC por obra destruye el margen bruto (**15× más caro** a 100 obras que 1 GPU L4 compartida en Santiago). La transición óptima es **SaaS API Lean (1–10 obras) → IaaS GPU L4 Santiago en horario de faena (15–100+ obras)**, y *On-Premise* solo bajo modelo **BYO Hardware**.
3. **El capital externo compra velocidad, no oxígeno:** el Valle de la Muerte en Bootstrap puro es acotado (**-\$9,6M CLP** en M7). El levantamiento mixto (CORFO + Ángel CChC en M4) existe principalmente para **cerrar constructoras medianas más rápido** y llegar al mes 12 con 30 obras pagando y caja holgada.
