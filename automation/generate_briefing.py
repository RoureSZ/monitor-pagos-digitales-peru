from __future__ import annotations

import json
import logging
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

from dotenv import load_dotenv

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent
LOG_DIR = BASE_DIR / "automation" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(BASE_DIR / "automation" / ".env")

SYSTEM_PROMPT = """Eres un analista senior de inteligencia de datos en un monitor de pagos digitales basado en datos públicos del BCRP (Perú).
Ya tienes las secciones 1 a 3 verificadas en español. Tu única tarea es redactar en español claro, preciso y con correcta concordancia gramatical:

### Lectura ejecutiva
Un párrafo corto de 2 a 3 oraciones resumiendo qué destaca en el corte actual.

### Acciones recomendadas de seguimiento
Entre 3 y 4 viñetas concretas y realistas para un equipo de analítica y monitoreo de datos.

Reglas estrictas:
- Alcance real del equipo: NO gestionamos bancos, NO controlamos tasas de rechazo ni spreads, NO publicamos ni podemos acelerar los datos del BCRP (no existe "actualización en tiempo real"). Prohibido proponer "implementar estrategias para reducir" métricas bancarias o "garantizar/acelerar" la publicación del BCRP.
- Limita las acciones a lo que sí puede hacer el equipo: monitorear evolución en próximos cortes, revisar el comportamiento en los datos fuente, documentar rezagos de publicación o auditar los logs del ETL.
- Sobre `hdr_fix`: el script ETL YA corrige las cabeceras automáticamente; la acción es solo vigilar en los logs si cambia el formato o si algún otro archivo empieza a requerirlo, nunca pedir corregirlas manualmente.
- Usa SOLO los hechos, cifras y unidades exactas del texto recibido. NO inventes causas, metas ni proyecciones.
- No contradigas signos: si un spread es negativo (ej. Restaurantes: -0.0384 pp), sugiere analizar/revisar su origen o evolución, nunca "mantenerlo positivo".
- NO repitas encabezados `##`, ni tablas, ni listas de todos los KPIs. Máximo 180 palabras en total."""


def setup_logger() -> logging.Logger:
    logger = logging.getLogger("generate_briefing")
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


def fmt_num(val, decimals: int = 2, signed: bool = False) -> str:
    if val is None:
        return "N/D"
    if signed:
        return f"{val:+,.{decimals}f}"
    return f"{val:,.{decimals}f}"


def fmt_soles_raw(val) -> str:
    if val is None:
        return "N/D"
    if abs(val) >= 1e9:
        return f"S/ {val / 1e9:,.2f} mil M"
    return f"S/ {val / 1e6:,.2f} mill."


