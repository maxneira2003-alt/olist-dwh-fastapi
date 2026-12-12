# AGENTS.md

## 1. Contexto del proyecto
Proyecto de Ingeniería de Datos moderna (**Analytics Engineering + Data Serving**) en Python (`olist-dwh-fastapi`) que construye un Mini Data Warehouse local por capas (**Bronce → Plata → Oro**) sobre el esquema transaccional de e-commerce **Olist** usando **DuckDB** y **dbt-core** (`dbt-duckdb`), valida la calidad de los datos mediante pruebas declarativas en SQL y expone indicadores de negocio a través de una API REST documentada en **FastAPI** (con `Dockerfile` opcional y lanzador directo `run_api.py`).

## 2. Convenciones de idioma y estilo
- Documentación, bitácora, descripciones de OpenAPI/Swagger, commits y Pull Requests en **español** (se permiten términos técnicos estándar en inglés).
- Código Python, modelos SQL, nombres de archivos y columnas sin tildes ni `ñ`, manteniendo consistencia en todo el proyecto.
- Linting y formato obligatorios con `ruff` (`ruff check .` y `ruff format --check .`).

## 3. Entorno y dependencias
- Python 3.12 en entorno virtual local (`.venv`).
- Dependencias declaradas en `requirements.txt` (`duckdb`, `dbt-core`, `dbt-duckdb`, `fastapi`, `uvicorn[standard]`, `httpx`, `pandas`, `pytest`, `ruff`, `spyder-kernels`).
- 100 % local y reproducible sin servicios pagos ni credenciales externas.

## 4. Rol del agente
- **Antigravity (Agente único, bajo autorización del usuario):**
  - Diseña la arquitectura de capas, mantiene `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `docs/BITACORA.md` y `README.md`.
  - Implementa ingesta Bronce en `src/olist_dwh/`, modelos SQL Plata/Oro y tests en `dbt_project/`, y API REST en `src/olist_dwh/api/`.
  - Escribe pruebas 100 % offline en `tests/` cubriendo generación sintética, ingesta DuckDB y endpoints FastAPI con `TestClient`.
  - Valida `dbt build`, `ruff check .`, `ruff format --check .` y `pytest -v` antes de subir cambios a GitHub.

## 5. Flujo de Git y definición de terminado
- No subir `.venv/`, `data/raw/*.csv`, `data/warehouse/*.duckdb`, `dbt_project/target/` ni `dbt_project/logs/`.
- Mensajes de commit claros en español con prefijo convencional (`feat:`, `fix:`, `test:`, `docs:`, `chore:`).
- Respetar la protección de `main` mediante ramas y Pull Requests tras el commit inicial.
- Una tarea se considera terminada cuando `dbt build`, `ruff check .`, `ruff format --check .` y `pytest -v` pasan sin errores ni advertencias.
