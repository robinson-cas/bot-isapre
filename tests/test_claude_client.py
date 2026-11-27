"""Pruebas de la llamada a Claude con un cliente simulado (sin gastar API)."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
for k in ["WHATSAPP_TOKEN", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_VERIFY_TOKEN",
          "ANTHROPIC_API_KEY", "GOOGLE_SHEETS_ID"]:
    os.environ.setdefault(k, "prueba")
os.environ.setdefault("GOOGLE_SERVICE_ACCOUNT_JSON", "{}")

import pytest

import app.claude_client as cc

PACIENTE = {"telefono": "569111", "nombre": "María", "codigo_plan": "X"}
PLAN = {"ficha": "ficha"}
CAPTADOR = {"nombre": "Ana", "telefono": "569000"}


class FakeMessages:
    def __init__(self, contenido, stop="end_turn"):
        self.contenido, self.stop, self.llamadas = contenido, stop, []

    def create(self, **kw):
        self.llamadas.append(kw)
        return NS(content=self.contenido, stop_reason=self.stop)


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setattr(cc, "texto_uf", lambda: "- Valor UF: prueba")
    cc._historiales.clear()

    def poner(contenido, stop="end_turn"):
        msgs = FakeMessages(contenido, stop)
        monkeypatch.setattr(cc, "_client", NS(messages=msgs))
        return msgs
    return poner


def test_deja_espacio_para_pensar_y_responder(fake):
    msgs = fake([NS(type="text", text="hola")])
    cc.generar_respuesta("hola", PACIENTE, PLAN, CAPTADOR)
    assert msgs.llamadas[0]["max_tokens"] >= 8000


def test_junta_todos_los_trozos_de_texto(fake):
    fake([NS(type="thinking", thinking=""), NS(type="text", text="Primera parte."),
          NS(type="text", text="Segunda parte.")])
    r = cc.generar_respuesta("hola", PACIENTE, PLAN, CAPTADOR)
    assert "Primera parte." in r and "Segunda parte." in r


def test_historial_siempre_empieza_con_el_paciente(fake):
    msgs = fake([NS(type="text", text="ok")])
    for i in range(15):
        cc.generar_respuesta(f"mensaje {i}", PACIENTE, PLAN, CAPTADOR)
    for llamada in msgs.llamadas:
        assert llamada["messages"][0]["role"] == "user"


def test_respuesta_vacia_no_ensucia_el_historial(fake):
    fake([NS(type="thinking", thinking="")], stop="max_tokens")
    r = cc.generar_respuesta("hola", PACIENTE, PLAN, CAPTADOR)
    assert r == cc.MENSAJES["respuesta_vacia"]
    roles = [m["role"] for m in cc._historiales["569111"]]
    assert "assistant" not in roles


def test_edad_desde_fecha_de_nacimiento():
    from datetime import date
    hoy = date(2026, 11, 27)
    assert cc.edad_desde("15-03-1985", hoy) == 41
    assert cc.edad_desde("28/11/1990", hoy) == 35
    assert cc.edad_desde("1990-11-27", hoy) == 36
    assert cc.edad_desde("", hoy) is None
    assert cc.edad_desde("no sé", hoy) is None


def test_contexto_muestra_edad_y_direccion(monkeypatch):
    monkeypatch.setattr(cc, "texto_uf", lambda: "- Valor UF: prueba")
    p = {**PACIENTE, "fecha_nacimiento": "01-01-1980", "direccion": "Calle 1, Ñuñoa"}
    ctx = cc._armar_contexto(p, PLAN, CAPTADOR)
    assert "Edad: " in ctx and "años" in ctx
    assert "Dirección: Calle 1, Ñuñoa" in ctx
