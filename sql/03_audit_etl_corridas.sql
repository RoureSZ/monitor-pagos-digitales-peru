USE DW_PagosDigitalesPeru;
GO

IF OBJECT_ID(N'dbo.audit_etl_corridas', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.audit_etl_corridas (
        corrida_id        INT IDENTITY(1,1) PRIMARY KEY,
        fecha_inicio      DATETIME2(0)  NOT NULL,
        fecha_fin         DATETIME2(0)  NULL,
        duracion_seg      DECIMAL(10,2) NULL,
        estado            VARCHAR(15)   NOT NULL, -- 'EN_PROCESO' | 'OK' | 'ERROR'
        archivos_audit    INT           NULL,
        total_series      INT           NULL,
        total_validos     INT           NULL,
        total_fechas_inv  INT           NULL,
        alertas_activas   INT           NULL,
        snapshot_ruta     NVARCHAR(260) NULL,
        mensaje_error     NVARCHAR(MAX) NULL
    );
END;
GO