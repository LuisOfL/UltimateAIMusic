# Generative AI & Audio Models Laboratory (`modelosML`)

This directory contains research, experimentation, and validation notebooks for the **Generative Artificial Intelligence and Audio Signal Processing** pipeline prior to its production packaging in `backend/`. It also includes sample test audio tracks and reference PDF study materials.

---

## File Structure

```text
modelosML/
├── Research & Experimentation Notebooks (.ipynb)
│   ├── 01_Pipeline_Completo_S3_Bedrock_XTTS.ipynb   # Complete pipeline integrated with AWS S3, Demucs, Whisper, Bedrock, and XTTS v2
│   ├── 02_Pipeline_Sincronizacion_Whisper.ipynb     # Audio alignment tuning (millisecond overlays) between Whisper and XTTS segments
│   └── 03_Exploracion_Componentes_IA.ipynb          # Step-by-step unit tests for pdfplumber, Demucs, Whisper, and Bedrock prompts
│
├── Test Inputs & Outputs
│   ├── transformers_teoria.pdf                      # Academic sample PDF document ("Transformer Neural Networks")
│   ├── example.mp3                                  # Reference music track #1
│   ├── example2.mp3                                 # Reference music track #2
│   ├── example3.mp3                                 # Reference music track #3
│   ├── rap_final.mp3                                # Sample educational song synthesized and mixed by the pipeline
│   └── separated/htdemucs/example2/no_vocals.mp3    # Sample instrumental stem separated with the Hybrid Transformer Demucs model
```

---

## Technologies Evaluated in this Laboratory

1. **Document Text Extraction (`pdfplumber`)**: Clean text extraction from technical PDF documents.
2. **Music Source Separation (`Demucs - htdemucs`)**: Two-stem isolation (`vocals` and `no_vocals`) and MP3 conversion with `ffmpeg`.
3. **Automatic Speech Recognition (`OpenAI Whisper`)**: Metric structure and per-line timestamp extraction (`start`, `end`).
4. **LLM Lyrics Generation (`AWS Bedrock - Gemma 3 12B IT`)**: Prompt engineering with strict anti-hallucination constraints to generate lyrics strictly grounded in the source PDF.
5. **Zero-Shot Voice Cloning (`Coqui TTS - XTTS v2`) and Mixing (`pydub`)**: Multilingual voice synthesis based on reference vocals, mixed with instrumental gain attenuation (`-8 dB`) and vocal boost (`+5 dB`).
