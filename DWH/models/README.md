# Modelos NLP Locales del Data Warehouse (`DWH/models`)

Esta carpeta almacena los artefactos serializados con `joblib` (scikit-learn) que utiliza [`ETLCancion.py`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/ETLCancion.py) durante la fase de transformación para etiquetar automáticamente las canciones del Data Lake antes de insertarlas en `CancionETL`.

---

## Artefactos Incluidos

| Archivo | Algoritmo | Propósito |
|---|---|---|
| `tfidf_vectorizer.joblib` | `TfidfVectorizer` | Transforma el texto plano de las letras generadas en vectores numéricos TF-IDF. |
| `logistic_regression_genre.joblib` | `LogisticRegression` | Clasificador supervisado de género musical a partir de la matriz TF-IDF. |
| `svm_topic_classifier.joblib` | `LinearSVC` | Clasificador de máquinas de soporte vectorial (SVM lineal) para predecir el tema predominante de la letra. |

---

## Regeneración de los Modelos

Para reentrenar o regenerar estos archivos localmente con la versión activa de `scikit-learn` en tu entorno, ejecuta desde la carpeta `DWH/`:

```bash
python entrenar_modelo.py
```

