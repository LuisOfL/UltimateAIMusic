# Laboratorio de Modelos de IA Generativa y Audio (`modelosML`)

Este directorio contiene los cuadernos de investigación, experimentación y validación del pipeline de **Inteligencia Artificial Generativa y Procesamiento de Señales de Audio** antes de su empaquetado productivo en `backend/`. También incluye pistas de audio de prueba y documentos PDF de referencia.

---

## Estructura de Archivos

```text
modelosML/
├── Cuadernos de Experimentación (.ipynb)
│   ├── 01_Pipeline_Completo_S3_Bedrock_XTTS.ipynb   # Pipeline completo integrado con AWS S3, Demucs, Whisper, Bedrock y XTTS v2
│   ├── 02_Pipeline_Sincronizacion_Whisper.ipynb     # Ajuste del alineamiento temporal (overlay en ms) entre segmentos de Whisper y XTTS
│   └── 03_Exploracion_Componentes_IA.ipynb          # Pruebas unitarias paso a paso de pdfplumber, Demucs, Whisper y prompts de Bedrock
│
├── Insumos y Resultados de Prueba
│   ├── transformers_teoria.pdf                      # Documento académico de prueba ("Redes Neuronales Transformers")
│   ├── example.mp3                                  # Pista musical de referencia #1
│   ├── example2.mp3                                 # Pista musical de referencia #2
│   ├── example3.mp3                                 # Pista musical de referencia #3
│   ├── rap_final.mp3                                # Ejemplo de canción educativa generada y mezclada por el pipeline
│   └── separated/htdemucs/example2/no_vocals.mp3    # Muestra de pista instrumental separada con el modelo Hybrid Transformer Demucs
```

---

## Tecnologías Evaluadas en este Laboratorio

1. **Extracción Documental (`pdfplumber`)**: Lectura limpia de documentos técnicos en PDF.
2. **Separación de Fuentes Musicales (`Demucs - htdemucs`)**: Aislamiento en dos stems (`vocals` y `no_vocals`) y codificación a MP3 con `ffmpeg`.
3. **Reconocimiento Automático del Habla (`OpenAI Whisper`)**: Extracción de la estructura métrica y marcas de tiempo (`start`, `end`) por verso.
4. **Generación de Letras con LLM (`AWS Bedrock - Gemma 3 12B IT`)**: Diseño de prompts con mitigación de alucinaciones para redactar letras educativas ceñidas exclusivamente al PDF.
5. **Clonación de Voz Zero-Shot (`Coqui TTS - XTTS v2`) y Mezcla (`pydub`)**: Síntesis vocal multilingüe con la voz de referencia y superposición sincronizada con atenuación de ganancia instrumental (`-8 dB`) y realce vocal (`+5 dB`).

