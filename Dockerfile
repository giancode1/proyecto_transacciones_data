FROM python:3.11-slim

WORKDIR /app

# Dependencia del sistema para psycopg2
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV RUNNING_IN_CONTAINER=1

CMD ["python", "run_pipeline.py"]
