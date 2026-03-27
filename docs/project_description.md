# Proyecto Integrador — Arquitectura de Datos
## Análisis de Transacciones de Matrícula Online — Universidad XYZ

---

## 1. Descripción del caso de análisis

La Universidad XYZ gestiona el proceso de matrícula de sus estudiantes a través de un sistema de pagos online con tarjeta de crédito. Cada período de matrícula (inicio, mitad y fin de semestre) genera una alta demanda en el sistema transaccional: cientos de estudiantes intentan realizar su pago simultáneamente, lo que puede provocar demoras, rechazos injustificados o caídas del servicio.

Actualmente, los datos de transacciones provienen del **gateway de pagos** (entregados en formato JSON) y los datos académicos (estudiantes, carreras, matrículas) residen en una **base de datos PostgreSQL**. No existe integración entre ambas fuentes, ni una vista analítica que permita entender cuándo ocurren los picos de uso, qué carreras generan mayor carga, o en qué franjas el sistema está más comprometido.

Para resolver esto, se construye una arquitectura de datos con capas Raw, Silver y Gold que integra ambas fuentes y genera tablas analíticas orientadas a la toma de decisiones de infraestructura.

---

## 2. Objetivo del análisis

Construir una arquitectura de datos medallón (Raw → Silver → Gold) que integre el gateway de pagos (JSON) con los registros académicos (PostgreSQL), generando vistas analíticas que permitan:

- Identificar las horas y días de mayor carga transaccional.
- Detectar franjas críticas donde el volumen alto coincide con alta tasa de rechazo (posible sobrecarga del servidor).
- Entender qué facultades y carreras generan mayor demanda sobre el sistema.
- Apoyar decisiones de escalamiento de infraestructura en períodos de matrícula.

---

## 3. Preguntas del negocio

| # | Pregunta | Tabla Gold que responde |
|---|----------|------------------------|
| 1 | ¿En qué horas del día se concentra el mayor número de transacciones? | `gld_picos_horarios` |
| 2 | ¿Qué días de la semana presentan mayor carga transaccional? | `gld_carga_por_dia_semana` |
| 3 | ¿Qué períodos de matrícula (inicio, mitad, fin) generan los picos más altos? | `gld_fact_transacciones_matricula` |
| 4 | ¿Qué facultad/carrera concentra mayor volumen de transacciones? | `gld_volumen_por_carrera_facultad` |
| 5 | ¿Cuál es la tasa de aprobación vs rechazo por período de matrícula? | `gld_fact_transacciones_matricula` |
| 6 | ¿Qué franjas horarias combinan alto volumen + alta tasa de rechazo? | `gld_franjas_criticas` |

---

## 3b. Respuestas a las preguntas del negocio

Resultados obtenidos tras ejecutar el pipeline completo sobre 10 000 transacciones sintéticas.

---

### Pregunta 1 — ¿En qué horas del día se concentra el mayor número de transacciones?

**Fuente:** `gld_picos_horarios`

| Hora | Transacciones | Tasa Aprobación |
|------|-------------|----------------|
| 09:00 | 873 | 52.6% |
| 15:00 | 761 | 53.9% |
| 19:00 | 759 | 53.6% |
| 20:00 | 732 | 56.2% |
| 10:00 | 726 | 55.5% |

**Conclusión:** La hora de mayor carga es las **9:00 AM**, con un segundo pico en la tarde (15:00–16:00) y un tercero nocturno (19:00–20:00). El sistema debería escalar recursos principalmente en la franja **08:00–10:00**.

---

### Pregunta 2 — ¿Qué días de la semana presentan mayor carga transaccional?

**Fuente:** `gld_carga_por_dia_semana`

