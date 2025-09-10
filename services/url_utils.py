# services/url_utils.py
import re
from typing import List, Tuple
from urllib.parse import urlparse

def normalize_url(u: str) -> str:
    u = (u or "").strip()
    if not u:
        return ""
    if not re.match(r"^https?://", u, re.I):
        u = "http://" + u
    return u

def _strip_www(host: str) -> str:
    host = (host or "").lower()
    return host[4:] if host.startswith("www.") else host

def _host_no_port(netloc: str) -> str:
    """
    Extrae host sin usuario/puerto de un netloc.
    """
    s = (netloc or "").strip().lower()
    # quitar userinfo si viene: user:pass@host:port
    if "@" in s:
        s = s.split("@", 1)[1]
    # quitar puerto
    if ":" in s:
        s = s.rsplit(":", 1)[0]
    return s

def is_safe_destination(u: str, safe_suffixes: List[str]) -> Tuple[bool, str]:
    """
    Devuelve (True, dominio_coincidente) si el host del URL pertenece
    a alguno de los sufijos de 'safe_suffixes'. Coincide por:
        host == sufijo  OR  host.endswith("." + sufijo)
    """
    try:
        p = urlparse(u)
        host = _host_no_port(p.netloc)
        if not host:
            return (False, "")
        h = host.lower()
        for sfx in (safe_suffixes or []):
            s = (sfx or "").lower().lstrip(".")
            if not s:
                continue
            if h == s or h.endswith("." + s):
                return (True, s)
        return (False, "")
    except Exception:
        return (False, "")

def normalization_diffs(a: str, b: str) -> dict:
    """
    Detecta si la diferencia entre a y b es SOLO “normalización”:
      - http <-> https
      - añadir/quitar 'www.' al host
      - añadir/quitar '/' final
    Manteniendo iguales: host base (ignora www), path (sin slash final) y query.
    """
    out = {
        "only_normalization": False,
        "forced_https": False,
        "forced_http": False,
        "www_toggled": False,
        "trailing_slash_changed": False,
        "reasons": [],
    }
    try:
        pa, pb = urlparse(a), urlparse(b)
        if (pa.query or "") != (pb.query or ""):
            return out

        base_host_equal = _strip_www(pa.netloc) == _strip_www(pb.netloc)
        base_path_equal = (pa.path or "/").rstrip("/") == (pb.path or "/").rstrip("/")
        if not (base_host_equal and base_path_equal):
            return out

        if (pa.scheme or "http") != (pb.scheme or "http"):
            if (pb.scheme or "").lower() == "https":
                out["forced_https"] = True; out["reasons"].append("HTTPS forzado")
            elif (pb.scheme or "").lower() == "http":
                out["forced_http"] = True; out["reasons"].append("HTTP forzado")

        if (pa.netloc or "").lower() != (pb.netloc or "").lower():
            out["www_toggled"] = True
            if (pa.netloc or "").lower().startswith("www.") and not (pb.netloc or "").lower().startswith("www."):
                out["reasons"].append("www → sin www")
            elif (pb.netloc or "").lower().startswith("www.") and not (pa.netloc or "").lower().startswith("www."):
                out["reasons"].append("sin www → www")

        path_a, path_b = (pa.path or "/"), (pb.path or "/")
        if path_a != path_b and (path_a.rstrip("/") == path_b.rstrip("/")):
            out["trailing_slash_changed"] = True
            if not path_a.endswith("/") and path_b.endswith("/"):
                out["reasons"].append("añadido '/'")
            elif path_a.endswith("/") and not path_b.endswith("/"):
                out["reasons"].append("quitado '/'")

        out["only_normalization"] = True
        return out
    except Exception:
        return out
