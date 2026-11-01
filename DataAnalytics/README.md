# Data Analytics & Decision Support System (DSS) — SealMusic

Este directorio contiene los cuadernos de ciencia de datos y los reportes analíticos generados sobre el cubo **OLAP (`OLAP_Operations`)** para resolver problemas estratégicos de retención de usuarios, optimización de presupuesto de marketing y detección de anomalías de contenido (Churn).

---

## Estructura de Archivos

```text
DataAnalytics/
├── Puntos de friccion.ipynb        # Detección estadística (Z-Score) de combinaciones {Tema, Género} con alto Skip Rate
├── reporte_anomalias_olap.csv      # Salida con las 140 combinaciones {Tema, Género}, su Skip Rate, Z-Score y estatus
├── RetentionFeatures.ipynb         # Modelo de Regresión Logística para predecir retención a 24h y asignar presupuesto Ads
└── score_retencion_marketing.csv   # Catálogo de 100,000 usuarios con su Score de Retención y acción recomendada de inversión
```

---

## Modelos Analíticos Incluidos

### 1. Detección de Puntos de Fricción de Contenido (`Puntos de friccion.ipynb`)
- **Objetivo**: Identificar qué combinaciones de `{tema, genero}` provocan que los usuarios abandonen la reproducción prematuramente o den *dislike*.
- **Definición de Skip**: Se marca `es_skip = 1.0` cuando `tiempo_reproduccion < (duracion * 0.3)` o `dio_dislike = 1`.
- **Metodología**: Calcula la media y desviación estándar ($\sigma$) global del *Skip Rate* a través de los 140 segmentos y tipifica mediante **Z-Score**:
  - $Z > 2$: **Críticamente mal alineado** (alerta de fricción / churn).
  - $Z < -2$: **Alta Retención**.
  - $-2 \le Z \le 2$: **Normal**.
- **Resultado exportado**: `reporte_anomalias_olap.csv`.

### 2. Propensión de Retención y Optimización de Marketing (`RetentionFeatures.ipynb`)
- **Objetivo**: Eliminar la "ceguera de marketing" determinando qué factores demográficos y tecnológicos (`pais`, `sistema_operativo`, `dia_registro`) maximizan la retención posterior al primer día (`retencion_24h`).
- **Metodología**: Pipeline de `scikit-learn` con `OneHotEncoder` + `LogisticRegression(class_weight='balanced')` entrenado sobre 100,000 usuarios del cubo OLAP.
- **Reglas de Negocio (Presupuesto Publicitario)**:
  - `Score_Retencion > 0.7` → **INVERTIR PRESUPUESTO**
  - `Score_Retencion < 0.3` → **SUSPENDER GASTO**
  - `0.3 <= Score_Retencion <= 0.7` → **Monitorear / Neutro**
- **Resultado exportado**: `score_retencion_marketing.csv` (listo para sincronizar audiencias con Meta Ads / Google Ads).

