"""
Entrenamiento y serialización de artefactos NLP locales (TF-IDF + Clasificadores de Género y Tema).

Genera los archivos `.joblib` dentro de `models/` utilizados por `ETLCancion.py`.
"""

import os

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC


def entrenar_y_guardar_modelos(output_dir: str = "models") -> None:
    """Entrena el vectorizador TF-IDF y los clasificadores de género y tema, guardándolos en disco."""
    os.makedirs(output_dir, exist_ok=True)

    textos_entrenamiento = [
        "amor corazon cantar feliz fiesta bailar",
        "tristeza soledad llorar dolor melancolia",
        "calle rima barrio beat rap improvisacion",
        "guitarra distorsion bateria rock metal grito",
    ]
    generos = ["Pop", "Balada", "Hip-Hop", "Rock"]
    temas = ["Romance", "Tristeza", "Social", "Energético"]

    # 1. Vectorizador TF-IDF
    vectorizer = TfidfVectorizer()
    X = vectorizer.fit_transform(textos_entrenamiento)
    joblib.dump(vectorizer, os.path.join(output_dir, "tfidf_vectorizer.joblib"))

    # 2. Clasificador de Género (Regresión Logística)
    genre_clf = LogisticRegression()
    genre_clf.fit(X, generos)
    joblib.dump(genre_clf, os.path.join(output_dir, "logistic_regression_genre.joblib"))

    # 3. Clasificador de Tema (SVM Lineal)
    topic_clf = LinearSVC()
    topic_clf.fit(X, temas)
    joblib.dump(topic_clf, os.path.join(output_dir, "svm_topic_classifier.joblib"))

    print(f"[ÉXITO] Artefactos .joblib generados en '{output_dir}/'. ¡Listos para el ETL!")


if __name__ == "__main__":
    entrenar_y_guardar_modelos()
