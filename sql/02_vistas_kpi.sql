USE DW_PagosDigitalesPeru;
GO

/* ============================================================================
   1. vw_kpi_billeteras_alias
   Dominio: 01_pagos_inmediatos_alias.csv (Yape, Plin, Otras, VisaDirect, CCE)
   Métricas: monto, operaciones, ticket promedio, share, MoM y YoY
   ============================================================================ */
CREATE OR ALTER VIEW dbo.vw_kpi_billeteras_alias AS
WITH mapa AS (
    SELECT v.riel_grupo, v.billetera, v.es_total_riel, v.cod_monto, v.cod_num
    FROM (VALUES
        (N'Intrabancaria',              N'Total',            1, 'PN42661EM', 'PN42671EM'),
        (N'Intrabancaria',              N'Yape',             0, 'PN42662EM', 'PN42672EM'),
        (N'Intrabancaria',              N'Plin',             0, 'PN42663EM', 'PN42673EM'),
        (N'Intrabancaria',              N'Otras billeteras', 0, 'PN42664EM', 'PN42674EM'),
        (N'Interbancaria',              N'Total',            1, 'PN42665EM', 'PN42675EM'),
        (N'Interbancaria - VisaDirect', N'Total',            1, 'PN42666EM', 'PN42676EM'),
        (N'Interbancaria - VisaDirect', N'Yape',             0, 'PN42667EM', 'PN42677EM'),
        (N'Interbancaria - VisaDirect', N'Plin',             0, 'PN42668EM', 'PN42678EM'),
        (N'Interbancaria - VisaDirect', N'Otras billeteras', 0, 'PN42669EM', 'PN42679EM'),
        (N'Interbancaria - CCE',        N'Total',            1, 'PN42670EM', 'PN42680EM')
    ) v(riel_grupo, billetera, es_total_riel, cod_monto, cod_num)
),
base AS (
    SELECT
        d.fecha_key,
        d.fecha,
        d.anio,
        d.mes,
        d.anio_mes,
        d.etapa_mercado,
        m.riel_grupo,
        m.billetera,
        m.es_total_riel,
        m.cod_monto,
        m.cod_num,
        CAST(fm.valor_unidad_base AS DECIMAL(28, 6)) AS monto_soles,
        CAST(fn.valor_unidad_base AS DECIMAL(28, 6)) AS num_operaciones
    FROM mapa m
    INNER JOIN dbo.dim_serie sm          ON sm.codigo_serie = m.cod_monto
    INNER JOIN dbo.fact_pagos_mensual fm ON fm.serie_key    = sm.serie_key
    INNER JOIN dbo.dim_serie sn          ON sn.codigo_serie = m.cod_num
    INNER JOIN dbo.fact_pagos_mensual fn ON fn.serie_key    = sn.serie_key
                                        AND fn.fecha_key    = fm.fecha_key
    INNER JOIN dbo.dim_fecha d           ON d.fecha_key     = fm.fecha_key
),
ventanas AS (
    SELECT
        b.*,
        MAX(CASE WHEN b.es_total_riel = 1 THEN b.monto_soles END)
            OVER (PARTITION BY b.fecha_key, b.riel_grupo) AS total_riel_monto,
        MAX(CASE WHEN b.riel_grupo = N'Interbancaria' AND b.billetera = N'Total' THEN b.monto_soles END)
            OVER (PARTITION BY b.fecha_key) AS total_interbancario_monto,
        LAG(b.fecha, 1)            OVER (PARTITION BY b.riel_grupo, b.billetera ORDER BY b.fecha_key) AS fecha_m1,
        LAG(b.monto_soles, 1)      OVER (PARTITION BY b.riel_grupo, b.billetera ORDER BY b.fecha_key) AS monto_m1,
        LAG(b.num_operaciones, 1)  OVER (PARTITION BY b.riel_grupo, b.billetera ORDER BY b.fecha_key) AS num_m1,
        LAG(b.fecha, 12)           OVER (PARTITION BY b.riel_grupo, b.billetera ORDER BY b.fecha_key) AS fecha_m12,
        LAG(b.monto_soles, 12)     OVER (PARTITION BY b.riel_grupo, b.billetera ORDER BY b.fecha_key) AS monto_m12,
        LAG(b.num_operaciones, 12) OVER (PARTITION BY b.riel_grupo, b.billetera ORDER BY b.fecha_key) AS num_m12
    FROM base b
)
SELECT
    fecha_key, fecha, anio, mes, anio_mes, etapa_mercado,
    riel_grupo, billetera, es_total_riel, cod_monto, cod_num,
    monto_soles,
    num_operaciones,
    CAST(monto_soles / NULLIF(num_operaciones, 0) AS DECIMAL(18, 2)) AS ticket_promedio_soles,
    CAST(100.0 * monto_soles / NULLIF(total_riel_monto, 0) AS DECIMAL(10, 2)) AS share_en_riel_pct,
    CAST(CASE
        WHEN riel_grupo IN (N'Interbancaria - VisaDirect', N'Interbancaria - CCE')
             AND es_total_riel = 1
        THEN 100.0 * monto_soles / NULLIF(total_interbancario_monto, 0)
    END AS DECIMAL(10, 2)) AS share_en_interbancario_pct,
    CAST(CASE WHEN DATEDIFF(MONTH, fecha_m1, fecha) = 1
              THEN 100.0 * (monto_soles - monto_m1) / NULLIF(monto_m1, 0) END AS DECIMAL(10, 2)) AS mom_monto_pct,
    CAST(CASE WHEN DATEDIFF(MONTH, fecha_m12, fecha) = 12
              THEN 100.0 * (monto_soles - monto_m12) / NULLIF(monto_m12, 0) END AS DECIMAL(10, 2)) AS yoy_monto_pct,
    CAST(CASE WHEN DATEDIFF(MONTH, fecha_m1, fecha) = 1
              THEN 100.0 * (num_operaciones - num_m1) / NULLIF(num_m1, 0) END AS DECIMAL(10, 2)) AS mom_operaciones_pct,
    CAST(CASE WHEN DATEDIFF(MONTH, fecha_m12, fecha) = 12
              THEN 100.0 * (num_operaciones - num_m12) / NULLIF(num_m12, 0) END AS DECIMAL(10, 2)) AS yoy_operaciones_pct
