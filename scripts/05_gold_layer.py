"""
05_gold_layer.py
----------------
Capa Gold — Vista final analitica
Genera 5 tablas de valor de negocio para responder las preguntas del proyecto.

Preguntas que responde:
  1. ¿En que horas del dia se concentra el mayor numero de transacciones?
  2. ¿Que dias de la semana presentan mayor carga transaccional?
  3. ¿Que periodos de matricula generan los picos mas altos?
  4. ¿Que facultad/carrera concentra mayor volumen en horas pico?
  5. ¿Cual es la tasa de aprobacion vs rechazo por periodo?
  6. ¿Que franjas horarias combinan alto volumen + alta tasa de rechazo?

Entradas:
  data/silver/integrated/int_transacciones_con_matricula.parquet
  data/silver/integrated/int_cobertura_estudiante.parquet

Salidas (Parquet + CSV):
  data/gold/gld_fact_transacciones_matricula
  data/gold/gld_picos_horarios
  data/gold/gld_carga_por_dia_semana
  data/gold/gld_volumen_por_carrera_facultad
  data/gold/gld_franjas_criticas
"""

import os
import sys
import pandas as pd
import numpy as np
from datetime import datetime, timezone
from utils import get_logger, safe_read_parquet

logger = get_logger("05_gold_layer")

BASE_DIR = os.path.join(os.path.dirname(__file__), "..")
INT_DIR  = os.path.join(BASE_DIR, "data", "silver", "integrated")
GLD_DIR  = os.path.join(BASE_DIR, "data", "gold")
os.makedirs(GLD_DIR, exist_ok=True)

TIMESTAMP_UTC = datetime.now(timezone.utc).isoformat()

logger.info(">>> INICIANDO CAPA GOLD <<<")

# ==============================================================================
# LECTURA DE FUENTE INTEGRADA
# ==============================================================================
df = safe_read_parquet(os.path.join(INT_DIR, "int_transacciones_con_matricula.parquet"), logger)
if df is None:
    logger.error("int_transacciones_con_matricula.parquet no encontrado. Abortando.")
    sys.exit(1)

logger.info(f"Filas en la tabla integrada: {len(df)}")


def save_gold(df_out, name):
    """Guarda un dataset Gold en Parquet y CSV."""
    df_out["fecha_procesamiento_utc"] = TIMESTAMP_UTC
    base = os.path.join(GLD_DIR, name)
    df_out.to_parquet(base + ".parquet", index=False)
    df_out.to_csv(base + ".csv", index=False, encoding="utf-8")
    logger.info(f"  Guardado: {base}.parquet | {len(df_out)} filas")


# ==============================================================================
# 1. FACT TABLE: TRANSACCIONES DE MATRICULA
# Vista maestra con todos los indicadores por transaccion.
# Permite drill-down sobre cualquier dimension.
# ==============================================================================
logger.info("\n1. Generando Fact Table de Transacciones de Matricula...")

cols_fact = [
    "transaction_id", "student_id", "timestamp", "amount", "card_type",
    "status", "is_approved", "device_type", "ip_country", "enrollment_period",
    "hora_dia", "dia_semana", "dia_semana_num", "fecha", "anio", "mes",
    "career_name", "faculty_name", "period", "year", "fee_amount"
]
cols_presentes = [c for c in cols_fact if c in df.columns]
df_fact = df[cols_presentes].copy()

save_gold(df_fact, "gld_fact_transacciones_matricula")


# ==============================================================================
# 2. PICOS HORARIOS (Pregunta 1 y 6)
# Conteo de transacciones y tasa de aprobacion por hora del dia (0-23).
# Permite identificar las horas criticas para escalar infraestructura.
# ==============================================================================
logger.info("\n2. Generando Picos Horarios (hora_dia 0-23)...")

df_horas = df.groupby("hora_dia").agg(
    total_transacciones   = ("transaction_id", "count"),
    transacciones_aprobadas = ("is_approved", "sum"),
    monto_total           = ("amount", "sum"),
    monto_promedio        = ("amount", "mean"),
).reset_index()

df_horas["tasa_aprobacion_pct"] = (
    df_horas["transacciones_aprobadas"] / df_horas["total_transacciones"] * 100
).round(2)
df_horas["tasa_rechazo_pct"] = (100 - df_horas["tasa_aprobacion_pct"]).round(2)
df_horas["monto_total"]      = df_horas["monto_total"].round(2)
df_horas["monto_promedio"]   = df_horas["monto_promedio"].round(2)

# Ranking de horas por volumen
df_horas["ranking_volumen"] = df_horas["total_transacciones"].rank(ascending=False).astype(int)

df_horas = df_horas.sort_values("hora_dia")

logger.info("Top 5 horas de mayor trafico:")
top5 = df_horas.nlargest(5, "total_transacciones")[["hora_dia", "total_transacciones", "tasa_aprobacion_pct"]]
logger.info(f"\n{top5.to_string(index=False)}")

save_gold(df_horas, "gld_picos_horarios")


# ==============================================================================
# 3. CARGA POR DIA DE SEMANA (Pregunta 2)
# Volumen transaccional por dia de la semana para planificar mantenimientos.
# ==============================================================================
logger.info("\n3. Generando Carga por Dia de Semana...")

DIAS_ES = {
    "Monday": "Lunes", "Tuesday": "Martes", "Wednesday": "Miercoles",
    "Thursday": "Jueves", "Friday": "Viernes", "Saturday": "Sabado", "Sunday": "Domingo"
}

