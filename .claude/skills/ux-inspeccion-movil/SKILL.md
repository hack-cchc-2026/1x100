---
name: ux-inspeccion-movil
description: Usar al diseñar, construir o revisar pantallas de la PWA de Águila (React + CSS nativo con tokens en frontend/src/theme.css y docs/BRAND.md) para el inspector, el subcontratista o el administrador, incluida la accesibilidad.
---

# UX de la PWA de Águila en terreno

Águila corre en el celular del inspector, en obra: luz de sol directa, guantes, una mano ocupada, ruido y señal intermitente. Cada pantalla se diseña para esas condiciones, no para un escritorio.

## Usuarios y su tarea principal

| Rol | Tarea que la pantalla debe resolver |
|---|---|
| Inspector (jefe de calidad, ITO) | Recorrer el recinto paso a paso, capturar evidencia y registrar el hallazgo sin escribir. |
| Subcontratista | Ver qué debe reparar, dónde, con qué cláusula y plazo, y subir la foto de cierre. |
| Administrador de obra | Ver unidades bloqueadas, tiempos de cierre e índice de recontratación antes de aprobar un Estado de Pago. |

El flujo de la demo (`docs/FUNDAMENTACION_PROBLEMA.md`) es la referencia: baño → cerámica hueca → asignación → unidad bloqueada → foto de reparación → cierre validado → tablero.

## Reglas de diseño en terreno

1. **Una acción principal por pantalla**, con un botón grande al alcance del pulgar (parte inferior). Áreas táctiles de al menos 48 × 48 px y 8 px de separación.
2. **Contraste alto para sol directo:** texto mínimo 16 px, contraste 7:1 en textos clave (AA 4.5:1 como mínimo). Evitar grises claros y estados que se distingan solo por color.
3. **Voz primero, teclado último.** La guía usa Web Speech API (`voice_prompt` del protocolo). Todo lo que se dice en voz también se muestra en texto.
4. **Offline visible:** indicar siempre si hay conexión y cuántos registros esperan sincronizar. Nunca bloquear la captura por falta de red; la cola offline guarda y reintenta.
5. **Calidad de foto en el momento:** si la nitidez (Laplaciano) o el brillo fallan (`globals` en `config/inspection_protocols.yaml`), decir qué hacer ("acércate", "más luz") y permitir repetir. No rechazar sin explicar.
6. **Confirmación humana antes de derivar:** el agente propone responsable, cláusula y plazo; el inspector confirma o corrige con un toque. Mostrar de dónde sale la propuesta (contrato y cláusula).
7. **Estados del hallazgo siempre a la vista:** abierto, notificado, en reparación, cierre por validar, cerrado verificado. Usar los mismos nombres en todas las pantallas.
8. **Antes vs después lado a lado** en la validación de cierre.
9. **Errores en lenguaje de obra**, en español de Chile, sin códigos técnicos. Decir qué pasó y qué hacer.
10. **Sin acciones irreversibles con un solo toque:** cerrar un hallazgo o desbloquear una unidad pide confirmación.

## Accesibilidad (WCAG 2.2 AA)

- HTML semántico: `button` para acciones, `label` asociado a cada campo, encabezados en orden.
- Foco visible y orden de tabulación lógico; todo operable sin gestos complejos.
- `aria-live="polite"` para avisos de sincronización y resultados del análisis acústico.
- Texto alternativo en fotos de evidencia: recinto, paso y estado ("Baño, paso B-03, antes").
- Respetar `prefers-reduced-motion` y permitir zoom hasta 200 % sin romper el diseño.

## Sistema visual y tokens CSS (`docs/BRAND.md`)

- Diseño mobile-first: estilos base para 360 px de ancho, y breakpoints responsivos solo donde el tablero del encargado o la landing lo necesiten.
- Definir y reutilizar tokens de color, tipografía y radios en `frontend/src/theme.css` (`docs/BRAND.md`, Opción B: Basalto y Caliza + Field Instrument `/app`); no inventar tonos por pantalla ni introducir Tailwind CSS.

## Cómo revisar una pantalla

1. Recorrer el flujo de la demo en un viewport de 360 × 740 con red desactivada.
2. Comprobar cada regla de arriba y anotar cualquier incumplimiento con la pantalla y el paso.
3. Si está instalado el plugin `ux-agent-skills`, usar `/ux-agent-skills:ux-spec` para definir los recorridos críticos en `.ux/cujs` y `/ux-agent-skills:ux-audit` para auditarlos con la app corriendo.
