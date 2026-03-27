# Evidencia de Uso de Prompting
## Proyecto: Análisis de Transacciones de Matrícula — XYZ

Este documento registra los prompts utilizados durante el desarrollo del proyecto, demostrando el uso de técnicas de prompting para distintas etapas de la arquitectura de datos.

---

## Prompt 1 — Perfilado inicial de la fuente JSON

**Objetivo:** Entender la estructura, calidad y posibles problemas del archivo `transactions.json`.

**Prompt utilizado:**
```
Analiza el archivo transactions.json como una fuente de datos para un proyecto
de arquitectura de datos de pagos universitarios.

Necesito que identifiques:
1. nombre de las columnas y su posible significado
2. tipo de dato esperado para cada una
3. posibles problemas de calidad de datos
4. columnas clave para identificar registros únicos
5. columnas que podrían servir para cruce con otras fuentes
6. reglas sugeridas de limpieza para una capa Silver
7. qué granularidad tiene esta fuente (¿qué representa una fila?)

Devuélveme la respuesta en formato estructurado con:
- resumen de la fuente
- diccionario de columnas
- problemas detectados
- reglas de limpieza sugeridas
- columnas candidatas a primary key o foreign key
```

**Respuesta resumida del modelo:**
- Granularidad: una fila = un intento de pago de un estudiante.
- PK sugerida: `transaction_id`
- FK para cruce: `student_id`
- Problemas detectados: posibles duplicados, `timestamp` puede venir como string, `status` puede tener variantes como "APPROVED" / "approved", `amount` puede tener valores nulos o negativos.
- Reglas Silver: parsear `timestamp` a datetime, lowercase en `status` y `card_type`, filtrar registros con `amount <= 0`, deduplicar por `transaction_id`.

---

## Prompt 2 — Reglas de limpieza Raw → Silver (transactions)

**Objetivo:** Definir reglas concretas de transformación para pasar la fuente de transacciones de Raw a Silver/standardized.

**Prompt utilizado:**
```
Tengo una fuente de datos en capa Raw: transactions.json con los campos:
transaction_id, student_id, timestamp, amount, card_type,
status, ip_country, device_type, enrollment_period.

Genera una propuesta de limpieza detallada para pasarla a Silver. Considera:
- manejo de valores nulos en cada campo
- tratamiento de duplicados (criterio para deduplicar)
- normalización del campo status (puede venir en mayúsculas o minúsculas)
- conversión de timestamp a datetime de pandas
- validación de columnas numéricas (amount)
- creación de columnas derivadas útiles para análisis temporal
- estandarización de card_type

Devuélveme la respuesta como pasos ordenados con:
1. problema detectado
2. regla de limpieza sugerida
3. ejemplo de transformación en Python/pandas
4. justificación de la regla
```

**Respuesta resumida del modelo:**
El modelo propuso los siguientes pasos (implementados en `03_silver_standardized.py`):
1. `pd.to_datetime(df['timestamp'], errors='coerce')` para parsear fechas.
2. `df['status'].str.lower().str.strip()` para normalizar estado.
3. `df.drop_duplicates(subset=['transaction_id'])` para deduplicar.
4. `df['amount'] = pd.to_numeric(df['amount'], errors='coerce')` y filtrar ≤ 0.
5. Crear `hora_dia = df['timestamp'].dt.hour`, `dia_semana = df['timestamp'].dt.day_name()`.
6. `df['is_approved'] = (df['status'] == 'approved').astype(int)` para flag binario.

---

## Prompt 3 — Diseño de la capa Gold para responder preguntas de negocio

**Objetivo:** Diseñar las tablas de salida Gold que respondan las 6 preguntas del negocio.

**Prompt utilizado:**
```
Tengo un dataset integrado de transacciones de matrícula universitaria que contiene:
transaction_id, student_id, timestamp, amount, card_type, status, is_approved,
hora_dia, dia_semana, dia_semana_num, enrollment_period, career_name, faculty_name, fee_amount.

El objetivo del proyecto es analizar los picos de uso del sistema para escalar
infraestructura. Las preguntas de negocio son:
1. ¿En qué horas del día se concentra el mayor número de transacciones?
2. ¿Qué días de la semana presentan mayor carga?
3. ¿Qué períodos de matrícula generan los picos más altos?
4. ¿Qué facultad/carrera concentra mayor volumen?
5. ¿Cuál es la tasa de aprobación vs rechazo por período?
6. ¿Qué franjas horarias combinan alto volumen + alta tasa de rechazo?

Propón:
1. qué datasets o vistas resumen deberían construirse
2. qué columnas tendría cada salida
3. qué métricas deberían calcularse
4. qué nivel de agregación conviene usar
5. qué nombre de archivo tendría cada salida en data/gold/
```

