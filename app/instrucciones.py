"""Lee los textos editables de la carpeta instrucciones/."""
from pathlib import Path

CARPETA = Path(__file__).resolve().parent.parent / "instrucciones"


def leer_estilo() -> str:
    """Devuelve las instrucciones de estilo que recibe Claude."""
    return (CARPETA / "estilo_bot.md").read_text(encoding="utf-8")


def leer_mensajes_fijos() -> dict[str, str]:
    """Devuelve los mensajes fijos como {nombre: texto}, según los títulos '## nombre'."""
    mensajes: dict[str, str] = {}
    actual = None
    lineas: list[str] = []
    for linea in (CARPETA / "mensajes_fijos.md").read_text(encoding="utf-8").splitlines():
        if linea.startswith("## "):
            if actual:
                mensajes[actual] = "\n".join(lineas).strip()
            actual = linea[3:].strip()
            lineas = []
        elif actual:
            lineas.append(linea)
    if actual:
        mensajes[actual] = "\n".join(lineas).strip()
    return mensajes


SYSTEM_PROMPT = leer_estilo()
MENSAJES = leer_mensajes_fijos()
