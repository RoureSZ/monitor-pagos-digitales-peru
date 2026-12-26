\# Monitor de Pagos Digitales Perú (BCRP)



Pipeline ETL automatizado, Data Warehouse en SQL Server, dashboard en Power BI y generación de \*\*briefing ejecutivo híbrido\*\* con LLM local (\*\*Ollama `qwen2.5:7b`\*\*) a partir de series públicas del \*\*Banco Central de Reserva del Perú (BCRP)\*\*.



\## Arquitectura del pipeline (`automation\\run\_pipeline.bat`)



1\. \*\*`\[1/5]` Limpieza y normalización (`notebooks\\01\_etl\_limpieza.py`)\*\*

&#x20;  - Procesa \*\*10 archivos CSV\*\* del BCRP (`552` series, `22,044` datos válidos), corrige codificación/cabeceras (`hdr\_fix` automático en `01\_pagos\_inmediatos\_alias.csv`) y genera auditoría de ingesta.

2\. \*\*`\[2/5]` Modelo dimensional (`notebooks\\02\_modelo\_dimensional.py`)\*\*

&#x20;  - Construye el esquema estrella (`dim\_fecha` dinámica desde `2019-01` hasta diciembre del año siguiente, `dim\_dominio`, `dim\_institucion`, `dim\_comercio\_segmento`, `dim\_serie`, `fact\_pagos\_mensual` y `audit\_etl\_ingesta`).

3\. \*\*`\[3/5]` Carga transaccional SQL Server (`automation\\load\_dw\_sql.py`)\*\*

&#x20;  - Recarga `DW\_PagosDigitalesPeru` preservando el historial `audit\_etl\_corridas` y validando integridad (`diff = 0` en los 10 dominios).

4\. \*\*`\[4/5]` Exportación de KPIs y alertas (`automation\\export\_snapshot\_kpis.py`)\*\*

&#x20;  - Registra la corrida en SQL Server y genera `data/output/snapshot\_kpis.json` con indicadores y alertas activas.

5\. \*\*`\[5/5]` Briefing ejecutivo híbrido (`automation\\generate\_briefing.py`)\*\*

&#x20;  - Python construye las \*\*secciones 1–3 exactas\*\* (0 % error en cifras, unidades y cortes).

&#x20;  - \*\*Ollama (`qwen2.5:7b`)\*\* redacta la \*\*sección 4\*\* (lectura ejecutiva y acciones recomendadas).

&#x20;  - Si Ollama no responde en `localhost:11434`, el `.bat` emite un aviso sin interrumpir la actualización de datos ni del snapshot.



\## Capturas y estructura



\- `assets/` — Evidencias de ingesta/auditoría y esquema estrella en SSMS.

\- `powerbi/monitor\_pagos\_digitales\_peru.pbix` — Dashboard conectado a `DW\_PagosDigitalesPeru`.

\- `sql/` — Scripts de esquema, vistas KPI y auditoría de corridas.

\- `data/output/briefing\_ejecutivo.md` — Ejemplo de reporte ejecutivo generado.



!\[Auditoría de ingesta ETL](assets/01\_ingesta\_etl\_auditoria.png)

!\[Esquema estrella en SSMS](assets/02\_star\_schema\_ssms.png)



\## Ejecución rápida



1\. Copia `automation\\.env.example` a `automation\\.env` y ajusta tus parámetros de SQL Server y Ollama.

2\. Verifica que \*\*Ollama\*\* esté abierto con el modelo descargado:

&#x20;  ```powershell

&#x20;  ollama pull qwen2.5:7b

