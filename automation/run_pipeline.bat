@echo off
chcp 65001 > nul
cd /d "%~dp0\.."

echo [1/5] Limpieza y normalizacion de CSVs BCRP...
python notebooks\01_etl_limpieza.py || exit /b %ERRORLEVEL%

echo [2/5] Construccion del modelo dimensional...
python notebooks\02_modelo_dimensional.py || exit /b %ERRORLEVEL%

echo [3/5] Recarga transaccional en SQL Server (DW_PagosDigitalesPeru)...
python automation\load_dw_sql.py || exit /b %ERRORLEVEL%

echo [4/5] Exportacion de snapshot KPIs y alertas...
python automation\export_snapshot_kpis.py || exit /b %ERRORLEVEL%

echo [5/5] Generacion de briefing ejecutivo (hibrido + Ollama)...
curl.exe -fsS --max-time 5 http://localhost:11434/api/tags > nul 2>&1
if errorlevel 1 (
    echo [AVISO] Ollama no responde en localhost:11434. Se omite [5/5]; datos, SQL y snapshot quedaron actualizados.
    exit /b 0
)
python automation\generate_briefing.py || (
    echo [AVISO] Fallo la generacion del briefing en [5/5]. Revisa automation\logs\pipeline_etl.log.
    exit /b 0
)

echo Pipeline completo finalizado OK.
