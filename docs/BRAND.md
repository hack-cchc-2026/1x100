# BRAND.md: Aguila (Sistema Visual y de UX)

Estado: **BLOQUEADO** (Foreman 4/8) para Landing `/` y PWA `/app`.
Direccion elegida: **Opcion B: Basalto y Caliza Alternado** en portada `/` + **Instrumento de Terreno** (fondo claro mineral de alto contraste bajo sol directo) en `/app`.

## 1. Principios de marca

1. **Legibilidad de obra antes que ornamento:** en `/app` manda el contraste alto sobre fondo caliza (`#FAF7F2` / `#EFECE6`) pensado para pantalla bajo sol directo y operacion con una mano.
2. **Tres voces tipograficas reales:** `Space Grotesk` para titulares firmes, `Inter` para cuerpo legible en terreno y `JetBrains Mono` para metadatos tecnicos (codigos normativos `CDT-CER-01`, indices `01 · 02 · 03`, telemetria de foto `640PX · NIT · KB`, tiempos en `ms` y estado de red).
3. **Bordes finos de `1px` y radios tecnicos (`6px` a `10px`):** eliminar cajas pesadas con franjas de `4px` a `6px`, radios inflados de `18px` y sopa de pildoras `999px`.
4. **Cero adornos genericos:** sin pildoras decorativas sobre el titular del hero, sin contenedores anidados redundantes dentro del paso activo y sin guiones largos en la interfaz.
5. **Tono comercial sobrio:** la portada `/` y la aplicacion `/app` hablan de inspeccion de obra integral (con primera version enfocada en obra fina y terminaciones), evidencia trazable y validacion humana obligatoria.
6. **Estados honestos:** el punto de estado de red (`EN LINEA` / `OFFLINE`) y las metricas de evidencia reflejan mediciones reales del dispositivo.

## 2. Paleta bloqueada

| Token | Valor | Rol |
| --- | --- | --- |
| `--brand-night` | `#0D141B` | Header oscuro, celdas de telemetria y hero base en `/` |
| `--brand-night-surface` | `#111B24` | Bandas tecnicas oscuras alternadas en `/` |
| `--brand-night-border` | `#1E2C3B` | Lineas finas de `1px` sobre fondo oscuro |
| `--brand-primary` | `#142029` | Basalto: tinta principal, botones primarios sobre claro |
| `--brand-accent` | `#B45309` | Ocre Obra: acento de accion sobre superficies claras |
| `--brand-accent-bright` | `#EAB308` | Iris Dorado: acento de accion solo sobre fondos oscuros |
| `--role-manager-accent` | `#24473B` | Cipres Andino: diferenciacion del rol Encargado |
| `--surface-caliza` | `#FAF7F2` | Fondo claro mineral principal |
| `--surface-subtle` | `#F3EFE8` | Superficie secundaria sutil |
| `--surface-canvas` | `#EFECE6` | Fondo piedra de soporte |
| `--surface-card` | `#FFFFFF` | Tarjetas y marcos limpios con borde `1px` |
| `--border-subtle` | `#DFD6C7` | Junta mineral de `1px` |
| `--border-strong` | `#B9AFA0` | Borde enfatico de `1px` |

## 3. Tipografia y escala

- **Display (`--font-display`):** `Space Grotesk`, pesos `600`, `700`.
- **Cuerpo (`--font-sans`):** `Inter`, pesos `400`, `500`, `600`, `700`.
- **Tecnica (`--font-mono`):** `JetBrains Mono`, pesos `500`, `600`, `700`.
- Carga mediante Google Fonts con `display=swap` y fallback a pilas nativas para operacion 100% offline.

## 4. Geometria y movimiento

- Radios: `--radius-sm: 6px`, `--radius-md: 8px`, `--radius-lg: 10px`.
- Borde base: `1px solid` (lineas divisorias de estructura en lugar de sombras elevadas).
- Curva de transicion: `cubic-bezier(0.16, 1, 0.3, 1)`.
- Respeto estricto a `@media (prefers-reduced-motion: reduce)`.
