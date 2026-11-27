"""Valor de la UF del día, leído de la tabla oficial del SII."""
import logging
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

import httpx

log = logging.getLogger(__name__)

URL_SII = "https://www.sii.cl/valores_y_fechas/uf/uf{anio}.htm"
MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]

# Último valor obtenido: (fecha, valor). Se reutiliza durante el día
# y sirve de respaldo si el SII no responde.
_cache: tuple[date, float] | None = None


def _hoy_chile() -> date:
    return datetime.now(ZoneInfo("America/Santiago")).date()


def _extraer_valor(html: str, dia: date) -> float | None:
    """Busca el valor del día en la tabla del mes dentro de la página del SII."""
    inicio = html.find(f"id='mes_{MESES[dia.month - 1]}'")
    if inicio == -1:
        return None
    fin = html.find("id='mes_", inicio + 10)
    bloque = html[inicio:fin if fin != -1 else None]
    m = re.search(
        rf"<strong>{dia.day}</strong></th>\s*<td[^>]*>\s*([\d.]+,\d+)\s*</td>", bloque
    )
    if not m:
        return None
    return float(m.group(1).replace(".", "").replace(",", "."))


def obtener_uf() -> tuple[date, float] | None:
    """Devuelve (fecha, valor) de la UF de hoy. Si falla, el último valor conocido."""
    global _cache
    hoy = _hoy_chile()
    if _cache and _cache[0] == hoy:
        return _cache
    try:
        resp = httpx.get(
            URL_SII.format(anio=hoy.year),
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10,
        )
        resp.raise_for_status()
        valor = _extraer_valor(resp.text, hoy)
        if valor:
            _cache = (hoy, valor)
            return _cache
        log.warning("No se encontró la UF de %s en la página del SII", hoy)
    except Exception as e:
        log.warning("No se pudo obtener la UF del SII: %s", e)
    return _cache


def texto_uf() -> str:
    """Línea para el contexto de Claude."""
    uf = obtener_uf()
    if uf is None:
        return (
            "- Valor UF: no disponible en este momento. Da los montos en UF y "
            "explica que el valor en pesos depende de la UF del día."
        )
    fecha, valor = uf
    valor_txt = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"- Valor UF del {fecha.strftime('%d-%m-%Y')} (fuente SII): ${valor_txt}"
