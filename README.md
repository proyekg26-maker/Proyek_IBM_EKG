# PROYEK_IBM

Aplicación Flet para gestión local de usuarios y pacientes, con arquitectura inicial de adquisición ECG serial y modo de demostración. Flet Studio/Pyodide mantiene compatibilidad usando simulación, porque el navegador no puede acceder directamente a los puertos COM del equipo.

## Estructura

```text
PROYEK_IBM/
├── README.md
├── requirements.txt
├── pyproject.toml
├── tests/
│   └── README.md
└── src/
    ├── main.py
    ├── app.py
    ├── state.py
    ├── models.py
    ├── theme.py
    ├── assets/
    │   ├── icon.svg
    │   ├── uaa_logo.png
    │   ├── ecg_placeholder.svg
    │   ├── icons/
    │   └── images/
    ├── authentication/
    │   ├── login.py
    │   ├── register.py
    │   └── security.py
    ├── components/
    │   ├── screen.py
    │   └── states.py
    ├── config/
    │   ├── routes.py
    │   ├── settings.py
    │   └── theme.py
    ├── database/
    │   ├── json_store.py
    │   ├── users_db.py
    │   └── patients_db.py
    ├── services/
    │   ├── patient_service.py
    │   └── acquisition_service.py
    ├── ui/
    │   ├── monitor.py
    │   ├── sensor_connection.py
    │   └── components/widgets.py
    ├── views/
    │   ├── login.py
    │   ├── register.py
    │   ├── user_dashboard.py
    │   ├── admin_dashboard.py
    │   ├── patients.py
    │   ├── monitor.py
    │   ├── advanced.py
    │   ├── history.py
    │   ├── mqtt_settings.py
    │   └── settings.py
    ├── hardware/
    │   ├── serial_manager.py
    │   ├── arduino_protocol.py
    │   └── ad8232.py
    ├── mqtt/              # reservado; sin conexión a broker
    ├── signal_processing/ # Fases 8–9: QRS/RR/calidad y DFT manual
    └── reports/           # reservado para exportación futura
```

## Persistencia local

Los repositorios `UsersDatabase` y `PatientsDatabase` trabajan con una interfaz JSON (`JsonPreferencesStore`). En Flet Studio/Pyodide, los documentos JSON se guardan mediante `ft.SharedPreferences`, que persiste en el almacenamiento local de la aplicación/navegador. No se intenta abrir SQLite ni acceder al sistema de archivos del equipo. La interfaz de repositorio permite sustituir este adaptador por SQLite en una futura ejecución local sin cambiar las vistas ni el servicio de pacientes.

El almacén usa el prefijo `proyek_ibm.` y una versión de esquema para futuras migraciones. Los datos pueden desaparecer si se borran los datos locales del navegador o de la aplicación; todavía no hay sincronización ni copias de seguridad.

### Entidades

- **Usuario:** `id`, `nombre`, `apellido_paterno`, `apellido_materno`, `correo`, `username`, `rol`, `fecha_creacion`. El almacenamiento también conserva internamente `password_hash` para el inicio de sesión.
- **Paciente:** `id`, `identificador_paciente`, `nombre`, `apellido_paterno`, `apellido_materno`, `edad`, `fecha_nacimiento`, `sexo`, `observaciones`, `fecha_registro`.

La pantalla de pacientes permite crear, editar, buscar y eliminar fichas. El identificador del paciente se valida sin distinguir mayúsculas/minúsculas para evitar duplicados. El servicio aplica validación además de la que presenta el formulario.

## Fase 6 · adquisición serial ECG

La ruta `/sensor` enumera puertos con PySerial únicamente en una ejecución nativa de escritorio; en Flet Studio/Web el acceso COM físico no está disponible. La aplicación incluye un modo de demostración separado y rotulado, que no representa una señal fisiológica.

El parser admite tramas Arduino `valor,lead_off,reservado` y `ECG,secuencia,valor,lead_off`. La Fase 7 conserva el objetivo de muestreo de 250 Hz y el protocolo usa 115200 baudios. MQTT y guardado ECG persistente siguen pendientes.

## Fase 7 · monitoreo ECG en tiempo real