| Día | Transacciones | Tasa Aprobación |
|-----|-------------|----------------|
| Jueves | 1 690 | 55.3% |
| Lunes | 1 665 | 56.2% |
| Miércoles | 1 656 | 54.8% |
| Martes | 1 601 | 55.8% |
| Viernes | 1 118 | 55.1% |
| Sábado | 1 147 | 49.9% |
| Domingo | 1 123 | 54.9% |

**Conclusión:** Los días **lunes a jueves** concentran la mayor carga (~1 600–1 690 tx/día). El fin de semana tiene ~35% menos volumen. Los mantenimientos deberían programarse viernes por la noche o fines de semana.

---

### Pregunta 3 — ¿Qué períodos de matrícula generan los picos más altos?

**Fuente:** `gld_fact_transacciones_matricula`

| Período | Total tx | Aprobadas | Rechazadas | Tasa Aprobación |
|---------|---------|----------|-----------|----------------|
| Inicio-2024 | 2 992 | 1 626 | 1 366 | 54.3% |
| Mitad-2024 | 2 475 | 1 327 | 1 148 | 53.6% |
| Fin-2024 | 1 991 | 1 113 | 878 | 55.9% |
| Inicio-2023 | 1 570 | 891 | 679 | 56.8% |
| Mitad-2023 | 972 | 520 | 452 | 53.5% |

**Conclusión:** El período **Inicio de semestre** genera consistentemente el mayor volumen. **Inicio-2024** es el pico absoluto con 2 992 transacciones, casi el triple que Mitad-2023. La infraestructura debe estar en máxima capacidad al inicio de cada ciclo académico.

---

### Pregunta 4 — ¿Qué facultad/carrera concentra mayor volumen de transacciones?

**Fuente:** `gld_volumen_por_carrera_facultad`

| Carrera | Facultad | Total tx | Tasa Aprobación |
|---------|---------|---------|----------------|
| Turismo | Ciencias de la Vida | 1 499 | 56.0% |
| Ingeniería Agroindustrial | Ciencias de la Vida | 1 369 | 52.6% |
| Ingeniería en Sistemas | Ciencias de la Tierra | 1 326 | 53.6% |
| Ingeniería Ambiental | Ciencias de la Tierra | 1 267 | 55.6% |
| Contabilidad y Auditoría | Ciencias Sociales | 1 251 | 55.6% |
| Administración de Empresas | Ciencias Sociales | 1 170 | 54.7% |
| Ingeniería Agropecuaria | Ciencias de la Vida | 1 164 | 54.7% |
| Educación Básica | Ciencias Sociales | 954 | 55.6% |

**Conclusión:** **Turismo** lidera con 1 499 transacciones, seguida de cerca por Ing. Agroindustrial e Ing. en Sistemas. La facultad **Ciencias de la Vida** acumula la mayor presión agregada sobre el sistema.

---

### Pregunta 5 — ¿Cuál es la tasa de aprobación vs rechazo por período?

**Fuente:** `gld_fact_transacciones_matricula`

| Período | Aprobadas | Rechazadas | Tasa Rechazo |
|---------|----------|-----------|-------------|
| Inicio-2024 | 1 626 | 1 366 | **45.7%** |
| Mitad-2024 | 1 327 | 1 148 | **46.4%** |
| Fin-2024 | 1 113 | 878 | **44.1%** |
| Inicio-2023 | 891 | 679 | **43.2%** |
| Mitad-2023 | 520 | 452 | **46.5%** |

**Conclusión:** La tasa de rechazo es sistemáticamente alta en todos los períodos (**43–47%**), muy por encima de lo aceptable (<5% en sistemas de pago normales). Esto confirma que el sistema colapsa bajo carga y rechaza pagos válidos por sobrecarga, no por problemas del usuario.

---

### Pregunta 6 — ¿Qué franjas horarias combinan alto volumen + alta tasa de rechazo?

**Fuente:** `gld_franjas_criticas`

