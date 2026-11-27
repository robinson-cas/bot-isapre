import asyncio
import logging
from collections import OrderedDict

from fastapi import BackgroundTasks, FastAPI, Request, Response
from app.config import WHATSAPP_VERIFY_TOKEN
from app.whatsapp import extraer_mensaje, enviar_mensaje
from app.sheets import buscar_paciente, obtener_plan, obtener_captador
from app.claude_client import generar_respuesta
from app.instrucciones import MENSAJES
from app.fichas import ficha_desde_json

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

app = FastAPI(title="Bot Isapre WhatsApp")


@app.get("/webhook")
async def verificar_webhook(request: Request):
    """Verificación del webhook de Meta (GET)."""
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if mode == "subscribe" and token == WHATSAPP_VERIFY_TOKEN:
        log.info("Webhook verificado correctamente")
        return Response(content=challenge, media_type="text/plain")

    log.warning("Verificación fallida: token inválido")
    return Response(content="Forbidden", status_code=403)


# Ids de mensajes ya recibidos. Meta reenvía el mismo mensaje si no recibe
# respuesta a tiempo (por ejemplo, cuando Render está despertando), y así no
# se contesta dos veces.
_vistos: OrderedDict[str, None] = OrderedDict()
MAX_VISTOS = 2000


def _ya_visto(msg_id: str) -> bool:
    if not msg_id:
        return False
    if msg_id in _vistos:
        return True
    _vistos[msg_id] = None
    if len(_vistos) > MAX_VISTOS:
        _vistos.popitem(last=False)
    return False


@app.post("/webhook")
async def recibir_mensaje(request: Request, tareas: BackgroundTasks):
    """Recibe mensajes de WhatsApp (POST).

    Responde 200 a Meta de inmediato y procesa el mensaje después,
    para que Meta no lo reenvíe por demora."""
    body = await request.json()

    resultado = extraer_mensaje(body)
    if resultado is None:
        return {"status": "ignored"}

    msg_id, telefono, texto = resultado
    if _ya_visto(msg_id):
        log.info(f"Mensaje repetido ignorado: {msg_id}")
        return {"status": "duplicate"}

    log.info(f"Mensaje de {telefono}: {texto[:50]}...")
    tareas.add_task(procesar_mensaje, telefono, texto)
    return {"status": "received"}


async def procesar_mensaje(telefono: str, texto: str):
    try:
        # Buscar paciente (las llamadas lentas van en un hilo aparte)
        paciente = await asyncio.to_thread(buscar_paciente, telefono)
        if paciente is None:
            log.warning(f"Paciente no registrado: {telefono}")
            await enviar_mensaje(
                telefono,
                MENSAJES["no_registrado"],
            )
            return

        # Obtener plan y captador
        codigo_plan = str(paciente.get("codigo_plan", ""))
        plan = await asyncio.to_thread(obtener_plan, codigo_plan)
        # Si el plan está en datos/planes/, se usa la ficha ordenada generada desde el JSON.
        # Si no, se mantiene la ficha de texto de la planilla.
        ficha_nueva = ficha_desde_json(codigo_plan)
        if ficha_nueva:
            plan = {**(plan or {}), "codigo": codigo_plan, "ficha": ficha_nueva}
        captador = await asyncio.to_thread(obtener_captador, str(paciente.get("captador", "")))

        if plan is None:
            await enviar_mensaje(
                telefono,
                MENSAJES["plan_no_encontrado"],
            )
            return

        if captador is None:
            captador = {"nombre": "tu asesor", "telefono": ""}

        # Generar respuesta con Claude
        try:
            respuesta = await asyncio.to_thread(generar_respuesta, texto, paciente, plan, captador)
        except Exception as e:
            log.error(f"Error generando respuesta: {e}", exc_info=True)
            respuesta = MENSAJES["error_tecnico"]

        await enviar_mensaje(telefono, respuesta)
    except Exception as e:
        log.error(f"Error procesando mensaje de {telefono}: {e}", exc_info=True)


@app.get("/health")
async def health():
    return {"status": "ok"}
