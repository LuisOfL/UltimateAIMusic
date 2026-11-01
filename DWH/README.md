# Data Warehouse (DWH) & ETL/ELT Pipelines — SealMusic

This directory encompasses the entire data engineering architecture of **SealMusic**: SQL schemas (OLTP, Staging, Fact Constellation OLAP Cube, Data Marts, and Graph models), Python ETL pipelines, NLP classifier training routines, synthetic stress-testing data injectors (`seed`), and evolution notebooks.

---

## Directory Structure

```text
DWH/
├── SQL Schemas (DDL)
│   ├── usuarioETL.sql                           # Normalized `ubicacion` and `usuario` tables (DB: UsersETL)
│   ├── cancionETL.sql                           # Analytical `cancion` table with author and topic indices (DB: CancionETL)
│   ├── Interacciones.sql                        # Transactional `fecha`, `dispositivo`, `interacciones` tables (DB: Interacciones)
│   ├── modeloOLAP.sql                           # OLAP Constellation Schema: 6 dimensions + 4 fact tables (DB: OLAP_Operations)
│   ├── DataMarts.sql                            # 3 Materialized Views for BI and DSS (content, acquisition, simulations)
│   └── Recomendaciones.sql                      # Graph models (`Nodos` and `Aristas`) for the recommendation engine
│
├── Production ETL/ELT Pipelines (.py)
│   ├── ETLUsuarios.py                           # ETL Users (OLTP) → UsersETL with geographic Fuzzy Matching (RapidFuzz)
│   ├── ETLCancion.py                            # ETL S3 Data Lake → CancionETL with parallel text mining and NLP classifiers
│   ├── ELTOlap.py                               # ELT DSS v5.2 to OLAP cube (COPY + UNLOGGED staging + parallel dblink)
│   ├── ETLOlap_batch.py                         # Batch execution variant of the v5.2 OLAP pipeline with global error handling
│   └── entrenar_modelo.py                       # Trains and exports TF-IDF, Logistic Regression, and LinearSVC models (.joblib)
│
├── Data Seeding & Database Utilities (.py)
│   ├── mod_inserccinon.py                       # Quick DDL initialization script for the `Interacciones` DB on AWS RDS
│   ├── seed_data.py                             # Initial bulk generator: 100k users, 50k songs, and 6M+ interactions
│   ├── seed_data2.py                            # Incremental data injector (Phase 2): +1,000,000 interactions with statistical shifts
│   └── test_telemetria.py                       # Verification script checking row counts and recent telemetry in `Interacciones`
│
├── Local NLP Models
│   └── models/                                  # Exported .joblib artifacts (TF-IDF, genre, and topic) consumed by ETLCancion.py
│
└── Development & Research Notebooks (.ipynb)
    ├── 01_Prototipo_Migracion_Usuarios.ipynb    # Initial prototype for user migration and age bracket calculations
    ├── 02_ETL_Usuarios_FuzzyMatching.ipynb      # Step-by-step development of geographic normalization with pycountry and RapidFuzz
    ├── 03_ETL_Usuarios_PySpark.ipynb            # Distributed scaling experiment for user ETL using PySpark and UDFs
    ├── 04_ETL_Canciones_NLP.ipynb               # Parallel S3 downloading and NLP/SVM lyric classification experiments
    ├── 05_ETL_OLAP_Incremental_dblink.ipynb     # Incremental OLAP cube loading via temporary tables and dblink
    └── InsertarDatos.ipynb                      # Ultra-optimized v4 OLAP pipeline notebook (COPY + UNLOGGED + lock eviction)
```

---

## Data Pipeline Architecture

```mermaid
flowchart LR
    subgraph OLTP["Transactional Layer (OLTP / S3)"]
        U_RAW[("RDS: Users\n(usuarios)")]
        S3_DL[("S3 Data Lake\n(option_one.csv + lyrics .txt)")]
        INT_RAW[("RDS: Interacciones\n(fecha, dispositivo, interacciones)")]
    end

    subgraph STG["Standardized Staging Layer"]
        U_ETL[("RDS: UsersETL\n(ubicacion, usuario)")]
        C_ETL[("RDS: CancionETL\n(cancion)")]
    end

    subgraph OLAP["Data Warehouse (RDS: OLAP_Operations)"]
        DIMS["Dimensions:\ndim_ubicacion, dim_usuario,\ndim_cancion, dim_dispositivo,\ndim_fecha_hora, dim_escenario"]
        FACTS["Fact Tables:\nhechos_interacciones,\nhechos_adquisicion,\nhechos_simulaciones,\nhechos_data_quality"]
        DM["Data Marts (Materialized Views):\ndm_rendimiento_contenido,\ndm_adquisicion_usuarios,\ndm_simulaciones_estrategicas"]
    end

    U_RAW -->|ETLUsuarios.py| U_ETL
    S3_DL -->|ETLCancion.py| C_ETL
    U_ETL -->|ELTOlap.py| DIMS
    C_ETL -->|ELTOlap.py| DIMS
    INT_RAW -->|ELTOlap.py| DIMS
    DIMS --> FACTS
    INT_RAW -->|COPY + Staging UNLOGGED| FACTS
    FACTS --> DM
```

---

## Recommended Execution Order

1. **Create SQL Schemas in RDS**:
   Execute [`usuarioETL.sql`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/usuarioETL.sql), [`cancionETL.sql`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/cancionETL.sql), [`Interacciones.sql`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/Interacciones.sql) (or `python mod_inserccinon.py`), and [`modeloOLAP.sql`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/modeloOLAP.sql).
2. **Train & Prepare Local NLP Models**:
   ```bash
   python entrenar_modelo.py
   ```
3. **Execute Domain ETLs (Staging)**:
   ```bash
   python ETLUsuarios.py
   python ETLCancion.py
   ```
4. **(Optional) Seed Synthetic Stress-Testing Data**:
   ```bash
   python seed_data.py
   python seed_data2.py
   ```
5. **Populate the OLAP Cube & DSS Simulations**:
   ```bash
   python ELTOlap.py
   ```
6. **Create or Refresh Data Marts**:
   Execute [`DataMarts.sql`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/DataMarts.sql) against `OLAP_Operations`.
