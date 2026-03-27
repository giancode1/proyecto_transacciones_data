-- ============================================================
-- Inicialización de la base de datos proyecto_transacciones_data
-- Se ejecuta automáticamente al crear el contenedor Docker
-- ============================================================

-- Crear tablas del sistema académico XYZ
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

-- Semilla: Carreras de la XYZ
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
