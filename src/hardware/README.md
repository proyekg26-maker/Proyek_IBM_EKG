# Hardware y adquisición serial

- `serial_manager.py`: único adaptador PySerial de escritorio; los accesos de serial se ejecutan fuera del hilo/UI asíncrono, con timeout de lectura.
- `arduino_protocol.py`: parser para `valor,lead_off,reservado` y `ECG,secuencia,valor,lead_off`.
- `ad8232.py`: representación de estado de electrodos; esto no verifica funcionamiento físico ni calibración del sensor.

Flet Studio/Web no expone los puertos COM del equipo anfitrión. La vista previa utiliza un simulador explícitamente rotulado; la prueba física requiere escritorio, Arduino y AD8232. Consulte el procedimiento de Fase 7 en el README raíz.
