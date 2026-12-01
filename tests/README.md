# Pruebas

Desde la raíz del proyecto: `python -m unittest discover -s tests -v`.

- `test_arduino_protocol.py`: parser de protocolo serial.
- `test_acquisition_service.py`: adquisición simulada, muestras raw, RUN/PAUSE/RESUME/STOP, sesión y huecos de secuencia.
- `test_phase8_processing.py`: señales sintéticas con R anotadas, ruido/amplitud variable, detector por bloques, RR/BPM, línea plana, discontinuidades, calidad, integración del servicio con `AppState` y ciclo de vida de la demo.
- `test_phase9_spectrum.py`: DFT manual, comparación opcional frente a NumPy, senoidales con frecuencia conocida, DC/ruido, Hamming, alineación R, magnitud/fase, ventanas incompletas, FIR/manual convolution y servicio asíncrono por ventana.
- `test_mqtt_service.py`: configuración, topics, esquema y validación JSON, cola limitada, operaciones/callbacks MQTT con cliente de prueba; la integración real de dos clientes EMQX se omite salvo que se habilite con credenciales.

No se incluyó ni se ejecutó MIT-BIH. La prueba de ciclo de vida usa modo demo, nunca valida hardware físico. En esta sesión no hay entorno para ejecutar `unittest`, así que ejecutar el comando localmente es necesario antes de considerar los resultados empíricos verificados. NumPy no es requisito de la aplicación y sólo se usa para la prueba independiente si está instalado.
