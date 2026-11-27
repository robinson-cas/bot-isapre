"""Pruebas de los datos de planes y de la ficha que lee el bot."""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from app.fichas import ficha_desde_json
from app.modelo_plan import Plan, Prestador


def test_todos_los_planes_pasan_la_revision():
    ids = {p["id"] for p in json.loads((RAIZ / "datos/prestadores.json").read_text(encoding="utf-8"))}
    for ruta in (RAIZ / "datos/planes").glob("*.json"):
        plan = Plan(**json.loads(ruta.read_text(encoding="utf-8")))
        usados = {pid for r in plan.redes for pid in r.prestadores}
        assert usados <= ids, f"{ruta.name}: prestadores sin ficha {usados - ids}"


def test_prestadores_y_sedes_validos():
    for p in json.loads((RAIZ / "datos/prestadores.json").read_text(encoding="utf-8")):
        Prestador(**p)


def test_ficha_incluye_direcciones():
    f = ficha_desde_json("13-SF177-26")
    assert "## 13. Direcciones de los prestadores" in f
    assert "Av. Los Leones 391, Providencia" in f
    assert "(por confirmar)" in f