| Franja | Transacciones | Tasa Rechazo | Estado |
|--------|-------------|-------------|--------|
| 08:00 – 10:00 | 1 486 | 46.6% | **CRÍTICA** |
| 10:00 – 12:00 | 1 216 | 46.6% | **CRÍTICA** |
| 14:00 – 16:00 | 1 473 | 45.8% | **CRÍTICA** |

**Conclusión:** Las **3 franjas críticas** se concentran en horario laboral matutino y de la tarde. La franja **08:00–10:00** es la más crítica: mayor volumen combinado con la tasa de rechazo más alta. Se recomienda escalar el servidor de pagos al menos 30 minutos antes de las 8:00 AM en días de matrícula.

---

## 4. Análisis de fuentes de datos

### Fuente 1: Gateway de Pagos — `transactions.json`

**Tipo:** JSON
**Origen:** Sistema de procesamiento de pagos online de la XYZ
**Descripción:** Contiene el registro completo de cada intento de transacción con tarjeta de crédito durante los procesos de matrícula. Un registro equivale a un intento de pago (aprobado, rechazado u otro estado).

| Campo | Tipo esperado | Descripción |
|-------|--------------|-------------|
| `transaction_id` | string (PK) | Identificador único de la transacción (ej: TXN-00001) |
| `student_id` | int (FK) | ID del estudiante que realiza el pago |
| `timestamp` | datetime | Fecha y hora exacta de la transacción |
| `amount` | float | Monto cobrado en dólares |
| `card_type` | string | Tipo de tarjeta: Visa, Mastercard, Diners, AmericanExpress |
| `status` | string | Estado: `approved`, `declined` |
| `ip_country` | string | País de origen de la IP (EC, PE, CO, …) |
| `device_type` | string | Dispositivo usado: desktop, mobile, tablet |
| `enrollment_period` | string | Período académico asociado: Inicio-2024, Mitad-2024, … |

**Pertinencia:** Es la fuente principal de análisis. Permite conocer cuándo se producen los picos de uso, qué tipo de tarjeta se usa más, y cuándo falla el sistema (status declined).

**Posibles problemas de calidad:** timestamps nulos, status inconsistentes, registros duplicados, montos negativos.

---

### Fuente 2: Sistema Académico — PostgreSQL (`proyecto_transacciones_data`)

**Tipo:** Base de datos relacional (PostgreSQL)
**Origen:** Sistema de información académica de la XYZ
**Descripción:** Contiene las tablas maestras del sistema académico: estudiantes matriculados, carreras, facultades y períodos de matrícula. Se exporta como `students_db_export.csv` mediante un query SQL de JOIN.

| Tabla | Campos principales |
|-------|-------------------|
| `students` | `student_id` PK, `name`, `career_id` FK |
| `careers` | `career_id` PK, `career_name`, `faculty_name` |
| `enrollments` | `enrollment_id` PK, `student_id` FK, `career_id` FK, `period`, `year`, `fee_amount` |

**Pertinencia:** Permite contextualizar cada transacción con la carrera y facultad del estudiante, lo que habilita el análisis de carga por unidad académica.

**Justificación de la combinación de fuentes:** La unión de estas dos fuentes (JSON + DB) permite cruzar el comportamiento técnico del sistema de pagos con la dimensión académica, produciendo análisis imposibles de hacer con una sola fuente.

---

## 5. Modelo Conceptual

Representa las entidades del dominio de negocio y sus relaciones principales, sin entrar en detalles técnicos de implementación.

```mermaid
erDiagram
    ESTUDIANTE ||--o{ MATRICULA : "realiza"
    MATRICULA  ||--|{ TRANSACCION : "genera"
    TRANSACCION }o--|| TARJETA : "se procesa con"
    CARRERA    ||--o{ MATRICULA : "corresponde a"
    FACULTAD   ||--o{ CARRERA : "agrupa"
```

