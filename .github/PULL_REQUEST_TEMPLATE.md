## Objetivo del PR
- Hito / tarea que resuelve:

## Cambios principales
-

## Cómo probarlo localmente
1. Activar entorno: `.venv\Scripts\Activate.ps1` (Windows) o `source .venv/bin/activate` (Linux)
2. Ejecutar pipeline + dbt:
   - `python -m olist_dwh.sample_data`
   - `python -m olist_dwh.ingest`
   - `dbt build --project-dir dbt_project --profiles-dir dbt_project`
3. Ejecutar calidad y pruebas:
   - `ruff format --check .`
   - `ruff check .`
   - `pytest -v`

## Checklist antes de merge
- [ ] El código está dentro de una rama separada (no en `main`).
- [ ] `dbt build` pasa 100 % de modelos y tests SQL.
- [ ] `ruff check .` y `ruff format --check .` pasan sin errores.
- [ ] `pytest -v` pasa sin errores ni advertencias.
- [ ] No se subieron `.venv`, CSVs crudos, archivos `.duckdb` ni carpetas `dbt_project/target/`.