FROM ventanas;
GO

/* ============================================================================
   2. vw_kpi_ipd_y_medios
   Dominios: 02_inst_monto_total.csv y 03_inst_num_total.csv
   Métricas: IPD, bajo valor, instrumentos, retiro de efectivo, ticket, MoM/YoY
   ============================================================================ */
CREATE OR ALTER VIEW dbo.vw_kpi_ipd_y_medios AS
WITH mapa AS (
    SELECT v.categoria_macro, v.instrumento, v.es_subtotal, v.cod_monto, v.cod_num
    FROM (VALUES
        (N'Alto Valor',  N'Alto valor (total)',                      1, 'PN42156EM', 'PN42185EM'),
        (N'Indicador',   N'IPD (Pagos Digitales)',                   1, 'PN42181EM', 'PN42210EM'),
        (N'Bajo Valor',  N'Bajo valor (total)',                      1, 'PN42160EM', 'PN42189EM'),
        (N'Bajo Valor',  N'Cheques (total)',                         1, 'PN42161EM', 'PN42190EM'),
        (N'Bajo Valor',  N'Tarjetas de pago (total)',                1, 'PN42164EM', 'PN42193EM'),
        (N'Bajo Valor',  N'Débito (total)',                          1, 'PN42165EM', 'PN42194EM'),
        (N'Bajo Valor',  N'Débito - No presencial',                  0, 'PN42166EM', 'PN42195EM'),
        (N'Bajo Valor',  N'Débito - Presencial',                     0, 'PN42167EM', 'PN42196EM'),
        (N'Bajo Valor',  N'Crédito (total)',                         1, 'PN42168EM', 'PN42197EM'),
        (N'Bajo Valor',  N'Crédito - No presencial',                 0, 'PN42169EM', 'PN42198EM'),
        (N'Bajo Valor',  N'Crédito - Presencial',                    0, 'PN42170EM', 'PN42199EM'),
        (N'Bajo Valor',  N'Transferencias intrabancarias',           0, 'PN42171EM', 'PN42200EM'),
        (N'Bajo Valor',  N'Transferencias interbancarias (total)',   1, 'PN42174EM', 'PN42203EM'),
        (N'Bajo Valor',  N'Transf. crédito vía CCE',                 0, 'PN42175EM', 'PN42204EM'),
        (N'Bajo Valor',  N'Pagos inmediatos (total)',                1, 'PN42176EM', 'PN42205EM'),
        (N'Bajo Valor',  N'Pagos inmediatos - Vía CCE',              0, 'PN42177EM', 'PN42206EM'),
        (N'Bajo Valor',  N'Pagos inmediatos - Vía VisaDirect',       0, 'PN42178EM', 'PN42207EM'),
        (N'Bajo Valor',  N'Débitos directos',                        0, 'PN42179EM', 'PN42208EM'),
        (N'Bajo Valor',  N'Dinero electrónico',                      0, 'PN42180EM', 'PN42209EM'),
        (N'Efectivo',    N'Retiro de efectivo (total)',              1, 'PN42182EM', 'PN42212EM'),
        (N'Efectivo',    N'Retiro de efectivo - Débito',             0, 'PN42183EM', 'PN42213EM'),
        (N'Efectivo',    N'Retiro de efectivo - Crédito',            0, 'PN42184EM', 'PN42214EM')
    ) v(categoria_macro, instrumento, es_subtotal, cod_monto, cod_num)
),
base AS (
    SELECT
        d.fecha_key, d.fecha, d.anio, d.mes, d.anio_mes, d.etapa_mercado,
        m.categoria_macro, m.instrumento, m.es_subtotal,
        CAST(fm.valor_unidad_base AS DECIMAL(28, 6)) AS monto_soles,
        CAST(fn.valor_unidad_base AS DECIMAL(28, 6)) AS num_operaciones
    FROM mapa m
    INNER JOIN dbo.dim_serie sm          ON sm.codigo_serie = m.cod_monto
    INNER JOIN dbo.fact_pagos_mensual fm ON fm.serie_key    = sm.serie_key
    INNER JOIN dbo.dim_serie sn          ON sn.codigo_serie = m.cod_num
    INNER JOIN dbo.fact_pagos_mensual fn ON fn.serie_key    = sn.serie_key
                                        AND fn.fecha_key    = fm.fecha_key
    INNER JOIN dbo.dim_fecha d           ON d.fecha_key     = fm.fecha_key
),
ventanas AS (
    SELECT
        b.*,
        MAX(CASE WHEN b.instrumento = N'Bajo valor (total)' THEN b.monto_soles END)
            OVER (PARTITION BY b.fecha_key) AS bajo_valor_monto,
        MAX(CASE WHEN b.instrumento = N'Bajo valor (total)' THEN b.num_operaciones END)
            OVER (PARTITION BY b.fecha_key) AS bajo_valor_num,
        LAG(b.fecha, 1)            OVER (PARTITION BY b.instrumento ORDER BY b.fecha_key) AS fecha_m1,
        LAG(b.monto_soles, 1)      OVER (PARTITION BY b.instrumento ORDER BY b.fecha_key) AS monto_m1,
        LAG(b.num_operaciones, 1)  OVER (PARTITION BY b.instrumento ORDER BY b.fecha_key) AS num_m1,
        LAG(b.fecha, 12)           OVER (PARTITION BY b.instrumento ORDER BY b.fecha_key) AS fecha_m12,
        LAG(b.monto_soles, 12)     OVER (PARTITION BY b.instrumento ORDER BY b.fecha_key) AS monto_m12,
        LAG(b.num_operaciones, 12) OVER (PARTITION BY b.instrumento ORDER BY b.fecha_key) AS num_m12
    FROM base b
)
SELECT
    fecha_key, fecha, anio, mes, anio_mes, etapa_mercado,
    categoria_macro, instrumento, es_subtotal,
    monto_soles,
    num_operaciones,
    CAST(monto_soles / NULLIF(num_operaciones, 0) AS DECIMAL(18, 2)) AS ticket_promedio_soles,
    CAST(CASE WHEN categoria_macro = N'Bajo Valor'
              THEN 100.0 * monto_soles / NULLIF(bajo_valor_monto, 0) END AS DECIMAL(10, 2)) AS pct_sobre_bajo_valor_monto,
    CAST(CASE WHEN categoria_macro = N'Bajo Valor'
              THEN 100.0 * num_operaciones / NULLIF(bajo_valor_num, 0) END AS DECIMAL(10, 2)) AS pct_sobre_bajo_valor_num,
    CAST(CASE WHEN DATEDIFF(MONTH, fecha_m1, fecha) = 1
              THEN 100.0 * (monto_soles - monto_m1) / NULLIF(monto_m1, 0) END AS DECIMAL(10, 2)) AS mom_monto_pct,
    CAST(CASE WHEN DATEDIFF(MONTH, fecha_m12, fecha) = 12
              THEN 100.0 * (monto_soles - monto_m12) / NULLIF(monto_m12, 0) END AS DECIMAL(10, 2)) AS yoy_monto_pct,
    CAST(CASE WHEN DATEDIFF(MONTH, fecha_m1, fecha) = 1
              THEN 100.0 * (num_operaciones - num_m1) / NULLIF(num_m1, 0) END AS DECIMAL(10, 2)) AS mom_operaciones_pct,
    CAST(CASE WHEN DATEDIFF(MONTH, fecha_m12, fecha) = 12
              THEN 100.0 * (num_operaciones - num_m12) / NULLIF(num_m12, 0) END AS DECIMAL(10, 2)) AS yoy_operaciones_pct
