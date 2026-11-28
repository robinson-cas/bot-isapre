"""Pruebas de la búsqueda de precios particulares."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.precios import buscar, texto_precios


def test_encuentra_consulta_de_especialidad():
    glosas = [f["glosa"] for f in buscar("¿cuánto cuesta la consulta con dermatólogo?")]
    assert "CONS. DERMATOLOGIA" in glosas


def test_encuentra_examen_aunque_el_pdf_perdio_la_tilde():
    glosas = [f["glosa"] for f in buscar("radiografía de tórax")]
    assert any("TRAX FRONTAL Y LATERAL" in g for g in glosas)


def test_hemograma_tiene_precio_correcto():
    f = buscar("hemograma")[0]
    assert f["glosa"] == "HEMOGRAMA VHS" and f["precio"] == 8632


def test_saludo_no_trae_precios():
    assert buscar("hola, buenas tardes") == []
    assert texto_precios("hola") is None


def test_bloque_avisa_que_es_estimado():
    bloque = texto_precios("consulta dermatología")
    assert "estimado" in bloque and "$96.924" in bloque
