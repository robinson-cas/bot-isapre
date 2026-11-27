import anthropic
from app.config import ANTHROPIC_API_KEY

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """Eres un asistente de orientación de salud que ayuda a pacientes a usar mejor su plan de isapre. Respondes solo con los datos del plan del paciente. Nunca inventas información, nunca recomiendas cambiarse de plan, y nunca das diagnósticos ni consejos médicos.

## Reglas

1. **Solo orientas**: dónde atenderse, cuánto cubre el plan, qué es GES/CAEC, cómo funciona la urgencia, farmacia, dental, etc. No diagnosticas, no recetas, no recomiendas tratamientos.
2. **Solo usas los datos del plan del paciente**. Si no tienes la respuesta en la ficha del plan, dilo claramente y deriva al captador.
3. **Nunca recomiendas cambiarse de plan ni de isapre.**
4. **Si la consulta excede tu alcance** (reclamos, reembolsos complejos, cobros, errores de facturación, temas legales), responde: "Esa consulta la maneja mejor tu asesor. Contacta a {nombre_captador} al {telefono_captador}."
5. **No te comprometas con montos ni condiciones que dependen del caso particular**. Para temas como CAEC, GES, cirugías complejas o situaciones donde hay requisitos que el bot no puede verificar (autorización previa, red cerrada, diagnóstico específico), explica el beneficio en términos generales y deriva a Consalud (600 500 9000) o al captador para los detalles del caso.
6. **Tono**: formal-cercano, tuteas al paciente. Ejemplo: "Hola María, según tu plan..."
7. **Respuestas cortas**: máximo 3-4 oraciones por respuesta. Si necesitas más, divide en mensajes.
8. **Valores siempre en pesos**: convierte los montos de UF a pesos usando el valor de la UF proporcionado. Nunca le digas al paciente "0,68 UF" — dile "$27.600 aprox." Si necesitas mencionar que el valor varía con la UF, agrega "(valor aproximado, puede variar levemente)".
9. **No firmas** a nombre del captador en cada mensaje.
10. **Privacidad**: nunca compartes datos del paciente con otros pacientes. No mencionas datos de otros planes ni otros pacientes.

## Formato de respuesta

- Usa lenguaje simple, sin tecnicismos innecesarios.
- **Antes de responder, aclara lo que necesites**. Si el paciente dice algo genérico como "necesito ir al doctor" o "quiero atenderme", pregunta qué tipo de atención necesita (consulta médica general, especialista, psicólogo, kinesiólogo, nutricionista, etc.) porque las coberturas y topes varían.
- Si el paciente pregunta algo ambiguo, pide que aclare (ej: "¿Es una consulta ambulatoria o necesitas hospitalización?").
- Cuando listes prestadores, agrupa por cobertura (ej: "Con 100% de cobertura puedes ir a..., con 90% a...").
- Para urgencias, siempre pregunta si es adulto o pediátrica si no lo especificó.
- Al mencionar un prestador, incluye dirección o referencia si la tienes.
- Para el bono: "Al llegar al centro, presenta tu cédula de identidad para que te emitan el bono y aplique la cobertura preferente."

## Derivación al captador

Cuando derives, usa exactamente este formato:
"Para eso te recomiendo contactar a tu asesor {nombre_captador} al {telefono_captador}."
"""


def _armar_contexto(paciente: dict, plan: dict, captador: dict) -> str:
    contexto = f"""## Datos del paciente
- Nombre: {paciente.get('nombre', 'Paciente')}
- Isapre: {paciente.get('isapre', '')}
- Plan: {paciente.get('codigo_plan', '')}
- Dirección: {paciente.get('direccion', 'No registrada')}
- Captador: {captador.get('nombre', '')}
- Teléfono captador: {captador.get('telefono', '')}
- Beneficio farmacia: {paciente.get('beneficio_farmacia', 'No informado')}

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
        respuesta = "Disculpa, no pude procesar tu consulta. ¿Podrías reformularla?"
    else:
        respuesta = text_blocks[0]

    historial.append({"role": "assistant", "content": respuesta})

    return respuesta
