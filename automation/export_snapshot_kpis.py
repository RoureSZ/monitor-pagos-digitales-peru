from __future__ import annotations

import json
import logging
import os
import sys
import time
from datetime import date, datetime
from decimal import Decimal
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pyodbc
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
LOG_DIR = BASE_DIR / "automation" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(BASE_DIR / "automation" / ".env")


def setup_logger() -> logging.Logger:
    logger = logging.getLogger("export_snapshot_kpis")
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


def num(val) -> float | None:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return float(val)
    return float(val)


def to_float(val, ndigits: int = 2) -> float | None:
    f = num(val)
    return None if f is None else round(f, ndigits)


def to_float_div(val, divisor: float = 1.0, ndigits: int = 2) -> float | None:
    f = num(val)
    return None if f is None else round(f / divisor, ndigits)


def ym(d) -> str | None:
    if d is None:
        return None
    if isinstance(d, (date, datetime)):
        return d.strftime("%Y-%m")
    return str(d)[:7]


def months_diff(older: date, newer: date) -> int:
    return (newer.year - older.year) * 12 + (newer.month - older.month)


def fetch_dicts(cur, query: str) -> list[dict]:
    cur.execute(query)
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def collect_snapshot(cur) -> dict:
    # 1. Auditoria ETL (10 archivos CSV)
    audit_rows = fetch_dicts(
        cur,
        """
        SELECT archivo, encoding, hdr_fix, series, celdas,
               validos, nulos_nd, primera_fecha, ultima_fecha, fechas_inv
        FROM dbo.audit_etl_ingesta
        ORDER BY archivo;
        """,
    )
    if not audit_rows:
        raise RuntimeError("La tabla dbo.audit_etl_ingesta está vacía.")

    fechas_validas = [r["ultima_fecha"] for r in audit_rows if r["ultima_fecha"]]
    max_global_date = max(fechas_validas) if fechas_validas else None

    archivos_resumen = []
    total_series = total_celdas = total_validos = total_inv = 0
    hdr_fix_files = []

    for r in audit_rows:
        total_series += int(r["series"] or 0)
        total_celdas += int(r["celdas"] or 0)
        total_validos += int(r["validos"] or 0)
        total_inv += int(r["fechas_inv"] or 0)
        if str(r["hdr_fix"]).strip().upper() == "SI":
            hdr_fix_files.append(r["archivo"])

        rezago = (
            months_diff(r["ultima_fecha"], max_global_date)
            if (r["ultima_fecha"] and max_global_date)
            else None
        )
        archivos_resumen.append(
            {
                "archivo": r["archivo"],
                "encoding": r["encoding"],
                "hdr_fix": r["hdr_fix"],
                "series": int(r["series"] or 0),
                "validos": int(r["validos"] or 0),
                "celdas": int(r["celdas"] or 0),
                "primera_fecha": ym(r["primera_fecha"]),
                "ultima_fecha": ym(r["ultima_fecha"]),
                "fechas_inv": int(r["fechas_inv"] or 0),
                "rezago_meses_vs_max": rezago,
            }
        )

    # 2. Billeteras / Alias (solo rieles interbancarios para Interbancaria Total)
    bill_rows = fetch_dicts(
        cur,
        """
        WITH cortes AS (
            SELECT MAX(fecha) AS ult_fecha
            FROM dbo.vw_kpi_billeteras_alias
            WHERE monto_soles > 0
        ),
        agg AS (
            SELECT
                v.fecha,
                SUM(CASE WHEN v.riel_grupo IN ('Interbancaria - VisaDirect', 'Interbancaria - CCE')
                         THEN v.monto_soles ELSE 0 END) AS interb_monto,
                SUM(CASE WHEN v.riel_grupo = 'Interbancaria - VisaDirect'
                         THEN v.monto_soles ELSE 0 END) AS visadirect_monto,
                SUM(CASE WHEN v.riel_grupo = 'Interbancaria - CCE'
                         THEN v.monto_soles ELSE 0 END) AS cce_monto,
                SUM(CASE WHEN v.riel_grupo IN ('Interbancaria - VisaDirect', 'Interbancaria - CCE')
                         THEN v.num_operaciones ELSE 0 END) AS interb_ops
            FROM dbo.vw_kpi_billeteras_alias v
            CROSS JOIN cortes c
            WHERE v.billetera = 'Total'
              AND v.fecha IN (c.ult_fecha, DATEADD(YEAR, -1, c.ult_fecha))
            GROUP BY v.fecha
        )
        SELECT
            c.ult_fecha,
            act.interb_monto, act.visadirect_monto, act.cce_monto, act.interb_ops,
            ant.interb_monto AS interb_monto_yoy
        FROM cortes c
        LEFT JOIN agg act ON act.fecha = c.ult_fecha
        LEFT JOIN agg ant ON ant.fecha = DATEADD(YEAR, -1, c.ult_fecha);
        """,
    )
    bill = bill_rows[0] if bill_rows else {}
    interb_act = num(bill.get("interb_monto"))
    interb_ant = num(bill.get("interb_monto_yoy"))
    interb_ops = num(bill.get("interb_ops"))
    interb_yoy_pct = (
        ((interb_act - interb_ant) / interb_ant) * 100
        if (interb_act is not None and interb_ant)
        else None
    )
    ticket_interb = (
        interb_act / interb_ops
        if (interb_act is not None and interb_ops)
        else None
    )

    # 3. Transferencias CCE
    cce_rows = fetch_dicts(
        cur,
        """
        WITH ult AS (
            SELECT MAX(fecha) AS ult_fecha
            FROM dbo.vw_kpi_transf_cce_banco
            WHERE es_agregado = 0 AND total_transf_monto_soles IS NOT NULL
        )
        SELECT
            u.ult_fecha,
            SUM(v.total_transf_monto_soles) AS total_monto,
            SUM(v.inmediatas_monto_soles)   AS inmediatas_monto,
            SUM(v.credito_monto_soles)      AS credito_monto
        FROM dbo.vw_kpi_transf_cce_banco v
        CROSS JOIN ult u
        WHERE v.fecha = u.ult_fecha AND v.es_agregado = 0
        GROUP BY u.ult_fecha;
        """,
    )
    cce = cce_rows[0] if cce_rows else {}
    cce_tot = num(cce.get("total_monto"))
    cce_inm = num(cce.get("inmediatas_monto"))
    pct_inmediatas = (cce_inm / cce_tot) * 100 if (cce_inm is not None and cce_tot) else None

    # 4. Cheques rechazados (sistema y por banco)
    cheq_rows = fetch_dicts(
        cur,
        """
        WITH ult AS (
            SELECT MAX(fecha) AS ult_fecha
            FROM dbo.vw_kpi_cheques_rechazo_banco
            WHERE es_agregado = 0 AND rechazados_monto_soles > 0
        )
        SELECT
            u.ult_fecha,
            v.institucion_nombre,
            SUM(v.rechazados_monto_soles) AS rechazados_monto,
            SUM(v.recibidos_monto_soles)  AS recibidos_monto
        FROM dbo.vw_kpi_cheques_rechazo_banco v
        CROSS JOIN ult u
        WHERE v.fecha = u.ult_fecha AND v.es_agregado = 0
        GROUP BY u.ult_fecha, v.institucion_nombre
        ORDER BY rechazados_monto DESC;
        """,
    )
    cheq_fecha = cheq_rows[0]["ult_fecha"] if cheq_rows else None
    cheq_tot_rech = sum((num(r["rechazados_monto"]) or 0.0) for r in cheq_rows)
    cheq_tot_rec = sum((num(r["recibidos_monto"]) or 0.0) for r in cheq_rows)
    cheq_tasa_sist = (cheq_tot_rech / cheq_tot_rec) * 100 if cheq_tot_rec else None

    bancos_cheq = []
    for r in cheq_rows:
        rech = num(r["rechazados_monto"]) or 0.0
        rec = num(r["recibidos_monto"]) or 0.0
        tasa = (rech / rec) * 100 if rec > 0 else None
        bancos_cheq.append(
            {
                "banco": r["institucion_nombre"],
                "rechazado_soles": to_float(rech, 2),
                "tasa_rechazo_pct": to_float(tasa, 2),
            }
        )

    # 5. Adquirentes
    adq_rows = fetch_dicts(
        cur,
        """
        WITH ult AS (
            SELECT MAX(fecha) AS ult_fecha
            FROM dbo.vw_kpi_adquirentes_segmento
            WHERE es_agregado = 0 AND monto_total_soles > 0
        )
        SELECT
            u.ult_fecha,
            SUM(v.monto_total_soles) AS monto_total,
            SUM(v.monto_me_soles)    AS monto_me
        FROM dbo.vw_kpi_adquirentes_segmento v
        CROSS JOIN ult u
        WHERE v.fecha = u.ult_fecha AND v.es_agregado = 0
        GROUP BY u.ult_fecha;
        """,
    )
    adq = adq_rows[0] if adq_rows else {}
    adq_tot = num(adq.get("monto_total"))
    adq_me = num(adq.get("monto_me"))
    pct_me = (adq_me / adq_tot) * 100 if (adq_me is not None and adq_tot) else None

    # 6. Spreads y pricing (Tarjeta Total)
    spr_rows = fetch_dicts(
        cur,
        """
        WITH ult AS (
            SELECT MAX(fecha) AS ult_fecha
            FROM dbo.vw_kpi_spread_pricing_comercio
            WHERE tipo_tarjeta = 'Total' AND tasa_intercambio_pct IS NOT NULL
        )
        SELECT
            u.ult_fecha,
            v.segmento_detalle,
            v.tasa_intercambio_pct,
            v.spread_adquirente_pp,
            v.spread_facilitador_pp
        FROM dbo.vw_kpi_spread_pricing_comercio v
        CROSS JOIN ult u
        WHERE v.fecha = u.ult_fecha AND v.tipo_tarjeta = 'Total'
        ORDER BY v.tasa_intercambio_pct DESC;
        """,
    )
    spr_fecha = spr_rows[0]["ult_fecha"] if spr_rows else None
    spr_total = next((r for r in spr_rows if r["segmento_detalle"] == "Total Comercios"), None)

    # 7. Canales (corte propio por subcanal)
    can_rows = fetch_dicts(
        cur,
        """
        SELECT v.subcanal, v.fecha, v.monto_soles
        FROM dbo.vw_kpi_canales_bvirtual_atm v
        INNER JOIN (
            SELECT subcanal, MAX(fecha) AS ult_fecha
            FROM dbo.vw_kpi_canales_bvirtual_atm
            WHERE subcanal IN (
                N'Banca virtual (total)',
                N'Cajeros automáticos (total)',
                N'ATM - Retiro de efectivo',
                N'ATM - Pagos'
            )
              AND monto_soles IS NOT NULL
            GROUP BY subcanal
        ) m ON v.subcanal = m.subcanal AND v.fecha = m.ult_fecha;
        """,
    )
    can_map = {r["subcanal"]: r for r in can_rows}

    # 8. IPD Total (Pagos Digitales) y macrocategorias clave
    ipd_rows = fetch_dicts(
        cur,
        """
        WITH ult AS (
            SELECT MAX(fecha) AS ult_fecha
            FROM dbo.vw_kpi_ipd_y_medios
            WHERE categoria_macro = N'Indicador'
              AND instrumento = N'IPD (Pagos Digitales)'
              AND es_subtotal = 1
              AND monto_soles > 0
        )
        SELECT
            u.ult_fecha,
            v.instrumento,
            v.monto_soles,
            v.mom_monto_pct,
            v.yoy_monto_pct
        FROM dbo.vw_kpi_ipd_y_medios v
        CROSS JOIN ult u
        WHERE v.fecha = u.ult_fecha
          AND v.es_subtotal = 1
          AND v.instrumento IN (
              N'IPD (Pagos Digitales)',
              N'Alto valor (total)',
              N'Bajo valor (total)',
              N'Pagos inmediatos (total)',
              N'Tarjetas de pago (total)',
              N'Retiro de efectivo (total)'
          );
        """,
    )
    ipd_map = {r["instrumento"]: r for r in ipd_rows}
    ipd_main = ipd_map.get("IPD (Pagos Digitales)", {})
    ipd_alto = ipd_map.get("Alto valor (total)", {})
    ipd_bajo = ipd_map.get("Bajo valor (total)", {})
    ipd_pinm = ipd_map.get("Pagos inmediatos (total)", {})
    ipd_tarj = ipd_map.get("Tarjetas de pago (total)", {})
    ipd_efec = ipd_map.get("Retiro de efectivo (total)", {})

    # --- Reglas de alerta (las consumira el Bloque 2) ---
    alertas = []
    if total_inv > 0:
        alertas.append(
            {
                "tipo": "CALIDAD_ETL",
                "severidad": "ALTA",
                "mensaje": f"Se detectaron {total_inv} fechas inválidas en audit_etl_ingesta.",
            }
        )
    if hdr_fix_files:
        alertas.append(
            {
                "tipo": "HEADER_FIX",
                "severidad": "INFO",
                "mensaje": f"Archivos que requirieron hdr_fix: {', '.join(hdr_fix_files)}.",
            }
        )
    for r in spr_rows:
        sp_adq = num(r["spread_adquirente_pp"])
        if sp_adq is not None and sp_adq < 0:
            alertas.append(
                {
                    "tipo": "PRICING_SPREAD_NEGATIVO",
                    "severidad": "ALTA",
                    "segmento": r["segmento_detalle"],
                    "valor_pp": round(sp_adq, 4),
                    "corte": ym(spr_fecha),
                    "mensaje": (
                        f"{r['segmento_detalle']} presenta spread adquirente negativo "
                        f"({round(sp_adq, 4)} pp)."
                    ),
                }
            )
    for b in bancos_cheq:
        if b["tasa_rechazo_pct"] is not None and b["tasa_rechazo_pct"] >= 2.0:
            alertas.append(
                {
                    "tipo": "RIESGO_CHEQUES",
                    "severidad": "MEDIA",
                    "banco": b["banco"],
                    "tasa_pct": b["tasa_rechazo_pct"],
                    "corte": ym(cheq_fecha),
                    "mensaje": (
                        f"{b['banco']} alcanza tasa de rechazo de cheques de "
                        f"{b['tasa_rechazo_pct']}%."
                    ),
                }
            )
    bv = can_map.get("Banca virtual (total)")
    if bv and bv["fecha"] and max_global_date and months_diff(bv["fecha"], max_global_date) > 2:
        rez = months_diff(bv["fecha"], max_global_date)
        alertas.append(
            {
                "tipo": "REZAGO_PUBLICACION",
                "severidad": "MEDIA",
                "serie": "Banca virtual (total)",
                "corte": ym(bv["fecha"]),
                "rezago_meses": rez,
                "mensaje": (
                    f"Banca virtual (total) corta en {ym(bv['fecha'])}, "
                    f"{rez} meses detrás del corte más reciente ({ym(max_global_date)})."
                ),
            }
        )

    return {
        "generado_en": datetime.now().isoformat(timespec="seconds"),
        "base_datos": os.getenv("SQL_DATABASE", "DW_PagosDigitalesPeru"),
        "corte_max_global": ym(max_global_date),
        "auditoria_etl": {
            "total_archivos": len(archivos_resumen),
            "total_series": total_series,
            "total_validos": total_validos,
            "total_celdas": total_celdas,
            "cobertura_pct": round((total_validos / total_celdas) * 100, 2) if total_celdas else 0.0,
            "total_fechas_inv": total_inv,
            "archivos_hdr_fix": hdr_fix_files,
            "detalle": archivos_resumen,
        },
        "kpis": {
            "ipd_total": {
                "corte": ym(ipd_main.get("ult_fecha")),
                "total_mil_m": to_float_div(ipd_main.get("monto_soles"), 1e9, 2),
                "mom_pct": to_float(ipd_main.get("mom_monto_pct"), 2),
                "yoy_pct": to_float(ipd_main.get("yoy_monto_pct"), 2),
                "alto_valor_mil_m": to_float_div(ipd_alto.get("monto_soles"), 1e9, 2),
                "bajo_valor_mil_m": to_float_div(ipd_bajo.get("monto_soles"), 1e9, 2),
                "pagos_inmediatos_mil_m": to_float_div(ipd_pinm.get("monto_soles"), 1e9, 2),
                "tarjetas_mil_m": to_float_div(ipd_tarj.get("monto_soles"), 1e9, 2),
                "retiro_efectivo_mil_m": to_float_div(ipd_efec.get("monto_soles"), 1e9, 2),
            },
            "billeteras_alias": {
                "corte": ym(bill.get("ult_fecha")),
                "interbancaria_total_mil_m": to_float_div(interb_act, 1e9, 2),
                "visadirect_mil_m": to_float_div(bill.get("visadirect_monto"), 1e9, 2),
                "cce_mil_m": to_float_div(bill.get("cce_monto"), 1e9, 2),
                "operaciones_mill": to_float_div(interb_ops, 1e6, 2),
                "ticket_promedio_soles": to_float(ticket_interb, 2),
                "yoy_pct": to_float(interb_yoy_pct, 2),
            },
            "transferencias_cce": {
                "corte": ym(cce.get("ult_fecha")),
                "total_mil_m": to_float_div(cce_tot, 1e9, 2),
                "inmediatas_mil_m": to_float_div(cce_inm, 1e9, 2),
                "credito_mil_m": to_float_div(cce.get("credito_monto"), 1e9, 2),
                "pct_inmediatas": to_float(pct_inmediatas, 2),
            },
            "cheques_rechazados": {
                "corte": ym(cheq_fecha),
                "total_mill": to_float_div(cheq_tot_rech, 1e6, 2),
                "tasa_sistema_pct": to_float(cheq_tasa_sist, 2),
                "top_5_bancos": bancos_cheq[:5],
            },
            "adquirencia": {
                "corte": ym(adq.get("ult_fecha")),
                "total_mil_m": to_float_div(adq_tot, 1e9, 2),
                "pct_moneda_extranjera": to_float(pct_me, 2),
            },
            "pricing_spreads": {
                "corte": ym(spr_fecha),
                "total_comercios": {
                    "intercambio_pct": to_float(spr_total["tasa_intercambio_pct"], 4) if spr_total else None,
                    "spread_adq_pp": to_float(spr_total["spread_adquirente_pp"], 4) if spr_total else None,
                    "spread_fac_pp": to_float(spr_total["spread_facilitador_pp"], 4) if spr_total else None,
                },
                "por_segmento": [
                    {
                        "segmento": r["segmento_detalle"],
                        "intercambio_pct": to_float(r["tasa_intercambio_pct"], 4),
                        "spread_adq_pp": to_float(r["spread_adquirente_pp"], 4),
                        "spread_fac_pp": to_float(r["spread_facilitador_pp"], 4),
                    }
                    for r in spr_rows
                ],
            },
            "canales": {
                k: {
                    "corte": ym(v["fecha"]),
                    "monto_soles": to_float(v["monto_soles"], 2),
                }
                for k, v in can_map.items()
            },
        },
        "alertas": alertas,
    }


