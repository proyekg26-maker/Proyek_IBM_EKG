# EMQX Cloud — Fase 10 (transporte MQTT DEMO)

## Estado y límites de esta integración

- Transporte implementado para **Python nativo de escritorio/backend**: Paho MQTT 2.x por MQTT/TLS, TCP 8883. El cliente conecta al hostname DNS, valida CA y nombre de servidor (SNI); no desactiva TLS.
- Flet Studio Preview/Pyodide no usa sockets TCP. El transporte queda deshabilitado en navegador; aunque se conoce WSS 8084 y `/mqtt`, este proyecto no tiene puente JavaScript seguro ni almacenamiento de credenciales de navegador. No se simula conexión.
- No se ha podido certificar una conexión al broker ni una prueba en vivo desde este entorno: el prompt no proporciona la contraseña MQTT y no debe incorporarse al repositorio. La UI solo declara CONNECTED al recibir CONNACK; el envío de la prueba DEMO solo se confirma tras el callback Paho. Para QoS 0 ese callback no prueba que otro suscriptor recibió el mensaje.
- La publicación continua de ECG real está **desactivada**. No existe un puente con AcquisitionService, no abre otro serial y no transmite muestras AD8232. Solo se publica un lote sintético marcado `DEMO` desde el botón.
- MQTT no tiene integración con API REST EMQX. El endpoint de administración no se llama.
- Fases 7–9, incluidos filtros/DFT/fase y procesamiento QRS, no se editan en esta entrega.

## Configuración segura (Windows, ejecución nativa)

1. Copia `.env.example` a `.env` para usarlo solo localmente. `.env` ya está excluido por `.gitignore`; no lo agregues al control de versiones.
2. Proporciona la contraseña del usuario MQTT desde el entorno del proceso/secret manager; no la escribas en Python, campos de Flet, GitHub ni archivos compartidos.
3. Variables usadas por el cliente nativo: `MQTT_HOST`, `MQTT_PORT`, `MQTT_USERNAME`, `MQTT_PASSWORD`, `MQTT_CA_CERT`, `MQTT_CLIENT_ID`. La ruta de `MQTT_CA_CERT` es opcional: vacía significa usar el almacén de CA de Python/OS. No reemplaces la comprobación TLS por `tls_insecure_set`.
4. Inicia la app desde un proceso que herede esas variables y abre **Configuración MQTT** con perfil Administrador. `.env` es una plantilla y no se carga automáticamente. En Windows PowerShell puedes obtener la clave con un diálogo de credenciales (no la escribas en el comando):

   ```powershell
   $env:MQTT_HOST = 'db7b9211.ala.us-east-1.emqxsl.com'
   $env:MQTT_PORT = '8883'
   $env:MQTT_USERNAME = 'proyek_ecg_sabie'
   $credential = Get-Credential -UserName $env:MQTT_USERNAME -Message 'Credencial MQTT de EMQX'
   $env:MQTT_PASSWORD = $credential.GetNetworkCredential().Password
   ```

   Inicia Flet desde esa misma sesión/proceso. La variable existe en memoria como texto para el proceso; usa un gestor de secretos empresarial/local si está disponible y limpia `$env:MQTT_PASSWORD` al terminar. No la pongas en un script guardado, el historial ni una captura.
5. `MQTT_WS_PORT=8084` aparece como referencia del endpoint proporcionado, pero no está habilitado ni consumido. Host WebSocket sería `wss://db7b9211.ala.us-east-1.emqxsl.com:8084/mqtt`; no se envían secretos desde el navegador en esta versión.

Las credenciales MQTT son independientes de las cuentas de inicio de sesión PROYEK_IBM.

## Topics y ACL requerida en EMQX

Los topics de usuario se construyen así:

- `proyek_ibm/v1/users/{user_id}/devices/{device_id}/ecg/live`
- `proyek_ibm/v1/users/{user_id}/devices/{device_id}/status`
- `proyek_ibm/v1/users/{user_id}/devices/{device_id}/events`

El servicio utiliza el identificador de cuenta opaco, no nombre, correo ni datos del paciente. Antes de uso con más usuarios, configura en EMQX autenticación no anónima y ACL reales:

- Credencial de cada dispositivo/usuario: permiso **PUBLISH** solo para sus propios topics `.../users/<su_id>/devices/<su_dispositivo>/{ecg/live,status,events}`; **SUBSCRIBE/READ** solo en lo autorizado. Denegar otras identidades y comodines amplios.
- Credencial administrativa separada: **SUBSCRIBE/READ** únicamente en el conjunto de usuarios/dispositivos supervisados y los topics requeridos; evita permiso de publicación global si no es necesario.
- Usa credenciales independientes por dispositivo/rol y rota credenciales si se exponen. Los permisos configurados en el código no sustituyen ACL del broker.
- Verifica las reglas desde EMQX antes de usar datos de usuarios. La pantalla actual no implementa recepción multiusuario de administrador.

La presencia puede ser retained/QoS 1 y se configura un Last Will retained con `OFFLINE`. ECG DEMO usa QoS 0, `retain=false`, 25 muestras y una secuencia incremental. QoS 0 no tiene PUBACK de entrega. El canal de cola está limitado a 16 lotes y descarta el lote más antiguo si se llena; cuenta descartes.

## Dependencia y pruebas locales

Dependencia añadida: `paho-mqtt>=2.1,<3`.

Desde la raíz del proyecto, con el entorno del proyecto instalado, ejecuta:

```text
python -m unittest discover -s tests -p "test_mqtt_*.py" -v
```

Las pruebas offline utilizan un cliente falso de callback y **no demuestran conectividad de EMQX**.

Para la prueba real de dos clientes, configura las variables seguras y ACL para `mqtttest/device01`, además de:

```text
MQTT_LIVE_TEST=1
python -m unittest discover -s tests -p "test_mqtt_service.py" -v
```

Ejecuta el mismo `unittest discover` con `MQTT_LIVE_TEST=1` y `MQTT_PASSWORD` configurados para incluir la prueba; sin ellos se omite. Requiere red, credenciales válidas, TLS y ACL que permitan al cliente recibir y publicar en su topic de prueba. Un error puede deberse a credenciales, CA/red o ACL; registra el error sin copiar secretos.

## Alcance pendiente

- No se ha probado el broker real en esta sesión porque falta `MQTT_PASSWORD` y no se recibió confirmación CONNACK.
- Las cuentas locales de demostración de PROYEK_IBM no autentican contra EMQX y no son credenciales MQTT.
- WSS para navegador, provisión segura de secretos en el preview, administración EMQX, monitor multiusuario y publicación ECG real requieren diseño y validación adicionales. La integración permanece apagada para el sensor real.
- Fase 10 aquí significa transporte MQTT DEMO listo para validación local, no despliegue multiusuario de producción ni dispositivo médico.
