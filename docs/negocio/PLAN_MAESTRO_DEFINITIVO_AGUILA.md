> [!NOTE]
> **ARCHIVO HISTÓRICO.** Borrador estratégico previo al cierre de entrega. Contiene métricas tempranas que fueron reemplazadas por las cifras verificadas de [`docs/PROBLEMA_PITCH.md`](../PROBLEMA_PITCH.md). Para presentar o defender el proyecto ante el jurado, usa exclusivamente [`docs/entrega/README.md`](../entrega/README.md) y el índice [`docs/INDEX.md`](../INDEX.md).

# Plan Maestro Definitivo — Águila (`1X100` · Hack 2026 CChC)

> **Claim:** *Águila · Visión de altura para la obra.*  
> **Corte de estado:** sábado 19-dic-2026, 14:20 CLT · **Cierre hackathon:** domingo 20-dic, 09:00 CLT *(congelar 08:30)*  
> **Repositorio oficial:** https://github.com/hack-cchc-2026/1x100 · **`origin/main`:** **`63f4fc2`** *(PR #15 Postgres ya mergeado)*  
> **Documentos hermanos:** [Dossier Pitch](./DOSSIER_INNOVACION_PITCH_AGUILA.md) · [Costes y Unit Economics](./DESGLOSE_COSTES_Y_UNIT_ECONOMICS_AGUILA.md) · [Informe Mike Researcher](../HANDOFF.md) · [Handoff Ramas/PRs](../HANDOFF.md)

---

## 1. Propósito, Tesis y Alcance del Producto

### 1.1 El problema que resolvemos
Las constructoras medianas chilenas (5–20 obras activas) pierden **dinero, plazo y memoria de obra** en el último metro de terreno:
- **22% de las partidas de terminaciones** requieren retrabajo *(Matrix / CChC)*.
- **90%–91% de los proyectos** presentan fallas críticas en los primeros 3 años post-entrega *(PlanOK · Art. 18 LGUC)*.
- Costo de no-calidad estimado en **5%–12%** de la producción *(Serpell & Alarcón, UC)*, agravado por **~50% de rotación laboral anual (INE)** y **50%–70% de subcontratación** en obra fina.
- En subterráneos sin señal, con guantes y celulares estándar (**Galaxy A1x–A3x**, 4–6 GB RAM), las apps pesadas fallan y la obra vuelve a fotos sueltas por WhatsApp y planillas Excel tardías: cuando reaparece la falla, el subcontratista ya cobró su Estado de Pago.

