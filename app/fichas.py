"""Convierte un plan en JSON (datos/planes/) en la ficha ordenada que lee Claude.

La ficha sale siempre con las mismas secciones y en el mismo orden, para que el
bot encuentre cada dato en el mismo lugar y cite cifras exactas.
"""
import json
import logging
from functools import lru_cache
from pathlib import Path

from app.modelo_plan import Cobertura, Copago, Isapre, Plan, Prestador, Tope

log = logging.getLogger(__name__)

DATOS = Path(__file__).resolve().parent.parent / "datos"

ALCANCES = {
    "por_prestacion": "por prestación",
    "anual": "anual",
    "mensual": "mensual",
    "por_evento": "por evento",
    "por_dia": "por día",
}


def _num(valor: float) -> str:
    """Número al estilo chileno: 1.000,5 / 0,95 / 9.900."""
    entero = float(valor).is_integer()
    txt = f"{valor:,.0f}" if entero else f"{valor:,.4f}".rstrip("0")
    return txt.replace(",", "X").replace(".", ",").replace("X", ".")


def _monto(valor: float, unidad: str) -> str:
    if unidad == "CLP":
        return f"${_num(valor)}"
    if unidad == "AC4":
        return f"{_num(valor)} veces el arancel AC4"
    return f"{_num(valor)} {unidad}"


def _tope(t: Tope | None) -> str | None:
    if t is None:
        return None
    if t.sin_tope:
        return "sin tope" + ("" if t.alcance == "por_prestacion" else f" {ALCANCES[t.alcance]}")
    if t.valor is None or t.unidad is None:
        return None
    return f"tope {ALCANCES[t.alcance]} {_monto(t.valor, t.unidad)}"


def _cobertura(c: Cobertura, red: bool) -> str:
    if c.tipo == "no_aplica":
        return "no cubre"
    partes = []
    if c.tipo == "incluido":
        partes.append("incluido en el % de la red preferente" if red else "incluido")
    elif c.pct is not None:
        partes.append(f"{_num(c.pct)}%")
    else:
        partes.append("% no informado en la ficha")
    for t in (c.tope, c.tope_anual):
        txt = _tope(t)
        if txt:
            partes.append(txt)
    return ", ".join(partes)


def _copago(c: Copago) -> str:
    return _monto(c.valor, c.unidad)


@lru_cache
def _prestadores() -> dict[str, Prestador]:
    datos = json.loads((DATOS / "prestadores.json").read_text(encoding="utf-8"))
    return {p["id"]: Prestador(**p) for p in datos}


def _nombre(pid: str) -> str:
    p = _prestadores().get(pid)
    if p is None:
        return pid
    return p.nombre + (f" (incluye {p.incluye})" if p.incluye else "")


def _ids_del_plan(plan: Plan) -> list[str]:
    """Prestadores nombrados en el plan, en orden de aparición y sin repetir."""
    ids: list[str] = []
    grupos = [r.prestadores for r in plan.redes] + [plan.prestadores_derivados]
    if plan.urgencias:
        grupos += [g.prestadores for g in plan.urgencias.integral]
    grupos += [r.prestadores for r in plan.restringidas]
    for grupo in grupos:
        for pid in grupo:
            if pid not in ids:
                ids.append(pid)
    return ids


def _seccion_sedes(plan: Plan) -> list[str]:
    L = ["\n## 13. Direcciones de los prestadores (Región Metropolitana)",
         "Úsalas para recomendar el lugar más cercano a la dirección del paciente. "
         "Si una dirección dice \"por confirmar\", sugiere llamar antes de ir."]
    for pid in _ids_del_plan(plan):
        p = _prestadores().get(pid)
        if p is None or not p.sedes:
            continue
        L.append(f"\n### {p.nombre}")
        for s in p.sedes:
            linea = f"- {s.nombre}: {s.direccion}, {s.comuna}"
            if s.telefono:
                linea += f" — tel. {s.telefono}"
            if not s.verificada:
                linea += " (por confirmar)"
            L.append(linea)
    return L


