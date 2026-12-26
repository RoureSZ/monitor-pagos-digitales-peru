from pathlib import Path
import csv
import io
import re
import sys
import pandas as pd

# Fuerza salida UTF-8 para mostrar tildes correctamente en terminal
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

RAW_DIR = Path("data/raw")
OUT_DIR = Path("data/processed")
OUT_DIR.mkdir(parents=True, exist_ok=True)

MESES_ES = {
    "ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
    "jul": 7, "ago": 8, "sep": 9, "set": 9, "oct": 10, "nov": 11, "dic": 12,
}

VALORES_NULOS = {"", "n.d.", "n.d", "nd", "n.a.", "na", "-", "--", "nan", "null", "none"}


def leer_lineas_con_encoding(path: Path):
    """Detecta encoding real y devuelve (lineas_no_vacias, encoding_usado)."""
    raw_bytes = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            texto = raw_bytes.decode(enc)
            lineas = [ln for ln in texto.splitlines() if ln.strip() != ""]
            return lineas, enc
        except UnicodeDecodeError:
            continue
    raise ValueError(f"No se pudo decodificar {path.name}")


def parsear_fila_csv(linea: str, sep: str = ",") -> list[str]:
    """Parsea una fila CSV y repara cabeceras envueltas en comillas externas
    con comillas internas duplicadas (caso 01_pagos_inmediatos_alias.csv)."""
    fila = next(csv.reader(io.StringIO(linea), delimiter=sep))

    if len(fila) == 1 and sep in fila[0]:
        fila = next(csv.reader(io.StringIO(fila[0]), delimiter=sep))

    limpia = []
    for val in fila:
        v = val.strip()
        if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
            v = v[1:-1].strip()
        limpia.append(v)
    return limpia


def parsear_periodo_bcrp(periodo_raw: str):
    """Convierte 'Ene19', 'Set24', 'Oct2026' -> 'YYYY-MM-01'."""
    if not isinstance(periodo_raw, str):
        return None
    s = periodo_raw.strip().lower().replace(".", "").replace("-", "").replace(" ", "")
    m = re.match(r"^([a-z]{3})(\d{2}|\d{4})$", s)
    if not m:
        return None
    mes = MESES_ES.get(m.group(1))
    if mes is None:
        return None
    anio = int(m.group(2))
    if anio < 100:
        anio += 2000 if anio <= 50 else 1900
    return f"{anio:04d}-{mes:02d}-01"


