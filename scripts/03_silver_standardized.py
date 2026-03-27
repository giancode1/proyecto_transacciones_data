"""
03_silver_standardized.py
-------------------------
Capa Silver — Standardized
Transforma las fuentes RAW a formatos limpios, tipados y estandarizados.

Entradas:
  data/raw/transactions.json
  data/raw/students_db_export.csv

Salidas:
  data/silver/standardized/std_transactions.parquet
  data/silver/standardized/std_students_enrollments.parquet
"""

import os
import sys
import pandas as pd
from datetime import datetime, timezone
from utils import get_logger, safe_read_json, safe_read_csv

logger = get_logger("03_silver_standardized")

BASE_DIR = os.path.join(os.path.dirname(__file__), "..")
RAW_DIR  = os.path.join(BASE_DIR, "data", "raw")
STD_DIR  = os.path.join(BASE_DIR, "data", "silver", "standardized")
os.makedirs(STD_DIR, exist_ok=True)

TIMESTAMP_UTC = datetime.now(timezone.utc).isoformat()

logger.info(">>> INICIANDO CAPA SILVER — STANDARDIZED <<<")

# ==============================================================================
# 1. ESTANDARIZAR TRANSACCIONES (JSON → Parquet)
# Granularidad: una fila = una transaccion del gateway de pagos
# ==============================================================================
logger.info("\n1. Estandarizando transactions.json...")

raw_json = os.path.join(RAW_DIR, "transactions.json")
records  = safe_read_json(raw_json, logger)

if records is None:
    logger.error("No se pudo leer transactions.json. Abortando.")
    sys.exit(1)

df_tx = pd.DataFrame(records)

# --- Renombrado a snake_case (ya estan en snake_case, verificar)
expected_cols = ["transaction_id", "student_id", "timestamp", "amount",
                 "card_type", "status", "ip_country",
                 "device_type", "enrollment_period"]
missing = [c for c in expected_cols if c not in df_tx.columns]
if missing:
    logger.warning(f"Columnas faltantes en JSON: {missing}")

# --- Conversion de tipos
df_tx["timestamp"]    = pd.to_datetime(df_tx["timestamp"], errors="coerce")
df_tx["amount"]       = pd.to_numeric(df_tx["amount"], errors="coerce")
df_tx["student_id"]   = pd.to_numeric(df_tx["student_id"], errors="coerce").astype("Int64")

# --- Normalizacion de texto
df_tx["card_type"]    = df_tx["card_type"].str.strip().str.title()
df_tx["status"]       = df_tx["status"].str.strip().str.lower()
df_tx["device_type"]  = df_tx["device_type"].str.strip().str.lower()
df_tx["ip_country"]   = df_tx["ip_country"].str.strip().str.upper()
df_tx["enrollment_period"] = df_tx["enrollment_period"].str.strip()

# --- Eliminar duplicados por transaction_id
antes = len(df_tx)
df_tx = df_tx.drop_duplicates(subset=["transaction_id"])
logger.info(f"  Duplicados eliminados: {antes - len(df_tx)}")

# --- Manejo de nulos
nulos_antes = df_tx.isnull().sum().sum()
df_tx["ip_country"]  = df_tx["ip_country"].fillna("DESCONOCIDO")
df_tx["device_type"] = df_tx["device_type"].fillna("desconocido")
df_tx["card_type"]   = df_tx["card_type"].fillna("Desconocida")
logger.info(f"  Nulos antes de limpieza: {nulos_antes} | Nulos criticos: {df_tx[['transaction_id','student_id','timestamp','amount','status']].isnull().sum().sum()}")

# --- Columnas derivadas utiles para analisis temporal
df_tx["hora_dia"]        = df_tx["timestamp"].dt.hour
df_tx["dia_semana"]      = df_tx["timestamp"].dt.day_name()
df_tx["dia_semana_num"]  = df_tx["timestamp"].dt.dayofweek  # 0=lunes
df_tx["fecha"]           = df_tx["timestamp"].dt.date
df_tx["anio"]            = df_tx["timestamp"].dt.year
df_tx["mes"]             = df_tx["timestamp"].dt.month