FROM ventanas;
GO

/* ============================================================================
   3. vw_kpi_cheques_rechazo_banco
   Dominio: 05_cce_cheques_inst_total.csv (PN42373EM - PN42516EM)
   Métricas: recibidos vs rechazados por institución, tasa rechazo, ticket, share
   ============================================================================ */
CREATE OR ALTER VIEW dbo.vw_kpi_cheques_rechazo_banco AS
WITH piv AS (
    SELECT
        f.fecha_key,
        f.institucion_key,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN42373EM' AND 'PN42408EM' THEN f.valor_unidad_base END) AS DECIMAL(28, 6)) AS recibidos_num,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN42409EM' AND 'PN42444EM' THEN f.valor_unidad_base END) AS DECIMAL(28, 6)) AS recibidos_monto_soles,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN42445EM' AND 'PN42480EM' THEN f.valor_unidad_base END) AS DECIMAL(28, 6)) AS rechazados_num,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN42481EM' AND 'PN42516EM' THEN f.valor_unidad_base END) AS DECIMAL(28, 6)) AS rechazados_monto_soles
    FROM dbo.fact_pagos_mensual f
    INNER JOIN dbo.dim_serie s ON s.serie_key = f.serie_key
    WHERE s.codigo_serie BETWEEN 'PN42373EM' AND 'PN42516EM'
    GROUP BY f.fecha_key, f.institucion_key
)
SELECT
    d.fecha_key, d.fecha, d.anio, d.mes, d.anio_mes,
    i.institucion_key, i.institucion_nombre, i.tipo_institucion, i.es_agregado,
    p.recibidos_num,
    p.recibidos_monto_soles,
    p.rechazados_num,
    p.rechazados_monto_soles,
    CAST(100.0 * p.rechazados_num / NULLIF(p.recibidos_num, 0) AS DECIMAL(10, 2)) AS tasa_rechazo_num_pct,
    CAST(100.0 * p.rechazados_monto_soles / NULLIF(p.recibidos_monto_soles, 0) AS DECIMAL(10, 2)) AS tasa_rechazo_monto_pct,
    CAST(p.recibidos_monto_soles / NULLIF(p.recibidos_num, 0) AS DECIMAL(18, 2)) AS ticket_recibido_soles,
    CAST(p.rechazados_monto_soles / NULLIF(p.rechazados_num, 0) AS DECIMAL(18, 2)) AS ticket_rechazado_soles,
    CAST(CASE WHEN i.es_agregado = 0 AND i.institucion_nombre <> N'Total'
              THEN 100.0 * p.rechazados_monto_soles /
                   NULLIF(SUM(CASE WHEN i.es_agregado = 0 AND i.institucion_nombre <> N'Total'
                                   THEN p.rechazados_monto_soles ELSE 0 END)
                          OVER (PARTITION BY d.fecha_key), 0)
         END AS DECIMAL(10, 2)) AS share_rechazo_monto_sistema_pct