def generar_ficha(plan: Plan) -> str:
    L: list[str] = []
    add = L.append

    add(f"# Plan {plan.nombre} ({plan.codigo})")
    add(f"- Isapre: {plan.isapre}")
    add(f"- Tipo: {plan.tipo}")
    if plan.arancel_nombre:
        add(f"- Arancel: {plan.arancel_nombre}")
    if plan.tope_general_anual:
        add(f"- Tope general anual por beneficiario: {_monto(plan.tope_general_anual.valor, plan.tope_general_anual.unidad)}")
    if plan.fecha_ficha:
        add(f"- Datos de la ficha a: {plan.fecha_ficha}")
    add("")
    add("Nota: los topes en \"veces el arancel AC4\" dependen de cada prestación. "
        "Si no tienes el valor en pesos, no lo calcules: explica que hay tope y deriva al asesor para el monto.")

    if plan.redes:
        add("\n## 1. Red de prestadores preferentes")
        for r in plan.redes:
            titulo = f"{r.tipo.capitalize()} — {_num(r.pct)}% {_tope(r.tope) or ''}".strip()
            if r.anexo:
                titulo += f" ({r.anexo})"
            add(f"\n### {titulo}")
            for pid in r.prestadores:
                add(f"- {_nombre(pid)}")
            for cond in r.condiciones:
                add(f"Condición: {cond}")
    if plan.prestadores_derivados:
        add("\n### Prestadores derivados (solo libre elección)")
        for pid in plan.prestadores_derivados:
            add(f"- {_nombre(pid)}")

    for grupo, titulo in (("hospitalaria", "2. Coberturas hospitalarias"),
                          ("ambulatoria", "3. Coberturas ambulatorias"),
                          ("otra", "4. Otras coberturas")):
        filas = [p for p in plan.prestaciones if p.grupo == grupo]
        if not filas:
            continue
        add(f"\n## {titulo}")
        for p in filas:
            add(f"- {p.nombre}:")
            add(f"  - En red preferente: {_cobertura(p.preferente, red=True)}")
            add(f"  - Libre elección: {_cobertura(p.libre_eleccion, red=False)}")
            if p.nota:
                add(f"  - Nota: {p.nota}")

    u = plan.urgencias
    if u:
        add("\n## 5. Urgencias")
        if u.integral:
            add("Urgencia integral (copago fijo, todo incluido). Pregunta siempre si es adulto o pediátrica:")
            for g in u.integral:
                nombres = ", ".join(_nombre(p) for p in g.prestadores)
                add(f"- {nombres}: simple adulto {_copago(g.simple_adulto)}; compleja adulto {_copago(g.compleja_adulto)}; "
                    f"simple pediátrica {_copago(g.simple_pediatrica)}; compleja pediátrica {_copago(g.compleja_pediatrica)}")
                if g.nota:
                    add(f"  - Ojo: {g.nota}")
        if u.definicion_compleja:
            add(f"- Urgencia compleja: {u.definicion_compleja}")
        if u.normal:
            add(f"- Urgencia normal (no integral): {u.normal}")
        if u.medicamentos_urgencia:
            add(f"- Medicamentos e insumos de urgencia: {_cobertura(u.medicamentos_urgencia, red=False)}")
        if u.internacional:
            add(f"- Urgencia en el extranjero: {_cobertura(u.internacional, red=False)}")
        if u.internacional_requisitos:
            add(f"  - {u.internacional_requisitos}")

    if plan.ges or plan.caec_tope:
        add("\n## 6. GES y CAEC")
        if plan.ges:
            add(f"- GES: {plan.ges}")
        if plan.caec_tope:
            add(f"- CAEC: deducible máximo {_monto(plan.caec_tope.valor, plan.caec_tope.unidad)} {ALCANCES[plan.caec_tope.alcance]}."
                + (f" {plan.caec_condiciones}" if plan.caec_condiciones else ""))

    if plan.restringidas:
        add("\n## 7. Prestaciones restringidas")
        for r in plan.restringidas:
            nombres = ", ".join(_nombre(p) for p in r.prestadores)
            add(f"- {', '.join(r.prestaciones)}: {_cobertura(r.preferente, red=False)} en {nombres}. "
                f"Libre elección: {_cobertura(r.libre_eleccion, red=False)}.")

    f = plan.farmacia
    if f:
        add(f"\n## 8. Farmacia — {f.nombre} ({f.codigo})")
        add(f"- Solo en: {', '.join(_nombre(p) for p in f.solo_en)}" + (", con receta médica" if f.requiere_receta else ""))
        for c in f.categorias:
            add(f"- {c.categoria}: {_num(c.pct)}%, {_tope(c.tope)}")
        if f.tope_compartido:
            add("- El tope es compartido entre las categorías.")
        if f.precio:
            add(f"- Precio del beneficio: {_copago(f.precio)} {f.precio_alcance or ''}".rstrip())
        if f.exclusiones:
            add(f"- No cubre: {'; '.join(f.exclusiones)}")

    if plan.tiempos_espera:
        add("\n## 9. Tiempos máximos de espera")
        for t in plan.tiempos_espera:
            add(f"- {t.prestacion}: {t.dias_corridos} días corridos")
        if plan.tiempos_espera_inicio:
            add(f"- {plan.tiempos_espera_inicio}")

    if plan.valorizadas:
        fecha = f" al {plan.valorizadas_fecha}" if plan.valorizadas_fecha else ""
        add(f"\n## 10. Montos exactos de prestaciones comunes (cartilla valorizada{fecha})")
        add("Úsalos tal cual cuando pregunten por estas prestaciones. El tope de libre elección es el máximo que paga la isapre por esa prestación.")
        for v in plan.valorizadas:
            linea = (f"- {v.prestacion} ({v.grupo.lower()}): libre elección {_num(v.libre_eleccion_pct)}% con tope "
                     f"${_num(v.libre_eleccion_tope_clp)}; red preferente {_num(v.preferente_pct)}% {v.preferente_tope}")
            if v.tope_anual:
                linea += f"; {_tope(v.tope_anual)}"
            add(linea)

    if plan.condiciones:
        add("\n## 11. Reglas del contrato que cambian la cobertura")
        for c in plan.condiciones:
            add(f"- {c}")

    isapre = _isapres().get(plan.isapre)
    if isapre and isapre.canales:
        add(f"\n## 12. Canales de atención {isapre.nombre}")
        for c in isapre.canales:
            add(f"- {c}")

    L.extend(_seccion_sedes(plan))

    return "\n".join(L)


@lru_cache
def _isapres() -> dict[str, Isapre]:
    ruta = DATOS / "isapres.json"
    if not ruta.is_file():
        return {}
    return {k: Isapre(**v) for k, v in json.loads(ruta.read_text(encoding="utf-8")).items()}


@lru_cache
def ficha_desde_json(codigo: str) -> str | None:
    """Ficha ordenada del plan si existe datos/planes/<codigo>.json; si no, None."""
    ruta = DATOS / "planes" / f"{codigo.strip()}.json"
    if not ruta.is_file():
        return None
    try:
        plan = Plan(**json.loads(ruta.read_text(encoding="utf-8")))
        return generar_ficha(plan)
    except Exception as e:
        log.error("Plan %s no pasa la revisión: %s", codigo, e)
        return None