- `AcquisitionService` es la instancia única de adquisición mantenida por `AppState`; el monitor recibe snapshots observables del servicio. La UI se publica en lotes de 10 muestras (objetivo 25 actualizaciones/s); las muestras recibidas no se reducen al lote.
- El monitor de Fase 7 entrega lotes al estado observable; Fase 8 grafica una ventana móvil inicial de 10 s (2500 muestras) en los paneles original y procesado. La señal original sigue sin filtros. Todas las muestras originales y sus tiempos monotónicos quedan disponibles en memoria con `AppState.raw_ecg_samples()` y `AppState.raw_ecg_timestamps()`, incluso después de STOP. Se reemplazan al iniciar una nueva sesión y aún no se guardan a disco.
- RUN inicia la fuente física previamente seleccionada en escritorio; PAUSE acumula temporalmente las tramas serial recibidas y RESUME las confirma en orden; STOP cierra el puerto y mantiene la captura. La UI dispone además de `INICIAR DEMO` como ruta inequívoca y separada.
- Se muestran estado COM, sensor/electrodos, adquisición, origen, muestras, tramas malformadas y saltos de secuencia cuando el firmware envía secuencia. Una apertura COM correcta no demuestra que AD8232/electrodos funcionen.
- Flet Studio/Web no puede acceder a puertos COM; allí se puede validar el flujo simulado. La prueba física exige una ejecución de escritorio Windows.

## Fase 8 · QRS, RR, BPM y calidad experimental

- `src/signal_processing/` contiene filtros streaming, detector Pan–Tompkins-style, tracker RR/BPM y evaluación determinista de calidad; no se añadió NumPy/SciPy para mantener compatibilidad del núcleo con Pyodide. La ventana inicial es 10 s/2500 muestras; el detector conserva estado entre lotes de 10 muestras y permite 5/10/15/20 s en ECG Avanzado.
- Monitor y ECG Avanzado presentan ECG original, ECG filtrado 5–15 Hz y marcadores R localizados en la señal filtrada. El filtrado sólo alimenta el análisis/gráfica procesada, no altera la captura raw. Se muestran índice/tiempo de muestra, QRS acumulados, RR instantáneo/promedio/desviación, BPM instantáneo y promedio móvil de BPM por RR válido, retardo nominal del algoritmo y calidad.
- BPM sólo aparece tras dos ondas R válidas. RR se calcula por diferencia de índices / 250 Hz; BPM instantáneo=60/último RR, promedio=media móvil de hasta ocho BPM por intervalo. Intervalos fuera del rango experimental 0.25–2 s y atípicos recientes se excluyen. La calidad usa lead-off informado por firmware, suficiencia, saturación, variación de línea base, variación rápida y QRS reciente.
- El estado muestra modo físico frente a MODO DEMOSTRACIÓN. La UI no crea BPM falsos ni reporta éxito del hardware; los resultados son académicos y no diagnósticos. Ver `src/signal_processing/README.md` para diseño, umbrales y limitaciones.

### Pruebas de Fase 8

`tests/test_phase8_processing.py` agrega señal sintética reproducible con anotaciones R, ruido y amplitud variable; valida detección por lotes, RR/BPM conocidos, línea plana, saltos de índices, calidad, integración adquisición→estado y RUN/PAUSE/RESUME/STOP de la demo. Suite prevista desde la raíz: `python -m unittest discover -s tests -v`. La suite está escrita; no se declara ejecutada sin una consola de pruebas disponible.

**Limitaciones abiertas:** no se probó físicamente Mega 2560/AD8232; no se ejecutó MIT-BIH ni se afirma precisión/validez clínica. El formato serial legacy no incluye secuencia para contar pérdidas individuales; lead-off sólo se conoce si el firmware emite esa bandera. Los umbrales están expresados en ADC no calibrado, la detección de T/recuperación omitida es heurística y la persistencia/exportación ECG sigue pendiente.

## Fase 9 · espectro de magnitud y fase

La Fase 9 preserva los adjuntos `FILTROS_CONV.py`, `DFT_ECG.py` y `actualizarFFT()` en `docs/reference_sources/` y expone rutas compatibles en `src/FILTROS_CONV.py` y `src/DFT_ECG.py`. Los algoritmos únicos viven en `src/signal_processing/filters_conv.py`, `spectrum.py` y `spectral_service.py`; se corrigió la asignación FIR que dejaba `y` sin definir. La DFT sigue siendo manual; la variante async sólo cede el loop entre bins.

La vista ECG Avanzado integra tabs temporal, Magnitud y Fase con `flet-charts`. Se procesa una ventana contigua de 250 muestras cada segundo (Fs=250 Hz, ventana=1 s, NFFT=250, Δf=1 Hz, Nyquist=125 Hz); la visualización se limita a 0–40 Hz. Se muestran regiones orientativas, magnitud relativa normalizada, fase desenvolvida en bins por encima del umbral del 5%, dominante y BPM validado de Fase 8. La comparación auxiliar `calcular_fc()` puede no estar disponible en una ventana de 1 s; no genera BPM ficticio.