FROM piv p
INNER JOIN dbo.dim_fecha d       ON d.fecha_key       = p.fecha_key
INNER JOIN dbo.dim_institucion i ON i.institucion_key = p.institucion_key;
GO

/* ============================================================================
   4. vw_kpi_transf_cce_banco
   Dominio: 04_cce_transf_inst_total.csv (PN42517EM - PN42660EM)
   Métricas: crédito vs inmediatas por banco, migración a inmediatas, ticket, share
   ============================================================================ */
CREATE OR ALTER VIEW dbo.vw_kpi_transf_cce_banco AS
WITH piv AS (
    SELECT
        f.fecha_key,
        f.institucion_key,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN42517EM' AND 'PN42552EM' THEN f.valor_unidad_base END) AS DECIMAL(28, 6)) AS credito_num,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN42553EM' AND 'PN42588EM' THEN f.valor_unidad_base END) AS DECIMAL(28, 6)) AS credito_monto_soles,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN42589EM' AND 'PN42624EM' THEN f.valor_unidad_base END) AS DECIMAL(28, 6)) AS inmediatas_num,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN42625EM' AND 'PN42660EM' THEN f.valor_unidad_base END) AS DECIMAL(28, 6)) AS inmediatas_monto_soles
    FROM dbo.fact_pagos_mensual f
    INNER JOIN dbo.dim_serie s ON s.serie_key = f.serie_key
    WHERE s.codigo_serie BETWEEN 'PN42517EM' AND 'PN42660EM'
    GROUP BY f.fecha_key, f.institucion_key
)
SELECT
    d.fecha_key, d.fecha, d.anio, d.mes, d.anio_mes,
    i.institucion_key, i.institucion_nombre, i.tipo_institucion, i.es_agregado,
    p.credito_num,
    p.credito_monto_soles,
    p.inmediatas_num,
    p.inmediatas_monto_soles,
    COALESCE(p.credito_num, 0) + COALESCE(p.inmediatas_num, 0) AS total_transf_num,
    COALESCE(p.credito_monto_soles, 0) + COALESCE(p.inmediatas_monto_soles, 0) AS total_transf_monto_soles,
    CAST(p.credito_monto_soles / NULLIF(p.credito_num, 0) AS DECIMAL(18, 2)) AS ticket_credito_soles,
    CAST(p.inmediatas_monto_soles / NULLIF(p.inmediatas_num, 0) AS DECIMAL(18, 2)) AS ticket_inmediatas_soles,
    CAST(100.0 * p.inmediatas_num / NULLIF(COALESCE(p.credito_num, 0) + COALESCE(p.inmediatas_num, 0), 0) AS DECIMAL(10, 2)) AS pct_inmediatas_num,
    CAST(100.0 * p.inmediatas_monto_soles / NULLIF(COALESCE(p.credito_monto_soles, 0) + COALESCE(p.inmediatas_monto_soles, 0), 0) AS DECIMAL(10, 2)) AS pct_inmediatas_monto,
    CAST(CASE WHEN i.es_agregado = 0 AND i.institucion_nombre <> N'Total'
              THEN 100.0 * p.inmediatas_monto_soles /
                   NULLIF(SUM(CASE WHEN i.es_agregado = 0 AND i.institucion_nombre <> N'Total'
                                   THEN p.inmediatas_monto_soles ELSE 0 END)
                          OVER (PARTITION BY d.fecha_key), 0)
         END AS DECIMAL(10, 2)) AS share_inmediatas_monto_sistema_pct
