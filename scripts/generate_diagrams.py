"""
generate_diagrams.py
--------------------
Genera imágenes PNG de los diagramas Mermaid (conceptual y lógico)
y capturas de pantalla del dashboard HTML.

Salidas:
  docs/conceptual_diagram.png
  docs/logical_diagram.png
  dashboards/dashboard_screenshot_01.png
  dashboards/dashboard_screenshot_02.png

Requiere: pip3 install playwright && python3 -m playwright install chromium
"""

import os
import time
from playwright.sync_api import sync_playwright
from utils import get_logger

logger = get_logger("generate_diagrams")

BASE_DIR   = os.path.join(os.path.dirname(__file__), "..")
DOCS_DIR   = os.path.join(BASE_DIR, "docs")
DASH_DIR   = os.path.join(BASE_DIR, "dashboards")

# ── Código Mermaid de los diagramas ─────────────────────────────────────────

CONCEPTUAL_MERMAID = """
erDiagram
    ESTUDIANTE ||--o{ MATRICULA : realiza
    MATRICULA  ||--|{ TRANSACCION : genera
    TRANSACCION }o--|| TARJETA : "se procesa con"
    CARRERA    ||--o{ MATRICULA : "corresponde a"
    FACULTAD   ||--o{ CARRERA : agrupa
"""

LOGICAL_MERMAID = """
erDiagram
    STUDENTS {
        int     student_id   PK
        string  name
        int     career_id    FK
    }
    CAREERS {
        int     career_id    PK
        string  career_name
        string  faculty_name
    }
    ENROLLMENTS {
        int     enrollment_id  PK
        int     student_id     FK
        int     career_id      FK
        string  period
        int     year
        float   fee_amount
    }
    TRANSACTIONS {
        string  transaction_id  PK
        int     student_id      FK
        string  timestamp
        float   amount
        string  card_type
        string  status
        string  ip_country
        string  device_type
        string  enrollment_period
    }
    STUDENTS    ||--o{ ENROLLMENTS  : student_id
    CAREERS     ||--o{ ENROLLMENTS  : career_id
    STUDENTS    ||--o{ TRANSACTIONS : student_id
"""

def mermaid_html(code: str, title: str) -> str:
    """Devuelve HTML con el diagrama Mermaid embebido."""
    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
  <style>
    body {{ margin: 0; padding: 32px; background: white; font-family: 'Segoe UI', sans-serif; }}
    h2 {{ color: #1a5276; margin-bottom: 20px; font-size: 1.1rem; }}
    .mermaid {{ background: white; }}
  </style>
</head>
<body>
  <h2>{title}</h2>
  <div class="mermaid">{code}</div>
  <script>mermaid.initialize({{ startOnLoad: true, theme: 'default' }});</script>
</body>
</html>"""


def main():
    logger.info(">>> GENERANDO IMÁGENES DE DIAGRAMAS Y SCREENSHOTS <<<")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page    = browser.new_page(viewport={"width": 1000, "height": 700})

        # ── 1. Diagrama Conceptual ────────────────────────────────────────────
        logger.info("Generando conceptual_diagram.png...")
        html_c = mermaid_html(CONCEPTUAL_MERMAID, "Modelo Conceptual — XYZ Transacciones de Matrícula")
        page.set_content(html_c)
        page.wait_for_selector(".mermaid svg", timeout=10000)
        time.sleep(1)
        out_c = os.path.join(DOCS_DIR, "conceptual_diagram.png")
        page.screenshot(path=out_c, full_page=True)
        logger.info(f"  Guardado: {out_c}")

        # ── 2. Diagrama Lógico ────────────────────────────────────────────────
        logger.info("Generando logical_diagram.png...")
        html_l = mermaid_html(LOGICAL_MERMAID, "Modelo Lógico — XYZ Transacciones de Matrícula")
        page.set_content(html_l)
        page.wait_for_selector(".mermaid svg", timeout=10000)
        time.sleep(1)
        out_l = os.path.join(DOCS_DIR, "logical_diagram.png")
        page.screenshot(path=out_l, full_page=True)
        logger.info(f"  Guardado: {out_l}")

        # ── 3. Screenshot del dashboard (parte superior) ──────────────────────
        logger.info("Generando dashboard_screenshot_01.png (parte superior)...")
        _dashboard_url = os.environ.get("DASHBOARD_URL", "http://localhost:8080")
        page.goto(_dashboard_url, wait_until="networkidle", timeout=15000)
        time.sleep(2)
        out_d1 = os.path.join(DASH_DIR, "dashboard_screenshot_01.png")
        page.screenshot(path=out_d1, clip={"x": 0, "y": 0, "width": 1300, "height": 700})
        logger.info(f"  Guardado: {out_d1}")

        # ── 4. Screenshot del dashboard (scroll a gráficos + tabla) ──────────
        logger.info("Generando dashboard_screenshot_02.png (gráficos completos)...")
        out_d2 = os.path.join(DASH_DIR, "dashboard_screenshot_02.png")
        page.screenshot(path=out_d2, full_page=True)
        logger.info(f"  Guardado: {out_d2}")

        browser.close()

    logger.info(">>> IMÁGENES GENERADAS EXITOSAMENTE <<<")


if __name__ == "__main__":
    main()