La cadena Fase 9 aplica mediana-3 y FIR `[0.05, 0.15, 0.60, 0.15, 0.05]` a una copia de los datos originales porque el servicio de Fase 7 no entrega un `filtered_data` mediana/FIR. No modifica la captura raw ni vuelve a filtrar en cascada la salida 5–15 Hz de Fase 8. La DFT manual usa 62,500 términos complejos por ventana y cede control asíncronamente. Las muestras se conservan aunque, por carga de cálculo, se coalesce una ventana espectral atrasada a la más reciente. Ver `src/signal_processing/PHASE9.md` para la auditoría, ecuaciones, pruebas y limitaciones.

### Pruebas de Fase 9

`tests/test_phase9_spectrum.py` cubre ecuación DFT, comparación opcional con `numpy.fft.fft`, senoidales, DC, ruido, Hamming, alineación R, normalización, fase/umbral, ventanas incompletas, señal plana, filtros manuales y análisis cooperativo. NumPy sólo se necesita para la comparación de referencia opcional; no se agrega como dependencia de la aplicación. La ejecución del conjunto no se afirma; consultar documentación de pruebas.

### Pruebas automáticas de Fase 7

Ejecuta desde la raíz del proyecto `python -m unittest discover -s tests -v`. `tests/test_acquisition_service.py` cubre señal simulada, retención raw, cadencia objetivo, estados RUN/PAUSE/RESUME/STOP y secuencias; `tests/test_arduino_protocol.py` cubre el parser. No son pruebas de hardware ni una garantía de tiempo real estricto.

### Prueba física: Windows + Arduino Mega 2560 + AD8232

1. Conectar OUT del AD8232 a A0 del Mega, LO+ a pin 10 y LO− a pin 11 (o ajustar firmware), VCC/GND de acuerdo con el módulo y el nivel lógico; conectar el Arduino por USB. No conectar electrodos puestos en una persona mientras se usa USB/equipo no aislado. Para cualquier uso humano se requiere diseño médico aislado y supervisión especializada: este prototipo no es dispositivo médico.
2. Cargar firmware que lea el ADC a 250 Hz y emita una línea ASCII por muestra a 115200 baudios. Formatos aceptados: `valor,lead_off,reservado` (secuencia no disponible) o `ECG,secuencia,valor,lead_off` (secuencia entera ascendente, valor 0–1023, lead_off 0/1). Mantener el ritmo con temporización del firmware; el monitor no sintetiza lecturas físicas.
3. Cerrar el Monitor Serial del IDE para liberar el COM. Ejecutar la app nativamente en Windows, abrir Conexión sensor, actualizar puertos, elegir el COM y conectar. Confirmar valores, contador y cambios de estado; RUN/PAUSE/RESUME/STOP están disponibles también desde Monitor ECG. Si la secuencia reporta huecos, revisar firmware/USB/baudios.
4. La app muestra explícitamente `AD8232 · SERIAL FÍSICO`; solo una prueba real puede confirmar el funcionamiento eléctrico y del sensor. Flet Studio/Web solo permite probar MODO DEMOSTRACIÓN.

**Pendiente:** validación física en equipo real, ECG durable/exportable e historial, calibración/unidades mV, detección de latencia/overflow a nivel firmware/driver, evaluación de seguridad eléctrica y validación clínica. El gráfico actual presenta códigos ADC no calibrados.

## Accesos de demostración

- Administrador: `admin` / `admin123`
- Usuario: `usuario` / `usuario123`
- Código visual de alta de administrador: `UAA-ADMIN-DEMO`

Los hashes usan temporalmente SHA-256 por compatibilidad con Pyodide. **Esto no equivale a almacenamiento seguro de contraseñas y no debe usarse en producción.** La migración a Argon2 debe acompañarse de ejecución local y una política de migración de credenciales.

## Rutas

`/` Login · `/register` Registro · `/user` Dashboard Usuario · `/admin` Dashboard Administrador · `/patients` Gestión de Pacientes · `/sensor` Conexión Sensor · `/monitor` Monitor ECG · `/advanced` ECG Avanzado · `/history` Historial · `/mqtt` Configuración MQTT · `/settings` Configuración General.

## Dependencias de esta fase

`requirements.txt` incluye Flet, `flet-charts` para las gráficas Flet y `pyserial` para conexión serial en escritorio. Los núcleos de Fases 8–9 usan Python estándar (sin dependencia obligatoria NumPy/SciPy); SciPy se usa opcionalmente para el detector auxiliar `find_peaks` cuando está instalado.
