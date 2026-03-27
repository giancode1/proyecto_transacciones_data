"""
01_setup_database.py
--------------------
Crea las tablas academicas en PostgreSQL (students, careers, enrollments)
e inserta datos sinteticos representativos de la XYZ.

Fuente: Base de datos PostgreSQL (proyecto_transacciones_data)
Conexion: PostgreSQL local (Docker)
"""

import os
import sys
import psycopg2
from utils import get_logger

logger = get_logger("01_setup_database")

_DB_HOST = os.environ.get("DB_HOST", "localhost")
_DB_PORT = os.environ.get("DB_PORT", "5440")
DATABASE_URL = f"postgresql://xyz_admin:1234@{_DB_HOST}:{_DB_PORT}/proyecto_transacciones_data"

# ==============================================================================
# DATOS DE REFERENCIA — CARRERAS Y FACULTADES DE LA XYZ
# ==============================================================================
CAREERS = [
    (1, "Ingenieria en Sistemas",          "Ciencias de la Tierra"),
    (2, "Ingenieria Ambiental",            "Ciencias de la Tierra"),
    (3, "Ingenieria Agroindustrial",       "Ciencias de la Vida"),
    (4, "Ingenieria Agropecuaria",         "Ciencias de la Vida"),
    (5, "Turismo",                         "Ciencias de la Vida"),
    (6, "Educacion Basica",                "Ciencias Sociales"),
    (7, "Contabilidad y Auditoria",        "Ciencias Sociales"),
    (8, "Administracion de Empresas",      "Ciencias Sociales"),
]

# Estudiantes sinteticos (200 registros representativos)
import random
random.seed(42)

FIRST_NAMES = ["Carlos", "Maria", "Juan", "Ana", "Luis", "Sofia", "Pedro", "Elena",
               "Diego", "Valeria", "Andres", "Gabriela", "Sebastian", "Camila",
               "Felipe", "Daniela", "Ricardo", "Natalia", "Jorge", "Paula"]
LAST_NAMES  = ["Grefa", "Shiguango", "Tanguila", "Cerda", "Alvarado", "Jimenez",
               "Morocho", "Tapuy", "Aguinda", "Vargas", "Andi", "Chimbo",
               "Rivadeneira", "Moya", "Calapucha", "Yumbo", "Mamallacta", "Noteno"]

def gen_students(n=500):
    students = []
    for i in range(1, n + 1):
        name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
        career_id = random.randint(1, 8)
        students.append((i, name, career_id))
    return students

# Periodos de matricula
PERIODS = [
    ("Inicio", 2024),
    ("Mitad",  2024),
    ("Fin",    2024),
    ("Inicio", 2023),
    ("Mitad",  2023),
]

def gen_enrollments(students):
    enrollments = []
    eid = 1
    for student_id, _, career_id in students:
        # Cada estudiante tiene entre 1 y 3 matriculas historicas
        n_enroll = random.randint(1, 3)
        periods_sample = random.sample(PERIODS, min(n_enroll, len(PERIODS)))
        for period, year in periods_sample:
            fee = round(random.uniform(280, 650), 2)
            enrollments.append((eid, student_id, career_id, period, year, fee))
            eid += 1
    return enrollments


# ==============================================================================
# CREAR TABLAS E INSERTAR DATOS
# ==============================================================================
DDL = """
CREATE TABLE IF NOT EXISTS careers (
    career_id    SERIAL PRIMARY KEY,
    career_name  VARCHAR(100) NOT NULL,
    faculty_name VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS students (
    student_id  SERIAL PRIMARY KEY,
    name        VARCHAR(150) NOT NULL,
    career_id   INT REFERENCES careers(career_id)
);

CREATE TABLE IF NOT EXISTS enrollments (
    enrollment_id SERIAL PRIMARY KEY,
    student_id    INT REFERENCES students(student_id),
    career_id     INT REFERENCES careers(career_id),
    period        VARCHAR(20) NOT NULL,
    year          INT NOT NULL,
    fee_amount    NUMERIC(10,2) NOT NULL
);

INSERT INTO careers (career_id, career_name, faculty_name) VALUES
  (1, 'Ingenieria en Sistemas',      'Ciencias de la Tierra'),
  (2, 'Ingenieria Ambiental',        'Ciencias de la Tierra'),
  (3, 'Ingenieria Agroindustrial',   'Ciencias de la Vida'),
  (4, 'Ingenieria Agropecuaria',     'Ciencias de la Vida'),
  (5, 'Turismo',                     'Ciencias de la Vida'),
  (6, 'Educacion Basica',            'Ciencias Sociales'),
  (7, 'Contabilidad y Auditoria',    'Ciencias Sociales'),
  (8, 'Administracion de Empresas',  'Ciencias Sociales')
ON CONFLICT (career_id) DO NOTHING;
"""


def main():
    logger.info(">>> INICIANDO CONFIGURACION DE BASE DE DATOS <<<")

    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = False
    cur = conn.cursor()

    try:
        # Crear tablas
        logger.info("Creando tablas (si no existen)...")
        cur.execute(DDL)
        conn.commit()

        cur.execute("SELECT COUNT(*) FROM students")
        if cur.fetchone()[0] > 0:
            logger.info("Tabla students ya tiene datos. Omitiendo insercion.")
        else:
            students = gen_students(500)
            logger.info(f"Insertando {len(students)} estudiantes...")
            cur.executemany(
                "INSERT INTO students (student_id, name, career_id) VALUES (%s, %s, %s)",
                students
            )
            conn.commit()

            enrollments = gen_enrollments(students)
            logger.info(f"Insertando {len(enrollments)} matriculas...")
            cur.executemany(
                "INSERT INTO enrollments (enrollment_id, student_id, career_id, period, year, fee_amount) VALUES (%s, %s, %s, %s, %s, %s)",
                enrollments
            )
            conn.commit()
            logger.info("Datos academicos insertados correctamente.")

        # Resumen
        for table in ("careers", "students", "enrollments"):
            cur.execute(f"SELECT COUNT(*) FROM {table}")
            count = cur.fetchone()[0]
            logger.info(f"  {table}: {count} registros")

    except Exception as e:
        conn.rollback()
        logger.error(f"Error durante setup: {e}")
        raise
    finally:
        cur.close()
        conn.close()

    logger.info(">>> BASE DE DATOS CONFIGURADA EXITOSAMENTE <<<")


if __name__ == "__main__":
    main()
