"""Busca precios particulares publicados por los prestadores (datos/precios/).

Hoy hay una tabla: Integramédica, sedes de la Región Metropolitana, aranceles
particulares 2026 publicados en integramedica.cl/aranceles-medicos. Cada fila
tiene un precio general y las sedes donde el precio es distinto.
"""
import csv
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

DATOS = Path(__file__).resolve().parent.parent / "datos" / "precios"

FUENTES = {
    "integramedica": "Integramédica, aranceles particulares 2026 (integramedica.cl/aranceles-medicos)",
}

PALABRAS_VACIAS = set("""
de del la las el los un una unos unas y o a al en con por para que mi mis me tu su sus es son
cuanto cuesta cuestan vale valen precio precios sale salen hacer hacerme quiero necesito tengo ir
voy donde como cual cuales hay plan isapre cubre cobertura pagar pago pagaria hola gracias favor
examen examenes atencion atenderme medico medica centro integramedica
""".split())

# Palabras del paciente -> raíz que aparece en la glosa del arancel
SINONIMOS = {
    "consulta": "cons", "control": "cons", "hora": "cons",
    "dermatologo": "dermatolog", "dermatologa": "dermatolog",
    "ginecologo": "ginecolog", "ginecologa": "ginecolog",
    "traumatologo": "traumatolog", "cardiologo": "cardiolog", "neurologo": "neurolog",
    "oftalmologo": "oftalmolog", "otorrino": "otorrino", "pediatra": "pediatr",
    "urologo": "urolog", "psiquiatra": "psiquiatr", "psicologo": "psicolog",
    "nutricionista": "nutricion", "kinesiologo": "kinesi", "kine": "kinesi",
    "general": "general", "sangre": "hemograma", "orina": "orina",
    "eco": "ecotomograf", "ecografia": "ecotomograf", "ecotomografia": "ecotomograf",
    "radiografia": "radiograf", "rayos": "radiograf", "scanner": "tomograf", "tac": "tomograf",
    "resonancia": "resonancia", "mamografia": "mamograf", "colesterol": "colesterol",
    "lipidos": "lipid", "tiroides": "tiro", "glicemia": "glucosa", "azucar": "glucosa",
}


def _norm(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def _raiz(palabra: str) -> str:
    return SINONIMOS.get(palabra, palabra[:7] if len(palabra) > 7 else palabra)


def _raices(texto: str) -> list[tuple[str, ...]]:
    """Por cada palabra útil, sus raíces posibles.

    Los PDF de origen perdieron las letras con tilde ("TÓRAX" quedó "TRAX"),
    así que cada palabra se busca con la tilde quitada y con la letra borrada."""
    raices = []
    for original in re.findall(r"\w+", texto.lower()):
        palabra = _norm(original)
        if palabra in PALABRAS_VACIAS or len(palabra) < 3 or not palabra.isalnum():
            continue
        sin_letra = "".join(c for c in original if c.isascii())
        variantes = tuple(dict.fromkeys(r for r in (_raiz(palabra), _raiz(sin_letra)) if len(r) >= 3))
        if variantes and variantes not in raices:
            raices.append(variantes)
    return raices


@lru_cache
def _tabla(prestador: str) -> list[dict]:
    ruta = DATOS / f"{prestador}.csv"
    if not ruta.is_file():
        return []
    filas = list(csv.DictReader(ruta.open(encoding="utf-8")))
    for f in filas:
        f["precio"] = int(f["precio"])
        f["_norm"] = _norm(f["glosa"])
    return filas


def buscar(texto: str, prestador: str = "integramedica", maximo: int = 8) -> list[dict]:
    """Prestaciones cuya glosa calza con las palabras del texto, de más a menos parecida."""
    raices = _raices(texto)
    if not raices:
        return []
    resultados = []
    for f in _tabla(prestador):
        palabras = re.findall(r"[a-z0-9]+", f["_norm"])
        puntaje = sum(1 for variantes in raices
                      if any(p.startswith(r) for r in variantes for p in palabras))
        if puntaje == 0:
            continue
        a_domicilio = f["_norm"].startswith("domi")
        resultados.append((puntaje, -a_domicilio, -int(f["n_sedes"]), f))
    resultados.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
    mejor = resultados[0][0] if resultados else 0
    # Solo las que calzan tan bien como la mejor (evita mostrar cosas sueltas)
    return [r[3] for r in resultados if r[0] == mejor][:maximo]


def texto_precios(mensaje: str) -> str | None:
    """Bloque para el contexto de Claude, o None si nada calza."""
    filas = buscar(mensaje)
    if not filas:
        return None
    lineas = [f"## Precios particulares relacionados con la pregunta ({FUENTES['integramedica']})",
              "Precio particular, sin bonificación. Con convenio isapre el precio cobrado puede variar: "
              "presenta el copago como estimado."]
    for f in filas:
        linea = f"- {f['glosa']} (código Fonasa {f['cod_fonasa'] or 's/c'}): ${f['precio']:,}".replace(",", ".")
        if f["excepciones"]:
            linea += f" — distinto en: {f['excepciones'].replace('=', ' $')}"
        lineas.append(linea)
    return "\n".join(lineas)