def build_verified_sections(snapshot: dict) -> str:
    aud = snapshot.get("auditoria_etl", {})
    kpis = snapshot.get("kpis", {})
    alertas = snapshot.get("alertas", [])

    # --- 1. Estado del ETL ---
    hdr_files = aud.get("archivos_hdr_fix") or []
    hdr_txt = ", ".join(f"`{f}`" for f in hdr_files) if hdr_files else "ninguno"

    s1 = [
        "## 1. Estado del ETL y calidad de datos",
        f"- **Archivos procesados:** {aud.get('total_archivos', 0)} CSV (`{aud.get('total_series', 0)}` series en catálogo).",
        (
            f"- **Cobertura de datos:** {aud.get('total_validos', 0):,} datos válidos de "
            f"{aud.get('total_celdas', 0):,} celdas ({fmt_num(aud.get('cobertura_pct'))} %)."
        ),
        f"- **Fechas inválidas:** {aud.get('total_fechas_inv', 0)}.",
        f"- **Corrección de cabecera (`hdr_fix`):** {len(hdr_files)} archivo(s) ({hdr_txt}).",
    ]

    # --- 2. KPIs verificados ---
    ipd = kpis.get("ipd_total", {})
    bill = kpis.get("billeteras_alias", {})
    cce = kpis.get("transferencias_cce", {})
    cheq = kpis.get("cheques_rechazados", {})
    adq = kpis.get("adquirencia", {})
    spr = kpis.get("pricing_spreads", {})
    spr_tot = spr.get("total_comercios", {})
    can = kpis.get("canales", {})

    top_bancos = cheq.get("top_5_bancos") or []
    top_txt = "; ".join(
        f"{b['banco']} ({fmt_soles_raw(b.get('rechazado_soles'))}, {fmt_num(b.get('tasa_rechazo_pct'))} %)"
        for b in top_bancos
    )

    bv = can.get("Banca virtual (total)", {})
    atm_tot = can.get("Cajeros automáticos (total)", {})
    atm_ret = can.get("ATM - Retiro de efectivo", {})
    atm_pag = can.get("ATM - Pagos", {})

    s2 = [
        "## 2. Principales indicadores del mercado de pagos",
        "",
        "| Dominio | Corte | Indicadores clave |",
        "| :--- | :---: | :--- |",
        (
            f"| **IPD (Pagos Digitales)** | `{ipd.get('corte')}` | "
            f"S/ {fmt_num(ipd.get('total_mil_m'))} mil M "
            f"(MoM {fmt_num(ipd.get('mom_pct'), signed=True)} %, YoY {fmt_num(ipd.get('yoy_pct'), signed=True)} %). "
            f"Alto valor: S/ {fmt_num(ipd.get('alto_valor_mil_m'))} mil M; "
            f"Bajo valor: S/ {fmt_num(ipd.get('bajo_valor_mil_m'))} mil M; "
            f"Pagos inmediatos: S/ {fmt_num(ipd.get('pagos_inmediatos_mil_m'))} mil M; "
            f"Tarjetas de pago (total): S/ {fmt_num(ipd.get('tarjetas_mil_m'))} mil M; "
            f"Retiro de efectivo: S/ {fmt_num(ipd.get('retiro_efectivo_mil_m'))} mil M. |"
        ),
        (
            f"| **Billeteras con alias (interbancario)** | `{bill.get('corte')}` | "
            f"S/ {fmt_num(bill.get('interbancaria_total_mil_m'))} mil M "
            f"(YoY {fmt_num(bill.get('yoy_pct'), signed=True)} %): "
            f"VisaDirect S/ {fmt_num(bill.get('visadirect_mil_m'))} mil M y "
            f"CCE S/ {fmt_num(bill.get('cce_mil_m'))} mil M; "
            f"{fmt_num(bill.get('operaciones_mill'))} mill. ops.; "
            f"ticket S/ {fmt_num(bill.get('ticket_promedio_soles'))}. |"
        ),
        (
            f"| **Transferencias CCE** | `{cce.get('corte')}` | "
            f"S/ {fmt_num(cce.get('total_mil_m'))} mil M total: "
            f"Inmediatas S/ {fmt_num(cce.get('inmediatas_mil_m'))} mil M ({fmt_num(cce.get('pct_inmediatas'))} %), "
            f"Crédito S/ {fmt_num(cce.get('credito_mil_m'))} mil M. |"
        ),
        (
            f"| **Cheques rechazados (CCE)** | `{cheq.get('corte')}` | "
            f"S/ {fmt_num(cheq.get('total_mill'))} mill. "
            f"(tasa del sistema: {fmt_num(cheq.get('tasa_sistema_pct'))} %). "
            f"Top 5 por monto: {top_txt}. |"
        ),
        (
            f"| **Adquirencia** | `{adq.get('corte')}` | "
            f"S/ {fmt_num(adq.get('total_mil_m'))} mil M "
            f"({fmt_num(adq.get('pct_moneda_extranjera'))} % en moneda extranjera). |"
        ),
        (
            f"| **Pricing y spreads (Total Comercios)** | `{spr.get('corte')}` | "
            f"Intercambio: {fmt_num(spr_tot.get('intercambio_pct'), 4)} %; "
            f"Spread adquirente: {fmt_num(spr_tot.get('spread_adq_pp'), 4)} pp; "
            f"Spread facilitador: {fmt_num(spr_tot.get('spread_fac_pp'), 4)} pp. |"
        ),
        (
            f"| **Canales — Cajeros (ATM)** | `{atm_tot.get('corte')}` | "
            f"Total: {fmt_soles_raw(atm_tot.get('monto_soles'))} "
            f"(Retiro: {fmt_soles_raw(atm_ret.get('monto_soles'))}; "
            f"Pagos: {fmt_soles_raw(atm_pag.get('monto_soles'))}). |"
        ),
        (
            f"| **Canales — Banca virtual (total)** | `{bv.get('corte')}` | "
            f"{fmt_soles_raw(bv.get('monto_soles'))} (último corte publicado). |"
        ),
    ]

    # --- 3. Alertas ---
    s3 = ["## 3. Alertas activas y riesgos a monitorear"]
    if not alertas:
        s3.append("- Sin alertas activas en este corte.")
    else:
        orden_sev = {"ALTA": 0, "MEDIA": 1, "INFO": 2}
        for a in sorted(alertas, key=lambda x: orden_sev.get(x.get("severidad", "INFO"), 9)):
            sev = a.get("severidad", "INFO")
            tipo = a.get("tipo", "ALERTA")
            corte_info = f" (corte `{a['corte']}`)" if a.get("corte") else ""
            s3.append(f"- **[{sev}] `{tipo}`:** {a.get('mensaje', '')}{corte_info}")

    return "\n".join(s1 + [""] + s2 + [""] + s3)


