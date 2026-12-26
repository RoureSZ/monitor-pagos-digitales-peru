from pathlib import Path
import sys
import pandas as pd

# Fuerza UTF-8 en consola Windows
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

PROC_DIR = Path("data/processed")
DW_DIR = PROC_DIR / "dw"
DW_DIR.mkdir(parents=True, exist_ok=True)

TIPO_INSTITUCION = {
    "Alfin": "Banca Múltiple",
    "BBVA": "Banca Múltiple",
    "BCI Perú": "Banca Múltiple",
    "Bank of China": "Banca Múltiple",
    "Citibank": "Banca Múltiple",
    "Comercio": "Banca Múltiple",
    "Compartamos Banco": "Banca Múltiple",
    "Crédito": "Banca Múltiple",
    "Falabella": "Banca Múltiple",
    "GNB": "Banca Múltiple",
    "ICBC": "Banca Múltiple",
    "Interamericano": "Banca Múltiple",
    "Interbank": "Banca Múltiple",
    "Mibanco": "Banca Múltiple",
    "Pichincha": "Banca Múltiple",
    "Ripley": "Banca Múltiple",
    "Santander": "Banca Múltiple",
    "Scotiabank": "Banca Múltiple",
    "BCRP": "Banca Estatal / Central",
    "Banco de la Nación": "Banca Estatal / Central",
    "CMAC Arequipa": "Caja Municipal",
    "CMAC Cuzco": "Caja Municipal",
    "CMAC Huancayo": "Caja Municipal",
    "CMAC Ica": "Caja Municipal",
    "CMAC Maynas": "Caja Municipal",
    "CMAC Metropolitana": "Caja Municipal",
    "CMAC Piura": "Caja Municipal",
    "CMAC Tacna": "Caja Municipal",
    "CMAC Trujillo": "Caja Municipal",
    "Financiera Confianza": "Financiera",
    "Financiera Efectiva": "Financiera",
    "Financiera Qapaq": "Financiera",
    "Financiera Santander Consumer": "Financiera",
    "InFinance XP": "Otra Entidad Financiera",  # Verificar clasificación regulatoria en SBS si deseas detallarla
    "Otros": "Otros",
    "Total": "Total Sistema",
}

DOMINIOS_META = {
    "01_pagos_inmediatos_alias.csv": (
        "PAGOS_ALIAS", "Pagos Inmediatos con Alias", "Billeteras y Pagos Instantáneos",
        "Mensual", "2024-01 a 2026-10", "Valor: Millones S/; Número: Millones ops. (verificar etiqueta BCRP)"
    ),
    "02_inst_monto_total.csv": (
        "INST_MONTO", "Instrumentos de Pago - Monto", "Panorama Macro de Pagos",
        "Mensual", "2019-01 a 2026-10", "Millones S/"
    ),
    "03_inst_num_total.csv": (
        "INST_NUM", "Instrumentos de Pago - Número", "Panorama Macro de Pagos",
        "Mensual", "2019-01 a 2026-10", "Millones ops."
    ),
    "04_cce_transf_inst_total.csv": (
        "CCE_TRANSF", "CCE Transferencias por Entidad", "Competencia Bancaria (CCE)",
        "Mensual", "2024-01 a 2026-11", "Monto: Millones S/; Número: Miles ops."
    ),
    "05_cce_cheques_inst_total.csv": (
        "CCE_CHEQUES", "CCE Cheques por Entidad", "Migración desde Cheques (CCE)",
        "Mensual", "2024-01 a 2026-11", "Monto: Millones S/; Número: Miles ops."
    ),
    "06_adquirentes_segmento.csv": (
        "ADQUIRENTES", "Adquirentes y Facilitadores por Comercio", "Ecosistema Comercios",
        "Mensual", "2024-01 a 2026-10", "Monto: Millones S/; Número: Miles ops."
    ),
    "07_tasas_intercambio.csv": (
        "TASA_INTERC", "Tasas de Intercambio", "Pricing y Spreads",
        "Mensual", "2024-01 a 2026-10", "Porcentaje (%)"
    ),
    "08_tasas_descuento.csv": (
        "TASA_DESC", "Tasas de Descuento (Adq./Fac.)", "Pricing y Spreads",
        "Mensual", "2024-01 a 2026-10", "Porcentaje (%)"
    ),
    "09_medios_cajeros_bvirtual_num_mn.csv": (
        "CANALES_NUM_MN", "Canales, Cajeros y Banca Virtual (MN) - Número", "Migración de Canales (MN)",
        "Mensual", "2019-01 a 2026-07 (corte parcial 2025-06)", "Miles ops."
    ),
    "10_medios_cajeros_bvirtual_monto_mn.csv": (
        "CANALES_MONTO_MN", "Canales, Cajeros y Banca Virtual (MN) - Monto", "Migración de Canales (MN)",
        "Mensual", "2019-01 a 2026-07 (corte parcial 2025-07)", "Millones S/"
    ),
}