FROM piv p
INNER JOIN dbo.dim_fecha d       ON d.fecha_key       = p.fecha_key
INNER JOIN dbo.dim_institucion i ON i.institucion_key = p.institucion_key;
GO

/* ============================================================================
   5. vw_kpi_spread_pricing_comercio
   Dominios: 07_tasas_intercambio.csv (PN42699EM-PN42734EM)
             08_tasas_descuento.csv   (PN42735EM-PN42770EM Adquirente,
                                       PN42771EM-PN42806EM Facilitador ["Faciltadores"])
   Usa f.valor para conservar la escala original en porcentaje (p.ej. 1.85 = 1.85%)
   ============================================================================ */
CREATE OR ALTER VIEW dbo.vw_kpi_spread_pricing_comercio AS
WITH tasas AS (
    SELECT
        f.fecha_key,
        f.comercio_key,
        CASE
            WHEN CHARINDEX(' - ', REVERSE(s.descripcion_raw)) > 0
            THEN LTRIM(RTRIM(RIGHT(s.descripcion_raw, CHARINDEX(' - ', REVERSE(s.descripcion_raw)) - 1)))
        END AS tipo_tarjeta,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN42699EM' AND 'PN42734EM' THEN f.valor END) AS DECIMAL(10, 4)) AS tasa_intercambio_pct,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN42735EM' AND 'PN42770EM' THEN f.valor END) AS DECIMAL(10, 4)) AS tasa_desc_adquirente_pct,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN42771EM' AND 'PN42806EM' THEN f.valor END) AS DECIMAL(10, 4)) AS tasa_desc_facilitador_pct
    FROM dbo.fact_pagos_mensual f
    INNER JOIN dbo.dim_serie s ON s.serie_key = f.serie_key
    WHERE s.codigo_serie BETWEEN 'PN42699EM' AND 'PN42806EM'
    GROUP BY
        f.fecha_key,
        f.comercio_key,
        CASE
            WHEN CHARINDEX(' - ', REVERSE(s.descripcion_raw)) > 0
            THEN LTRIM(RTRIM(RIGHT(s.descripcion_raw, CHARINDEX(' - ', REVERSE(s.descripcion_raw)) - 1)))
        END
)
SELECT
    d.fecha_key, d.fecha, d.anio, d.mes, d.anio_mes,
    c.comercio_key, c.segmento_grupo, c.segmento_detalle, c.es_agregado,
    t.tipo_tarjeta,
    t.tasa_intercambio_pct,
    t.tasa_desc_adquirente_pct,
    t.tasa_desc_facilitador_pct,
    CAST(t.tasa_desc_adquirente_pct - t.tasa_intercambio_pct AS DECIMAL(10, 4))  AS spread_adquirente_pp,
    CAST(t.tasa_desc_facilitador_pct - t.tasa_intercambio_pct AS DECIMAL(10, 4)) AS spread_facilitador_pp,
    CAST(t.tasa_desc_facilitador_pct - t.tasa_desc_adquirente_pct AS DECIMAL(10, 4)) AS brecha_facilitador_vs_adq_pp