### 1.2 Visión integral vs. Alcance del MVP
| Dimensión | Alcance MVP (Hoy — Hack 2026) | Visión Integral (Meses 4–18) |
| :--- | :--- | :--- |
| **Etapa de obra** | **Obra fina y terminaciones** (edificación residencial en altura: baños, cerámicas, sellos, pintura, artefactos). | **Inspección integral de obra:** obra gruesa, instalaciones sanitarias/eléctricas, recepción municipal y postventa. |
| **Entrada de alcance** | **Plano PDF local** (procesado en el celular sin subir el PDF) → recintos confirmados → pauta congelada (`A = C + O + P`). | Planos PDF + sincronización de versiones de planos/BIM y avance por piso/torre. |
| **Captura en terreno** | PWA **100% offline** en Android/iOS: voz guiada, prueba acústica de golpe (3 s contra referencia), chequeo local de nitidez/brillo (`<150 KB`), cola IndexedDB sin duplicados. | Captura multimodal enriquecida + drones para fachada/obra gruesa exterior (etapa posterior). |
| **Copiloto IA y normativa** | Agente híbrido 1-turno (`gemma4:e2b` + `faster-whisper` CPU) con **87 reglas locales** (3 Manual CDT 3ª ed. 2018 + 84 borrador OGUC/RIC/RIDAA) y fallback determinista offline. | Catálogo normativo validado jurídicamente + agente de planificación/soluciones con humano en el ciclo (**PR #21 / #23**). |
| **Cierre y encaje ERP** | **Carril 1 (*Standalone*):** Bandeja Encargado Antes vs. Después + confirmación humana obligatoria + Scorecard subcontratistas. | **Carril 2 (*Integración*):** exportación auditable (`aguila.ep_export.v1` JSON/CSV/XLSX) hacia **iConstruye / ERPs** antes del Estado de Pago. |

### 1.3 Invariantes no negociables del sistema
1. **Humano en el ciclo (*Human-in-the-Loop*):** ni una foto ni una respuesta de IA pueden cerrar un hallazgo automáticamente; siempre exige decisión registrada de `SITE_MANAGER` o `QUALITY_LEAD` tras comparar Antes vs. Después.
2. **Seguridad física inviolable:** el agente nunca instruye presurizar instalaciones (`RIDAA-R03`) ni abrir tableros o cajas energizadas (`RIC-E04`, `RIC-E07`).
3. **Privacidad de planos:** el archivo PDF original permanece en el dispositivo del inspector; al servidor solo viajan metadatos, huella y recintos confirmados.
4. **Separación legal/tributaria:** Águila respalda la **retención contractual de garantía técnica** (5%–10% del flujo neto, respetando facturación SII sobre avance bruto + IVA), sin invadir la retención laboral F30-1 (Ley 20.123).

---

## 2. Respuestas Obligatorias — Anexo 1 (`Bases-CChC-2026.pdf`, 20% de la rúbrica)

| Pregunta obligatoria del Anexo 1 | Respuesta oficial de Águila |
| :--- | :--- |
| **1. ¿Quién es el dueño del proceso / agente?** | El **Encargado / Administrador de Obra** (y Jefatura de Calidad) es el responsable legal y operativo; el **Inspector / ITO** opera la captura guiada en terreno. |
| **2. ¿Cuándo actúa el agente?** | En 3 momentos: **(a)** al preparar el recorrido (extrae recintos desde plano PDF y congela la pauta), **(b)** durante la inspección en terreno (guía paso a paso por voz, valida foto/audio y responde consultas normativas) y **(c)** al sincronizar (consolida informes versionados y prepara la bandeja Antes vs. Después). |
| **3. ¿Hasta dónde llega sola la IA?** | Clasifica señal acústica/calidad de foto, transcribe voz, cita criterios normativos (marcando borradores referenciales) y propone abrir un hallazgo o avanzar de paso. **Nunca** auto-cierra observaciones, **nunca** aprueba Estados de Pago ni instruye maniobras de riesgo eléctrico/hidráulico. |
| **4. ¿Cómo se corrige o revierte?** | Toda acción de registro pide confirmación explícita del inspector (`requires_confirmation: true`); todo cierre o reapertura exige decisión humana con fundamento en la Bandeja del Encargado, preservando historial auditable e inmutable de evidencias (`SHA-256`). |
| **5. ¿Qué necesita para operar en una empresa real?** | Autenticación por obra/rol (`AGUILA_ENV=production`), PostgreSQL gestionado (**PR #15**, ya en `main`), almacenamiento persistente de evidencias (GCS `southamerica-west1` / Supabase Storage), validación jurídica de las 84 reglas borrador y 1 GPU compartida en Chile (o SaaS API Lean en pilotos `<10` obras). |

---

## 3. Arquitectura Real Desplegada Hoy

```mermaid
flowchart LR
    U["Inspector / Encargado<br/>Android Chrome · iOS Safari<br/>(PWA Offline · IndexedDB · PDF.js)"]
    V["Vercel Edge CDN<br/>(Frontend Vite opcional)"]
    C["OCI ARM64 · Caddy HTTPS<br/>pedropenedol.duckdns.org<br/>(pronto aguila.feliperiquel.me)"]
    API["aguila_api (Docker ARM64)<br/>FastAPI + 87 reglas locales<br/>SQLite WAL / Postgres"]
    GPU["Nodo Inferencia GTX 1660<br/>Ollama gemma4:e2b (think:false)<br/>faster-whisper small CPU (PyAV)"]
    FB["Fallback Determinista<br/>87 reglas + Guardrails<br/>(0% HTTP 500 sin red/GPU)"]

    U -->|"HTTPS"| C
    U -.->|"Espejo opcional"| V
    V -.->|"/api/*"| C
    C -->|"reverse_proxy :8000"| API
    API -->|"POST /chat y /transcribe"| GPU
    API -->|"Timeout o sin GPU"| FB
```

### Inventario de infraestructura viva
| Componente | Ubicación | URL / Acceso | Estado real |
| :--- | :--- | :--- | :--- |
| **Backend + PWA 24/7** | OCI Always Free ARM64 (`4 OCPU / 24 GB`, Docker `aguila_api`, `mem_limit: 512m`) | `https://pedropenedol.duckdns.org` *(+ `aguila.feliperiquel.me` en curso vía Cloudflare)* | **Activo y verificado (`HTTP 200`, Let's Encrypt HTTPS, 87 reglas, volumen persistente)** |
| **Inferencia IA (LLM + STT)** | PC Escritorio GTX 1660 (`C:\aguila-gpu`, `inference_node.py`) | `https://boulder-alice-grill-skilled.trycloudflare.com` | **Activo y verificado** (`gemma4:e2b` ~0,51 s directo / `faster-whisper` CPU 34 ms warm) |
| **Espejo Frontend Vercel** | Vercel (`Pipin333/1x100`, `Root Directory: frontend`) | `https://1x100-chi.vercel.app/` | Pendiente sync inicial de espejo `Pipin333/1x100` (o usar directo `aguila.feliperiquel.me`) |
| **Servicios previos en OCI** | `crafty` (4 servers Minecraft), `microtoodles`, `jd_legacy_server` | Puertos/dominios propios | **100% intactos y saludables** |

---

## 4. Estado Actual del Código y PRs (`origin/main` @ `63f4fc2`)

- **Tamaño actual:** ~106+ archivos rastreados (~1,21 MB), ~14.845 líneas de código puro, **63+ tests automatizados en verde** (`44` pytest + `19` frontend Node).
- **Ya mergeado en `main`:**
  - **PR #1–#13:** Motor R3 (`A = C + O + P`), roles separados Inspector/Encargado, planos PDF locales, golpe acústico con referencia, 84 reglas normativas SQL borrador, Landing `/` + marca **Águila · Cordillera & Obra**.
  - **PR #14 (`f1756d3`):** Agente conversacional híbrido (`gemma4:e2b` + `faster-whisper` PyAV + 87 reglas + guardrails de negación, cierre y seguridad).
  - **PR #15 (`63f4fc2`):** Almacenamiento PostgreSQL por obra + migración transaccional desde SQLite (`AGUILA_DB_ENGINE=postgres`; SQLite sigue como default).
  - **PR #16–#17 (`127a86a`, `08a743e`):** Hardening PWA Galaxy A56 (`sw.js v14`, precarga `/app` + PDF demo, íconos PNG `192`/`512`, `AccessGate` en `localStorage`, timeouts + banner de instalación Android/iOS).
  - **PR #18–#19 (`09dd1ed`, `0de372a`):** `Dockerfile` multi-stage (con `frontend/dist` + `supabase/migrations`) y `frontend/vercel.json` apuntando a OCI.
  - **PR #22 (`b309922`):** [docs/HANDOFF.md](../HANDOFF.md).

### PRs abiertos actualmente (revisar en equipo antes de congelar)
| PR | Rama | Contenido | Recomendación antes de mañana 09:00 |
| :---: | :--- | :--- | :--- |
| **#20** | `fix/examen-normativo-ric11` | Correcciones normativas RIC N°11 y OGUC-A21 + examen de referencia | **Revisar y mergear** si `pytest` pasa limpio (mejora rigor normativo sin riesgo de UI). |
| **#21** | `claude/project-thread-2vbvqr` | Entrecruce normativo por control (`cumple` / `no cumple` / `requiere revisión`) | **Revisar diff y tests**; si es acotado y limpio, suma mucho valor a la demo; si introduce cambios masivos de UI sin probar en celular, dejar en revisión. |
| **#23** | `claude/project-thread-df8thv` | Agente de soluciones y planificación (humano en el ciclo) | Evaluar conflictos con `agent.py` y estabilidad antes de mergear en horario de congelamiento. |
| **#24** | `docs/handoff-2026-12-19` | Handoff alternativo del 19-dic | **Consolidar o cerrar** para no duplicar `docs/HANDOFF.md` (ya en `main` vía PR #22). |

---

## 5. Modelo de Negocio, Costes y Financiamiento (Resumen Ejecutivo)

- **Cliente ancla:** Constructoras medianas residenciales en Chile (5–20 obras activas).
- **Pricing en UF:** **Plan Obra 10 UF/obra/mes** (~\$385.000 CLP, inspectores ilimitados, cabe en *Gastos Generales*) · **Plan Constructora 8 UF/obra/mes** (desde 5 obras) · **Add-on Enterprise On-Premise (*BYO Hardware*)**.
- **Inferencia óptima por etapa:** **SaaS API Lean** en piloto 1–10 obras (~\$2.500 CLP/obra/mes con margen 5×) → **IaaS GPU NVIDIA L4 en Santiago (`southamerica-west1`) horario faena** sobre 15–100+ obras (\$217.500 CLP/mes por cada 50 obras = **\$4.350 CLP/obra @50**, soberanía en Chile). **Cero compra de PCs por obra** (15× más caro a 100 obras).
- **Punto de equilibrio y Valle de la Muerte:**
  - *Break-Even infra nube:* **2 obras activas**.
  - *Break-Even operativo (equipo completo):* **Mes 8 · 16 obras activas** (MRR ~\$5,54M CLP/mes = solo 2 constructoras medianas).
  - *Valle de la Muerte (Bootstrap puro):* **-\$9,58M CLP en M7** (recupera caja en M12).
  - *Financiamiento Mixto Águila:* **Start-Up Chile Build / CORFO Semilla Inicia** (hasta \$15M CLP no dilutivo) + **Ángel / CVC constructora CChC** (US\$50K–\$100K SAFE en Mes 3–4 para acceso puerta adentro) → la caja nunca pisa negativo y cierra Año 1 con **30 obras (ARR ~3.060 UF)**.

---

## 6. Plan de Acción Inmediato y Hoja de Ruta (Hoy → Mes 18)

### Fase A · Cierre Hackathon (Hoy sábado 14:20 → Domingo 20-dic 08:30)
1. **Dominio limpio en OCI (10 min):** activar `https://aguila.feliperiquel.me` en Caddy apenas quede el registro DNS en Cloudflare (y re-buildear `aguila_api` en OCI si se mergean PRs nuevos).
2. **Triaje de PRs #20, #21, #23, #24 (30 min):** revisar tests, mergear solo lo que pase 100% verde y cerrar duplicados (`#24`).
3. **Sincronización documental CChC (20 min):** actualizar `README.md`, `docs/ARQUITECTURA_STACK.md` y `docs/DOCUMENTO_CERO_AGUILA_V2.md §6` (incluyendo la tabla del Anexo 1, declaración de uso de IA/open-source y origen 100% sintético de datos Ley 19.628).
4. **Ensayo físico + Respaldo (30 min):** probar recorrido completo en **Samsung Galaxy A56** (voz real, plano PDF A101, Modo Avión, reconexión, Antes/Después), insertar **QR final** en Slide 10 de [Pitch_Aguila_2026.pptx](./Pitch_Aguila_2026.pptx), verificar cero logos CChC no autorizados y grabar video de respaldo de 90 s.
5. **Pre-pitch (T-10 y T-3 min):** precalentar `/chat` y `/transcribe` en la GTX 1660 (evita el arranque frío de 13 s tras el `keep_alive` de 15 min).

### Fase B · Despliegue Piloto Real (Semana 1 — Lunes 21-dic en adelante)
- **Storage persistente (`EvidenceVault`):** implementar `Protocol EvidenceStore` (`LocalDisk` + `GcsEvidenceStore` `southamerica-west1` vía ADC) para que fotos y audios no dependan de disco efímero en Cloud Run.
- **Hardening de producción:** activar Postgres de **PR #15** en staging, agregar límite `413` en uploads de audio/foto, activar `AGUILA_ENV=production` con cuentas reales por obra, rotar `AGUILA_INFERENCE_TOKEN` y agregar adaptador `openai_compat` / Vertex AI.
- **Constitución legal:** registrar SpA (*Tu Empresa en un Día*) + dominio `.cl` (\$9.990 CLP/año) + Certificado Digital SII (~\$250.000 CLP arranque total).

### Fase C · Tracción y Escala (Meses 1–18)
- **Meses 1–3:** 2 pilotos pagados de 60 días en constructoras medianas + postulación **Start-Up Chile Build / CORFO Semilla Inicia** + validación jurídica de las 84 reglas `OGUC/RIC/RIDAA`.
- **Meses 3–9:** incorporación de **Ángel / CVC CChC**, alcanzar **16 obras** (*Break-Even* operativo) y activar exportación **Carril 2 (`aguila.ep_export.v1`)** hacia iConstruye/ERPs.
- **Meses 10–18:** superar **30–50 obras activas**, migrar inferencia a **GPU L4 Santiago horario faena** y expandir protocolos desde obra fina hacia obra gruesa e instalaciones.