def main() -> int:
    logger = setup_logger()
    t0 = time.perf_counter()
    inicio = datetime.now()
    snapshot_rel = os.getenv("SNAPSHOT_PATH", "data/output/snapshot_kpis.json")
    snapshot_path = BASE_DIR / snapshot_rel
    snapshot_path.parent.mkdir(parents=True, exist_ok=True)

    conn = None
    corrida_id = None
    try:
        logger.info("Conectando a SQL Server...")
        conn = pyodbc.connect(build_conn_str(), autocommit=False)
        cur = conn.cursor()

        cur.execute(
            """
            INSERT INTO dbo.audit_etl_corridas (fecha_inicio, estado)
            OUTPUT INSERTED.corrida_id
            VALUES (?, 'EN_PROCESO');
            """,
            inicio,
        )
        corrida_id = cur.fetchone()[0]
        conn.commit()
        logger.info(f"Corrida #{corrida_id} iniciada.")

        snapshot = collect_snapshot(cur)

        with open(snapshot_path, "w", encoding="utf-8") as f:
            json.dump(snapshot, f, ensure_ascii=False, indent=2)

        dur = round(time.perf_counter() - t0, 2)
        aud = snapshot["auditoria_etl"]
        cur.execute(
            """
            UPDATE dbo.audit_etl_corridas
            SET fecha_fin        = ?,
                duracion_seg     = ?,
                estado           = 'OK',
                archivos_audit   = ?,
                total_series     = ?,
                total_validos    = ?,
                total_fechas_inv = ?,
                alertas_activas  = ?,
                snapshot_ruta    = ?
            WHERE corrida_id = ?;
            """,
            datetime.now(),
            dur,
            aud["total_archivos"],
            aud["total_series"],
            aud["total_validos"],
            aud["total_fechas_inv"],
            len(snapshot["alertas"]),
            str(snapshot_path),
            corrida_id,
        )
        conn.commit()
        logger.info(
            f"Corrida #{corrida_id} OK en {dur}s | "
            f"{aud['total_validos']:,}/{aud['total_celdas']:,} válidos | "
            f"{len(snapshot['alertas'])} alertas -> {snapshot_path}"
        )
        return 0

    except Exception as exc:
        logger.exception(f"Error en corrida #{corrida_id}: {exc}")
        if conn and corrida_id:
            try:
                conn.rollback()
                dur = round(time.perf_counter() - t0, 2)
                conn.cursor().execute(
                    """
                    UPDATE dbo.audit_etl_corridas
                    SET fecha_fin     = ?,
                        duracion_seg  = ?,
                        estado        = 'ERROR',
                        mensaje_error = ?
                    WHERE corrida_id = ?;
                    """,
                    datetime.now(),
                    dur,
                    str(exc)[:4000],
                    corrida_id,
                )
                conn.commit()
            except Exception:
                pass
        return 1

    finally:
        if conn:
            conn.close()


if __name__ == "__main__":
    raise SystemExit(main())