FROM tasas t
INNER JOIN dbo.dim_fecha d             ON d.fecha_key    = t.fecha_key
INNER JOIN dbo.dim_comercio_segmento c ON c.comercio_key = t.comercio_key;
GO

/* ============================================================================
   6. vw_kpi_adquirentes_segmento
   Dominio: 06_adquirentes_segmento.csv (Total, MN y ME por segmento de comercio)
   ============================================================================ */
CREATE OR ALTER VIEW dbo.vw_kpi_adquirentes_segmento AS
WITH piv AS (
    SELECT
        f.fecha_key,
        f.comercio_key,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN42681EM' AND 'PN42689EM' THEN f.valor_unidad_base END) AS DECIMAL(28, 6)) AS monto_total_soles,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN42690EM' AND 'PN42698EM' THEN f.valor_unidad_base END) AS DECIMAL(28, 6)) AS num_total,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN43373EM' AND 'PN43381EM' THEN f.valor_unidad_base END) AS DECIMAL(28, 6)) AS monto_mn_soles,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN43382EM' AND 'PN43390EM' THEN f.valor_unidad_base END) AS DECIMAL(28, 6)) AS num_mn,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN43391EM' AND 'PN43399EM' THEN f.valor_unidad_base END) AS DECIMAL(28, 6)) AS monto_me_soles,
        CAST(MAX(CASE WHEN s.codigo_serie BETWEEN 'PN43400EM' AND 'PN43408EM' THEN f.valor_unidad_base END) AS DECIMAL(28, 6)) AS num_me,
        MAX(CASE WHEN s.codigo_serie = 'PN42689EM' THEN 1 ELSE 0 END) AS es_fila_total_global
    FROM dbo.fact_pagos_mensual f
    INNER JOIN dbo.dim_serie s ON s.serie_key = f.serie_key
    WHERE s.codigo_serie BETWEEN 'PN42681EM' AND 'PN42698EM'
       OR s.codigo_serie BETWEEN 'PN43373EM' AND 'PN43408EM'
    GROUP BY f.fecha_key, f.comercio_key
)
SELECT
    d.fecha_key, d.fecha, d.anio, d.mes, d.anio_mes,
    c.comercio_key, c.segmento_grupo, c.segmento_detalle, c.es_agregado,
    p.monto_total_soles,
    p.num_total,
    CAST(p.monto_total_soles / NULLIF(p.num_total, 0) AS DECIMAL(18, 2)) AS ticket_total_soles,
    p.monto_mn_soles,
    p.num_mn,
    p.monto_me_soles,
    p.num_me,
    CAST(100.0 * p.monto_me_soles / NULLIF(p.monto_total_soles, 0) AS DECIMAL(10, 2)) AS pct_me_monto,
    CAST(100.0 * p.num_me / NULLIF(p.num_total, 0) AS DECIMAL(10, 2)) AS pct_me_num,
    CAST(100.0 * p.monto_total_soles /
         NULLIF(MAX(CASE WHEN p.es_fila_total_global = 1 THEN p.monto_total_soles END)
                OVER (PARTITION BY d.fecha_key), 0) AS DECIMAL(10, 2)) AS share_monto_sobre_total_pct
