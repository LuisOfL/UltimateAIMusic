# Local NLP Models for Data Warehouse (`DWH/models`)

This directory contains serialized `joblib` artifacts (scikit-learn) used by [`ETLCancion.py`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/ETLCancion.py) during the transformation phase to automatically label and classify songs extracted from the Data Lake before inserting them into `CancionETL`.

---

## Included Artifacts

| File | Algorithm | Purpose |
|---|---|---|
| `tfidf_vectorizer.joblib` | `TfidfVectorizer` | Transforms raw text from generated lyrics into numerical TF-IDF feature vectors. |
| `logistic_regression_genre.joblib` | `LogisticRegression` | Supervised music genre classifier trained on TF-IDF features. |
| `svm_topic_classifier.joblib` | `LinearSVC` | Linear Support Vector Machine classifier predicting the predominant academic subject/topic of the lyrics. |

---

## Retraining the Models

To retrain or regenerate these artifacts locally with your active Python/scikit-learn environment, run from the `DWH/` directory:

```bash
python entrenar_modelo.py
```
