"""
run_all_pipeline.py
-------------------
Orquestador completo del pipeline ETL.
Ejecuta todos los scripts en orden secuencial.

Uso:
    cd scripts/
    python run_all_pipeline.py
"""

import os
import sys
import subprocess
import time
from utils import get_logger

logger = get_logger("run_all_pipeline")

PIPELINE_SCRIPTS = [
    # 1. Configurar base de datos y tablas academicas
    "01_setup_database.py",

    # 2. Capa RAW: generar JSON del gateway + exportar CSV de PostgreSQL
    "02_generate_raw_json.py",

    # 3. Capa Silver Standardized: limpiar y tipar ambas fuentes
    "03_silver_standardized.py",

    # 4. Capa Silver Integrated: JOIN transacciones + matriculas + cobertura
    "04_silver_integrated.py",

    # 5. Capa Gold: tablas analiticas para escalar recursos
    "05_gold_layer.py",

    # 6. [EXTRA] Cargar Gold a PostgreSQL
    "06_load_postgres_gold.py",

    # 7. Generar imágenes de diagramas Mermaid + screenshots del dashboard
    "generate_diagrams.py",
]


def run_pipeline():
    logger.info("=" * 65)
    logger.info("INICIANDO PIPELINE — TRANSACCIONES MATRICULA XYZ")
    logger.info("=" * 65)

    script_dir = os.path.dirname(os.path.abspath(__file__))
    failed     = []
    start_global = time.time()

    for script_name in PIPELINE_SCRIPTS:
        script_path = os.path.join(script_dir, script_name)

        if not os.path.exists(script_path):
            logger.error(f"Script no encontrado: {script_name}")
            failed.append(script_name)
            continue

        logger.info(f"\n[{time.strftime('%H:%M:%S')}] Ejecutando: {script_name} ...")
        t0 = time.time()

        try:
            result = subprocess.run(
                [sys.executable, script_name],
                cwd=script_dir,
                check=True,
                capture_output=False
            )
            elapsed = time.time() - t0
            logger.info(f"OK  {script_name} completado en {elapsed:.2f}s")

        except subprocess.CalledProcessError as e:
            logger.error(f"FALLO  {script_name} (exit code: {e.returncode})")
            failed.append(script_name)

    total = time.time() - start_global
    logger.info("\n" + "=" * 65)
    ok = len(PIPELINE_SCRIPTS) - len(failed)
    logger.info(f"PIPELINE FINALIZADO EN {total:.2f}s — {ok}/{len(PIPELINE_SCRIPTS)} exitosos")
    if failed:
        logger.warning(f"Scripts con errores: {', '.join(failed)}")
    logger.info("=" * 65)


if __name__ == "__main__":
    run_pipeline()
