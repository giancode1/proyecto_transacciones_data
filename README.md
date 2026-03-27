# Análisis de Transacciones de Matrícula Online — XYZ
## Proyecto Integrador — Fundamentos de la Arquitectura de Datos

Curso: Fundamentos de Arquitectura de Datos para IA (CEDIA)
Estudiante: Giancarlo Culcay Oñate
**Universidad XYZ**

---

## Descripción del caso

La Universidad XYZ gestiona el proceso de matrícula a través de un sistema de pagos online con tarjeta de crédito. Cada período de matrícula genera alta demanda simultánea, lo que puede provocar demoras, rechazos o caídas del servicio.

Este proyecto construye una arquitectura de datos medallón **(Raw → Silver → Gold)** que integra dos fuentes para identificar picos de uso y apoyar decisiones de escalamiento de infraestructura.

---

## Preguntas del negocio respondidas

| # | Pregunta | Tabla Gold |
|---|----------|-----------|
| 1 | ¿En qué horas del día se concentra el mayor número de transacciones? | `gld_picos_horarios` |
| 2 | ¿Qué días de la semana presentan mayor carga transaccional? | `gld_carga_por_dia_semana` |
| 3 | ¿Qué períodos de matrícula (inicio, mitad, fin) generan los picos más altos? | `gld_fact_transacciones_matricula` |
| 4 | ¿Qué facultad/carrera concentra mayor volumen de transacciones? | `gld_volumen_por_carrera_facultad` |
| 5 | ¿Cuál es la tasa de aprobación vs rechazo por período? | `gld_fact_transacciones_matricula` |
| 6 | ¿Qué franjas horarias combinan alto volumen + alta tasa de rechazo? | `gld_franjas_criticas` |

---

## Fuentes de datos

| Fuente | Tipo | Registros | Descripción |
|--------|------|-----------|-------------|
| `transactions.json` | JSON | 10 000 | Feed del gateway de pagos (tarjeta de crédito) |
| `students_db_export.csv` | PostgreSQL export | ~1 027 | JOIN de students + careers + enrollments |

---

## Arquitectura de capas

```
RAW       data/raw/           → datos tal como llegan de la fuente
SILVER    data/silver/
  ├─ standardized/            → limpieza, tipado y normalización por fuente
  └─ integrated/              → JOIN transacciones + matrículas + tabla cobertura
GOLD      data/gold/          → tablas analíticas finales (.parquet + .csv)
```

---

## Estructura del proyecto

```
PROYECTO_TRANSACCIONES/
├── README.md
├── requirements.txt              ← Dependencias Python
├── setup_venv.sh                 ← Crea el entorno virtual (ejecutar una vez)
├── run_pipeline.py               ← Orquestador principal
├── docker-compose.yml            ← PostgreSQL (5440) + nginx (8080)
├── init_db/
│   └── 01_schema_seed.sql        ← Esquema inicial de la BD
├── docs/
│   ├── project_description.md    ← Descripción, modelos conceptual/lógico, capas
│   ├── prompting_evidence.md     ← Evidencia de uso de prompting (5 prompts)
│   ├── conceptual_diagram.png
│   └── logical_diagram.png
├── data/
│   ├── raw/
│   ├── silver/
│   └── gold/
├── scripts/
│   ├── utils.py
│   ├── 01_setup_database.py      ← Crea tablas y semilla en PostgreSQL
│   ├── 02_generate_raw_json.py   ← Genera RAW: transactions.json + students_db_export.csv
│   ├── 03_silver_standardized.py ← Raw → Silver/standardized
│   ├── 04_silver_integrated.py   ← Silver/std → Silver/integrated
│   ├── 05_gold_layer.py          ← Silver/integrated → Gold
│   ├── 06_load_postgres_gold.py  ← Carga tablas Gold a PostgreSQL
│   └── generate_diagrams.py      ← Genera imágenes de diagramas y screenshots
├── dashboards/
│   └── dashboard.html            ← Dashboard interactivo HTML
└── nginx/
    └── nginx.conf
```

---

## Despliegue

### Requisitos previos
- Docker Desktop instalado y en ejecución
- Python 3.9+

### Paso 1 — Instalar dependencias (solo la primera vez)

```bash
bash setup_venv.sh
```

Crea `venv/`, instala las librerías de `requirements.txt` e instala Chromium para Playwright.

### Paso 2 — Ejecutar el pipeline

```bash
python3 run_pipeline.py
```

El orquestador se encarga de todo automáticamente:
1. Verifica si los contenedores Docker están corriendo; si no, ejecuta `docker compose up -d`
2. Espera a que PostgreSQL esté listo para aceptar conexiones
3. Ejecuta los 7 scripts en orden
4. Si un script crítico (01 o 02) falla, detiene el pipeline

### Paso 3 — Ver el dashboard

Abrir en el navegador:

**http://localhost:8080**

---

## Servicios Docker

| Servicio | Contenedor | Puerto | Descripción |
|----------|-----------|--------|-------------|
| PostgreSQL 15 | `xyz_postgres` | **5440** | Base de datos académica + tablas Gold |
| nginx | `xyz_dashboard` | **8080** | Sirve el dashboard HTML + CSVs Gold |

---

## Salidas Gold

| Archivo | Responde pregunta | Descripción |
|---------|------------------|-------------|
| `gld_fact_transacciones_matricula` | 3, 5 | Tabla fact maestra (10 000 filas) |
| `gld_picos_horarios` | 1, 6 | Volumen y tasa de aprobación por hora (0–23) |
| `gld_carga_por_dia_semana` | 2 | Carga transaccional por día de la semana |
| `gld_volumen_por_carrera_facultad` | 4 | Ranking de carga por carrera y facultad |
| `gld_franjas_criticas` | 6 | Franjas de 2h con alto volumen + alta tasa de rechazo |

Todos los archivos se generan en `.parquet` y `.csv` en `data/gold/`.

---

## Documentación adicional

- [Descripción del proyecto, modelos y capas](docs/project_description.md)
- [Evidencia de prompting (5 prompts documentados)](docs/prompting_evidence.md)
- [Dashboard interactivo](dashboards/dashboard.html)
