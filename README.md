# 📊 Monitor de Pagos Digitales Perú (BCRP)

![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)
![SQL Server](https://img.shields.io/badge/SQL_Server-DW-CC2927?logo=microsoftsqlserver&logoColor=white)
![Power BI](https://img.shields.io/badge/Power_BI-Dashboard-F2C811?logo=powerbi&logoColor=black)
![Ollama](https://img.shields.io/badge/Ollama-qwen2.5:7b-000000?logo=ollama&logoColor=white)
![Status](https://img.shields.io/badge/Pipeline-5%2F5_Automatizado-2EA44F)

Pipeline ETL automatizado de extremo a extremo que transforma las series públicas del **Banco Central de Reserva del Perú (BCRP)** en un **Data Warehouse en SQL Server**, visualizaciones en **Power BI** y un **briefing ejecutivo híbrido** generado con IA local (**Ollama `qwen2.5:7b`**).

---

## 📌 Resumen del proyecto

| Métrica | Valor |
| :--- | :---: |
| **Archivos fuente (BCRP)** | `10` CSV |
| **Series procesadas** | `552` |
| **Datos válidos cargados** | `22,044` |
| **Cobertura temporal (`dim_fecha`)** | `2019-01` → `2027-12` *(dinámica)* |
| **Validación de integridad SQL** | `diff = 0` en los 10 dominios |
| **Motor de briefing** | Híbrido: Python (exacto) + `qwen2.5:7b` (local) |

---

## ⚙️ Arquitectura del pipeline

```text
[10 CSV BCRP] ─► [1/5] ETL Limpieza (Python)
                      │
                      ▼
                 [2/5] Modelo Dimensional (Esquema Estrella)
                      │
                      ▼
                 [3/5] Carga Transaccional ─► SQL Server (DW_PagosDigitalesPeru) ──► Power BI
                      │
                      ▼
                 [4/5] Snapshot KPIs y Alertas (JSON + audit_etl_corridas)
                      │
                      ▼
                 [5/5] Briefing Ejecutivo Híbrido (Python + Ollama qwen2.5:7b) ─► briefing_ejecutivo.md
