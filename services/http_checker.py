# services/http_checker.py
import requests
from typing import Tuple, Optional, Dict
from config import USER_AGENT, REQUEST_TIMEOUT

def check_http_redirect_chain(
    url: str,
    proxies: Optional[Dict[str, str]] = None,
    accept_language: Optional[str] = None,
) -> Tuple[bool, bool, str]:
    """
    Devuelve (http_checked, redirected, final_url_o_error)
    - proxies: dict con claves 'http', 'https', 'no_proxy' (Oxylabs u otro)
    - accept_language: encabezado Accept-Language según región
    """
    try:
        sess = requests.Session()
        sess.headers.update({"User-Agent": USER_AGENT})
        if accept_language:
            sess.headers.update({"Accept-Language": accept_language})
        if proxies:
            # requests ignora 'no_proxy', pero lo dejamos por consistencia
            sess.proxies.update({
                k: v for k, v in proxies.items() if k in ("http", "https")
            })

        resp = sess.get(url, timeout=REQUEST_TIMEOUT, allow_redirects=True)
        final_url = str(resp.url)
        redirected = (len(resp.history) > 0)
        return True, redirected, final_url
    except Exception as e:
        return False, False, f"HTTP error: {e.__class__.__name__}: {e}"
