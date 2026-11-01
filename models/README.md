# NLP Classification Model Artifacts (`models`)

This root directory contains copies of the lightweight **Natural Language Processing (NLP)** models trained with `scikit-learn` and serialized with `joblib`.

---

## Contents

| File | Model | Role in Platform |
|---|---|---|
| `tfidf_vectorizer.joblib` | `TfidfVectorizer` | Vectorization of AI-generated song lyrics. |
| `logistic_regression_genre.joblib` | `LogisticRegression` | Fast supervised classification of musical genres. |
| `svm_topic_classifier.joblib` | `LinearSVC` | Automatic classification of academic topics/subjects. |

> [!NOTE]
> Identical copies of these artifacts are maintained in [`DWH/models/`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/models/README.md) for direct consumption by [`DWH/ETLCancion.py`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/ETLCancion.py), and can be retrained via [`DWH/entrenar_modelo.py`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/entrenar_modelo.py).
