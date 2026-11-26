import gspread
from google.oauth2.service_account import Credentials
from app.config import GOOGLE_SHEETS_ID, GOOGLE_SERVICE_ACCOUNT_JSON

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

_client = None


def _get_client():
    global _client
    if _client is None:
        creds = Credentials.from_service_account_info(
            GOOGLE_SERVICE_ACCOUNT_JSON, scopes=SCOPES
        )
        _client = gspread.authorize(creds)
    return _client


def _get_sheet():
    return _get_client().open_by_key(GOOGLE_SHEETS_ID)


def buscar_paciente(telefono: str) -> dict | None:
    """Busca un paciente por teléfono en la pestaña Pacientes."""
    ws = _get_sheet().worksheet("Pacientes")
    registros = ws.get_all_records()
    for r in registros:
        if str(r.get("telefono", "")).strip() == telefono.strip():
            return r
    return None


def obtener_plan(codigo_plan: str) -> dict | None:
    """Obtiene los datos de un plan por su código."""
    ws = _get_sheet().worksheet("Planes")
    registros = ws.get_all_records()
    for r in registros:
        if str(r.get("codigo", "")).strip() == codigo_plan.strip():
            return r
    return None


def obtener_captador(nombre_captador: str) -> dict | None:
    """Obtiene los datos de un captador por nombre."""
    ws = _get_sheet().worksheet("Captadores")
    registros = ws.get_all_records()
    for r in registros:
        if str(r.get("nombre", "")).strip() == nombre_captador.strip():
            return r
    return None
