# Fase 8 · procesamiento ECG experimental

## Arquitectura

- `filters.py`: IIR biquads de segundo orden conectados en cascada: pasa-altas Butterworth de 5 Hz + pasa-bajas Butterworth de 15 Hz, Fs=250 Hz y orden total 4. El front-end añade derivada discreta de cinco puntos, elevación al cuadrado e integración móvil de 150 ms. Estado de filtros e integración persiste entre lotes.
- `qrs_detector.py`: detector Pan–Tompkins-style sin dependencias externas. Los picos de energía integrada son candidatos, no posiciones R; la localización vuelve a la señal filtrada dentro de ±80 ms. Usa inicialización de 2 s, umbral adaptativo señal/ruido, periodo refractario de 200 ms, rechazo heurístico de onda T y recuperación de candidatos omitidos. Notifica discontinuidades en índices de muestra.
- `bpm.py`: RR se calcula desde índices consecutivos / Fs. Rechaza intervalos fuera de 0.25–2 s (30–240 BPM nominales) y atípicos frente a la mediana reciente. BPM promedio = media móvil aritmética de los BPM por RR válido; no es `60 / RR promedio`. La desviación estándar reportada describe RR válidos recientes.
- `quality.py`: comprobaciones reproducibles de lead-off, cantidad de muestras, saturación ADC, cambio de medias por segmentos, variación rápida y ausencia de QRS reciente. Los umbrales son heurísticas en cuentas ADC, no calibración clínica.
- `state.py`: consume únicamente muestras nuevas de la instancia Fase 7, conserva los estados entre lotes, separa bloques alrededor de lead-off/huecos y publica resultados observables a las vistas. La adquisición retiene el ADC original y timestamps monotónicos, sin filtros aplicados en el camino de almacenamiento.

## Ventanas y latencia

Fs=250 Hz y Ts=4 ms. Ventana inicial móvil de 10 s = 2500 muestras; selección visual 5/10/15/20 s no reinicia detector ni tracker RR. Flet recibe lotes de 10 muestras (25 actualizaciones/s objetivo), el detector procesa continuamente en el hilo asíncrono ligero con Python puro. El retardo nominal mostrado se estima a partir de la integración móvil (150 ms) y confirmación de máximo; no es una medición de extremo a extremo. La onda R se retro-localiza en el tiempo de muestra original.

## Interpretación y límites

Esto es software académico experimental. No es dispositivo médico, no tiene validez clínica ni sustituye interpretación profesional. Los códigos ADC no están calibrados a mV. El algoritmo heurístico debe contrastarse y ajustarse con anotaciones ECG antes de evaluar rendimiento. No se descargó ni ejecutó MIT-BIH; no se publican sensibilidad, precisión o exactitud clínica. El modo de demostración usa señal sintética y se rotula expresamente; no se sustituye por demo cuando hay fuente física activa.

El núcleo de Fase 8 no depende de NumPy/SciPy y no modifica muestras archivadas. La Fase 9 está desacoplada en `filters_conv.py`, `spectrum.py` y `spectral_service.py`; conserva la DFT manual de referencia y su capa Flet se describe en [PHASE9.md](PHASE9.md). Lead-off depende de que el firmware transmita la bandera; el formato legacy sin secuencia no permite identificar con certeza pérdidas individuales entre tramas.
