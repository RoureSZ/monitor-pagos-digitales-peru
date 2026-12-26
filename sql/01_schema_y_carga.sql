/* ==========================================================================
   Monitor de Pagos Digitales Perú (BCRP 2019-2026)
   Script 01: Creación de Esquema Estrella + Carga Masiva + Validaciones
   Motor: SQL Server (T-SQL)
   ========================================================================== */

IF DB_ID(N'DW_PagosDigitalesPeru') IS NULL
    CREATE DATABASE DW_PagosDigitalesPeru;
GO

USE DW_PagosDigitalesPeru;
GO

/* 1. Limpieza en orden de dependencias (hijo -> padres) */
IF OBJECT_ID(N'dbo.fact_pagos_mensual', N'U') IS NOT NULL DROP TABLE dbo.fact_pagos_mensual;
IF OBJECT_ID(N'dbo.dim_serie', N'U') IS NOT NULL DROP TABLE dbo.dim_serie;
IF OBJECT_ID(N'dbo.dim_comercio_segmento', N'U') IS NOT NULL DROP TABLE dbo.dim_comercio_segmento;
IF OBJECT_ID(N'dbo.dim_institucion', N'U') IS NOT NULL DROP TABLE dbo.dim_institucion;
IF OBJECT_ID(N'dbo.dim_dominio', N'U') IS NOT NULL DROP TABLE dbo.dim_dominio;
IF OBJECT_ID(N'dbo.dim_fecha', N'U') IS NOT NULL DROP TABLE dbo.dim_fecha;
IF OBJECT_ID(N'dbo.audit_etl_ingesta', N'U') IS NOT NULL DROP TABLE dbo.audit_etl_ingesta;
GO

/* 2. Dimensiones conformadas (5 puntas de la estrella) */
CREATE TABLE dbo.dim_fecha (
    fecha_key           INT           NOT NULL,
    fecha               DATE          NOT NULL,
    anio                SMALLINT      NOT NULL,
    mes                 TINYINT       NOT NULL,
    trimestre           TINYINT       NOT NULL,
    anio_trimestre      VARCHAR(10)   NOT NULL,
    nombre_mes          NVARCHAR(15)  NOT NULL,
    anio_mes            VARCHAR(7)    NOT NULL,
    etapa_mercado       NVARCHAR(40)  NOT NULL,
    es_ventana_forecast BIT           NOT NULL,
    CONSTRAINT PK_dim_fecha PRIMARY KEY (fecha_key),
    CONSTRAINT UQ_dim_fecha_fecha UNIQUE (fecha)
);

CREATE TABLE dbo.dim_dominio (
    dominio_key          INT           NOT NULL,
    archivo_origen       VARCHAR(60)   NOT NULL,
    dominio_codigo       VARCHAR(25)   NOT NULL,
    dominio_nombre       NVARCHAR(80)  NOT NULL,
    categoria_negocio    NVARCHAR(50)  NOT NULL,
    frecuencia           VARCHAR(15)   NOT NULL,
    alcance_temporal     NVARCHAR(60)  NOT NULL,
    ultimo_mes_publicado DATE          NOT NULL,
    regla_unidad         NVARCHAR(100) NOT NULL,
    CONSTRAINT PK_dim_dominio PRIMARY KEY (dominio_key),
    CONSTRAINT UQ_dim_dominio_archivo UNIQUE (archivo_origen)
);

CREATE TABLE dbo.dim_institucion (
    institucion_key    INT          NOT NULL,
    institucion_nombre NVARCHAR(60) NOT NULL,
    tipo_institucion   NVARCHAR(40) NOT NULL,
    es_agregado        BIT          NOT NULL,
    CONSTRAINT PK_dim_institucion PRIMARY KEY (institucion_key),
    CONSTRAINT UQ_dim_institucion_nombre UNIQUE (institucion_nombre)
);

CREATE TABLE dbo.dim_comercio_segmento (
    comercio_key     INT          NOT NULL,
    segmento_grupo   NVARCHAR(40) NOT NULL,
    segmento_detalle NVARCHAR(60) NOT NULL,
    es_agregado      BIT          NOT NULL,
    CONSTRAINT PK_dim_comercio_segmento PRIMARY KEY (comercio_key),
    CONSTRAINT UQ_dim_comercio_detalle UNIQUE (segmento_detalle)
);

