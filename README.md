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

```

| Paso | Script | Qué hace |
| :---: | :--- | :--- |
| **`[1/5]`** | `notebooks/01_etl_limpieza.py` | Normaliza los 10 CSV (`cp1252`), aplica `hdr_fix` automático en `01_pagos_inmediatos_alias.csv` y audita la ingesta. |
| **`[2/5]`** | `notebooks/02_modelo_dimensional.py` | Genera el esquema estrella: `dim_fecha`, `dim_dominio`, `dim_institucion`, `dim_comercio_segmento`, `dim_serie`, `fact_pagos_mensual` y `audit_etl_ingesta`. |
| **`[3/5]`** | `automation/load_dw_sql.py` | Recarga `DW_PagosDigitalesPeru` preservando el historial `audit_etl_corridas` y valida `diff = 0`. |
| **`[4/5]`** | `automation/export_snapshot_kpis.py` | Registra la corrida en SQL Server y exporta `data/output/snapshot_kpis.json` con KPIs y alertas activas. |
| **`[5/5]`** | `automation/generate_briefing.py` | Python redacta las **secciones 1–3 exactas** (0 % alucinación numérica) y **Ollama (`qwen2.5:7b`)** genera la **sección 4** (lectura ejecutiva y acciones). Si Ollama no responde, emite aviso sin abortar la carga de datos. |

---

## 🖼️ Evidencias

| Auditoría de ingesta ETL | Esquema estrella en SQL Server (SSMS) |
| :---: | :---: |
| ![Auditoría de ingesta ETL](assets/01_ingesta_etl_auditoria.png) | ![Esquema estrella en SSMS](assets/02_star_schema_ssms.png) |

---

## 🗂️ Estructura del repositorio

```text
monitor-pagos-digitales-peru/
├── assets/                   # Capturas de auditoría ETL y esquema estrella
├── automation/               # Orquestación (.bat), carga SQL, snapshot y briefing IA
│   ├── .env.example          # Plantilla de variables de entorno
│   └── run_pipeline.bat      # Ejecutor completo [1/5] → [5/5]
├── data/
│   ├── raw/                  # 10 CSV fuente del BCRP
│   ├── processed/            # Tablas limpias y modelo dimensional (dw/)
│   └── output/               # Briefing ejecutivo generado (briefing_ejecutivo.md)
├── notebooks/                # Scripts de inspección, limpieza y modelado dimensional
├── powerbi/                  # Dashboard conectado a DW_PagosDigitalesPeru (.pbix)
└── sql/                      # DDL del esquema, vistas KPI y auditoría de corridas
