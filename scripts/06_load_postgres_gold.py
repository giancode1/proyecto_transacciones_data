"""
06_load_postgres_gold.py
------------------------
[EXTRA] Carga las tablas Gold a PostgreSQL (base de datos local: proyecto_transacciones_data).
Crea las tablas si no existen y reemplaza los datos en cada ejecucion.

Entradas:  data/gold/gld_*.parquet
Destino:   PostgreSQL local (Docker)
"""

import os
import sys
import pandas as pd
import psycopg2
from psycopg2 import sql
from utils import get_logger, safe_read_parquet

logger = get_logger("06_load_postgres_gold")

_DB_HOST = os.environ.get("DB_HOST", "localhost")
_DB_PORT = os.environ.get("DB_PORT", "5440")
DATABASE_URL = f"postgresql://xyz_admin:1234@{_DB_HOST}:{_DB_PORT}/proyecto_transacciones_data"

BASE_DIR = os.path.join(os.path.dirname(__file__), "..")
GLD_DIR  = os.path.join(BASE_DIR, "data", "gold")

# Mapeo: nombre de tabla PostgreSQL → archivo parquet
GOLD_TABLES = {
    "gld_fact_transacciones_matricula": "gld_fact_transacciones_matricula.parquet",
    "gld_picos_horarios":               "gld_picos_horarios.parquet",
    "gld_carga_por_dia_semana":         "gld_carga_por_dia_semana.parquet",
    "gld_volumen_por_carrera_facultad": "gld_volumen_por_carrera_facultad.parquet",
    "gld_franjas_criticas":             "gld_franjas_criticas.parquet",
}

# Mapeo de tipos Pandas → PostgreSQL
def pandas_dtype_to_pg(dtype):
    if pd.api.types.is_integer_dtype(dtype):
        return "BIGINT"
    if pd.api.types.is_float_dtype(dtype):
        return "DOUBLE PRECISION"
    if pd.api.types.is_bool_dtype(dtype):
        return "BOOLEAN"
    if pd.api.types.is_datetime64_any_dtype(dtype):
        return "TIMESTAMP"
    return "TEXT"


def create_and_load(conn, table_name, df):
    """Crea (o recrea) la tabla y carga el DataFrame."""
    cur = conn.cursor()

    # Drop y recrear (REPLACE strategy)
    cur.execute(f'DROP TABLE IF EXISTS "{table_name}" CASCADE;')

    # Construir DDL dinamicamente
    col_defs = []
    for col in df.columns:
        pg_type = pandas_dtype_to_pg(df[col].dtype)
        col_defs.append(f'"{col}" {pg_type}')
    ddl = f'CREATE TABLE "{table_name}" ({", ".join(col_defs)});'
    cur.execute(ddl)

    # Insertar filas
    cols_quoted = [f'"{c}"' for c in df.columns]
    placeholders = ", ".join(["%s"] * len(df.columns))
    insert_sql = f'INSERT INTO "{table_name}" ({", ".join(cols_quoted)}) VALUES ({placeholders})'

    # Convertir tipos especiales para psycopg2
    records = []
    for row in df.itertuples(index=False):
        clean_row = []
        for val in row:
            if pd.isna(val) if not isinstance(val, str) else False:
                clean_row.append(None)
            elif hasattr(val, 'item'):  # numpy scalar
                clean_row.append(val.item())
            else:
                clean_row.append(val)
        records.append(tuple(clean_row))

    cur.executemany(insert_sql, records)
    conn.commit()
    cur.close()
    logger.info(f"  Tabla '{table_name}' cargada: {len(df)} filas")


def main():
    logger.info(">>> INICIANDO CARGA GOLD → POSTGRESQL <<<")

    conn = psycopg2.connect(DATABASE_URL)
    errores = []

    for table_name, parquet_file in GOLD_TABLES.items():
        path = os.path.join(GLD_DIR, parquet_file)
        df = safe_read_parquet(path, logger)
        if df is None:
            logger.warning(f"  Omitiendo {table_name}: archivo no encontrado.")
            errores.append(table_name)
            continue

        # Convertir columnas fecha a string para evitar problemas de tipo
        for col in df.select_dtypes(include=["datetime64[ns]", "datetime64[ns, UTC]"]).columns:
            df[col] = df[col].astype(str)
        # Convertir date objects a string
        for col in df.columns:
            if df[col].dtype == object and len(df) > 0:
                sample = df[col].dropna().iloc[0] if df[col].dropna().shape[0] > 0 else None
                import datetime
                if isinstance(sample, (datetime.date,)):
                    df[col] = df[col].astype(str)

        try:
            create_and_load(conn, table_name, df)
        except Exception as e:
            conn.rollback()
            logger.error(f"  Error cargando {table_name}: {e}")
            errores.append(table_name)

    conn.close()

    if errores:
        logger.warning(f"Tablas con errores: {errores}")
    else:
        logger.info("Todas las tablas Gold cargadas exitosamente en PostgreSQL.")

    # Verificacion rapida
    conn2 = psycopg2.connect(DATABASE_URL)
    cur2  = conn2.cursor()
    for table_name in GOLD_TABLES:
        try:
            cur2.execute(f'SELECT COUNT(*) FROM "{table_name}"')
            count = cur2.fetchone()[0]
            logger.info(f"  {table_name}: {count} filas en PostgreSQL")
        except Exception:
            pass
    cur2.close()
    conn2.close()

    logger.info(">>> CARGA GOLD COMPLETADA <<<")


if __name__ == "__main__":
    main()