FROM piv p
INNER JOIN dbo.dim_fecha d             ON d.fecha_key    = p.fecha_key
INNER JOIN dbo.dim_comercio_segmento c ON c.comercio_key = p.comercio_key;
GO

/* ============================================================================
   7. vw_kpi_canales_bvirtual_atm
   Dominios: 09_medios_cajeros_bvirtual_num_mn.csv y 10_..._monto_mn.csv
   Histórico MN: Banca virtual, ATM (retiro vs pagos), tarjetas, cheques
   ============================================================================ */
CREATE OR ALTER VIEW dbo.vw_kpi_canales_bvirtual_atm AS
WITH mapa AS (
    SELECT v.canal_grupo, v.subcanal, v.cod_monto, v.cod_num
    FROM (VALUES
        (N'Cheques',       N'Cobrados en ventanilla',        'PN09398SM', 'PN09418SM'),
        (N'Cheques',       N'Depositados en cuenta',         'PN09399SM', 'PN09419SM'),
        (N'Tarjetas',      N'Tarjetas de débito',            'PN09401SM', 'PN09421SM'),
        (N'Tarjetas',      N'Tarjetas de crédito',           'PN09404SM', 'PN09424SM'),
        (N'Transferencias',N'Transferencias de crédito',     'PN09407SM', 'PN09427SM'),
        (N'Transferencias',N'Transf. crédito por CCE',       'PN09409SM', 'PN09429SM'),
        (N'Débitos',       N'Débitos directos misma entidad','PN09411SM', 'PN09431SM'),
        (N'ATM',           N'Cajeros automáticos (total)',   'PN09412SM', 'PN09432SM'),
        (N'ATM',           N'ATM - Retiro de efectivo',      'PN09413SM', 'PN09433SM'),
        (N'ATM',           N'ATM - Pagos',                   'PN09414SM', 'PN09434SM'),
        (N'Banca Virtual', N'Banca virtual (total)',         'PN09415SM', 'PN09435SM'),
        (N'Banca Virtual', N'Banca virtual - Pagos',         'PN09416SM', 'PN09436SM')
    ) v(canal_grupo, subcanal, cod_monto, cod_num)
),
base AS (
    SELECT
        d.fecha_key, d.fecha, d.anio, d.mes, d.anio_mes,
        m.canal_grupo, m.subcanal,
        CAST(fm.valor_unidad_base AS DECIMAL(28, 6)) AS monto_soles,
        CAST(fn.valor_unidad_base AS DECIMAL(28, 6)) AS num_operaciones
    FROM mapa m
    INNER JOIN dbo.dim_serie sm          ON sm.codigo_serie = m.cod_monto
    INNER JOIN dbo.fact_pagos_mensual fm ON fm.serie_key    = sm.serie_key
    INNER JOIN dbo.dim_serie sn          ON sn.codigo_serie = m.cod_num
    INNER JOIN dbo.fact_pagos_mensual fn ON fn.serie_key    = sn.serie_key
                                        AND fn.fecha_key    = fm.fecha_key
    INNER JOIN dbo.dim_fecha d           ON d.fecha_key     = fm.fecha_key
),
ventanas AS (
    SELECT
        b.*,
        LAG(b.fecha, 1)        OVER (PARTITION BY b.subcanal ORDER BY b.fecha_key) AS fecha_m1,
        LAG(b.monto_soles, 1)  OVER (PARTITION BY b.subcanal ORDER BY b.fecha_key) AS monto_m1,
        LAG(b.fecha, 12)       OVER (PARTITION BY b.subcanal ORDER BY b.fecha_key) AS fecha_m12,
        LAG(b.monto_soles, 12) OVER (PARTITION BY b.subcanal ORDER BY b.fecha_key) AS monto_m12
    FROM base b
)
SELECT
    fecha_key, fecha, anio, mes, anio_mes, canal_grupo, subcanal,
    monto_soles,
    num_operaciones,
    CAST(monto_soles / NULLIF(num_operaciones, 0) AS DECIMAL(18, 2)) AS ticket_promedio_soles,
    CAST(CASE WHEN DATEDIFF(MONTH, fecha_m1, fecha) = 1
              THEN 100.0 * (monto_soles - monto_m1) / NULLIF(monto_m1, 0) END AS DECIMAL(10, 2)) AS mom_monto_pct,
    CAST(CASE WHEN DATEDIFF(MONTH, fecha_m12, fecha) = 12
              THEN 100.0 * (monto_soles - monto_m12) / NULLIF(monto_m12, 0) END AS DECIMAL(10, 2)) AS yoy_monto_pct
