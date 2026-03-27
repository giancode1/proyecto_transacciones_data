"""
04_silver_integrated.py
-----------------------
Capa Silver — Integrated
Integra las dos fuentes estandarizadas mediante JOIN por student_id.
Genera ademas una tabla de cobertura para validar disponibilidad de datos.

Entradas:
  data/silver/standardized/std_transactions.parquet
  data/silver/standardized/std_students_enrollments.parquet

Salidas:
  data/silver/integrated/int_transacciones_con_matricula.parquet
  data/silver/integrated/int_cobertura_estudiante.parquet
"""

import os
import sys
import pandas as pd
from datetime import datetime, timezone
from utils import get_logger, safe_read_parquet

logger = get_logger("04_silver_integrated")

BASE_DIR = os.path.join(os.path.dirname(__file__), "..")
STD_DIR  = os.path.join(BASE_DIR, "data", "silver", "standardized")
INT_DIR  = os.path.join(BASE_DIR, "data", "silver", "integrated")
os.makedirs(INT_DIR, exist_ok=True)

TIMESTAMP_UTC = datetime.now(timezone.utc).isoformat()

logger.info(">>> INICIANDO CAPA SILVER — INTEGRATED <<<")

# ==============================================================================
# LECTURA DE FUENTES ESTANDARIZADAS
# ==============================================================================
df_tx  = safe_read_parquet(os.path.join(STD_DIR, "std_transactions.parquet"), logger)
df_stu = safe_read_parquet(os.path.join(STD_DIR, "std_students_enrollments.parquet"), logger)

if df_tx is None:
    logger.error("std_transactions.parquet no encontrado. Abortando.")
    sys.exit(1)
if df_stu is None:
    logger.error("std_students_enrollments.parquet no encontrado. Abortando.")
    sys.exit(1)

# ==============================================================================
# 1. TABLA INTEGRADA: TRANSACCIONES CON CONTEXTO ACADEMICO
# Granularidad: una fila = una transaccion + informacion academica del estudiante
#
# Estrategia de JOIN:
#   - LEFT JOIN de transacciones sobre matriculas por student_id
#   - Se prioriza la matricula del mismo periodo que la transaccion
#   - Si no hay coincidencia de periodo, se toma la matricula mas reciente
# ==============================================================================
logger.info("\n1. Integrando transacciones con informacion academica...")

# Extraer anio y periodo de la columna enrollment_period de transacciones
# Formato: "Inicio-2024", "Mitad-2024", "Fin-2024"
df_tx["period_tx"] = df_tx["enrollment_period"].str.split("-").str[0]
df_tx["year_tx"]   = df_tx["enrollment_period"].str.split("-").str[1].astype("Int64")

# Intentar JOIN exacto por student_id + period + year
df_tx_join = df_tx.merge(
    df_stu[["student_id", "career_id", "career_name", "faculty_name",
            "enrollment_id", "period", "year", "fee_amount"]],
    left_on=["student_id", "period_tx", "year_tx"],
    right_on=["student_id", "period", "year"],
    how="left",
    suffixes=("", "_stu")
)

# Para transacciones sin match de periodo, buscar la matricula mas reciente
sin_match = df_tx_join["enrollment_id"].isna().sum()
logger.info(f"  Transacciones sin match exacto de periodo: {sin_match}")

if sin_match > 0:
    # Tomar la matricula mas reciente por estudiante como fallback
    stu_latest = (df_stu
        .sort_values(["student_id", "year", "period"], ascending=[True, False, False])
        .drop_duplicates(subset=["student_id"], keep="first")
        [["student_id", "career_id", "career_name", "faculty_name",
          "enrollment_id", "period", "year", "fee_amount"]]
    )

    mask_sin = df_tx_join["enrollment_id"].isna()
    df_sin   = df_tx_join[mask_sin].drop(
        columns=["career_id", "career_name", "faculty_name",
                 "enrollment_id", "period", "year", "fee_amount"],
        errors="ignore"
    ).merge(stu_latest, on="student_id", how="left")

    df_con_match = df_tx_join[~mask_sin]
    df_tx_join   = pd.concat([df_con_match, df_sin], ignore_index=True)

    sin_match_final = df_tx_join["enrollment_id"].isna().sum()
    logger.info(f"  Transacciones sin match despues de fallback: {sin_match_final}")

# Reporte de cobertura del JOIN
total   = len(df_tx_join)
con_stu = df_tx_join["career_id"].notna().sum()
logger.info(f"  Transacciones con contexto academico: {con_stu}/{total} ({100*con_stu/total:.1f}%)")

df_tx_join["fecha_procesamiento_utc"] = TIMESTAMP_UTC

out_int = os.path.join(INT_DIR, "int_transacciones_con_matricula.parquet")
df_tx_join.to_parquet(out_int, index=False)
out_int_csv = out_int.replace(".parquet", ".csv")
df_tx_join.to_csv(out_int_csv, index=False, encoding="utf-8")
logger.info(f"  Guardado: {out_int} | {len(df_tx_join)} filas")


# ==============================================================================
# 2. TABLA DE COBERTURA: TODOS LOS ESTUDIANTES CON FLAGS
# Propósito: validar disponibilidad de datos en cada dominio
# (similar a la tabla de cobertura del ejemplo del profesor)
# ==============================================================================
logger.info("\n2. Generando tabla de cobertura por estudiante...")

# Base: todos los estudiantes unicos de la fuente academica
df_estudiantes_unicos = df_stu[["student_id", "student_name", "career_name", "faculty_name"]].drop_duplicates("student_id")

# IDs con transacciones
ids_con_tx = set(df_tx["student_id"].dropna().unique())

# IDs con matricula registrada
ids_con_matricula = set(df_stu["student_id"].dropna().unique())

df_cobertura = df_estudiantes_unicos.copy()
df_cobertura["tiene_transaccion"] = df_cobertura["student_id"].isin(ids_con_tx)
df_cobertura["tiene_matricula"]   = df_cobertura["student_id"].isin(ids_con_matricula)
df_cobertura["n_transacciones"]   = df_cobertura["student_id"].map(
    df_tx.groupby("student_id").size()
).fillna(0).astype(int)

df_cobertura["fecha_procesamiento_utc"] = TIMESTAMP_UTC

# Resumen de cobertura
logger.info(f"  Total estudiantes: {len(df_cobertura)}")
logger.info(f"  Con transaccion:   {df_cobertura['tiene_transaccion'].sum()}")
logger.info(f"  Con matricula:     {df_cobertura['tiene_matricula'].sum()}")
logger.info(f"  Sin transaccion:   {(~df_cobertura['tiene_transaccion']).sum()}")

out_cob = os.path.join(INT_DIR, "int_cobertura_estudiante.parquet")
df_cobertura.to_parquet(out_cob, index=False)
out_cob_csv = out_cob.replace(".parquet", ".csv")
df_cobertura.to_csv(out_cob_csv, index=False, encoding="utf-8")
logger.info(f"  Guardado: {out_cob}")

logger.info("\n>>> CAPA SILVER INTEGRATED COMPLETADA <<<")