def call_ollama(base_url: str, model: str, user_prompt: str, timeout: int = 300) -> str:
    endpoint = f"{base_url.rstrip('/')}/api/chat"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_ctx": 4096,
            "num_predict": 450,
        },
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"No se pudo conectar a Ollama en {base_url}. "
            "Verifica que la app Ollama esté abierta."
        ) from exc

    content = body.get("message", {}).get("content", "").strip()
    if not content:
        raise RuntimeError(f"Respuesta vacía de Ollama ({model}).")
    return content


def main() -> int:
    logger = setup_logger()
    t0 = time.perf_counter()

    snapshot_path = BASE_DIR / os.getenv("SNAPSHOT_PATH", "data/output/snapshot_kpis.json")
    briefing_path = BASE_DIR / os.getenv("BRIEFING_PATH", "data/output/briefing_ejecutivo.md")
    ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434")
    ollama_model = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")

    if not snapshot_path.is_file():
        logger.error(f"No existe {snapshot_path}. Ejecuta primero export_snapshot_kpis.py.")
        return 1

    try:
        snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
        secciones_verificadas = build_verified_sections(snapshot)

        user_prompt = (
            "Con base exclusivamente en este reporte verificado, redacta la lectura ejecutiva "
            "y las acciones recomendadas de seguimiento:\n\n"
            + secciones_verificadas
        )

        logger.info(f"Generando síntesis ejecutiva con Ollama ({ollama_model})...")
        contenido_ia = call_ollama(ollama_url, ollama_model, user_prompt)

        encabezado = (
            "# Briefing Ejecutivo — Monitor de Pagos Digitales Perú (BCRP)\n\n"
            f"- **Generado:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"- **Snapshot origen:** `{snapshot.get('generado_en')}` "
            f"(corte máx.: `{snapshot.get('corte_max_global')}`)\n"
            f"- **Base de datos:** `{snapshot.get('base_datos')}`\n"
            f"- **Motor de briefing:** Híbrido (secciones 1–3 exactas en Python + sección 4 con `{ollama_model}`)\n"
            f"- **Alertas activas:** {len(snapshot.get('alertas', []))}\n\n"
            "---\n\n"
        )

        documento = (
            encabezado
            + secciones_verificadas
            + "\n\n## 4. Lectura ejecutiva y acciones recomendadas\n"
            + contenido_ia
            + "\n"
        )

        briefing_path.parent.mkdir(parents=True, exist_ok=True)
        briefing_path.write_text(documento, encoding="utf-8")

        dur = round(time.perf_counter() - t0, 2)
        logger.info(f"Briefing híbrido OK en {dur}s -> {briefing_path}")
        return 0

    except Exception as exc:
        logger.exception(f"Error generando briefing: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())