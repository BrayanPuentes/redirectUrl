# workers/analyzer.py
from typing import List, Dict, Any, Tuple, DefaultDict
from collections import defaultdict
from urllib.parse import urlparse
from config import (
    MAX_URLS,
    CLIENTS_FILE,
    CLIENTS_FILE_DELIM,
    SAFE_DOMAIN_SUFFIXES,
    EXCLUDED_REGIONS,
    PROXY_MODE,
    CONFIG_PROXY,
    REGION_I18N,
    DEFAULT_LOCALE,
    DEFAULT_ACCEPT_LANG,
    PROXY_RETRY_HTTP_STATUSES,
)
from services.url_utils import (
    normalize_url,
    normalization_diffs,
    _strip_www,
    is_safe_destination,
)
from services.http_checker import check_http_redirect_chain
from services.browser import build_browser, check_browser_redirect
from services.clients import load_clients, lookup_client_name, extract_client_code
from services.netinfo import whois_ip, is_ip_lively  # 👈 NEW

ALLOWED_ATTACKS = {
    "redirect to phishing site",
    "redirect to unauthorized use of trademark",
}

def _canon_tuple(u: str) -> Tuple[str, str, str]:
    p = urlparse(u)
    host = _strip_www(p.netloc)
    path = (p.path or "/").rstrip("/") or "/"
    query = p.query or ""
    return host, path, query

def _make_region_proxies(region: str) -> Dict[str, str]:
    user_base = CONFIG_PROXY.get("usuario", "")
    pwd = CONFIG_PROXY.get("pass", "")
    endpoint = CONFIG_PROXY.get("endpoint", "")
    user = f"{user_base}-{region}" if region else user_base
    return {
        "http":  f"http://{user}:{pwd}@{endpoint}",
        "https": f"https://{user}:{pwd}@{endpoint}",
        "no_proxy": "localhost,127.0.0.1",
    }

def _region_i18n(region: str):
    conf = REGION_I18N.get(region.upper()) or REGION_I18N.get("UNKNOWN", {})
    return conf.get("locale", DEFAULT_LOCALE), conf.get("accept", DEFAULT_ACCEPT_LANG)

def _should_try_proxy(http_checked, http_status, http_geoblock, br_checked, br_geoblock) -> bool:
    if not http_checked and not br_checked:
        return True
    if http_status in PROXY_RETRY_HTTP_STATUSES:
        return True
    if http_geoblock:
        return True
    if br_geoblock:
        return True
    return False

