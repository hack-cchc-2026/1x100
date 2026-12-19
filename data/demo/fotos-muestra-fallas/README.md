# Fotos de muestra de fallas (terceros)

16 fotos **reales de terceros**, sacadas de Wikimedia Commons, para ensayar la app de inspección en modo demo: fallas de terminación en baños, cañerías y la instalación eléctrica (RIC).

**No son de nuestra obra ficticia** (Edificio Mirador Los Aromos ni Condominio Parque Los Boldos). No las presentes como hallazgos de esas obras. La muestra propia del flujo de demo sigue en [`../bano/`](../bano/).

## Carpetas

| Carpeta | Qué hay |
|---|---|
| `01_ceramicas_y_juntas/` | Palmetas quebradas o levantadas, piso dañado por sello deficiente de tina, eflorescencia en junta |
| `02_humedad_y_manchas/` | Pintura ampollada, moho y salitre en muro, cielo dañado por cañería |
| `03_canerias/` | Fugas en sifón, codo y uniones, llave de paso agrietada, muro abierto por rotura |
| `04_electricas_RIC/` | Interruptores sin caja ni tapa, cableado expuesto, tablero sin tapas ciegas |

Recomendadas para la demo: `03_piso_bano_danado_por_filtracion_tina`, `02_ceramica_piso_agrietada`, `05_pintura_ampollada_por_humedad`, `10_fuga_sifon_pvc_bajo_lavamanos`, `13_muro_abierto_por_rotura_de_caneria` y `17_interruptores_con_cables_expuestos`.

Faltan ejemplos de sellos de ducha con moho y de pendiente deficiente: Commons casi no tiene.

## Licencias

Todas tienen licencia libre: dominio público, CC0, CC BY 2.0/4.0 o CC BY-SA 2.0/3.0/4.0. [`ATRIBUCION.md`](ATRIBUCION.md) lista para cada foto la fuente, el autor y la licencia.

- Si una foto se muestra fuera del repo (pitch, video, app publicada), cita autor, licencia y enlace a la fuente, como aparece en `ATRIBUCION.md`.
- Las **CC BY-SA** obligan a compartir con la misma licencia cualquier versión editada (recorte, marcas, anotaciones). Si se marca una de esas fotos para la demo, la versión marcada queda bajo CC BY-SA.
- No agregues aquí fotos con derechos reservados.

## Uso para pruebas

Ningún test ni script carga esta carpeta automáticamente: úsalas a mano.

- En la PWA o en la API, adjunta una de estas fotos como evidencia de un hallazgo (por ejemplo `03_canerias/10_fuga_sifon_pvc_bajo_lavamanos.jpg` para una fuga bajo lavamanos).
- Para pruebas de visión (sugerir elemento o tipo de falla), recorre una carpeta y compara lo sugerido con la carpeta en que está la foto.