df_dias = df.groupby(["dia_semana_num", "dia_semana"]).agg(
    total_transacciones    = ("transaction_id", "count"),
    transacciones_aprobadas = ("is_approved", "sum"),
    monto_total            = ("amount", "sum"),
).reset_index()

df_dias["tasa_aprobacion_pct"] = (
    df_dias["transacciones_aprobadas"] / df_dias["total_transacciones"] * 100
).round(2)
df_dias["monto_total"] = df_dias["monto_total"].round(2)
df_dias["dia_semana_es"] = df_dias["dia_semana"].map(DIAS_ES)
df_dias = df_dias.sort_values("dia_semana_num")

logger.info(f"Carga por dia:\n{df_dias[['dia_semana_es', 'total_transacciones', 'tasa_aprobacion_pct']].to_string(index=False)}")

save_gold(df_dias, "gld_carga_por_dia_semana")


# ==============================================================================
# 4. VOLUMEN POR CARRERA Y FACULTAD (Pregunta 3 y 4)
# Identifica que carreras generan mayor carga en el sistema.
# ==============================================================================
logger.info("\n4. Generando Volumen por Carrera y Facultad...")

# Reemplazar nulls en career_name/faculty_name
df["career_name"]  = df["career_name"].fillna("Sin Informacion")
df["faculty_name"] = df["faculty_name"].fillna("Sin Informacion")

df_carreras = df.groupby(["faculty_name", "career_name"]).agg(
    total_transacciones    = ("transaction_id", "count"),
    transacciones_aprobadas = ("is_approved", "sum"),
    monto_total            = ("amount", "sum"),
    monto_promedio_tx      = ("amount", "mean"),
    estudiantes_unicos     = ("student_id", "nunique"),
).reset_index()

df_carreras["tasa_aprobacion_pct"]  = (
    df_carreras["transacciones_aprobadas"] / df_carreras["total_transacciones"] * 100
).round(2)
df_carreras["monto_total"]          = df_carreras["monto_total"].round(2)
df_carreras["monto_promedio_tx"]    = df_carreras["monto_promedio_tx"].round(2)
df_carreras["ranking_volumen"]      = df_carreras["total_transacciones"].rank(ascending=False).astype(int)
df_carreras = df_carreras.sort_values("ranking_volumen")

logger.info(f"Top 5 carreras por volumen:\n{df_carreras[['career_name','total_transacciones','tasa_aprobacion_pct']].head(5).to_string(index=False)}")

save_gold(df_carreras, "gld_volumen_por_carrera_facultad")


# ==============================================================================
# 5. FRANJAS CRITICAS (Pregunta 5 y 6)
# Franjas horarias (bloques de 2h) con alto volumen + alta tasa de rechazo.
# Son las ventanas donde la infraestructura esta mas comprometida.
# Criterio: volumen > percentil 60 Y tasa_rechazo > percentil 60
# ==============================================================================
logger.info("\n5. Generando Franjas Criticas (alto volumen + alta tasa de rechazo)...")

# Agregar por franja de 2 horas para suavizar el analisis
df["franja_2h"] = (df["hora_dia"] // 2) * 2  # 0,2,4,...,22

df_franjas = df.groupby("franja_2h").agg(
    total_transacciones    = ("transaction_id", "count"),
    transacciones_aprobadas = ("is_approved", "sum"),
    monto_total            = ("amount", "sum"),
).reset_index()

df_franjas["tasa_rechazo_pct"]   = (
    (df_franjas["total_transacciones"] - df_franjas["transacciones_aprobadas"])
    / df_franjas["total_transacciones"] * 100
).round(2)
df_franjas["tasa_aprobacion_pct"] = (100 - df_franjas["tasa_rechazo_pct"]).round(2)
df_franjas["monto_total"]         = df_franjas["monto_total"].round(2)
df_franjas["franja_label"]        = df_franjas["franja_2h"].apply(
    lambda h: f"{h:02d}:00 - {h+2:02d}:00"
)

# Criterio de franja critica
p60_vol = df_franjas["total_transacciones"].quantile(0.60)
p60_rec = df_franjas["tasa_rechazo_pct"].quantile(0.60)

df_franjas["es_franja_critica"] = (
    (df_franjas["total_transacciones"] >= p60_vol) &
    (df_franjas["tasa_rechazo_pct"]    >= p60_rec)
)
df_franjas["criterio_critico"] = (
    f"Volumen >= P60 ({p60_vol:.0f} tx) Y Rechazo >= P60 ({p60_rec:.1f}%)"
)

df_franjas = df_franjas.sort_values("franja_2h")

criticas = df_franjas[df_franjas["es_franja_critica"]]
logger.info(f"Franjas criticas identificadas: {len(criticas)}")
if not criticas.empty:
    logger.info(f"\n{criticas[['franja_label', 'total_transacciones', 'tasa_rechazo_pct']].to_string(index=False)}")
else:
    logger.info("No se identificaron franjas criticas con el criterio actual.")

save_gold(df_franjas, "gld_franjas_criticas")


# ==============================================================================
# RESUMEN FINAL
# ==============================================================================
logger.info("\n" + "=" * 55)
logger.info("RESUMEN DE SALIDAS GOLD:")
for fname in ["gld_fact_transacciones_matricula", "gld_picos_horarios",
              "gld_carga_por_dia_semana", "gld_volumen_por_carrera_facultad",
              "gld_franjas_criticas"]:
    path = os.path.join(GLD_DIR, fname + ".parquet")
    if os.path.exists(path):
        size_kb = os.path.getsize(path) // 1024
        logger.info(f"  {fname}.parquet  ({size_kb} KB)")
logger.info("=" * 55)
logger.info(">>> CAPA GOLD COMPLETADA CON EXITO <<<")
