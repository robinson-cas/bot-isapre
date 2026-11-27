import anthropic
from app.config import ANTHROPIC_API_KEY
from app.instrucciones import SYSTEM_PROMPT, MENSAJES
from app.uf import texto_uf

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)



def _armar_contexto(paciente: dict, plan: dict, captador: dict) -> str:
    contexto = f"""## Datos del paciente
- Nombre: {paciente.get('nombre', 'Paciente')}
- Isapre: {paciente.get('isapre', '')}
- Plan: {paciente.get('codigo_plan', '')}
- Dirección: {paciente.get('direccion', 'No registrada')}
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

    if telefono not in _historiales:
        _historiales[telefono] = []

    historial = _historiales[telefono]
    historial.append({"role": "user", "content": mensaje_paciente})

    # Limitar historial para no exceder contexto
    if len(historial) > MAX_HISTORIAL:
        historial = historial[-MAX_HISTORIAL:]
        _historiales[telefono] = historial

    response = _client.messages.create(
        model="claude-haiku-5-5",
        max_tokens=1024,
        system=system_full,
        messages=historial,
    )

    text_blocks = [block.text for block in response.content if block.type == "text"]
    if not text_blocks:
        respuesta = MENSAJES["respuesta_vacia"]
    else:
        respuesta = text_blocks[0]

    historial.append({"role": "assistant", "content": respuesta})

    return respuesta
