"""
run_pipeline.py
---------------
Orquestador completo del pipeline ETL.
Levanta Docker (PostgreSQL + nginx) si no están corriendo,
espera a que la base de datos esté lista y ejecuta todos los scripts en orden.

Uso:
    python3 run_pipeline.py          (desde la raíz del proyecto)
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

# ── Rutas base ────────────────────────────────────────────────────────────────
ROOT_DIR    = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.join(ROOT_DIR, "scripts")
VENV_PYTHON = os.path.join(ROOT_DIR, "venv", "bin", "python3")

# Usa el Python del venv si existe, si no el Python actual
PYTHON = VENV_PYTHON if os.path.exists(VENV_PYTHON) else sys.executable

if PYTHON == VENV_PYTHON:
    logger.info(f"Usando entorno virtual: {VENV_PYTHON}")
else:
    logger.warning("venv no encontrado — usando Python del sistema. Ejecuta: bash setup_venv.sh")

# Scripts donde un fallo debe detener el pipeline (datos dependientes)
PIPELINE_SCRIPTS = [
    "01_setup_database.py",
    "02_generate_raw_json.py",
    "03_silver_standardized.py",
    "04_silver_integrated.py",
    "05_gold_layer.py",
    "06_load_postgres_gold.py",
    "generate_diagrams.py",
]
CRITICAL_SCRIPTS = {"01_setup_database.py", "02_generate_raw_json.py"}

DB_HOST = "localhost"
DB_PORT = 5440


# ── Docker ────────────────────────────────────────────────────────────────────

def docker_running(container_name):
    """Devuelve True si el contenedor está en estado 'running'."""
    result = subprocess.run(
        ["docker", "inspect", "-f", "{{.State.Running}}", container_name],
        capture_output=True, text=True
    )
    return result.stdout.strip() == "true"


def ensure_docker():
    """Levanta docker compose si xyz_postgres o xyz_dashboard no están corriendo."""
    postgres_up  = docker_running("xyz_postgres")
    dashboard_up = docker_running("xyz_dashboard")

    if postgres_up and dashboard_up:
        logger.info("Docker: xyz_postgres y xyz_dashboard ya están corriendo.")
        return

    if not postgres_up:
        logger.info("Docker: xyz_postgres no está corriendo — ejecutando docker compose up -d ...")
    if not dashboard_up:
        logger.info("Docker: xyz_dashboard no está corriendo — ejecutando docker compose up -d ...")

    result = subprocess.run(
        ["docker", "compose", "up", "-d"],
        cwd=ROOT_DIR,
        capture_output=False,
    )
    if result.returncode != 0:
        logger.error("docker compose up -d falló. Verifica que Docker Desktop esté abierto.")
        sys.exit(1)


def wait_for_postgres(max_wait=60):
    """Espera hasta que PostgreSQL acepte queries reales (no solo TCP)."""
    import psycopg2
    DB_URL = "postgresql://xyz_admin:1234@localhost:5440/proyecto_transacciones_data"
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

    ensure_docker()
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