CREATE TABLE dbo.dim_serie (
    serie_key            INT            NOT NULL,
    codigo_serie         VARCHAR(15)    NOT NULL,
    nombre_corto         NVARCHAR(180)  NOT NULL,
    descripcion_raw      NVARCHAR(260)  NOT NULL,
    metrica              NVARCHAR(20)   NOT NULL,
    unidad_raw           NVARCHAR(60)   NOT NULL,
    unidad_base          NVARCHAR(20)   NOT NULL,
    factor_a_unidad_base DECIMAL(14,4)  NOT NULL,
    es_aditiva           BIT            NOT NULL,
    moneda               NVARCHAR(25)   NOT NULL,
    canal_o_instrumento  NVARCHAR(50)   NOT NULL,
    subcategoria         NVARCHAR(120)  NOT NULL,
    billetera            NVARCHAR(30)   NOT NULL,
    riel                 NVARCHAR(50)   NOT NULL,
    tipo_tarjeta         NVARCHAR(25)   NOT NULL,
    actor_pricing        NVARCHAR(40)   NOT NULL,
    nivel_jerarquia      TINYINT        NOT NULL,
    es_hoja              BIT            NOT NULL,
    es_total             BIT            NOT NULL,
    primera_fecha_dato   DATE           NOT NULL,
    ultima_fecha_dato    DATE           NOT NULL,
    meses_con_dato       SMALLINT       NOT NULL,
    estado_actualizacion NVARCHAR(35)   NOT NULL,
    CONSTRAINT PK_dim_serie PRIMARY KEY (serie_key),
    CONSTRAINT UQ_dim_serie_codigo UNIQUE (codigo_serie)
);

/* 3. Tabla de hechos central */
CREATE TABLE dbo.fact_pagos_mensual (
    fecha_key         INT           NOT NULL,
    serie_key         INT           NOT NULL,
    dominio_key       INT           NOT NULL,
    institucion_key   INT           NOT NULL,
    comercio_key      INT           NOT NULL,
    valor             DECIMAL(20,6) NOT NULL,
    valor_unidad_base DECIMAL(24,4) NOT NULL,
    CONSTRAINT PK_fact_pagos_mensual PRIMARY KEY (fecha_key, serie_key),
    CONSTRAINT FK_fact_fecha       FOREIGN KEY (fecha_key)       REFERENCES dbo.dim_fecha (fecha_key),
    CONSTRAINT FK_fact_serie       FOREIGN KEY (serie_key)       REFERENCES dbo.dim_serie (serie_key),
    CONSTRAINT FK_fact_dominio     FOREIGN KEY (dominio_key)     REFERENCES dbo.dim_dominio (dominio_key),
    CONSTRAINT FK_fact_institucion FOREIGN KEY (institucion_key) REFERENCES dbo.dim_institucion (institucion_key),
    CONSTRAINT FK_fact_comercio    FOREIGN KEY (comercio_key)    REFERENCES dbo.dim_comercio_segmento (comercio_key)
);

CREATE INDEX IX_fact_dominio_fecha ON dbo.fact_pagos_mensual (dominio_key, fecha_key);
CREATE INDEX IX_fact_institucion   ON dbo.fact_pagos_mensual (institucion_key);
CREATE INDEX IX_fact_comercio      ON dbo.fact_pagos_mensual (comercio_key);

/* 4. Tabla de gobernanza / auditoría ETL (fuera de la estrella analítica) */
CREATE TABLE dbo.audit_etl_ingesta (
    archivo       VARCHAR(60) NOT NULL,
    encoding      VARCHAR(15) NOT NULL,
    hdr_fix       VARCHAR(5)  NOT NULL,
    series        INT         NOT NULL,
    celdas        INT         NOT NULL,
    validos       INT         NOT NULL,
    nulos_nd      INT         NOT NULL,
    primera_fecha DATE        NOT NULL,
    ultima_fecha  DATE        NOT NULL,
    fechas_inv    INT         NOT NULL,
    CONSTRAINT PK_audit_etl_ingesta PRIMARY KEY (archivo)
);
GO

/* 5. Carga masiva (UTF-8 sin BOM, delimitador '|', LF = 0x0a) */
BULK INSERT dbo.dim_fecha
FROM 'C:\Proyectos\monitor-pagos-digitales-peru\data\processed\dw\dim_fecha.csv'
WITH (FIRSTROW = 2, FIELDTERMINATOR = '|', ROWTERMINATOR = '0x0a', CODEPAGE = '65001', TABLOCK);

