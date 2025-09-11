# config.py
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36")

REQUEST_TIMEOUT = 15
BROWSER_LOAD_TIMEOUT = 12
BROWSER_WAIT_AFTER_LOAD = 3.5
MAX_URLS = 1000

# Archivo maestro de clientes (cli_name;cli_public_id;cli_country)
CLIENTS_FILE = "data/clientes.csv"
CLIENTS_FILE_DELIM = ";"

# Dominios de destino considerados "seguros" (coincidencia por sufijo de dominio)
SAFE_DOMAIN_SUFFIXES = [
    "google.com",
    "googleusercontent.com",
    "gstatic.com",
    "googleapis.com",
    "youtube.com",
    "youtu.be",
    "gmail.com",
]

# Regiones a excluir temporalmente del procesamiento (usar códigos en MAYÚSCULAS)
EXCLUDED_REGIONS = {"JP"}  # ejemplo; puedes dejar vacío: set()

# ====== PROXY OXYLABS POR REGIÓN ======
# Habilita/deshabilita el uso de proxy en HTTP y navegador
PROXY_ENABLED = True   # pon True para activar

# Credenciales/base del proxy
CONFIG_PROXY = {
    
}

# ====== Idioma por región ======
# Map regional -> locale y Accept-Language. Claves en MAYÚSCULAS.
# Añade las que necesites.
REGION_I18N = {
    "CO": {"locale": "es-CO", "accept": "es-CO,es;q=0.9,en;q=0.8"},
    "MX": {"locale": "es-MX", "accept": "es-MX,es;q=0.9,en;q=0.8"},
    "AR": {"locale": "es-AR", "accept": "es-AR,es;q=0.9,en;q=0.8"},
    "CL": {"locale": "es-CL", "accept": "es-CL,es;q=0.9,en;q=0.8"},
    "PE": {"locale": "es-PE", "accept": "es-PE,es;q=0.9,en;q=0.8"},
    "US": {"locale": "en-US", "accept": "en-US,en;q=0.9"},
    "GB": {"locale": "en-GB", "accept": "en-GB,en;q=0.9"},
    "BR": {"locale": "pt-BR", "accept": "pt-BR,pt;q=0.9,en;q=0.8"},
    "FR": {"locale": "fr-FR", "accept": "fr-FR,fr;q=0.9,en;q=0.8"},
    "DE": {"locale": "de-DE", "accept": "de-DE,de;q=0.9,en;q=0.8"},
    "JP": {"locale": "ja-JP", "accept": "ja-JP,ja;q=0.9,en;q=0.8"},
    "UNKNOWN": {"locale": "en-US", "accept": "en-US,en;q=0.9"},
}

DEFAULT_LOCALE = "en-US"
DEFAULT_ACCEPT_LANG = "en-US,en;q=0.9"
