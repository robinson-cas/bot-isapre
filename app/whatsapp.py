import httpx
from app.config import WHATSAPP_TOKEN, WHATSAPP_PHONE_NUMBER_ID

API_URL = f"https://graph.facebook.com/v21.0/{WHATSAPP_PHONE_NUMBER_ID}/messages"


async def enviar_mensaje(telefono: str, texto: str):
    """Envía un mensaje de texto por WhatsApp Cloud API."""
    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": telefono,
        "type": "text",
        "text": {"body": texto},
    }
    async with httpx.AsyncClient() as client:
        resp = await client.post(API_URL, headers=headers, json=payload)
        resp.raise_for_status()
        return resp.json()


def extraer_mensaje(body: dict) -> tuple[str, str] | None:
    """Extrae teléfono y texto del webhook de WhatsApp.
    Retorna (telefono, texto) o None si no es un mensaje de texto."""
    try:
        entry = body["entry"][0]
        changes = entry["changes"][0]
        value = changes["value"]
        if "messages" not in value:
            return None
        msg = value["messages"][0]
        if msg["type"] != "text":
            return None
        telefono = msg["from"]
        texto = msg["text"]["body"]
        return (telefono, texto)
    except (KeyError, IndexError):
        return None
