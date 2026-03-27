"""
run_pipeline.py
---------------
Punto de entrada único del proyecto.

- Fuera del contenedor: construye la imagen, levanta los servicios Docker
  y ejecuta este mismo script dentro del contenedor Python.
- Dentro del contenedor: espera a PostgreSQL y ejecuta todos los scripts ETL.

"""

import os
import sys
import subprocess
import time
import logging

# ── Logger básico (no depende de utils) ──────────────────────────────────────
logging.basicConfig(
    format="[%(asctime)s] [%(levelname)s] - %(message)s",
    datefmt="%H:%M:%S",
    level=logging.INFO,
)
logger = logging.getLogger("run_pipeline")

ROOT_DIR    = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.join(ROOT_DIR, "scripts")
IN_CONTAINER = os.environ.get("RUNNING_IN_CONTAINER") == "1"

# ── Modo lanzador (fuera del contenedor) ──────────────────────────────────────
if not IN_CONTAINER:
    logger.info("=" * 60)
    logger.info("  PIPELINE - TRANSACCIONES MATRICULA XYZ")
    logger.info("=" * 60)

    def _run(cmd):
        logger.info(f">>> {' '.join(cmd)}")
        result = subprocess.run(cmd, cwd=ROOT_DIR)
        if result.returncode != 0:
            logger.error(f"Fallo: {' '.join(cmd)}")
            sys.exit(result.returncode)

    _run(["docker", "compose", "build", "pipeline"])
    _run(["docker", "compose", "up", "-d"])
    _run(["docker", "compose", "run", "--rm", "pipeline"])
    sys.exit(0)

# ── Modo pipeline (dentro del contenedor) ─────────────────────────────────────
PYTHON = sys.executable

# Scripts donde un fallo debe detener el pipeline (datos dependientes)
PIPELINE_SCRIPTS = [
    "01_setup_database.py",
    "02_generate_raw_json.py",
    "03_silver_standardized.py",
    "04_silver_integrated.py",
    "05_gold_layer.py",
    "06_load_postgres_gold.py",
]
CRITICAL_SCRIPTS = {"01_setup_database.py", "02_generate_raw_json.py"}

DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = int(os.environ.get("DB_PORT", "5440"))
DB_URL  = f"postgresql://xyz_admin:1234@{DB_HOST}:{DB_PORT}/proyecto_transacciones_data"


def wait_for_postgres(max_wait=60):
    """Espera hasta que PostgreSQL acepte queries reales (no solo TCP)."""
    import psycopg2
    logger.info(f"Esperando a que PostgreSQL esté listo en {DB_HOST}:{DB_PORT} ...")
    deadline = time.time() + max_wait
    while time.time() < deadline:
        try:
            conn = psycopg2.connect(DB_URL, connect_timeout=2)
            conn.close()
            logger.info("PostgreSQL listo.")
            return
        except Exception:
            time.sleep(2)
    logger.error(f"PostgreSQL no respondió en {max_wait}s. Abortando.")
    sys.exit(1)


# ── Pipeline ──────────────────────────────────────────────────────────────────

def run_pipeline():
    logger.info("=" * 65)
    logger.info("INICIANDO PIPELINE — TRANSACCIONES MATRICULA XYZ")
    logger.info("=" * 65)

    wait_for_postgres()

    failed       = []
    start_global = time.time()

    for script_name in PIPELINE_SCRIPTS:
        script_path = os.path.join(SCRIPTS_DIR, script_name)

        if not os.path.exists(script_path):
            logger.error(f"Script no encontrado: {script_name}")
            failed.append(script_name)
            continue

        logger.info(f"\n[{time.strftime('%H:%M:%S')}] Ejecutando: {script_name} ...")
        t0 = time.time()

        result = subprocess.run(
            [PYTHON, script_path],
            cwd=SCRIPTS_DIR,
        )
        elapsed = time.time() - t0

        if result.returncode == 0:
            logger.info(f"OK   {script_name} completado en {elapsed:.2f}s")
        else:
            logger.error(f"FALLO  {script_name} (exit code: {result.returncode})")
            failed.append(script_name)
            if script_name in CRITICAL_SCRIPTS:
                logger.error(f"{script_name} es crítico — abortando pipeline.")
                break

    total = time.time() - start_global
    ok    = len(PIPELINE_SCRIPTS) - len(failed)
    logger.info("\n" + "=" * 65)
    logger.info(f"PIPELINE FINALIZADO EN {total:.2f}s — {ok}/{len(PIPELINE_SCRIPTS)} exitosos")
    if failed:
        logger.warning(f"Scripts con errores: {', '.join(failed)}")
    logger.info("=" * 65)
    if not failed:
        logger.info("")
        logger.info("  Dashboard disponible en: http://localhost:8080")
        logger.info("")


if __name__ == "__main__":
    run_pipeline()