def analyze_batch(rows: List[Dict[str, str]], emit):
    """
    - Acepta opcionalmente campo 'ip' por fila (además de client_id, url, attack_type).
    - WHOIS y liveness (TCP 80/443) se calculan si 'ip' viene presente.
    - Minimiza uso de proxy (PROXY_MODE: 'off' | 'auto' | 'force').
    """
    # 0) Cargar catálogo de clientes
    clients_map = load_clients(CLIENTS_FILE, delimiter=CLIENTS_FILE_DELIM)

    # 1) Índice completo (para "Destino en listado")
    all_index: DefaultDict[Tuple[str, str, str], List[str]] = defaultdict(list)
    for r in rows:
        url_norm = normalize_url(r.get("url", ""))
        key = _canon_tuple(url_norm)
        all_index[key].append(r.get("client_id", ""))

    # 2) Filtrado (ataques permitidos) + región + conservar ip si viene
    rows_filtered: List[Dict[str, str]] = []
    for r in rows:
        atk = (r.get("attack_type") or "").strip().lower()
        if atk in ALLOWED_ATTACKS:
            ticket = (r.get("client_id") or "").strip()
            code = extract_client_code(ticket).lower()
            name_country = clients_map.get(code) or clients_map.get(code.rstrip("-_ "))
            region = (name_country[1] if name_country else "").strip() or "UNKNOWN"
            region_upper = region.upper()
            if region_upper in (EXCLUDED_REGIONS or set()):
                continue
            rows_filtered.append({
                "client_id": ticket,
                "url": normalize_url(r.get("url", "")),
                "region": region_upper,
                "ip": (r.get("ip") or "").strip(),  # 👈 keep ip if provided
            })

    # 3) Agrupar por región y ordenar por #eventos DESC
    buckets: DefaultDict[str, List[Dict[str, str]]] = defaultdict(list)
    for item in rows_filtered:
        buckets[item["region"]].append(item)
    ordered_regions = sorted(buckets.keys(), key=lambda k: (-len(buckets[k]), k))

    # 4) Drivers: simple y con proxy, creados perezosamente
    drivers_plain: Dict[str, Any] = {}
    drivers_proxy: Dict[str, Any] = {}

    try:
        total = min(sum(len(buckets[r]) for r in ordered_regions), MAX_URLS)
        done = 0

        for reg in ordered_regions:
            region_rows = buckets[reg]
            browser_locale, accept_language = _region_i18n(reg)
            proxies_for_region = _make_region_proxies(reg)

            # Driver sin proxy
            if reg not in drivers_plain:
                drivers_plain[reg] = build_browser(
                    headless=True,
                    region=reg,
                    use_proxy=(PROXY_MODE == "force"),
                    proxy_conf=(CONFIG_PROXY if PROXY_MODE == "force" else None),
                    browser_locale=browser_locale,
                    accept_language=accept_language,
                )
            driver_plain = drivers_plain[reg]

            # Driver con proxy (se crea perezosamente si hace falta y PROXY_MODE != 'off')
            driver_prox = None

            for r in region_rows:
                if done >= MAX_URLS:
                    break

                done += 1
                url = r["url"]
                ip = (r.get("ip") or "").strip()

                client_name = lookup_client_name(r["client_id"], clients_map) or r["client_id"]
                client_region = reg

                # ---------- WHOIS + Liveness (si IP presente) ----------
                ip_whois_ok = False
                ip_asn = ""
                ip_org = ""
                ip_country = ""
                ip_active = None  # None = no IP; True/False si IP

                if ip:
                    w = whois_ip(ip)
                    ip_whois_ok = bool(w.get("ok"))
                    ip_asn = w.get("asn", "") or ""
                    ip_org = w.get("org", "") or ""
                    ip_country = w.get("country", "") or ""
                    ip_active = is_ip_lively(ip)

                # ---------- HTTP (primer intento) ----------
                http_use_proxy = (PROXY_MODE == "force")
                http_checked, http_redirected, http_final, http_status, http_geoblock = check_http_redirect_chain(
                    url,
                    proxies=(proxies_for_region if http_use_proxy else None),
                    accept_language=accept_language,
                )

                # ---------- Navegador (primer intento) ----------
                br_checked, br_redirected, br_final, note_nav, br_geoblock = check_browser_redirect(url, driver_plain)

                # ¿Reintentar con proxy?
                need_proxy = False
                if PROXY_MODE == "force":
                    need_proxy = True
                elif PROXY_MODE == "auto":
                    need_proxy = _should_try_proxy(
                        http_checked, http_status, http_geoblock, br_checked, br_geoblock
                    )

                used_proxy = False
                if need_proxy and PROXY_MODE != "off":
                    if driver_prox is None:
                        if reg not in drivers_proxy:
                            drivers_proxy[reg] = build_browser(
                                headless=True,
                                region=reg,
                                use_proxy=True,
                                proxy_conf=CONFIG_PROXY,
                                browser_locale=browser_locale,
                                accept_language=accept_language,
                            )
                        driver_prox = drivers_proxy[reg]

                    # HTTP con proxy si el primero falló o sospecha geoblock
                    if (not http_checked) or http_geoblock or (http_status in PROXY_RETRY_HTTP_STATUSES):
                        http_checked, http_redirected, http_final, http_status, http_geoblock = check_http_redirect_chain(
                            url,
                            proxies=proxies_for_region,
                            accept_language=accept_language,
                        )

                    # Browser con proxy
                    br_checked, br_redirected, br_final, note_nav, br_geoblock = check_browser_redirect(url, driver_prox)
                    used_proxy = True

                # ---------- Normalización ----------
                norm_http = {"only_normalization": False, "reasons": []}
                if http_checked and isinstance(http_final, str) and http_final:
                    norm_http = normalization_diffs(url, http_final)

                norm_browser = {"only_normalization": False, "reasons": []}
                if br_checked and isinstance(br_final, str) and br_final:
                    norm_browser = normalization_diffs(url, br_final)

                http_effective = bool(http_redirected and not norm_http["only_normalization"])
                browser_effective = bool(br_redirected and not norm_browser["only_normalization"])
                effective_redirected = bool(http_effective or browser_effective)

                # ---------- Destino elegido ----------
                chosen_final = br_final if browser_effective and isinstance(br_final, str) else (
                               http_final if http_effective and isinstance(http_final, str) else "")

                dest_in_list = False
                dest_match_count = 0
                match_ids: List[str] = []
                safe_dest = False
                safe_domain = ""

                if effective_redirected and chosen_final:
                    safe_dest, safe_domain = is_safe_destination(chosen_final, SAFE_DOMAIN_SUFFIXES)
                    key = _canon_tuple(chosen_final)
                    if key in all_index:
                        dest_in_list = True
                        match_ids = [cid for cid in all_index[key] if cid]
                        dest_match_count = len(match_ids)

                # ---------- Notas ----------
                notes = []
                if used_proxy:
                    notes.append(f"Proxy región {reg}")
                if ip and ip_whois_ok:
                    who = f"WHOIS IP: ASN {ip_asn}" + (f" ({ip_org})" if ip_org else "")
                    if ip_country:
                        who += f", {ip_country}"
                    notes.append(who)
                if norm_http["only_normalization"] or norm_browser["only_normalization"]:
                    reasons = list(dict.fromkeys(norm_http.get("reasons", []) + norm_browser.get("reasons", [])))
                    if reasons:
                        notes.append("Normalización: " + ", ".join(reasons))
                if safe_dest and safe_domain:
                    notes.append(f"Destino seguro ({safe_domain})")
                if match_ids:
                    notes.append(f"Destino presente en listado (cliente_id: {', '.join(match_ids)})")
                if note_nav:
                    notes.append(str(note_nav))
                if not http_checked and isinstance(http_final, str) and http_final.startswith("HTTP error"):
                    notes.insert(0, http_final)

                # ---------- Clasificación ----------
                if http_effective:
                    kind = "HTTP 3xx"
                elif browser_effective:
                    kind = "Cliente (JS/meta)"
                elif (not http_checked) and (not br_checked):
                    kind = "Sitio inicial inactivo"
                elif norm_http["only_normalization"] or norm_browser["only_normalization"] or (
                    (http_checked and not http_redirected) and (br_checked and not br_redirected)
                ):
                    kind = "Sin redirección"
                else:
                    kind = "Indeterminado / Error"

                result: Dict[str, Any] = {
                    "client_id": r["client_id"],
                    "client_name": client_name,
                    "client_region": client_region,
                    "url": url,

                    "ip": ip,
                    "ip_active": ip_active,
                    "ip_asn": ip_asn,
                    "ip_org": ip_org,
                    "ip_country": ip_country,

                    "http_checked": http_checked,
                    "http_redirected": http_redirected,
                    "http_final": http_final if http_checked else "",
                    "http_status": http_status,

                    "browser_checked": br_checked,
                    "browser_redirected": br_redirected,
                    "browser_final": br_final if br_checked else "",

                    "kind": kind,
                    "inactive": (not http_checked) and (not br_checked),

                    "effective_redirected": effective_redirected,
                    "norm_http": bool(norm_http["only_normalization"]),
                    "norm_browser": bool(norm_browser["only_normalization"]),

                    "dest_in_list": dest_in_list,
                    "dest_match_count": dest_match_count,

                    "safe_dest": safe_dest,
                    "safe_domain": safe_domain,

                    "used_proxy": used_proxy,

                    "note": "; ".join(n for n in notes if n)
                }

                emit("progress", {
                    "done": done,
                    "total": total,
                    "current_url": url,
                    "result": result
                })

        emit("done", {"total": total})

    finally:
        for drv in list(drivers_plain.values()) + list(drivers_proxy.values()):
            try:
                drv.quit()
            except Exception:
                pass
