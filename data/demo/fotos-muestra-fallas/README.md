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

Para ensayar la demo, usa la foto **02** en el control de cerámicas, la **06** en terminación de pintura y la **19** para identificar el tablero. La imagen muestra el elemento, pero por sí sola no demuestra adherencia, causa de una mancha ni cumplimiento eléctrico.

Faltan ejemplos de sellos de ducha con moho y de pendiente deficiente: Commons casi no tiene.

## Licencias

Todas tienen licencia libre: dominio público, CC0, CC BY 2.0/4.0 o CC BY-SA 2.0/3.0/4.0. [`ATRIBUCION.md`](ATRIBUCION.md) lista para cada foto la fuente, el autor y la licencia.

- Si una foto se muestra fuera del repo (pitch, video, app publicada), cita autor, licencia y enlace a la fuente, como aparece en `ATRIBUCION.md`.
- Las **CC BY-SA** obligan a compartir con la misma licencia cualquier versión editada (recorte, marcas, anotaciones). Si se marca una de esas fotos para la demo, la versión marcada queda bajo CC BY-SA.
- No agregues aquí fotos con derechos reservados.

## Uso para pruebas

Ningún test ni script carga esta carpeta automáticamente: úsalas a mano.

- **En la PWA**, selecciona el control y adjunta la foto. El navegador comprime la imagen antes de enviarla. Las 16 fotos pasaron el filtro del navegador en Chrome, pero el servidor vuelve a evaluar la nitidez.
- **Como control negativo**, usa la foto `03_canerias/10_fuga_sifon_pvc_bajo_lavamanos.jpg`. El servidor midió 36,7 de nitidez después de la compresión, por debajo del mínimo de 60. Espera una solicitud de repetir la captura. Para probar pertinencia con una foto nítida, envía la foto 02 al control de tablero.
- **En la API conversacional**, envía JPEG de hasta 150 KiB (153.600 bytes) por imagen. Solo las originales 05, 10, 18 y 19 caben sin recompresión. La 10 falla además por nitidez. Para ensayar directamente, usa la 19.
- **Para evaluar el modelo**, anota antes de cada prueba qué elemento debería verse y si se distingue. Registra por separado los rechazos por calidad, las fotos ajenas al control y las tomas ambiguas. Una misma imagen puede mostrar varios elementos.