BULK INSERT dbo.dim_dominio
FROM 'C:\Proyectos\monitor-pagos-digitales-peru\data\processed\dw\dim_dominio.csv'
WITH (FIRSTROW = 2, FIELDTERMINATOR = '|', ROWTERMINATOR = '0x0a', CODEPAGE = '65001', TABLOCK);

BULK INSERT dbo.dim_institucion
FROM 'C:\Proyectos\monitor-pagos-digitales-peru\data\processed\dw\dim_institucion.csv'
WITH (FIRSTROW = 2, FIELDTERMINATOR = '|', ROWTERMINATOR = '0x0a', CODEPAGE = '65001', TABLOCK);

BULK INSERT dbo.dim_comercio_segmento
FROM 'C:\Proyectos\monitor-pagos-digitales-peru\data\processed\dw\dim_comercio_segmento.csv'
WITH (FIRSTROW = 2, FIELDTERMINATOR = '|', ROWTERMINATOR = '0x0a', CODEPAGE = '65001', TABLOCK);

BULK INSERT dbo.dim_serie
FROM 'C:\Proyectos\monitor-pagos-digitales-peru\data\processed\dw\dim_serie.csv'
WITH (FIRSTROW = 2, FIELDTERMINATOR = '|', ROWTERMINATOR = '0x0a', CODEPAGE = '65001', TABLOCK);

BULK INSERT dbo.fact_pagos_mensual
FROM 'C:\Proyectos\monitor-pagos-digitales-peru\data\processed\dw\fact_pagos_mensual.csv'
WITH (FIRSTROW = 2, FIELDTERMINATOR = '|', ROWTERMINATOR = '0x0a', CODEPAGE = '65001', TABLOCK);

BULK INSERT dbo.audit_etl_ingesta
FROM 'C:\Proyectos\monitor-pagos-digitales-peru\data\processed\dw\audit_etl_ingesta.csv'
WITH (FIRSTROW = 2, FIELDTERMINATOR = '|', ROWTERMINATOR = '0x0a', CODEPAGE = '65001', TABLOCK);
GO

/* 6. Validaciones rápidas */
-- A) Conteo por tabla
SELECT 'dim_fecha' AS tabla, COUNT(*) AS filas FROM dbo.dim_fecha
UNION ALL SELECT 'dim_dominio', COUNT(*) FROM dbo.dim_dominio
UNION ALL SELECT 'dim_institucion', COUNT(*) FROM dbo.dim_institucion
UNION ALL SELECT 'dim_comercio_segmento', COUNT(*) FROM dbo.dim_comercio_segmento
UNION ALL SELECT 'dim_serie', COUNT(*) FROM dbo.dim_serie
UNION ALL SELECT 'fact_pagos_mensual', COUNT(*) FROM dbo.fact_pagos_mensual
UNION ALL SELECT 'audit_etl_ingesta', COUNT(*) FROM dbo.audit_etl_ingesta;

-- B) Conciliación exacta vs auditoría ETL (diferencia debe ser 0 en los 10 dominios)
SELECT
    d.archivo_origen,
    a.validos AS esperado_etl,
    COUNT(f.serie_key) AS cargado_sql,
    COUNT(f.serie_key) - a.validos AS diff
FROM dbo.dim_dominio d
INNER JOIN dbo.audit_etl_ingesta a ON a.archivo = d.archivo_origen
LEFT JOIN dbo.fact_pagos_mensual f ON f.dominio_key = d.dominio_key
GROUP BY d.archivo_origen, a.validos
ORDER BY d.archivo_origen;

-- C) Verificación empírica de unidad en 01_pagos_inmediatos_alias (Valor vs Número, últimos 3 meses)
SELECT TOP 6
    fe.anio_mes,
    s.codigo_serie,
    s.metrica,
    s.subcategoria,
    f.valor
FROM dbo.fact_pagos_mensual f
INNER JOIN dbo.dim_fecha fe ON fe.fecha_key = f.fecha_key
INNER JOIN dbo.dim_serie s  ON s.serie_key = f.serie_key
WHERE s.codigo_serie IN ('PN42661EM', 'PN42671EM')
ORDER BY fe.fecha DESC, s.codigo_serie;