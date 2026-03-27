"""
02_generate_raw_json.py
-----------------------
Genera los datos RAW del proyecto:
  1. transactions.json   — Simula el feed del gateway de pagos con ~2000 transacciones
  2. students_db_export.csv — Exporta desde PostgreSQL el JOIN de students+careers+enrollments

Fuentes:
  - JSON  : generado sinteticamente (simula API del gateway de tarjetas)
  - DB    : snapshot exportado de PostgreSQL (fuente academica)
"""

import os
import sys
import json
import random
import psycopg2
import pandas as pd
from datetime import datetime, timedelta
from utils import get_logger

logger = get_logger("02_generate_raw_json")

_DB_HOST = os.environ.get("DB_HOST", "localhost")
_DB_PORT = os.environ.get("DB_PORT", "5440")
DATABASE_URL = f"postgresql://xyz_admin:1234@{_DB_HOST}:{_DB_PORT}/proyecto_transacciones_data"

RAW_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
os.makedirs(RAW_DIR, exist_ok=True)

# ==============================================================================
# PARTE 1 — GENERAR transactions.json (Gateway de pagos)
# ==============================================================================
logger.info(">>> GENERANDO transactions.json <<<")

random.seed(2024)

CARD_TYPES   = ["Visa", "Mastercard", "Diners", "AmericanExpress"]
STATUSES     = ["approved", "approved", "approved", "declined", "declined"]  # ~60% approved
DEVICE_TYPES = ["desktop", "mobile", "tablet"]
IP_COUNTRIES = ["EC", "EC", "EC", "EC", "PE", "CO"]  # mayoria Ecuador

# Periodos de matricula con sus ventanas de fechas
# Cada periodo dura ~3 semanas con picos al inicio
PERIOD_WINDOWS = [
    # (label, start_date, end_date, weight)
    ("Inicio-2024", datetime(2024, 2,  5), datetime(2024, 2, 23), 0.30),
    ("Mitad-2024",  datetime(2024, 7, 15), datetime(2024, 8,  2), 0.25),
    ("Fin-2024",    datetime(2024, 11, 4), datetime(2024, 11,22), 0.20),
    ("Inicio-2023", datetime(2023, 2,  6), datetime(2023, 2, 24), 0.15),
    ("Mitad-2023",  datetime(2023, 7, 17), datetime(2023, 8,  4), 0.10),
]

# Pesos de hora del dia: simular picos en 8-10 AM y 2-4 PM y 7-9 PM
HOUR_WEIGHTS = [
    0.5, 0.3, 0.2, 0.2, 0.3, 0.5,   # 0-5
    1.5, 3.0, 5.0, 6.5, 5.5, 4.0,   # 6-11
    3.5, 3.0, 5.5, 6.0, 5.0, 4.0,   # 12-17
    3.5, 5.5, 6.0, 4.5, 2.0, 1.0,   # 18-23
]
HOURS = list(range(24))


def weighted_hour():
    return random.choices(HOURS, weights=HOUR_WEIGHTS, k=1)[0]


def random_timestamp(start: datetime, end: datetime) -> str:
    delta = (end - start).total_seconds()
    rand_seconds = random.randint(0, int(delta))
    ts = start + timedelta(seconds=rand_seconds)
    # Reemplazar hora con distribucion realista
    ts = ts.replace(hour=weighted_hour(), minute=random.randint(0, 59), second=random.randint(0, 59))
    return ts.strftime("%Y-%m-%dT%H:%M:%S")


N_TRANSACTIONS = 10000
period_labels  = [pw[0] for pw in PERIOD_WINDOWS]
period_weights = [pw[3] for pw in PERIOD_WINDOWS]

transactions = []
for i in range(1, N_TRANSACTIONS + 1):
    # Seleccionar periodo
    p_idx = random.choices(range(len(PERIOD_WINDOWS)), weights=period_weights, k=1)[0]
    _, p_start, p_end, _ = PERIOD_WINDOWS[p_idx]
    period_label = period_labels[p_idx]

    student_id = random.randint(1, 300)
    card_type  = random.choice(CARD_TYPES)
    status     = random.choice(STATUSES)
    amount     = round(random.uniform(250, 700), 2)

    # Tarjetas Diners/AmericanExpress tienen mas rechazos
    if card_type in ("Diners", "AmericanExpress") and random.random() < 0.15:
        status = "declined"

    tx = {
        "transaction_id": f"TXN-{i:05d}",
        "student_id":     student_id,
        "timestamp":      random_timestamp(p_start, p_end),
        "amount":         amount,
        "card_type":      card_type,
        "status":         status,
        "ip_country":     random.choice(IP_COUNTRIES),
        "device_type":    random.choice(DEVICE_TYPES),
        "enrollment_period": period_label,
    }
    transactions.append(tx)

out_json = os.path.join(RAW_DIR, "transactions.json")
with open(out_json, "w", encoding="utf-8") as f:
    json.dump({"source": "XYZ Payment Gateway", "generated_at": datetime.now().isoformat(),
               "total_records": len(transactions), "transactions": transactions}, f,
              ensure_ascii=False, indent=2)

logger.info(f"transactions.json generado: {len(transactions)} transacciones → {out_json}")


# ==============================================================================
# PARTE 2 — EXPORTAR students_db_export.csv desde PostgreSQL
# ==============================================================================
logger.info(">>> EXPORTANDO students_db_export.csv desde PostgreSQL <<<")

SQL_EXPORT = """
SELECT
    s.student_id,
    s.name        AS student_name,
    c.career_id,
    c.career_name,
    c.faculty_name,
    e.enrollment_id,
    e.period,
    e.year,
    e.fee_amount
FROM students s
JOIN careers    c ON s.career_id    = c.career_id
JOIN enrollments e ON s.student_id = e.student_id
ORDER BY s.student_id, e.year, e.period;
"""

try:
    conn = psycopg2.connect(DATABASE_URL)
    df_export = pd.read_sql_query(SQL_EXPORT, conn)
    conn.close()

    out_csv = os.path.join(RAW_DIR, "students_db_export.csv")
    df_export.to_csv(out_csv, index=False, encoding="utf-8")
    logger.info(f"students_db_export.csv exportado: {len(df_export)} filas → {out_csv}")
    logger.info(f"Ejemplo:\n{df_export.head(3)}")

except Exception as e:
    logger.error(f"Error exportando desde PostgreSQL: {e}")
    logger.error("Asegurate de haber ejecutado 01_setup_database.py primero.")
    sys.exit(1)

logger.info(">>> DATOS RAW GENERADOS EXITOSAMENTE <<<")
