"""Pruebas del webhook sin claves reales: WhatsApp, Sheets y Claude simulados.

Correr con:  python -m pytest tests -q
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
for k in ["WHATSAPP_TOKEN", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_VERIFY_TOKEN",
          "ANTHROPIC_API_KEY", "GOOGLE_SHEETS_ID"]:
    os.environ.setdefault(k, "prueba")
os.environ.setdefault("GOOGLE_SERVICE_ACCOUNT_JSON", "{}")

import pytest
from fastapi.testclient import TestClient

import app.main as m


def mensaje(tel, txt, msg_id="wamid.1"):
    return {"entry": [{"changes": [{"value": {"messages": [
        {"id": msg_id, "from": tel, "type": "text", "text": {"body": txt}}]}}]}]}


@pytest.fixture
def bot(monkeypatch):
    enviados, fichas = [], []

    async def fake_enviar(tel, txt):
        enviados.append((tel, txt))

    def fake_generar(texto, paciente, plan, captador):
        fichas.append(plan["ficha"])
        return "respuesta de prueba"

    monkeypatch.setattr(m, "enviar_mensaje", fake_enviar)
    monkeypatch.setattr(m, "generar_respuesta", fake_generar)
    monkeypatch.setattr(m, "obtener_captador", lambda n: {"nombre": "Ana", "telefono": "569000"})
    monkeypatch.setattr(m, "buscar_paciente", lambda t: {
        "telefono": t, "nombre": "María", "codigo_plan": "13-SF177-26", "captador": "Ana"})
    monkeypatch.setattr(m, "obtener_plan", lambda cod: None)
    m._vistos.clear()
    return TestClient(m.app), enviados, fichas


def test_mensaje_repetido_se_responde_una_vez(bot):
    c, enviados, _ = bot
    c.post("/webhook", json=mensaje("56911111111", "urgencia", "wamid.ABC"))
    c.post("/webhook", json=mensaje("56911111111", "urgencia", "wamid.ABC"))
    assert len(enviados) == 1


def test_mensajes_distintos_se_responden(bot):
    c, enviados, _ = bot
    c.post("/webhook", json=mensaje("56911111111", "hola", "wamid.1"))
    c.post("/webhook", json=mensaje("56911111111", "chao", "wamid.2"))
    assert len(enviados) == 2


def test_usa_ficha_json_cuando_existe(bot):
    c, _, fichas = bot
    c.post("/webhook", json=mensaje("56911111111", "urgencia"))
    assert fichas[-1].startswith("# Plan SELECT FULL")


def test_usa_planilla_si_no_hay_json(bot, monkeypatch):
    c, _, fichas = bot
    monkeypatch.setattr(m, "buscar_paciente", lambda t: {
        "telefono": t, "nombre": "Juan", "codigo_plan": "OTRO-1", "captador": "Ana"})
    monkeypatch.setattr(m, "obtener_plan", lambda cod: {"codigo": cod, "ficha": "FICHA PLANILLA"})
    c.post("/webhook", json=mensaje("56922222222", "hola"))
    assert fichas[-1] == "FICHA PLANILLA"


def test_responde_200_a_meta(bot):
    c, _, _ = bot
    r = c.post("/webhook", json=mensaje("56911111111", "hola"))
    assert r.status_code == 200
