# Imagen liviana opcional para servir la API REST Olist Mini Data Warehouse
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    OLIST_DWH_DB_PATH=/app/data/warehouse/olist.duckdb

WORKDIR /app

# Instalar dependencias Python del proyecto
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /app/requirements.txt

# Copiar codigo fuente, proyecto dbt y directorios de datos
COPY src/ /app/src/
COPY dbt_project/ /app/dbt_project/
COPY data/ /app/data/

# Construir warehouse de ejemplo si no se monto un volumen con olist.duckdb
RUN if [ ! -f "$OLIST_DWH_DB_PATH" ]; then \
      python -m olist_dwh.sample_data \
      && python -m olist_dwh.ingest \
      && dbt build --project-dir dbt_project --profiles-dir dbt_project; \
    fi

EXPOSE 8000

CMD ["uvicorn", "olist_dwh.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