# --- Flag binario de aprobacion
df_tx["is_approved"] = (df_tx["status"] == "approved").astype(int)

# --- Metadatos
df_tx["fecha_procesamiento_utc"] = TIMESTAMP_UTC

# --- Validacion de rangos
tx_invalidas = df_tx[df_tx["amount"] <= 0]
if len(tx_invalidas) > 0:
    logger.warning(f"  {len(tx_invalidas)} transacciones con monto <= 0. Se mantienen con advertencia.")

logger.info(f"  Total transacciones estandarizadas: {len(df_tx)}")
logger.info(f"  Distribucion de status:\n{df_tx['status'].value_counts().to_string()}")
logger.info(f"  Distribucion por tipo de tarjeta:\n{df_tx['card_type'].value_counts().to_string()}")

out_tx = os.path.join(STD_DIR, "std_transactions.parquet")
df_tx.to_parquet(out_tx, index=False)
logger.info(f"  Guardado: {out_tx}")


# ==============================================================================
# 2. ESTANDARIZAR ESTUDIANTES + MATRICULAS (CSV → Parquet)
# Granularidad: una fila = una matricula de un estudiante en un periodo
# ==============================================================================
logger.info("\n2. Estandarizando students_db_export.csv...")

raw_csv = os.path.join(RAW_DIR, "students_db_export.csv")
df_stu  = safe_read_csv(raw_csv, logger=logger)

if df_stu is None:
    logger.error("No se pudo leer students_db_export.csv. Abortando.")
    sys.exit(1)

# --- Renombrado defensivo (ya en snake_case desde la exportacion SQL)
df_stu.columns = [c.strip().lower().replace(" ", "_") for c in df_stu.columns]

# --- Tipos
df_stu["student_id"]    = pd.to_numeric(df_stu["student_id"], errors="coerce").astype("Int64")
df_stu["career_id"]     = pd.to_numeric(df_stu["career_id"], errors="coerce").astype("Int64")
df_stu["enrollment_id"] = pd.to_numeric(df_stu["enrollment_id"], errors="coerce").astype("Int64")
df_stu["year"]          = pd.to_numeric(df_stu["year"], errors="coerce").astype("Int64")
df_stu["fee_amount"]    = pd.to_numeric(df_stu["fee_amount"], errors="coerce")

# --- Normalizacion de texto
df_stu["student_name"] = df_stu["student_name"].str.strip().str.title()
df_stu["career_name"]  = df_stu["career_name"].str.strip().str.title()
df_stu["faculty_name"] = df_stu["faculty_name"].str.strip().str.title()
df_stu["period"]       = df_stu["period"].str.strip().str.title()

# --- Eliminar duplicados en enrollment_id
antes = len(df_stu)
df_stu = df_stu.drop_duplicates(subset=["enrollment_id"])
logger.info(f"  Duplicados matriculas eliminados: {antes - len(df_stu)}")

# --- Nulos
nulos = df_stu.isnull().sum()
if nulos.sum() > 0:
    logger.warning(f"  Nulos detectados:\n{nulos[nulos > 0]}")
df_stu = df_stu.dropna(subset=["student_id", "career_id", "enrollment_id"])

# --- Metadatos
df_stu["fecha_procesamiento_utc"] = TIMESTAMP_UTC

logger.info(f"  Total matriculas estandarizadas: {len(df_stu)}")
logger.info(f"  Distribucion por facultad:\n{df_stu['faculty_name'].value_counts().to_string()}")

out_stu = os.path.join(STD_DIR, "std_students_enrollments.parquet")
df_stu.to_parquet(out_stu, index=False)
logger.info(f"  Guardado: {out_stu}")

logger.info("\n>>> CAPA SILVER STANDARDIZED COMPLETADA <<<")