NOMBRES_MES = {
    1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril",
    5: "Mayo", 6: "Junio", 7: "Julio", 8: "Agosto",
    9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre",
}


def normalizar_texto(s: str) -> str:
    s = s.replace("  ", " ").replace("|", "/").strip()
    s = s.replace("Adquirientes", "Adquirentes").replace("Faciltadores", "Facilitadores")
    return s


def clasificar_serie(row):
    fn = row["archivo_origen"]
    raw = normalizar_texto(str(row["descripcion_raw"]))
    parts = [p.strip() for p in raw.split(" - ")]
    sub = parts[1:]

    metrica = "No clasificado"
    unidad_raw = "N/A"
    unidad_base = "N/A"
    factor_a_unidad_base = 1.0
    es_aditiva = 1
    moneda = "Total (S/ eq.)"
    canal_o_instrumento = "N/A"
    subcategoria = "N/A"
    billetera = "N/A"
    riel = "N/A"
    tipo_tarjeta = "N/A"
    actor_pricing = "N/A"
    institucion_nombre = "No aplica"
    segmento_grupo = "No aplica"
    segmento_detalle = "No aplica"
    nivel_jerarquia = 1
    es_hoja = 0
    es_total = 0

    if fn == "01_pagos_inmediatos_alias.csv":
        if sub[0] == "Valor":
            metrica, unidad_raw, unidad_base, factor_a_unidad_base = "Monto", "Millones S/", "S/", 1_000_000.0
        else:
            metrica, unidad_raw, unidad_base, factor_a_unidad_base = "Número", "Millones ops. (header BCRP dice S/)", "Operaciones", 1_000_000.0

        alcance = sub[1]
        canal_o_instrumento = "Pagos inmediatos con alias"
        subcategoria = alcance
        if len(sub) == 2:
            riel = "Intrabancario" if "Intrabancarias" in alcance else "Interbancario (Total)"
            billetera = "Total"
            nivel_jerarquia, es_hoja, es_total = 1, 0, 1
        elif len(sub) == 3:
            if "Intrabancarias" in alcance:
                riel = "Intrabancario"
                billetera = sub[2]
                nivel_jerarquia, es_hoja, es_total = 2, 1, 0
            elif "Visadirect" in sub[2]:
                riel = "Interbancario - Visa Direct / Similar"
                billetera = "Total riel"
                nivel_jerarquia, es_hoja, es_total = 2, 0, 1
            elif "CCE" in sub[2]:
                riel = "Interbancario - CCE"
                billetera = "Todas (vía CCE)"
                nivel_jerarquia, es_hoja, es_total = 2, 1, 0
        elif len(sub) == 4:
            riel = "Interbancario - Visa Direct / Similar"
            billetera = sub[3]
            nivel_jerarquia, es_hoja, es_total = 3, 1, 0

    elif fn in ("02_inst_monto_total.csv", "03_inst_num_total.csv"):
        if fn == "02_inst_monto_total.csv":
            metrica, unidad_raw, unidad_base, factor_a_unidad_base = "Monto", "Millones S/", "S/", 1_000_000.0
        else:
            metrica, unidad_raw, unidad_base, factor_a_unidad_base = "Número", "Millones ops.", "Operaciones", 1_000_000.0

        grupo = sub[0]
        canal_o_instrumento = grupo
        subcategoria = " - ".join(sub[1:]) if len(sub) > 1 else "Total"

        if grupo == "Alto valor":
            riel = "LBTR"
            nivel_jerarquia = len(sub)
            es_hoja = 1 if len(sub) == 3 else 0
            es_total = 0 if es_hoja else 1
        elif grupo == "Indicador de Pagos Digitales":
            nivel_jerarquia, es_hoja, es_total = 1, 0, 1
        elif grupo == "Retiro de efectivo":
            if len(sub) == 1:
                nivel_jerarquia, es_hoja, es_total = 1, 0, 1
            else:
                tipo_tarjeta = "Débito" if "Débito" in sub[1] else "Crédito"
                nivel_jerarquia, es_hoja, es_total = 2, 1, 0
        elif grupo == "Bajo valor":
            if len(sub) == 1:
                nivel_jerarquia, es_hoja, es_total = 1, 0, 1
            elif sub[1] in ("Débitos Directos", "Dinero Electrónico"):
                nivel_jerarquia, es_hoja, es_total = 2, 1, 0
            elif sub[1] == "Cheques":
                if len(sub) == 2:
                    nivel_jerarquia, es_hoja, es_total = 2, 0, 1
                else:
                    riel = "Intrabancario" if "Intrabancarios" in sub[2] else "Interbancario - CCE"
                    nivel_jerarquia, es_hoja, es_total = 3, 1, 0
            elif sub[1] == "Tarjetas de Pago":
                if len(sub) == 2:
                    tipo_tarjeta = "Total Tarjetas"
                    nivel_jerarquia, es_hoja, es_total = 2, 0, 1
                elif len(sub) == 3:
                    tipo_tarjeta = "Débito" if "Débito" in sub[2] else "Crédito"
                    nivel_jerarquia, es_hoja, es_total = 3, 0, 1
                else:
                    tipo_tarjeta = "Débito" if "Débito" in sub[2] else "Crédito"
                    riel = "No presencial" if "no presenciales" in sub[3].lower() else "Presencial"
                    nivel_jerarquia, es_hoja, es_total = 4, 1, 0
            elif sub[1] == "Transferencias Intrabancarias":
                riel = "Intrabancario"
                if len(sub) == 2:
                    nivel_jerarquia, es_hoja, es_total = 2, 0, 1
                else:
                    nivel_jerarquia, es_hoja, es_total = 3, 1, 0
            elif sub[1] == "Transferencias Interbancarias":
                if len(sub) == 2:
                    riel = "Interbancario (Total)"
                    nivel_jerarquia, es_hoja, es_total = 2, 0, 1
                elif sub[2] == "Transferencias de Crédito vía CCE":
                    riel = "Interbancario - CCE"
                    nivel_jerarquia, es_hoja, es_total = 3, 1, 0
                elif sub[2] == "Pagos Inmediatos":
                    if len(sub) == 3:
                        riel = "Interbancario (Total)"
                        nivel_jerarquia, es_hoja, es_total = 3, 0, 1
                    else:
                        riel = "Interbancario - CCE" if "CCE" in sub[3] else "Interbancario - Visa Direct / Similar"
                        nivel_jerarquia, es_hoja, es_total = 4, 1, 0

    elif fn in ("04_cce_transf_inst_total.csv", "05_cce_cheques_inst_total.csv"):
        canal_o_instrumento = sub[0]
        subcategoria = "CCE por institución"
        riel = "Interbancario - CCE"
        if sub[1] == "Monto":
            metrica, unidad_raw, unidad_base, factor_a_unidad_base = "Monto", "Millones S/", "S/", 1_000_000.0
        else:
            metrica, unidad_raw, unidad_base, factor_a_unidad_base = "Número", "Miles ops.", "Operaciones", 1_000.0
        institucion_nombre = sub[2]
        if institucion_nombre == "Total":
            nivel_jerarquia, es_hoja, es_total = 1, 0, 1
        else:
            nivel_jerarquia, es_hoja, es_total = 2, 1, 0

    elif fn == "06_adquirentes_segmento.csv":
        idx = 0
        if sub[0] in ("Moneda Nacional", "Moneda Extranjera"):
            moneda = "MN (S/)" if sub[0] == "Moneda Nacional" else "ME (eq. S/)"
            idx = 1
        else:
            moneda = "Total (S/ eq.)"

        if sub[idx] == "Monto":
            metrica, unidad_raw, unidad_base, factor_a_unidad_base = "Monto", "Millones S/", "S/", 1_000_000.0
        else:
            metrica, unidad_raw, unidad_base, factor_a_unidad_base = "Número", "Miles ops.", "Operaciones", 1_000.0

        canal_o_instrumento = "Adquirentes y facilitadores"
        actor_pricing = "Adquirentes y Facilitadores"
        seg_parts = sub[idx + 1:]
        if seg_parts[0] == "Total":
            segmento_grupo, segmento_detalle = "Total", "Total Comercios"
            nivel_jerarquia, es_hoja, es_total = 1, 0, 1
        elif seg_parts[0] == "Otros segmentos":
            segmento_grupo, segmento_detalle = "Otros segmentos", "Otros segmentos"
            nivel_jerarquia, es_hoja, es_total = 2, 1, 0
        elif len(seg_parts) == 1:
            segmento_grupo, segmento_detalle = "Segmentos minoristas", "Segmentos minoristas (Total)"
            nivel_jerarquia, es_hoja, es_total = 2, 0, 1
        else:
            segmento_grupo, segmento_detalle = "Segmentos minoristas", seg_parts[1]
            nivel_jerarquia, es_hoja, es_total = 3, 1, 0
        subcategoria = segmento_detalle

    elif fn in ("07_tasas_intercambio.csv", "08_tasas_descuento.csv"):
        metrica, unidad_raw, unidad_base, factor_a_unidad_base = "Tasa (%)", "Porcentaje (%)", "%", 1.0
        es_aditiva = 0
        if fn == "07_tasas_intercambio.csv":
            canal_o_instrumento = "Tasa de intercambio"
            actor_pricing = "Intercambio"
            seg_parts = sub[:-1]
        else:
            canal_o_instrumento = "Tasa de descuento"
            actor_pricing = sub[0]
            seg_parts = sub[1:-1]

        tipo_tarjeta = sub[-1]
        if seg_parts[0] == "Total":
            segmento_grupo, segmento_detalle = "Total", "Total Comercios"
            nivel_jerarquia, es_hoja = 1, 0
            es_total = 1 if tipo_tarjeta == "Total" else 0
        elif seg_parts[0] == "Otros segmentos":
            segmento_grupo, segmento_detalle = "Otros segmentos", "Otros segmentos"
            nivel_jerarquia = 2
            es_hoja = 1 if tipo_tarjeta != "Total" else 0
            es_total = 1 if tipo_tarjeta == "Total" else 0
        elif len(seg_parts) == 1:
            segmento_grupo, segmento_detalle = "Segmentos minoristas", "Segmentos minoristas (Total)"
            nivel_jerarquia, es_hoja, es_total = 2, 0, 1
        else:
            segmento_grupo, segmento_detalle = "Segmentos minoristas", seg_parts[1]
            nivel_jerarquia = 3
            es_hoja = 1 if tipo_tarjeta != "Total" else 0
            es_total = 1 if tipo_tarjeta == "Total" else 0
        subcategoria = f"{actor_pricing} / {segmento_detalle} / {tipo_tarjeta}"

    elif fn in ("09_medios_cajeros_bvirtual_num_mn.csv", "10_medios_cajeros_bvirtual_monto_mn.csv"):
        moneda = "MN (S/)"
        if fn.startswith("09_"):
            metrica, unidad_raw, unidad_base, factor_a_unidad_base = "Número", "Miles ops.", "Operaciones", 1_000.0
        else:
            metrica, unidad_raw, unidad_base, factor_a_unidad_base = "Monto", "Millones S/", "S/", 1_000_000.0

        canal_o_instrumento = sub[0]
        subcategoria = " - ".join(sub[1:]) if len(sub) > 1 else "Total"
        if sub[0] in ("Cajeros automáticos", "Banca Virtual", "Transferencias de Crédito"):
            if len(sub) == 1:
                nivel_jerarquia, es_hoja, es_total = 1, 0, 1
            else:
                if "CCE" in sub[1]:
                    riel = "Interbancario - CCE"
                nivel_jerarquia, es_hoja, es_total = 2, 1, 0
        else:
            if "Débito" in sub[0]:
                tipo_tarjeta = "Débito"
            elif "Crédito" in sub[0]:
                tipo_tarjeta = "Crédito"
            nivel_jerarquia, es_hoja, es_total = 1, 1, 0

    ult = str(row["ultima_fecha_dato"])
    estado_actualizacion = "Activa" if ult >= "2026-07-01" else "Rezagada (corte 2025)"

    nombre_corto = " - ".join(sub)
    if len(nombre_corto) > 150:
        nombre_corto = nombre_corto[:147] + "..."

    return pd.Series({
        "nombre_corto": nombre_corto,
        "metrica": metrica,
        "unidad_raw": unidad_raw,
        "unidad_base": unidad_base,
        "factor_a_unidad_base": factor_a_unidad_base,
        "es_aditiva": es_aditiva,
        "moneda": moneda,
        "canal_o_instrumento": canal_o_instrumento,
        "subcategoria": subcategoria,
        "billetera": billetera,
        "riel": riel,
        "tipo_tarjeta": tipo_tarjeta,
        "actor_pricing": actor_pricing,
        "institucion_nombre": institucion_nombre,
        "segmento_grupo": segmento_grupo,
        "segmento_detalle": segmento_detalle,
        "nivel_jerarquia": nivel_jerarquia,
        "es_hoja": es_hoja,
        "es_total": es_total,
        "estado_actualizacion": estado_actualizacion,
    })


