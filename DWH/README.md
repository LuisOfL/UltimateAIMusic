# Data Warehouse (DWH) & Pipelines ETL — SealMusic

Este directorio concentra toda la arquitectura de ingeniería de datos de **SealMusic**: esquemas SQL (OLTP, Staging, Cubo OLAP en Constelación de Hechos, Data Marts y Grafos), pipelines ETL en Python, entrenamiento de clasificadores NLP, inyectores de datos sintéticos (`seed`) y cuadernos de evolución del pipeline.

---

## Estructura de Archivos

```text
DWH/
├── Esquemas SQL (DDL)
│   ├── usuarioETL.sql                           # Tablas normalizadas `ubicacion` y `usuario` (BD: UsersETL)
│   ├── cancionETL.sql                           # Tabla analítica `cancion` con índices por autor y tema (BD: CancionETL)
│   ├── Interacciones.sql                        # Tablas transaccionales `fecha`, `dispositivo`, `interacciones` (BD: Interacciones)
│   ├── modeloOLAP.sql                           # Modelo Constelación OLAP: 6 dimensiones + 4 tablas de hechos (BD: OLAP_Operations)
│   ├── DataMarts.sql                            # 3 Vistas Materializadas para BI y DSS (contenido, adquisición, simulaciones)
│   └── Recomendaciones.sql                      # Modelo de grafos (`Nodos` y `Aristas`) para motor de recomendación
│
├── Pipelines ETL en Producción (.py)
│   ├── ETLUsuarios.py                           # ETL Users (OLTP) → UsersETL con Fuzzy Matching geográfico (RapidFuzz)
│   ├── ETLCancion.py                            # ETL S3 Data Lake → CancionETL con minería de texto paralela y NLP
│   ├── ELTOlap.py                               # ETL DSS v5.2 hacia el cubo OLAP (COPY + staging UNLOGGED + dblink paralelo)
│   ├── ETLOlap_batch.py                         # Variante de ejecución por lotes del pipeline OLAP v5.2 con manejo global de errores
│   └── entrenar_modelo.py                       # Entrena y exporta los modelos TF-IDF, Regresión Logística y LinearSVC (.joblib)
│
├── Generación de Datos (Seeding) y Utilidades (.py)
│   ├── mod_inserccinon.py                       # Script DDL de inicialización rápida para la BD `Interacciones` en AWS RDS
│   ├── seed_data.py                             # Generador masivo inicial: 100k usuarios, 50k canciones y 6M+ interacciones
│   ├── seed_data2.py                            # Inyector incremental (Fase 2): +1,000,000 de interacciones con variación estadística
│   └── test_telemetria.py                       # Verificador rápido de conteo y últimos eventos en `Interacciones`
│
├── Modelos Locales NLP
│   └── models/                                  # Artefactos .joblib (TF-IDF, género y tema) consumidos por ETLCancion.py
│
└── Cuadernos de Desarrollo y Experimentación (.ipynb)
    ├── 01_Prototipo_Migracion_Usuarios.ipynb    # Primer prototipo de migración de usuarios y cálculo de rangos de edad
    ├── 02_ETL_Usuarios_FuzzyMatching.ipynb      # Desarrollo paso a paso de normalización geográfica con pycountry y RapidFuzz
    ├── 03_ETL_Usuarios_PySpark.ipynb            # Experimento de escalado distribuido del ETL de usuarios con PySpark y UDFs
    ├── 04_ETL_Canciones_NLP.ipynb               # Pruebas de descarga paralela desde S3 y clasificación léxica/SVM de letras
    ├── 05_ETL_OLAP_Incremental_dblink.ipynb     # Iteración incremental del cubo OLAP mediante tablas temporales y dblink
    └── InsertarDatos.ipynb                      # Cuaderno del pipeline OLAP ultra-optimizado v4 (COPY + UNLOGGED + anti-locks)
```

---

## Arquitectura del Flujo de Datos

```mermaid
flowchart LR
    subgraph OLTP["Capa Transaccional (OLTP / S3)"]
        U_RAW[("RDS: Users\n(usuarios)")]
        S3_DL[("S3 Data Lake\n(option_one.csv + letras .txt)")]
        INT_RAW[("RDS: Interacciones\n(fecha, dispositivo, interacciones)")]
    end

    subgraph STG["Capa Staging Estandarizada"]
        U_ETL[("RDS: UsersETL\n(ubicacion, usuario)")]
        C_ETL[("RDS: CancionETL\n(cancion)")]
    end

    subgraph OLAP["Data Warehouse (RDS: OLAP_Operations)"]
        DIMS["Dimensiones:\ndim_ubicacion, dim_usuario,\ndim_cancion, dim_dispositivo,\ndim_fecha_hora, dim_escenario"]
        FACTS["Tablas de Hechos:\nhechos_interacciones,\nhechos_adquisicion,\nhechos_simulaciones,\nhechos_data_quality"]
        DM["Data Marts (Vistas Materializadas):\ndm_rendimiento_contenido,\ndm_adquisicion_usuarios,\ndm_simulaciones_estrategicas"]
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

## Orden Recomendado de Ejecución

1. **Crear esquemas SQL en RDS**:
   Ejecutar [`usuarioETL.sql`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/usuarioETL.sql), [`cancionETL.sql`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/cancionETL.sql), [`Interacciones.sql`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/Interacciones.sql) (o `python mod_inserccinon.py`) y [`modeloOLAP.sql`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/modeloOLAP.sql).
2. **Preparar modelos NLP locales**:
   ```bash
   python entrenar_modelo.py
   ```
3. **Ejecutar ETLs de Dominio (Staging)**:
   ```bash
   python ETLUsuarios.py
   python ETLCancion.py
   ```
4. **(Opcional) Poblar datos sintéticos de estrés**:
   ```bash
   python seed_data.py
   python seed_data2.py
   ```
5. **Poblar el Cubo OLAP y Simulaciones DSS**:
   ```bash
   python ELTOlap.py
   ```
6. **Crear o refrescar Data Marts**:
   Ejecutar [`DataMarts.sql`](file:///c:/Users/luigu/OneDrive/Escritorio/UltimateAIMusic/DWH/DataMarts.sql) sobre `OLAP_Operations`.

