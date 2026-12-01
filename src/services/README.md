# Servicios

- `acquisition_service.py`: único orquestador de adquisición, modo demo/serial, publicación en lotes, buffer de visualización y captura de muestras originales en memoria.
- `sample_buffer.py`: único buffer circular de ventana visible. La señal completa de la sesión se mantiene separada para análisis posterior.
- `patient_service.py`: reglas y operaciones de fichas de pacientes.

La adquisición serial física requiere escritorio y equipo conectado; Flet Studio/Web ofrece únicamente la señal simulada.