def main():
    df_cat = pd.read_csv(PROC_DIR / "bcrp_dim_series_catalogo.csv", encoding="utf-8-sig")
    df_fact_raw = pd.read_csv(PROC_DIR / "bcrp_fact_long_base.csv", encoding="utf-8-sig")
    df_aud = pd.read_csv(PROC_DIR / "bcrp_auditoria_etl.csv", encoding="utf-8-sig")

    enr = pd.concat([df_cat, df_cat.apply(clasificar_serie, axis=1)], axis=1)
    assert (enr["metrica"] == "No clasificado").sum() == 0, "Hay series sin clasificar"

    # 1) dim_fecha (dinámica: 2019-01 hasta diciembre del año siguiente)
    anio_fin = max(2027, pd.Timestamp.today().year + 1)
    fechas = pd.date_range("2019-01-01", f"{anio_fin}-12-01", freq="MS")
    dim_fecha = pd.DataFrame({
        "fecha_key": [int(d.strftime("%Y%m%d")) for d in fechas],
        "fecha": [d.strftime("%Y-%m-%d") for d in fechas],
        "anio": fechas.year,
        "mes": fechas.month,
        "trimestre": ((fechas.month - 1) // 3) + 1,
        "anio_trimestre": [f"{d.year}-T{((d.month - 1) // 3) + 1}" for d in fechas],
        "nombre_mes": [NOMBRES_MES[m] for m in fechas.month],
        "anio_mes": [d.strftime("%Y-%m") for d in fechas],
        "etapa_mercado": [
            "Pre-pandemia (2019)" if y == 2019
            else ("Pandemia (2020-2021)" if y in (2020, 2021) else "Post-pandemia (2022-Actualidad)")
            for y in fechas.year
        ],
        "es_ventana_forecast": [1 if y >= 2022 else 0 for y in fechas.year],
    })

    # 2) dim_dominio (10 filas)
    dom_rows = []
    for idx, fn in enumerate(sorted(DOMINIOS_META.keys()), start=1):
        cod, nom, cat_neg, frec, alc, reg = DOMINIOS_META[fn]
        ult_pub = enr.loc[enr["archivo_origen"] == fn, "ultima_fecha_dato"].max()
        dom_rows.append({
            "dominio_key": idx,
            "archivo_origen": fn,
            "dominio_codigo": cod,
            "dominio_nombre": nom,
            "categoria_negocio": cat_neg,
            "frecuencia": frec,
            "alcance_temporal": alc,
            "ultimo_mes_publicado": ult_pub,
            "regla_unidad": reg,
        })
    dim_dominio = pd.DataFrame(dom_rows)

    # 3) dim_institucion (0 = No aplica + 36 entidades CCE)
    inst_unicas = sorted(i for i in enr["institucion_nombre"].unique() if i != "No aplica")
    inst_rows = [{
        "institucion_key": 0,
        "institucion_nombre": "No aplica",
        "tipo_institucion": "No aplica / Agregado Nacional",
        "es_agregado": 0,
    }]
    for idx, nombre in enumerate(inst_unicas, start=1):
        inst_rows.append({
            "institucion_key": idx,
            "institucion_nombre": nombre,
            "tipo_institucion": TIPO_INSTITUCION[nombre],
            "es_agregado": 1 if nombre in ("Total", "Otros") else 0,
        })
    dim_institucion = pd.DataFrame(inst_rows)

    # 4) dim_comercio_segmento (0 = No aplica + 9 segmentos)
    seg_df = (
        enr.loc[enr["segmento_detalle"] != "No aplica", ["segmento_grupo", "segmento_detalle"]]
        .drop_duplicates()
        .sort_values(["segmento_grupo", "segmento_detalle"])
        .reset_index(drop=True)
    )
    seg_rows = [{
        "comercio_key": 0,
        "segmento_grupo": "No aplica",
        "segmento_detalle": "No aplica",
        "es_agregado": 0,
    }]
    for idx, r in seg_df.iterrows():
        det = r["segmento_detalle"]
        seg_rows.append({
            "comercio_key": idx + 1,
            "segmento_grupo": r["segmento_grupo"],
            "segmento_detalle": det,
            "es_agregado": 1 if "Total" in det else 0,
        })
    dim_comercio = pd.DataFrame(seg_rows)

    # 5) dim_serie (552 filas)
    enr = enr.sort_values(["archivo_origen", "codigo_serie"]).reset_index(drop=True)
    enr.insert(0, "serie_key", range(1, len(enr) + 1))

    dim_serie = enr[[
        "serie_key", "codigo_serie", "nombre_corto", "descripcion_raw",
        "metrica", "unidad_raw", "unidad_base", "factor_a_unidad_base", "es_aditiva",
        "moneda", "canal_o_instrumento", "subcategoria", "billetera", "riel",
        "tipo_tarjeta", "actor_pricing", "nivel_jerarquia", "es_hoja", "es_total",
        "primera_fecha_dato", "ultima_fecha_dato", "meses_con_dato", "estado_actualizacion",
    ]].copy()
    dim_serie["descripcion_raw"] = dim_serie["descripcion_raw"].apply(normalizar_texto)

    # 6) fact_pagos_mensual (22,044 filas)
    map_fecha = dict(zip(dim_fecha["fecha"], dim_fecha["fecha_key"]))
    map_dom = dict(zip(dim_dominio["archivo_origen"], dim_dominio["dominio_key"]))
    map_inst = dict(zip(dim_institucion["institucion_nombre"], dim_institucion["institucion_key"]))
    map_com = dict(zip(dim_comercio["segmento_detalle"], dim_comercio["comercio_key"]))

    fact_join = df_fact_raw.merge(
        enr[["codigo_serie", "serie_key", "archivo_origen", "institucion_nombre", "segmento_detalle", "factor_a_unidad_base"]],
        on=["codigo_serie", "archivo_origen"],
        how="left",
        validate="many_to_one",
    )
    assert fact_join["serie_key"].isna().sum() == 0, "Series sin cruce en dim_serie"

    fact_pagos = pd.DataFrame({
        "fecha_key": fact_join["fecha"].map(map_fecha).astype(int),
        "serie_key": fact_join["serie_key"].astype(int),
        "dominio_key": fact_join["archivo_origen"].map(map_dom).astype(int),
        "institucion_key": fact_join["institucion_nombre"].map(map_inst).astype(int),
        "comercio_key": fact_join["segmento_detalle"].map(map_com).astype(int),
        "valor": fact_join["valor"].round(6),
        "valor_unidad_base": (fact_join["valor"] * fact_join["factor_a_unidad_base"]).round(4),
    }).sort_values(["fecha_key", "serie_key"]).reset_index(drop=True)

    assert fact_pagos.duplicated(subset=["fecha_key", "serie_key"]).sum() == 0, "PK duplicada en fact"
    assert fact_pagos.isna().sum().sum() == 0, "Nulos inesperados en fact"

    # Exportar en UTF-8 SIN BOM, separador '|' y LF para carga limpia en SQL Server
    salidas = {
        "dim_fecha.csv": dim_fecha,
        "dim_dominio.csv": dim_dominio,
        "dim_institucion.csv": dim_institucion,
        "dim_comercio_segmento.csv": dim_comercio,
        "dim_serie.csv": dim_serie,
        "fact_pagos_mensual.csv": fact_pagos,
        "audit_etl_ingesta.csv": df_aud,
    }
    for fname, df_out in salidas.items():
        for col in df_out.select_dtypes(include="object").columns:
            assert not df_out[col].astype(str).str.contains("|", regex=False).any(), f"Caracter | en {fname}.{col}"
        if fname == "fact_pagos_mensual.csv":
            df_out = df_out.copy()
            df_out["valor"] = df_out["valor"].map(lambda x: f"{x:.6f}")
            df_out["valor_unidad_base"] = df_out["valor_unidad_base"].map(lambda x: f"{x:.4f}")
        df_out.to_csv(DW_DIR / fname, index=False, sep="|", encoding="utf-8", lineterminator="\n")

    print("=" * 72)
    print("MODELO DIMENSIONAL GENERADO EN data/processed/dw/ (UTF-8 sin BOM, sep='|')")
    print("=" * 72)
    for fname, df_out in salidas.items():
        print(f"  {fname:<28} {len(df_out):>7,} filas x {df_out.shape[1]:>2} cols")
    print("-" * 72)
    print(f"Series clasificadas:   {len(dim_serie)} / {len(df_cat)} (0 sin clasificar)")
    print(f"Duplicados PK fact:    {fact_pagos.duplicated(subset=['fecha_key', 'serie_key']).sum()}")
    print(f"Nulos en fact:         {fact_pagos.isna().sum().sum()}")
    print("=" * 72)


if __name__ == "__main__":
    main()