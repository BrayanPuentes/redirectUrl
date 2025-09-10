# services/clients.py
import os, csv, re, io
from typing import Dict, Tuple, List

_HEADER = ("cli_name", "cli_public_id", "cli_country")
_TICKET_RE = re.compile(r'^\s*(.+?)(\d+)\s*$', re.DOTALL)  # <codigo_cliente><numero_caso>

# Orden típico de pruebas de codificación (las primeras son las más probables)
_TRY_ENCODINGS: List[str] = [
    "utf-8-sig",  # UTF-8 con BOM
    "utf-8",
    "cp1252",     # Windows-1252 (muy común en archivos guardados desde Excel)
    "latin-1",
    "utf-16",
    "utf-16le",
    "utf-16be",
]

def _read_text_any_encoding(path: str) -> Tuple[str, str]:
    """Lee el archivo en binario y prueba varios encodings. Devuelve (texto, encoding_usado)."""
    with open(path, "rb") as f:
        data = f.read()

    last_err = None
    for enc in _TRY_ENCODINGS:
        try:
            return data.decode(enc), enc
        except UnicodeDecodeError as e:
            last_err = e
            continue

    # Último recurso: latin-1 con reemplazo (nunca falla, pero puede deformar caracteres)
    try:
        return data.decode("latin-1", errors="replace"), "latin-1*"
    except Exception as e:
        # Si incluso esto falla, re-lanza el último UnicodeError que vimos
        raise last_err or e

def load_clients(path: str, delimiter: str = ";") -> Dict[str, Tuple[str, str]]:
    """
    Devuelve un mapa: cli_public_id.lower() -> (cli_name, cli_country)

    - Tolera distintos encodings (UTF-8/CP1252/Latin-1/UTF-16…)
    - Ignora líneas vacías y el encabezado 'cli_name;cli_public_id;cli_country'
    - Soporta archivos con o sin BOM
    """
    out: Dict[str, Tuple[str, str]] = {}
    if not path or not os.path.exists(path):
        return out

    text, used_encoding = _read_text_any_encoding(path)
    # Si quieres ver qué codificación se usó:
    # print(f"[clients] loaded {path} with encoding={used_encoding}")

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    for row in reader:
        if not row:
            continue
        # Recorta espacios
        row = [ (c or "").strip() for c in row ]
        # Ignora comentarios tipo "# ..."
        if row and row[0].startswith("#"):
            continue
        if len(row) < 2:
            continue

        name = row[0]
        pid  = row[1]
        country = row[2] if len(row) > 2 else ""

        # Salta encabezado (insensible a mayúsculas)
        if (name.lower(), pid.lower()) == (_HEADER[0], _HEADER[1]):
            continue

        if not pid:
            continue

        out[pid.lower()] = (name, country)
    return out

def extract_client_code(ticket: str) -> str:
    """
    Extrae el código de cliente del ticket. Ej: 'IDCLIENTE15651' -> 'IDCLIENTE'.
    Si no coincide el patrón, devuelve el ticket tal cual.
    """
    s = (ticket or "").strip()
    m = _TICKET_RE.match(s)
    return m.group(1).strip() if m else s

def lookup_client_name(ticket: str, mapping: Dict[str, Tuple[str, str]]) -> str:
    """
    Busca el nombre del cliente usando el código extraído del ticket.
    """
    code = extract_client_code(ticket)
    key1 = (code or "").lower()
    key2 = key1.rstrip("-_ ")
    tup = mapping.get(key1) or mapping.get(key2)
    return tup[0] if tup else ""
