# Artefactos de Clasificación NLP (`models`)

Este directorio contiene una copia en la raíz del proyecto de los modelos ligeros de **Procesamiento de Lenguaje Natural (NLP)** entrenados con `scikit-learn` y serializados con `joblib`.

---

## Contenido

| Archivo | Modelo | Uso en la Plataforma |
|---|---|---|
| `tfidf_vectorizer.joblib` | `TfidfVectorizer` | Vectorización de letras musicales generadas por IA. |
| `logistic_regression_genre.joblib` | `LogisticRegression` | Inferencia rápida de género musical. |
| `svm_topic_classifier.joblib` | `LinearSVC` | Clasificación automática de la temática de cada canción. |

> [!NOTE]
> Estos mismos artefactos se encuentran en [`DWH/models/`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/models/README.md) para la ejecución autónoma del script [`DWH/ETLCancion.py`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/ETLCancion.py), y pueden regenerarse con [`DWH/entrenar_modelo.py`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/entrenar_modelo.py).

