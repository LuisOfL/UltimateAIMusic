# Data Analytics & Decision Support System (DSS) — SealMusic

This directory contains data science notebooks and analytical reports generated on the **OLAP Cube (`OLAP_Operations`)** to solve strategic challenges in user retention, marketing budget allocation, and content friction/churn detection.

---

## File Structure

```text
DataAnalytics/
├── Puntos de friccion.ipynb        # Statistical detection (Z-Score) of {Topic, Genre} pairs with high Skip Rates
├── reporte_anomalias_olap.csv      # Output file covering 140 {Topic, Genre} segments, Skip Rate, Z-Score, and status
├── RetentionFeatures.ipynb         # Logistic Regression model predicting 24-hour retention for ad spend optimization
└── score_retencion_marketing.csv   # Catalog of 100,000 users with Retention Scores and investment recommendations
```

---

## Included Analytical Models

### 1. Content Friction Point Detection (`Puntos de friccion.ipynb`)
- **Objective**: Identify which `{topic, genre}` combinations cause users to abandon playback prematurely or register a *dislike*.
- **Skip Definition**: Flagged as `es_skip = 1.0` when `tiempo_reproduccion < (duracion * 0.3)` or `dio_dislike = 1`.
- **Methodology**: Computes the global mean and standard deviation ($\sigma$) of the *Skip Rate* across 140 segments and standardizes with **Z-Scores**:
  - $Z > 2$: **Critically misaligned** (friction / churn alert).
  - $Z < -2$: **High Retention** (viral / optimal engagement).
  - $-2 \le Z \le 2$: **Normal**.
- **Exported Output**: `reporte_anomalias_olap.csv`.

### 2. Retention Propensity & Marketing Optimization (`RetentionFeatures.ipynb`)
- **Objective**: Eliminate marketing blindness by determining which demographic and technological factors (`country`, `operating_system`, `registration_day`) maximize Day-1 retention (`retencion_24h`).
- **Methodology**: A `scikit-learn` pipeline with `OneHotEncoder` + `LogisticRegression(class_weight='balanced')` trained on 100,000 users from the OLAP cube.
- **Business Rules (Ad Budget Allocation)**:
  - `Score_Retencion > 0.7` → **INVEST BUDGET** (high propensity to retain).
  - `Score_Retencion < 0.3` → **SUSPEND SPEND** (low conversion/retention).
  - `0.3 <= Score_Retencion <= 0.7` → **Monitor / Neutral**.
- **Exported Output**: `score_retencion_marketing.csv` (ready for custom audience synchronization with Meta Ads and Google Ads).