**Respuesta resumida del modelo:**
El modelo propuso exactamente las 5 tablas Gold implementadas:
- `gld_picos_horarios`: agrupar por `hora_dia`, calcular count, tasa_aprobacion, ranking.
- `gld_carga_por_dia_semana`: agrupar por `dia_semana_num`, ordenar de lunes a domingo.
- `gld_volumen_por_carrera_facultad`: agrupar por `career_name` y `faculty_name`.
- `gld_franjas_criticas`: crear franjas de 2h con `hora_dia // 2`, detectar outliers con percentiles.
- `gld_fact_transacciones_matricula`: tabla maestra sin agregación para drill-down.

---

## Prompt 4 — Generación del script de integración (JOIN)

**Objetivo:** Generar el código Python para unir las dos fuentes estandarizadas.

**Prompt utilizado:**
```
Tengo dos fuentes de datos estandarizadas:
- std_transactions.parquet: campos relevantes: transaction_id, student_id,
  enrollment_period (formato "Inicio-2024"), hora_dia, dia_semana, is_approved, amount
- std_students_enrollments.parquet: campos: student_id, career_name, faculty_name,
  enrollment_id, period (formato "Inicio"), year (int), fee_amount

Quiero integrarlas en una capa Silver Integrated.

Ayúdame a definir:
1. qué campo usar para unir ambas fuentes
2. cómo manejar que el período en transactions está en "Inicio-2024" y en students en "Inicio" + 2024
3. qué estrategia usar cuando no hay match exacto de período (fallback)
4. qué columnas conservar en el dataset integrado
5. cómo generar una tabla de cobertura (todos los estudiantes con flags)

Genera el código Python con comentarios explicativos.
```

**Respuesta del modelo:** El modelo propuso:
1. JOIN por `student_id` + período descompuesto (`split("-")`).
2. Estrategia de JOIN exacto primero, con fallback a la matrícula más reciente por estudiante.
3. Uso de `pd.concat` para unir transacciones con y sin match.
4. Tabla de cobertura con `isin()` para flags booleanos.
Este código fue adaptado e implementado en `04_silver_integrated.py`.

---

## Prompt 5 — Diseño del Star Schema (metodología Hefesto)

**Objetivo:** Transformar la solución analítica en un Star Schema para la capa Gold.

**Prompt utilizado:**
```
Quiero transformar mi solución analítica de transacciones de matrícula universitaria
en un Star Schema como parte de la capa Gold.

El caso de negocio es: analizar picos de uso del sistema de pagos para escalar
infraestructura en la Universidad XYZ.

Usando una lógica cercana a la metodología Hefesto, ayúdame a proponer:
- una tabla de hechos con sus métricas
- dimensiones necesarias con sus atributos
- primary keys y foreign keys
- nivel de granularidad de la tabla de hechos
- relación del modelo con las preguntas del negocio (¿qué dimensión responde qué pregunta?)

Justifica por qué cada dimensión y cada métrica son relevantes para el análisis
de escalamiento de recursos.
```

**Respuesta resumida del modelo:**
- **Hecho:** `FACT_TRANSACCIONES` a granularidad de transacción individual.
- **DIM_TIEMPO:** permite análisis por hora, día, período → responde preguntas 1, 2, 3.
- **DIM_CARRERA:** permite segmentación por unidad académica → responde preguntas 3 y 4.
- **DIM_TARJETA:** permite análisis de tasas de rechazo por tipo de tarjeta → pregunta 5.
- **DIM_ESTUDIANTE:** enriquece el análisis demográfico y de cobertura.
- Métricas del hecho: `amount`, `is_approved`, `fee_amount`.
- Justificación Hefesto: el análisis parte de las preguntas del negocio, identifica indicadores (tasas de aprobación, volumen por hora), define perspectivas (tiempo, carrera, tarjeta) y construye las dimensiones desde esas perspectivas.
