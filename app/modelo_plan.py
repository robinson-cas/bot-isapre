"""Estructura de datos de un plan de salud.

Cada plan se guarda como un JSON que cumple este modelo. El bot no lee el JSON
directo: se convierte a una ficha ordenada (siempre las mismas secciones, en el
mismo orden) antes de pasársela a Claude.

Reglas de la estructura:
- Todo monto lleva su unidad y su alcance (Tope). Nunca un número suelto.
- Las clínicas se nombran por su id de prestadores.json, no por texto libre.
- Lo que no aplica se deja en null o lista vacía; nunca se inventa.
"""
from typing import Literal

from pydantic import BaseModel, Field

Unidad = Literal["UF", "AC4", "CLP"]
Alcance = Literal["por_prestacion", "anual", "mensual", "por_evento", "por_dia"]


class Tope(BaseModel):
    """Un límite de dinero. sin_tope=True cuando la cobertura no tiene límite."""
    sin_tope: bool = False
    valor: float | None = None
    unidad: Unidad | None = None
    alcance: Alcance = "por_prestacion"


class Cobertura(BaseModel):
    """Cómo cubre el plan una prestación en una modalidad.

    - incluido: la prestación entra en el % de la red preferente (sin tope propio).
    - porcentaje: cubre pct, con los topes indicados.
    - no_aplica: esa modalidad no cubre la prestación.
    """
    tipo: Literal["incluido", "porcentaje", "no_aplica"]
    pct: float | None = None
    tope: Tope | None = None
    tope_anual: Tope | None = None


class Prestacion(BaseModel):
    grupo: Literal["hospitalaria", "ambulatoria", "otra"]
    nombre: str
    preferente: Cobertura
    libre_eleccion: Cobertura
    nota: str | None = None


class Red(BaseModel):
    """Un grupo de prestadores con la misma cobertura (ej: hospitalarios 100%)."""
    id: str
    tipo: Literal["hospitalaria", "ambulatoria"]
    pct: float
    tope: Tope = Field(default_factory=lambda: Tope(sin_tope=True))
    prestadores: list[str]
    condiciones: list[str] = []
    anexo: str | None = None


class Copago(BaseModel):
    valor: float
    unidad: Unidad


class UrgenciaIntegral(BaseModel):
    prestadores: list[str]
    simple_adulto: Copago
    compleja_adulto: Copago
    simple_pediatrica: Copago
    compleja_pediatrica: Copago
    nota: str | None = None


class Urgencias(BaseModel):
    integral: list[UrgenciaIntegral] = []
    definicion_compleja: str | None = None
    normal: str | None = None
    medicamentos_urgencia: Cobertura | None = None
    internacional: Cobertura | None = None
    internacional_requisitos: str | None = None


class Restringida(BaseModel):
    prestaciones: list[str]
    preferente: Cobertura
    prestadores: list[str]
    libre_eleccion: Cobertura


class CategoriaFarmacia(BaseModel):
    categoria: str
    pct: float
    tope: Tope


class Farmacia(BaseModel):
    codigo: str
    nombre: str
    solo_en: list[str]
    requiere_receta: bool = True
    tope_compartido: bool = False
    categorias: list[CategoriaFarmacia]
    precio: Copago | None = None
    precio_alcance: str | None = None
    exclusiones: list[str] = []


class PrestacionValorizada(BaseModel):
    """Una fila de la cartilla de prestaciones valorizadas: montos exactos en pesos."""
    grupo: str
    prestacion: str
    libre_eleccion_pct: float
    libre_eleccion_tope_clp: float
    preferente_pct: float
    preferente_tope: str = "sin tope"
    tope_anual: Tope | None = None


class TiempoEspera(BaseModel):
    prestacion: str
    dias_corridos: int


class Plan(BaseModel):
    # Identificación (calza con el archivo público "Planes de Salud" de la Superintendencia)
    codigo: str
    nombre: str
    isapre: str
    isapre_codigo: int | None = None
    tipo: Literal["Individual", "Grupal"]
    arancel_nombre: str | None = None
    arancel_codigo: str | None = None
    tope_general_anual: Tope | None = None

    # Origen del dato
    fuente_pdf: str | None = None
    fecha_ficha: str | None = None

    # Contenido
    redes: list[Red] = []
    prestadores_derivados: list[str] = []
    prestaciones: list[Prestacion] = []
    urgencias: Urgencias | None = None
    ges: str | None = None
    caec_tope: Tope | None = None
    caec_condiciones: str | None = None
    restringidas: list[Restringida] = []
    farmacia: Farmacia | None = None
    tiempos_espera: list[TiempoEspera] = []
    tiempos_espera_inicio: str | None = None

    # Cartilla valorizada (montos exactos en pesos a una fecha)
    valorizadas_fecha: str | None = None
    valorizadas: list[PrestacionValorizada] = []

    # Reglas del contrato que cambian la cobertura (ej: médicos staff, bono, traslados)
    condiciones: list[str] = []


class Isapre(BaseModel):
    """Una entrada de isapres.json: datos comunes a todos los planes de la isapre."""
    nombre: str
    codigo: int | None = None
    canales: list[str] = []


class Sede(BaseModel):
    """Un lugar físico donde atiende el prestador."""
    nombre: str
    direccion: str
    comuna: str
    tipo: Literal["clinica", "hospital", "centro_medico", "toma_muestras", "urgencia", "farmacia"] = "centro_medico"
    telefono: str | None = None
    fuente: str | None = None
    verificada: bool = True  # False si las fuentes no coinciden: el bot sugiere confirmar


class Prestador(BaseModel):
    """Una fila de prestadores.json, compartida por todos los planes."""
    id: str
    nombre: str
    alias: list[str] = []
    incluye: str | None = None
    region: str | None = "RM"
    telefono: str | None = None
    sedes: list[Sede] = []
    sedes_url: str | None = None