def parsear_numero(valor_raw: str):
    """Convierte string numerico a float; retorna None para 'n.d.' u otros nulos."""
    if valor_raw is None:
        return None
    s = str(valor_raw).strip()
    if s.lower() in VALORES_NULOS:
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        partes = s.split(",")
        if len(partes[-1]) == 3:
            s = s.replace(",", "")
        else:
            s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def main():
    archivos = sorted(RAW_DIR.glob("*.csv"))
    if not archivos:
        raise FileNotFoundError(f"No se encontraron CSVs en {RAW_DIR}")

    filas_largas = []
    catalogo_series = []
    resumen_auditoria = []
    codigos_vistos = {}

    for path in archivos:
        lineas, enc = leer_lineas_con_encoding(path)
        if len(lineas) < 3:
            raise ValueError(f"{path.name} tiene menos de 3 lineas utiles")

        sep = ";" if lineas[2].count(";") > lineas[2].count(",") else ","
        codigos = parsear_fila_csv(lineas[0], sep)[1:]
        descs = parsear_fila_csv(lineas[1], sep)[1:]
        n_series = len(codigos)

        if len(descs) != n_series:
            raise ValueError(
                f"Desajuste de columnas en {path.name}: "
                f"{n_series} codigos vs {len(descs)} descripciones"
            )

        for cod in codigos:
            if cod in codigos_vistos:
                print(f"[AVISO] Codigo duplicado: {cod} ({codigos_vistos[cod]} y {path.name})")
            codigos_vistos[cod] = path.name

        reparado = (
            "SI"
            if lineas[0].startswith('",""')
            or len(next(csv.reader(io.StringIO(lineas[0]), delimiter=sep))) == 1
            else "NO"
        )

        total_celdas = 0
        celdas_validas = 0
        celdas_nulas = 0
        fechas_archivo = []
        fechas_invalidas = 0

        stats_serie = [
            {"min_f": None, "max_f": None, "validos": 0, "nulos": 0}
            for _ in range(n_series)
        ]

        for linea_dato in lineas[2:]:
            campos = parsear_fila_csv(linea_dato, sep)
            if not campos or all(c == "" for c in campos):
                continue
            periodo_raw = campos[0]
            fecha_iso = parsear_periodo_bcrp(periodo_raw)
            if fecha_iso is None:
                fechas_invalidas += 1
                continue

            if len(campos) - 1 != n_series:
                raise ValueError(
                    f"Desajuste de datos en {path.name} periodo {periodo_raw}: "
                    f"esperaba {n_series} series, encontro {len(campos) - 1}"
                )

            anio = int(fecha_iso[:4])
            mes = int(fecha_iso[5:7])

            for idx in range(n_series):
                total_celdas += 1
                val = parsear_numero(campos[idx + 1])
                if val is None:
                    celdas_nulas += 1
                    stats_serie[idx]["nulos"] += 1
                else:
                    celdas_validas += 1
                    stats_serie[idx]["validos"] += 1
                    fechas_archivo.append(fecha_iso)
                    if stats_serie[idx]["min_f"] is None or fecha_iso < stats_serie[idx]["min_f"]:
                        stats_serie[idx]["min_f"] = fecha_iso
                    if stats_serie[idx]["max_f"] is None or fecha_iso > stats_serie[idx]["max_f"]:
                        stats_serie[idx]["max_f"] = fecha_iso

                    filas_largas.append({
                        "archivo_origen": path.name,
                        "codigo_serie": codigos[idx],
                        "periodo_raw": periodo_raw,
                        "fecha": fecha_iso,
                        "anio": anio,
                        "mes": mes,
                        "valor": val,
                    })

        for idx in range(n_series):
            catalogo_series.append({
                "codigo_serie": codigos[idx],
                "archivo_origen": path.name,
                "descripcion_raw": descs[idx],
                "primera_fecha_dato": stats_serie[idx]["min_f"] or "",
                "ultima_fecha_dato": stats_serie[idx]["max_f"] or "",
                "meses_con_dato": stats_serie[idx]["validos"],
                "meses_nulos": stats_serie[idx]["nulos"],
            })

        resumen_auditoria.append({
            "archivo": path.name,
            "encoding": enc,
            "hdr_fix": reparado,
            "series": n_series,
            "celdas": total_celdas,
            "validos": celdas_validas,
            "nulos_nd": celdas_nulas,
            "primera_fecha": min(fechas_archivo) if fechas_archivo else "N/A",
            "ultima_fecha": max(fechas_archivo) if fechas_archivo else "N/A",
            "fechas_inv": fechas_invalidas,
        })

    df_fact = pd.DataFrame(filas_largas).sort_values(
        ["archivo_origen", "codigo_serie", "fecha"]
    ).reset_index(drop=True)
    df_cat = pd.DataFrame(catalogo_series).sort_values(
        ["archivo_origen", "codigo_serie"]
    ).reset_index(drop=True)
    df_aud = pd.DataFrame(resumen_auditoria)

    f_fact = OUT_DIR / "bcrp_fact_long_base.csv"
    f_cat = OUT_DIR / "bcrp_dim_series_catalogo.csv"
    f_aud = OUT_DIR / "bcrp_auditoria_etl.csv"

    df_fact.to_csv(f_fact, index=False, encoding="utf-8-sig")
    df_cat.to_csv(f_cat, index=False, encoding="utf-8-sig")
    df_aud.to_csv(f_aud, index=False, encoding="utf-8-sig")

    print("=" * 102)
    print("ETL LIMPIEZA Y NORMALIZACION BCRP -> PROCESSED | AUDITORIA DE INGESTA")
    print("=" * 102)
    print(f"{'Archivo':<40} {'Enc':<7} {'Fix':<4} {'Ser':>4} {'Validos':>8} {'n.d.':>7} {'Desde':<11} {'Hasta':<10}")
    print("-" * 102)
    for _, r in df_aud.iterrows():
        print(
            f"{r['archivo']:<40} {r['encoding']:<7} {r['hdr_fix']:<4} " 
            f"{int(r['series']):>4} {int(r['validos']):>8,} {int(r['nulos_nd']):>7,} "
            f"{r['primera_fecha']:<11} {r['ultima_fecha']:<10}"
        )
    print("-" * 102)
    print(
        f"{f'TOTAL ({len(df_aud)} archivos)':<40} {'':<7} {'':<4} "
        f"{int(df_aud['series'].sum()):>4} {int(df_aud['validos'].sum()):>8,} "
        f"{int(df_aud['nulos_nd'].sum()):>7,} "
        f"{df_fact['fecha'].min():<11} {df_fact['fecha'].max():<10}"
    )
    print("=" * 102)
    print(f"Series unicas en catalogo: {df_cat['codigo_serie'].nunique()} / {len(df_cat)} filas")
    print(f"Duplicados (serie, fecha): {df_fact.duplicated(subset=['codigo_serie', 'fecha']).sum()}")
    print(f"Valores nulos en fact:     {df_fact['valor'].isna().sum()}")
    print(f"Salidas generadas en {OUT_DIR}:")
    print(f"  - {f_fact.name} ({len(df_fact):,} filas)")
    print(f"  - {f_cat.name} ({len(df_cat):,} series)")
    print(f"  - {f_aud.name} ({len(df_aud)} archivos)")
    print("=" * 102)


if __name__ == "__main__":
    main()