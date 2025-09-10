# services/netinfo.py
import socket
from typing import Dict, Any, Tuple

def is_ip_lively(ip: str, ports=(80, 443), timeout: float = 2.0) -> bool:
    """
    Devuelve True si se puede abrir una conexión TCP a cualquiera de los puertos indicados.
    No garantiza servicio HTTP válido, solo reachability de red.
    """
    ip = (ip or "").strip()
    if not ip:
        return False
    for p in ports:
        try:
            with socket.create_connection((ip, int(p)), timeout=timeout):
                return True
        except Exception:
            continue
    return False

def whois_ip(ip: str) -> Dict[str, Any]:
    """
    WHOIS/RDAP simple para IP.
    Intenta usar el paquete 'ipwhois'. Si no está instalado, devuelve ok=False.
    Resumen:
      - ok: bool
      - asn: str | ''
      - org: str | ''
      - country: str | ''
      - source: 'ipwhois' | 'unavailable'
      - error: str (si falla)
    """
    ip = (ip or "").strip()
    if not ip:
        return {"ok": False, "asn": "", "org": "", "country": "", "source": "unavailable", "error": "empty_ip"}

    try:
        from ipwhois import IPWhois  # type: ignore
    except Exception as e:
        return {
            "ok": False,
            "asn": "",
            "org": "",
            "country": "",
            "source": "unavailable",
            "error": f"ipwhois_import_error: {e}",
        }

    try:
        obj = IPWhois(ip)
        # RDAP suele ser rápido; si falla, que sea silencioso
        data = obj.lookup_rdap(asn_methods=['whois'], retry_count=0)
        asn = (data.get("asn") or "")[:32]
        org = (data.get("asn_description") or data.get("network", {}).get("name") or "").strip()
        country = (data.get("network", {}).get("country") or data.get("asn_country_code") or "").strip()
        return {
            "ok": True,
            "asn": asn,
            "org": org,
            "country": country,
            "source": "ipwhois",
            "error": "",
        }
    except Exception as e:
        return {
            "ok": False,
            "asn": "",
            "org": "",
            "country": "",
            "source": "ipwhois",
            "error": f"{e.__class__.__name__}: {e}",
        }
