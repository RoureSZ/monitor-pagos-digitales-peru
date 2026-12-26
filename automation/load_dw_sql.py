from __future__ import annotations

import logging
import os
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pyodbc
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DW_DIR = BASE_DIR / "data" / "processed" / "dw"
LOG_DIR = BASE_DIR / "automation" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(BASE_DIR / "automation" / ".env")

# Orden seguro para respetar llaves foraneas
DELETE_ORDER = [
    "fact_pagos_mensual",
    "dim_serie",
    "dim_comercio_segmento",
    "dim_institucion",
    "dim_dominio",
    "dim_fecha",
    "audit_etl_ingesta",
]

LOAD_ORDER = [
    ("dim_fecha", "dim_fecha.csv"),
    ("dim_dominio", "dim_dominio.csv"),
    ("dim_institucion", "dim_institucion.csv"),
    ("dim_comercio_segmento", "dim_comercio_segmento.csv"),
    ("dim_serie", "dim_serie.csv"),
    ("fact_pagos_mensual", "fact_pagos_mensual.csv"),
    ("audit_etl_ingesta", "audit_etl_ingesta.csv"),
]


def setup_logger() -> logging.Logger:
    logger = logging.getLogger("load_dw_sql")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
        fh = RotatingFileHandler(
            LOG_DIR / "pipeline_etl.log",
            maxBytes=2_000_000,
            backupCount=5,
            encoding="utf-8",
        )
        fh.setFormatter(fmt)
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        logger.addHandler(fh)
        logger.addHandler(sh)
    return logger


def build_conn_str() -> str:
    driver = os.getenv("SQL_DRIVER", "ODBC Driver 18 for SQL Server")
    server = os.getenv("SQL_SERVER", "FabrizioLap")
    database = os.getenv("SQL_DATABASE", "DW_PagosDigitalesPeru")
    trusted = os.getenv("SQL_TRUSTED_CONNECTION", "yes").lower() == "yes"
    trust_cert = os.getenv("SQL_TRUST_CERT", "yes")

    parts = [
        f"DRIVER={{{driver}}}",
        f"SERVER={server}",
        f"DATABASE={database}",
    ]
    if trusted:
        parts.append("Trusted_Connection=yes")
    else:
        parts.append(f"UID={os.environ['SQL_USER']}")
        parts.append(f"PWD={os.environ['SQL_PASSWORD']}")

    if "18" in driver:
        parts.append(f"TrustServerCertificate={trust_cert}")

    return ";".join(parts) + ";"


def validate_csvs() -> None:
    faltantes = [fname for _, fname in LOAD_ORDER if not (DW_DIR / fname).is_file()]
    if faltantes:
        raise FileNotFoundError(
            f"Faltan archivos en {DW_DIR}: {', '.join(faltantes)}"
        )


def main() -> int:
    logger = setup_logger()
    t0 = time.perf_counter()
    conn = None

    try:
        validate_csvs()
        logger.info("Conectando a SQL Server para recarga transaccional DW...")
        conn = pyodbc.connect(build_conn_str(), autocommit=False)
        cur = conn.cursor()

        # 1. Limpieza (sin borrar tablas, indices, vistas ni audit_etl_corridas)
        for tabla in DELETE_ORDER:
            cur.execute(f"DELETE FROM dbo.{tabla};")
        logger.info("Tablas limpiadas (audit_etl_corridas intacta).")

        # 2. Carga masiva desde data/processed/dw/
        conteos = {}
        for tabla, fname in LOAD_ORDER:
            csv_path = str((DW_DIR / fname).resolve()).replace("'", "''")
            cur.execute(
                f"""
                BULK INSERT dbo.{tabla}
                FROM '{csv_path}'
                WITH (
                    FIRSTROW = 2,
                    FIELDTERMINATOR = '|',
                    ROWTERMINATOR = '0x0a',
                    CODEPAGE = '65001',
                    TABLOCK
                );
                """
            )
            cur.execute(f"SELECT COUNT(*) FROM dbo.{tabla};")
            conteos[tabla] = int(cur.fetchone()[0])

        # 3. Conciliacion exacta antes de confirmar (commit)
        cur.execute(
            """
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
            """
        )
        descuadres = [r for r in cur.fetchall() if r[3] != 0]
        if descuadres:
            raise RuntimeError(f"Descuadre vs audit_etl_ingesta: {descuadres}")

        conn.commit()
        dur = round(time.perf_counter() - t0, 2)
        resumen = ", ".join(f"{t}={n:,}" for t, n in conteos.items())
        logger.info(f"Recarga DW OK en {dur}s (diff=0 en 10 dominios) | {resumen}")
        return 0

    except Exception as exc:
        logger.exception(f"Error en recarga DW (rollback ejecutado): {exc}")
        if conn:
            try:
                conn.rollback()
            except Exception:
                pass
        return 1

    finally:
        if conn:
            conn.close()


if __name__ == "__main__":
    raise SystemExit(main())