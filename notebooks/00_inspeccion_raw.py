from pathlib import Path
import pandas as pd

RAW_DIR = Path("data/raw")
archivos = sorted(RAW_DIR.glob("*.csv"))

print(f"Archivos encontrados en {RAW_DIR}: {len(archivos)}\n")

for path in archivos:
    print("=" * 70)
    print(f"ARCHIVO: {path.name}")

    enc_usado = None
    muestra = []
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            with open(path, "r", encoding=enc) as f:
                muestra = [f.readline().rstrip("\r\n") for _ in range(5)]
            enc_usado = enc
            break
        except UnicodeDecodeError:
            continue

    linea_enc = muestra[0] if muestra else ""
    sep = ";" if linea_enc.count(";") > linea_enc.count(",") else ","
    print(f"Encoding: {enc_usado} | Separador: {repr(sep)}")

    for i, linea in enumerate(muestra[:3], start=1):
        print(f"L{i}: {linea[:140]}")

    try:
        df = pd.read_csv(path, encoding=enc_usado, sep=sep, low_memory=False)
        n_filas, n_cols = df.shape
        col_fecha = df.columns[0]
        fechas_validas = df[col_fecha].dropna()
        f_ini = fechas_validas.iloc[0] if len(fechas_validas) else "N/A"
        f_fin = fechas_validas.iloc[-1] if len(fechas_validas) else "N/A"

        print(f"Shape: {n_filas} filas x {n_cols} cols ({max(n_cols - 1, 0)} series)")
        print(f"Col fecha: {repr(col_fecha)} | Rango: {f_ini} -> {f_fin}")
        print(f"Primeras 2 series: {list(df.columns[1:3])}")
        if n_cols > 1:
            print(f"Ultima serie: {df.columns[-1]}")
        print(f"Muestra fila 1 (primeras 4 cols): {df.iloc[0, :4].to_dict()}")
        print(f"Muestra ultima fila (primeras 4 cols): {df.iloc[-1, :4].to_dict()}")
    except Exception as e:
        print(f"ERROR al leer con pandas: {e}")