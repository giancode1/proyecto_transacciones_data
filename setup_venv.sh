#!/bin/bash
# setup_venv.sh — Crea el entorno virtual e instala dependencias
# Uso: bash setup_venv.sh

set -e

VENV_DIR="venv"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "=== Creando entorno virtual en $SCRIPT_DIR/$VENV_DIR ==="
python3 -m venv "$SCRIPT_DIR/$VENV_DIR"

echo "=== Instalando dependencias ==="
"$SCRIPT_DIR/$VENV_DIR/bin/pip" install --upgrade pip setuptools wheel -q
"$SCRIPT_DIR/$VENV_DIR/bin/pip" install -r "$SCRIPT_DIR/requirements.txt"

echo "=== Instalando navegador Playwright (Chromium) ==="
"$SCRIPT_DIR/$VENV_DIR/bin/playwright" install chromium

echo ""
echo "✓ Entorno listo. Para ejecutar el pipeline:"
echo "  python3 run_pipeline.py"
