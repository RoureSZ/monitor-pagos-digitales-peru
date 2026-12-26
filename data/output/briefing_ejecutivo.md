# Briefing Ejecutivo — Monitor de Pagos Digitales Perú (BCRP)

- **Generado:** 2026-12-26 13:42:04
- **Snapshot origen:** `2026-12-26T13:39:38` (corte máx.: `2026-11`)
- **Base de datos:** `DW_PagosDigitalesPeru`
- **Motor de briefing:** Híbrido (secciones 1–3 exactas en Python + sección 4 con `qwen2.5:7b`)
- **Alertas activas:** 5

---

## 1. Estado del ETL y calidad de datos
- **Archivos procesados:** 10 CSV (`552` series en catálogo).
- **Cobertura de datos:** 22,044 datos válidos de 52,992 celdas (41.60 %).
- **Fechas inválidas:** 0.
- **Corrección de cabecera (`hdr_fix`):** 1 archivo(s) (`01_pagos_inmediatos_alias.csv`).

## 2. Principales indicadores del mercado de pagos

| Dominio | Corte | Indicadores clave |
| :--- | :---: | :--- |
| **IPD (Pagos Digitales)** | `2026-10` | S/ 661.64 mil M (MoM +1.90 %, YoY +5.53 %). Alto valor: S/ 518.69 mil M; Bajo valor: S/ 429.26 mil M; Pagos inmediatos: S/ 44.19 mil M; Tarjetas de pago (total): S/ 19.61 mil M; Retiro de efectivo: S/ 41.21 mil M. |
| **Billeteras con alias (interbancario)** | `2026-10` | S/ 20.87 mil M (YoY +46.87 %): VisaDirect S/ 14.38 mil M y CCE S/ 6.49 mil M; 301.95 mill. ops.; ticket S/ 69.11. |
| **Transferencias CCE** | `2026-11` | S/ 62.11 mil M total: Inmediatas S/ 28.59 mil M (46.04 %), Crédito S/ 33.51 mil M. |
| **Cheques rechazados (CCE)** | `2026-11` | S/ 63.85 mill. (tasa del sistema: 0.86 %). Top 5 por monto: Crédito (S/ 26.02 mill., 2.01 %); BBVA (S/ 13.13 mill., 1.14 %); Scotiabank (S/ 9.55 mill., 0.99 %); Interbank (S/ 4.13 mill., 0.53 %); Interamericano (S/ 2.70 mill., 1.03 %). |
| **Adquirencia** | `2026-10` | S/ 12.73 mil M (1.55 % en moneda extranjera). |
| **Pricing y spreads (Total Comercios)** | `2026-10` | Intercambio: 1.5815 %; Spread adquirente: 0.4196 pp; Spread facilitador: 1.0632 pp. |
| **Canales — Cajeros (ATM)** | `2026-07` | Total: S/ 14.94 mil M (Retiro: S/ 14.69 mil M; Pagos: S/ 242.41 mill.). |
| **Canales — Banca virtual (total)** | `2025-06` | S/ 239.81 mil M (último corte publicado). |

## 3. Alertas activas y riesgos a monitorear
- **[ALTA] `PRICING_SPREAD_NEGATIVO`:** Restaurantes presenta spread adquirente negativo (-0.0384 pp). (corte `2026-10`)
- **[MEDIA] `RIESGO_CHEQUES`:** Crédito alcanza tasa de rechazo de cheques de 2.01%. (corte `2026-11`)
- **[MEDIA] `RIESGO_CHEQUES`:** Mibanco alcanza tasa de rechazo de cheques de 5.88%. (corte `2026-11`)
- **[MEDIA] `REZAGO_PUBLICACION`:** Banca virtual (total) corta en 2025-06, 17 meses detrás del corte más reciente (2026-11). (corte `2025-06`)
- **[INFO] `HEADER_FIX`:** Archivos que requirieron hdr_fix: 01_pagos_inmediatos_alias.csv.

## 4. Lectura ejecutiva y acciones recomendadas
### Lectura ejecutiva
El corte actual muestra un incremento en los pagos digitales, con un valor alto de S/ 518.69 mil M y un valor bajo de S/ 429.26 mil M. Además, se observa un rezago significativo en la publicación de datos de banca virtual, que se encuentra 17 meses detrás del corte más reciente. El spread adquirente para restaurantes es negativo, lo que requiere revisión.

### Acciones recomendadas de seguimiento
- **Monitorear evolución de pagos digitales:** Analizar la tendencia en los próximos cortes para confirmar si el crecimiento persiste.
- **Auditar publicación de datos:** Verificar si el rezago en la publicación de datos de banca virtual persiste y documentar cualquier cambio en el formato de los archivos.
- **Revisar origen del spread negativo:** Investigar las causas del spread adquirente negativo en restaurantes y su evolución en futuros cortes.
- **Monitorear tasa de rechazo de cheques:** Seguir el comportamiento de las tasas de rechazo de cheques, especialmente en instituciones como Crédito y Mibanco.