FROM ventanas;
GO




-- 1) Último mes disponible: Yape/Plin/VisaDirect/CCE (sanity check de ticket y share)
SELECT TOP (10)
    anio_mes, riel_grupo, billetera, monto_soles, num_operaciones,
    ticket_promedio_soles, share_en_riel_pct, yoy_monto_pct
FROM dbo.vw_kpi_billeteras_alias
WHERE monto_soles IS NOT NULL
ORDER BY fecha_key DESC, riel_grupo, billetera;

-- 2) Top 5 bancos por monto rechazado de cheques en el último mes
SELECT TOP (5)
    anio_mes, institucion_nombre, recibidos_monto_soles, rechazados_monto_soles,
    tasa_rechazo_monto_pct, share_rechazo_monto_sistema_pct
FROM dbo.vw_kpi_cheques_rechazo_banco
WHERE es_agregado = 0 AND rechazados_monto_soles IS NOT NULL
ORDER BY fecha_key DESC, rechazados_monto_soles DESC;

-- 3) Spreads descuento vs intercambio por segmento (último mes, tarjeta Total)
SELECT TOP (9)
    anio_mes, segmento_detalle, tipo_tarjeta, tasa_intercambio_pct,
    tasa_desc_adquirente_pct, tasa_desc_facilitador_pct,
    spread_adquirente_pp, spread_facilitador_pp
FROM dbo.vw_kpi_spread_pricing_comercio
WHERE tipo_tarjeta = N'Total' AND tasa_intercambio_pct IS NOT NULL
ORDER BY fecha_key DESC, segmento_detalle;