**Descripción de entidades:**
- **ESTUDIANTE**: Persona inscrita en la XYZ que desea pagar su matrícula.
- **MATRICULA**: Acto formal de inscripción en un período académico, con un costo asociado.
- **TRANSACCION**: Intento de pago electrónico generado por el gateway al procesar la matrícula.
- **TARJETA**: Instrumento de pago utilizado (Visa, Mastercard, etc.).
- **CARRERA**: Programa académico al que pertenece el estudiante.
- **FACULTAD**: Unidad organizativa que agrupa carreras.

---

## 6. Modelo Lógico

Representa la estructura de datos con claves primarias, foráneas, atributos y relaciones. Este es el modelo de referencia para la integración en la capa Silver.

```mermaid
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

    STUDENTS    ||--o{ ENROLLMENTS  : "student_id"
    CAREERS     ||--o{ ENROLLMENTS  : "career_id"
    STUDENTS    ||--o{ TRANSACTIONS : "student_id"
```

---

## 7. Arquitectura por Capas

### Capa Raw
Datos tal como llegan desde la fuente, sin transformación.

| Archivo | Origen | Descripción |
|---------|--------|-------------|
| `data/raw/transactions.json` | Gateway de pagos | 10 000 transacciones del sistema de pagos |
| `data/raw/students_db_export.csv` | PostgreSQL (query JOIN) | Snapshot de students + careers + enrollments |

### Capa Silver — Standardized
Limpieza, tipado y normalización de cada fuente por separado.

| Archivo | Transformaciones aplicadas |
|---------|---------------------------|
| `std_transactions.parquet` | Parseo de timestamps, normalización de status/card_type, eliminación de duplicados, columnas derivadas (hora_dia, dia_semana, is_approved) |
| `std_students_enrollments.parquet` | Normalización de nombres, tipado correcto, eliminación de nulos en campos clave |

### Capa Silver — Integrated
Integración de ambas fuentes mediante JOIN por `student_id`. Tabla de cobertura con flags de disponibilidad.

| Archivo | Contenido |
|---------|-----------|
| `int_transacciones_con_matricula.parquet` | Una fila = una transacción con contexto académico (carrera, facultad, período) |
| `int_cobertura_estudiante.parquet` | Todos los estudiantes con flags: tiene_transaccion, tiene_matricula, n_transacciones |

### Capa Gold
Tablas analíticas finales listas para consumo de negocio.

| Tabla | Responde |
|-------|----------|
| `gld_fact_transacciones_matricula` | Vista maestra completa (drill-down libre) |
| `gld_picos_horarios` | Preguntas 1 y 6: horas con mayor volumen y mayor tasa de rechazo |
| `gld_carga_por_dia_semana` | Pregunta 2: días más cargados de la semana |
| `gld_volumen_por_carrera_facultad` | Preguntas 3 y 4: volumen y ranking por carrera/facultad |
| `gld_franjas_criticas` | Pregunta 6: franjas de 2h con alto volumen + alta tasa de rechazo |

---

## 8. Star Schema (opcional — metodología Hefesto)

Para enriquecer el análisis con un modelo dimensional:

```
FACT_TRANSACCIONES
  transaction_id (PK)
  time_id (FK → DIM_TIEMPO)
  student_id (FK → DIM_ESTUDIANTE)
  career_id (FK → DIM_CARRERA)
  card_type_id (FK → DIM_TARJETA)
  amount
  is_approved
  fee_amount

DIM_TIEMPO: time_id, hora_dia, dia_semana, periodo_matricula, anio, mes
DIM_ESTUDIANTE: student_id, name, faculty_name
DIM_CARRERA: career_id, career_name, faculty_name
DIM_TARJETA: card_type_id, card_type, risk_category
```

**Justificación Hefesto:** La tabla de hechos (`FACT_TRANSACCIONES`) captura el evento transaccional. Las dimensiones permiten analizar el hecho desde perspectivas de tiempo, carrera, tarjeta y estudiante, respondiendo directamente a las 6 preguntas del negocio.
