# services/browser.py
import time
import base64
from typing import Tuple, Optional, Dict
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import WebDriverException, TimeoutException
from config import USER_AGENT, BROWSER_LOAD_TIMEOUT, BROWSER_WAIT_AFTER_LOAD

def build_browser(
    headless: bool = True,
    *,
    region: Optional[str] = None,
    use_proxy: bool = False,
    proxy_conf: Optional[Dict[str, str]] = None,
    browser_locale: Optional[str] = None,
    accept_language: Optional[str] = None,
):
    """
    Construye un Chrome (headless por defecto) con:
    - Proxy autenticado (Oxylabs) por región (opcional).
    - Idioma/locale por región (opcional).
    - Accept-Language a través de CDP (opcional).
    """
    opts = Options()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--ignore-certificate-errors")
    opts.add_argument("--start-maximized")
    opts.add_argument("--window-size=1366,864")
    opts.add_argument(f"--user-agent={USER_AGENT}")

    # Idioma de UI del navegador (afecta navigator.language y formatos)
    if browser_locale:
        opts.add_argument(f"--lang={browser_locale}")

    # Proxy por región
    proxy_user = proxy_pass = proxy_endpoint = None
    if use_proxy and proxy_conf:
        region = (region or "").upper().strip()
        proxy_user = f"{proxy_conf.get('usuario','')}-{region}" if region else proxy_conf.get("usuario","")
        proxy_pass = proxy_conf.get("pass","")
        proxy_endpoint = proxy_conf.get("endpoint","")
        # En Chrome, declaramos el proxy endpoint (sin credenciales) en la flag:
        # En muchos entornos, las credenciales se deben mandar vía header Proxy-Authorization (CDP abajo).
        if proxy_endpoint:
            opts.add_argument(f"--proxy-server=http://{proxy_endpoint}")
            # Bypass loopback
            opts.add_argument("--proxy-bypass-list=<-loopback>")

    driver = webdriver.Chrome(options=opts)
    driver.set_page_load_timeout(BROWSER_LOAD_TIMEOUT)

    # Configurar CDP: Accept-Language + Locale override + Proxy-Authorization (si aplica)
    try:
        driver.execute_cdp_cmd("Network.enable", {})
        # Idioma Accept-Language para todas las peticiones
        extra_headers = {}
        if accept_language:
            extra_headers["Accept-Language"] = accept_language

        # Autenticación de proxy por header (si se está usando proxy con auth)
        if use_proxy and proxy_user and proxy_pass:
            token = base64.b64encode(f"{proxy_user}:{proxy_pass}".encode("utf-8")).decode("ascii")
            extra_headers["Proxy-Authorization"] = f"Basic {token}"

        if extra_headers:
            driver.execute_cdp_cmd("Network.setExtraHTTPHeaders", {"headers": extra_headers})

        # Localización UI (fecha/hora/formatos); no todos los Chromes la soportan, por eso try/except
        if browser_locale:
            driver.execute_cdp_cmd("Emulation.setLocaleOverride", {"locale": browser_locale})
    except Exception:
        # Si alguna instrucción CDP falla, seguimos sin bloquear
        pass

    return driver

def _detect_meta_refresh(driver) -> Tuple[bool, str]:
    """
    Devuelve (True, url_destino) si encuentra meta refresh con URL.
    """
    try:
        metas = driver.find_elements("css selector", 'meta[http-equiv="refresh" i]')
        for m in metas:
            content = (m.get_attribute("content") or "").strip()
            if not content:
                continue
            # Formato típico: "3;url=https://destino"
            parts = content.split(";", 1)
            if len(parts) == 2 and "url=" in parts[1].lower():
                url_part = parts[1].split("=", 1)[-1].strip().strip("'\"")
                return True, url_part
        return False, ""
    except Exception:
        return False, ""

def check_browser_redirect(url: str, driver) -> Tuple[bool, bool, str, str]:
    """
    Carga la URL en el navegador y detecta redirección a nivel cliente (JS/meta).
    Retorna: (browser_checked, browser_redirected, browser_final, note)
    """
    try:
        driver.get(url)
    except TimeoutException:
        return False, False, "", "Navegador: Timeout al cargar"
    except WebDriverException as e:
        return False, False, "", f"Navegador: {e.__class__.__name__}"

    note = ""
    # Detección temprana de meta refresh
    has_meta, meta_url = _detect_meta_refresh(driver)
    if has_meta and meta_url:
        note = f"meta-refresh → {meta_url}"

    # Espera breve para permitir redirecciones via JS
    time.sleep(BROWSER_WAIT_AFTER_LOAD)

    try:
        final_url = driver.current_url or ""
    except WebDriverException:
        return False, False, "", "Navegador: error al leer current_url"

    redirected = final_url.strip() != "" and final_url.strip() != url.strip()
    return True, redirected, final_url, note
