import logging
from datetime import date, datetime

import anthropic
from app.config import ANTHROPIC_API_KEY
from app.instrucciones import SYSTEM_PROMPT, MENSAJES
from app.uf import texto_uf
from app.precios import texto_precios

log = logging.getLogger(__name__)

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)



def edad_desde(fecha_nacimiento, hoy: date | None = None) -> int | None:
    """Edad en años desde una fecha como 15-03-1985, 15/03/1985 o 1985-03-15."""
    texto = str(fecha_nacimiento or "").strip()
    for formato in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d"):
        try:
            nac = datetime.strptime(texto, formato).date()
            break
        except ValueError:
            continue
    else:
        return None
    hoy = hoy or date.today()
    return hoy.year - nac.year - ((hoy.month, hoy.day) < (nac.month, nac.day))


def _armar_contexto(paciente: dict, plan: dict, captador: dict) -> str:
    edad = edad_desde(paciente.get("fecha_nacimiento"))
    contexto = f"""## Datos del paciente
- Nombre: {paciente.get('nombre', 'Paciente')}
- Edad: {f'{edad} años' if edad is not None else 'No registrada'}
- Isapre: {paciente.get('isapre', '')}
- Plan: {paciente.get('codigo_plan', '')}
- Dirección: {paciente.get('direccion') or 'No registrada'}
- Captador: {captador.get('nombre', '')}
- Teléfono captador: {captador.get('telefono', '')}
- Beneficio farmacia: {paciente.get('beneficio_farmacia', 'No informado')}
{texto_uf()}

## Datos del plan

{plan.get('ficha', 'Sin datos del plan disponibles.')}
"""
    return contexto


# Historial en memoria por teléfono (para mantener contexto en la conversación)
_historiales: dict[str, list] = {}
MAX_HISTORIAL = 20


def generar_respuesta(
    mensaje_paciente: str,
    paciente: dict,
    plan: dict,
    captador: dict,
) -> str:
    telefono = str(paciente.get("telefono", ""))
    contexto = _armar_contexto(paciente, plan, captador)
    system = SYSTEM_PROMPT.replace(
        "{nombre_captador}", captador.get("nombre", "tu asesor")
    ).replace("{telefono_captador}", captador.get("telefono", ""))

    system_full = system + "\n\n" + contexto

    # Precios particulares que calzan con lo que el paciente pregunta ahora
    # (se miran también sus 2 mensajes anteriores, por si dijo antes la especialidad).
    previos = [m["content"] for m in _historiales.get(telefono, []) if m["role"] == "user"][-2:]
    precios = texto_precios(" ".join(previos + [mensaje_paciente]))
    if precios:
        system_full += "\n\n" + precios

    if telefono not in _historiales:
        _historiales[telefono] = []

    historial = _historiales[telefono]
    historial.append({"role": "user", "content": mensaje_paciente})

    # Limitar historial para no exceder contexto. Debe empezar siempre con un
    # mensaje del paciente: la API rechaza un historial que empieza con el bot.
    if len(historial) > MAX_HISTORIAL:
        historial = historial[-MAX_HISTORIAL:]
    while historial and historial[0]["role"] != "user":
        historial = historial[1:]
    _historiales[telefono] = historial

    # Claude Haiku 5.5 razona antes de responder y ese razonamiento usa el mismo
    # límite de tokens que la respuesta. Con 1.024 tokens las respuestas salían
    # cortadas o vacías; 16.000 deja espacio de sobra (solo se cobra lo que se usa).
    response = _client.messages.create(
        model="claude-haiku-5-5",
        max_tokens=16000,
        system=system_full,
        messages=historial,
    )
    if response.stop_reason != "end_turn":
        log.warning("Claude terminó con stop_reason=%s", response.stop_reason)

    # La respuesta puede venir en varios bloques de texto: se juntan todos.
    text_blocks = [b.text.strip() for b in response.content if b.type == "text" and b.text.strip()]
    if not text_blocks:
        # No se guarda en el historial, para que el bot no "recuerde" un error.
        historial.pop()
        return MENSAJES["respuesta_vacia"]

    respuesta = "\n\n".join(text_blocks)
    historial.append({"role": "assistant", "content": respuesta})
    return respuesta
