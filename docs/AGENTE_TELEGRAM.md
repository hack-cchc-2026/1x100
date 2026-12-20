# Águila · Informe y resolución por Telegram

## Recorrido para la demo

1. El inspector emite el informe de la unidad. Águila usa el canal configurado para enviar la tarjeta, hasta tres hallazgos abiertos prioritarios, una conclusión, el informe HTML y las fotos disponibles. Los críticos aparecen primero. Dentro de cada nivel se prioriza la evidencia pendiente.
2. El encargado abre **Informes → Ver detalle completo** en Águila. Si existe una URL pública HTTPS puede entrar desde el botón del resumen de Telegram. En el hallazgo elegido pulsa **Pedir resolución por Telegram**.
3. El mismo chat recibe un segundo documento HTML con la recomendación, alternativas, costos estimados en CLP, plazos, riesgos e impacto disponible. Se usa el agente de soluciones y el reloj de la solicitud. La [muestra de Los Boldos](entrega/Demo/Los_Boldos_propuesta.json) ilustra los datos de simulación.
4. El encargado elige el plan y valida el cierre en Águila. Solicitar una propuesta deja el hallazgo abierto.

## Operación

Se mantiene la configuración del PR #57, con un bot y un chat de destino por despliegue. Verificar quién tiene acceso al chat antes de habilitar los envíos. La aplicación usa TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID del servidor. Para pruebas locales mantener TELEGRAM_DRY_RUN y AGUILA_OFFLINE_MODE en true. El modo real requiere ambas variables en false y credenciales válidas. No se necesita un segundo proceso, webhook ni otro token.

En producción pueden solicitar el detalle SITE_MANAGER y QUALITY_LEAD. La solicitud se hace en la aplicación autenticada. El backend exige que Telegram haya aceptado el documento del informe en el mismo destino y que el encargado siga asignado. Una tarjeta sola no acredita ese envío. Los informes anteriores sin registro del destino requieren reenviar el informe al chat verificado.

Cada versión reserva un envío por hallazgo y destino en la base de datos. Si se pierde la confirmación, comprobar el chat antes de emitir una nueva versión. Una entrega aceptada por Telegram no acredita lectura. Los rechazos explícitos permiten reintentar. Los documentos se generan desde datos estructurados de Águila. No se procesan documentos externos.

## Verificación

Ejecutar `python -m pytest tests/test_telegram_and_dashboard.py`. Las pruebas usan un transporte HTTP simulado y datos de ejemplo.
