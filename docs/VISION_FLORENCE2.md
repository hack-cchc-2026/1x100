# Reconocimiento de foto con Florence-2 (opcional)

Al tomar la foto de un control, un modelo de visión liviano (Florence-2-base, 0,23 B parámetros, licencia MIT) describe la imagen y Águila sugiere **qué elemento** parece mostrar y **qué controles del protocolo** calzan. Es solo una sugerencia: el inspector confirma y la foto nunca crea ni cierra un hallazgo.

## Qué se probó (19-12-2026, CPU de 4 núcleos, sin GPU)

Foto `data/demo/bano/piso_bano_real.jpg` (porcelanato de gran formato en baño):

| Tarea | Salida | Tiempo |
|---|---|---|
| `<CAPTION>` | "A bathroom with a tiled floor and a wooden wall." | 2,1 s |
| `<DETAILED_CAPTION>` (la que se usa) | "...a bathroom with a tiled floor and a wooden wall... The floor is made of porcelain tiles..." | 2,6 s |
| `<OD>` | 3 × "door" (son los tabiques/puertas de los cubículos) | 1,8 s |
| `<OCR>` | "www.shutterstock.com" (alucinación: la foto no tiene texto) | 1,8 s |

Foto `antes_marcada.jpg` (misma foto con círculo rojo y texto): describe "a room with a red circle" y lee bien el texto de la marca, pero ya no nombra el piso cerámico.

**Lo que sí sirve:** reconoce el recinto (baño) y el elemento (piso de baldosas de porcelanato), que es lo que se mapea al control `CERAMICA_ADHERENCIA`.

**Lo que no sirve:** no ve defectos de adherencia (una palmeta soplada no se ve; por eso existe el golpe acústico). Confunde el revestimiento de madera/laminado de los muros con "wooden wall/doors". El OCR inventa texto cuando no lo hay, así que no se usa. Las marcas encima de la foto lo distraen del elemento.

Por eso el estado siempre sale "no determinable por la foto" salvo que el modelo nombre algo explícito (crack, stain, water, gap), y aun así es una "posible" pista.

## Cómo activarlo

```bash
pip install -r requirements-vision.txt
# Descarga única de los pesos (~450 MB) a la caché de Hugging Face:
python -c "from transformers import AutoProcessor, Florence2ForConditionalGeneration as M; \
  m='florence-community/Florence-2-base'; AutoProcessor.from_pretrained(m); M.from_pretrained(m)"
export AGUILA_VISION_ENABLED=true
```

- `AGUILA_VISION_MODEL` acepta un id de Hugging Face o una carpeta local.
- Con `AGUILA_VISION_ALLOW_DOWNLOAD=false` (por defecto) el backend nunca descarga: si los pesos no están, `/api/v1/vision/suggest` responde `available: false` y la PWA no muestra nada.
- El modelo se carga la primera vez que se usa (~5 s) y el proceso llega a ~1,3 GB de RAM (medido en CPU).

## API

- `GET /api/v1/vision/status` → `{enabled, available, loaded, model, reason}`
- `POST /api/v1/vision/suggest` (multipart: `photo`, `room_code`, `step_code` opcionales) → `element_label`, `state_hint`, `candidate_steps`, `matches_current_step`, `caption_en`, y siempre `requires_inspector_confirmation: true`, `closes_findings: false`.

En producción (no development) el endpoint exige sesión de inspector, como los demás POST.
