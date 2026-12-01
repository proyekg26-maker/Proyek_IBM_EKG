# Fase 9 · DFT manual, magnitud y fase del ECG

## Auditoría y límites de integración

- El repositorio ya contiene una única `AcquisitionService`, un `CircularBuffer` y la Fase 8 (`ECGProcessingService`, detector QRS, BPM y calidad). Fase 9 consume copias inmutables de la cola de muestras original; no crea otro lector serial ni modifica la captura ADC.
- La fase de adquisición del repositorio conserva ADC y timestamps originales, pero no expone un `filtered_data` mediana/FIR de Fase 7. Fase 8 sí calcula su pasa-banda 5–15 Hz. Para conservar la matemática de las referencias se aplica mediana-3 + FIR a una copia espectral aislada; la salida de Fase 8 no se filtra otra vez ni se altera.
- Los archivos adjuntos originales se conservaron literalmente como referencias `.py.txt` en `docs/reference_sources/`. Los módulos ejecutables son `src/signal_processing/filters_conv.py` y `spectrum.py`; `src/FILTROS_CONV.py` y `src/DFT_ECG.py` ofrecen las rutas/importaciones originales sin duplicar algoritmos.
- `actualizarFFT()` pertenecía a PyQtGraph/PyQt5. La vista Flet se implementa con el `flet-charts` que ya estaba declarado en `pyproject.toml`; no se importa PyQtGraph.

## Cálculo que se conserva

- Fs=250 Hz; NFFT=250; ventana temporal=1 s; Δf=1 Hz; Nyquist=125 Hz. Las gráficas limitan la vista a 0–40 Hz.
- Media de la ventana eliminada, Hamming simétrica de 250 muestras y `np.roll` reproducido como rotación circular equivalente. Con detección disponible se alinea al último índice R de Fase 8 dentro de la ventana; si no, queda rotulado el respaldo original de máximo de amplitud. El respaldo no se presenta como detección QRS.
- La transformada principal es la suma manual O(N²) de exponentiales complejos en `dft_ecg()`. La variante asíncrona calcula los mismos bins y cede control entre grupos para evitar congelar Flet/Pyodide.
- Magnitud unilateral original `2*abs(X)/NFFT`; fase `unwrap(angle(X))`; máscara estricta del 5%; bins positivos; recorte hasta 40 Hz; suavizado con kernel uniforme de cinco bins y normalización relativa.
- `calcular_fc()` sigue siendo auxiliar: mínimos 0.45 s entre picos y prominencia igual a la desviación estándar de la ventana. Usa SciPy `find_peaks` si existe; en Studio/Pyodide hay respaldo local de máximos con distancia/prominencia equivalentes. La tasa principal visible siempre procede del BPM validado de Fase 8. Un resultado auxiliar 0 se presenta como “BPM NO DISPONIBLE”.

## Procesamiento y pantalla

- Se solicita una ventana completa cada 250 muestras. Si llegan varios segundos mientras una DFT está pendiente, el análisis pendiente se coalesce a la ventana más reciente para proteger el hilo de interfaz; la cola de adquisición conserva todas las muestras y la ventana que se grafica identifica sus índices de inicio/fin.
- Un `asyncio` task trabaja con una tupla snapshot inmutable y cede el loop durante la DFT. El análisis se descarta cuando la ventana contiene lead-off o huecos secuenciales. No se reconstruye la DFT por cada una de las 250 muestras.
- La pantalla ECG Avanzado presenta temporal (ADC original y filtro/QRS de Fase 8), magnitud y fase en tabs; indicadores identifican banda, alineación, BPM QRS, comparar `calcular_fc`, Fs, NFFT, resolución, ventana, Nyquist, calidad del resultado y origen. Los BPM se dejan indisponibles si Fase 8 no produjo RR válido.
- Bandas visuales orientativas: Respiración 0–0.5 Hz (naranja), P-T >0.5–5 (amarillo), QRS >5–15 (verde), EMG >15–40 (rojo), curva ECG cian. Como el paso espectral es 1 Hz, la región 0–0.5 Hz sólo contiene el bin DC; no se infiere una separación fisiológica de ondas a partir de estas bandas.

## Correcciones/advertencias matemáticas

- `filtro_convulcion()` ahora asigna `y = convolucion(x, h)` y recorta el centro con el mismo FIR original `[0.05, 0.15, 0.60, 0.15, 0.05]`. La mediana conserva el kernel de 3 y el padding con ceros de `scipy.signal.medfilt`.
- Se preserva el factor 2 unilateral también en DC, igual que la fuente; por ello no es una calibración unilateral física correcta de DC. Nyquist no aparece en la mitad positiva de 125 bins usada por el código original; si se requiriera amplitud física calibrada, DC y Nyquist necesitarían tratamiento especial.
- El suavizado de cinco bins modifica la forma del espectro. La amplitud se normaliza por su máximo y no se presenta en voltios.
- Una ventana con amplitud nula genera magnitud nula y fase no disponible, no fase cero fabricada. La fase débil se omite con el umbral solicitado.
- La rotación `roll` conserva el método original y cambia fase espectral según la referencia temporal; no cambia la magnitud ideal, salvo errores numéricos.

## Pruebas

`tests/test_phase9_spectrum.py` incluye DFT manual frente a ecuación y (si NumPy está instalado) frente a `numpy.fft.fft`, senoidales de 5/10/20 Hz, resolución/Nyquist, DC, ruido, normalización, Hamming, alineación, máscara/fase, ventanas insuficientes, señal nula, FIR/manual convolution, cálculo auxiliar, servicio asíncrono y coalescencia/descartado de resultados obsoletos. `tests/test_phase8_processing.py` conserva cobertura sintética QRS/RR, adquisición por lotes, pausas y reanudación.

Las pruebas están escritas para `unittest` y no requieren descargar MIT-BIH. La comparación de NumPy se omite cuando NumPy no está instalado; la aplicación no depende de NumPy/SciPy. Esta sesión no dispone de una consola de shell para ejecutar `python -m unittest`; por tanto no se declara que el conjunto de pruebas se haya ejecutado. La verificación disponible es sintaxis/API de Flet y arranque del preview, que se reportan por separado.

## Uso y limitaciones

1. Abrir Monitor ECG y elegir MODO DEMOSTRACIÓN, o conectar el Arduino en la aplicación de escritorio. El origen físico y demo permanece diferenciado.
2. Esperar 250 muestras (aprox. 1 s nominal) y abrir ECG Avanzado → Magnitud o Fase. “ESPERANDO” hasta tener ventana completa y “PROCESANDO” mientras se calcula son estados normales.
3. Para sensor físico, usar firmware/protocolo serial compatible con la Fase 7; el preview Flet Studio/Pyodide no abre COM. Abrir el proyecto en Windows escritorio para usar COM. La conexión del puerto no prueba el AD8232 físicamente.
4. No hay comparación MIT-BIH ni validación diagnóstica. Los valores ADC no están calibrados en mV; la DFT manual tiene coste O(250²), aunque se programa cooperativamente. Las bandas son educativas, la ventana de 1 s tiene resolución limitada y `calcular_fc` no sustituye a Fase 8.
