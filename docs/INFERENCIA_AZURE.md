# Inferencia Azure Foundry en Águila

Los cuatro agentes del proyecto Foundry configurado se invocan directamente desde FastAPI mediante Responses API y Microsoft Entra. Comparten el despliegue `gpt-5-mini`. La definición versionada se conserva en `config/foundry_agents.json`.

| Agente Foundry | Versión | Responsabilidad |
| --- | --- | --- |
| Conversacional | 3 | Consulta normativa y acciones propuestas al inspector. |
| Visual | 3 | Relevancia de objetos, segunda lectura, evidencia y consultas multimodales. |
| Reparacion | 3 | Justificación de alternativas y resumen de un plan elegido por un humano. |
| Reportador | 3 | Orden de referencias de hallazgos y controles pendientes, validado en backend. |

Los agentes tienen instrucciones especializadas, herramientas deshabilitadas y un esquema JSON estricto con la propiedad `result`. Cada petición es independiente, con `store: false`. Águila valida el resultado con Pydantic, conserva el catálogo local, los guardrails HITL, los cálculos deterministas y los estados originales. No envía archivos PDF ni el audio de la prueba acústica al modelo.

## Activación local

Iniciar sesión mediante `az login` y configurar las siguientes variables en el ambiente del backend (o en el archivo local `.env`, excluido de Git).

```dotenv
AGUILA_INFERENCE_PROVIDER=foundry
AGUILA_FOUNDRY_ENDPOINT=https://<recurso>.services.ai.azure.com/api/projects/<proyecto>
AGUILA_FOUNDRY_AUTH=cli
AGUILA_FOUNDRY_CONVERSATION_VERSION=3
AGUILA_FOUNDRY_VISUAL_VERSION=3
AGUILA_FOUNDRY_REMEDIATION_VERSION=3
AGUILA_FOUNDRY_REPORT_VERSION=3
VLM_DRY_RUN=false
```

El selector `foundry` deshabilita el uso del nodo anterior incluso si sus variables siguen presentes. El selector `offline` usa el motor local. El selector `legacy` permite mantener compatibilidad con instalaciones anteriores.

## Servidor (OCI / Docker)

Configurar `AGUILA_FOUNDRY_AUTH=service_principal` y las variables `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET` en los secretos del proceso. Usar una identidad dedicada autorizada a invocar los agentes con rol **Foundry Agent Consumer** (o el permiso de invocación equivalente en el proyecto). Nunca incluir la credencial en Git, en el navegador ni en registros. El cliente usa un token de Entra en caché con renovación.

La transcripción de archivos tiene dos variables opcionales, `AGUILA_AZURE_STT_ENDPOINT` y `AGUILA_AZURE_STT_DEPLOYMENT`, para un despliegue de voz autorizado. Sin ellas, la PWA usa el reconocimiento del navegador cuando está disponible y conserva los controles manuales. El despliegue GPT-5 Mini se usa para texto e imágenes, no para transcripción de archivos.

## Informe y Telegram

`CREATE_REPORT` respeta el orden de la cola del inspector. El agente recibe referencias estructuradas de los hallazgos y los controles pendientes, sin importes, documentos, fotos, notas privadas ni identificadores personales. Solo devuelve una permutación de identificadores existentes. La prioridad crítica está impuesta por código. Los datos que renderizan cada nueva versión se congelan en SQLite/PostgreSQL como parte del JSON de la versión. Ante timeout, rechazo o falta de conectividad, se utiliza el orden determinista.

Con Foundry, el envío automático de Telegram después del clic humano «Enviar informe» se realiza después de la respuesta HTTP, con estado pendiente y posterior actualización de entrega. Telegram recibe una sola tarjeta compacta con métricas, hallazgos prioritarios y registros pendientes. El informe HTML completo y sus evidencias se consultan en Águila mediante el botón de acceso cuando existe una URL pública HTTPS. Si se interrumpe el proceso, el informe persistido permanece disponible para reenvío humano. Las versiones antiguas siguen disponibles mediante su renderizado anterior.

## Comprobación

Tras iniciar la API, consultar `GET /api/v1/agent/status` con sesión autorizada. Debe indicar `provider: foundry`, los nombres de los agentes visual y reportador, y el estado de la transcripción. Los tests de `tests/test_foundry_agents.py` verifican los contratos, la privacidad, el fallback, el replay y el informe congelado. Las pruebas de integración utilizan respuestas simuladas, mientras que una prueba de humo real comprende una petición sintética por agente.
