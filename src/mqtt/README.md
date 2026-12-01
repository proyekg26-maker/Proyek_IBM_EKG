# MQTT EMQX Cloud

Implementación nativa en `mqtt_client.py` / `mqtt_service.py`, con configuración segura, topics y esquema JSON versionado. Consulte [`docs/MQTT_EMQX.md`](../../docs/MQTT_EMQX.md) para entorno, ACL, pruebas y límites.

La publicación de muestras usa DEMO exclusivamente; la integración con AcquisitionService/AD8232 queda deshabilitada por diseño. El transporte se rechaza en Flet Studio/Pyodide, donde no existe puente WSS con credenciales seguras.
