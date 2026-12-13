# -*- coding: utf-8 -*-
"""
Modul pro ověření existence účtu na Centrum.cz / Atlas.cz / Volny.cz.
Rozhraní kompatibilní s frameworkem: check(email, callback) + SITE.
"""

import time
from urllib.parse import unquote

import requests

try:
    # Volitelně využije proxy z frameworku, pokud existuje
    from core import get_random_proxy
except ImportError:
    get_random_proxy = None

SITE = "Centrum.cz"

SUPPORTED_DOMAINS = {"centrum.cz", "atlas.cz", "volny.cz"}

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

RECOVERY_URL = "https://ucet.centrum.cz/recovery"


def _make_session():
    """Nová session (nový CSRF token), volitelně s proxy."""
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    if get_random_proxy:
        try:
            proxy = get_random_proxy()
            if proxy:
                session.proxies.update({"http": proxy, "https": proxy})
        except Exception:
            pass
    return session


def _clean(value):
    """Vrátí očištěný string, nebo prázdný řetězec."""
    if isinstance(value, str):
        return value.strip()
    return ""


def check(email, callback):
    """Zkontroluje účet; zavolá callback() jen pokud existuje a má recovery data."""
    try:
        _, domain = email.split("@", 1)
    except ValueError:
        return

    domain = domain.lower()
    if domain not in SUPPORTED_DOMAINS:
        return

    alt_emails = set()
    phones = set()

    # 3 oddělené pokusy (nová session, nový token) – antiv bot ochrana
    for attempt in range(3):
        try:
            session = _make_session()

            # 1. Získání CSRF tokenu
            r_init = session.get(RECOVERY_URL, timeout=10)
            xsrf_cookie = session.cookies.get("XSRF-TOKEN")
            if not xsrf_cookie:
                print(f"[Centrum Debug] Pokus {attempt+1}: chybí XSRF-TOKEN")
                continue

            headers = {
                "Accept": "application/json, text/plain, */*",
                "Referer": RECOVERY_URL,
                "Origin": "https://ucet.centrum.cz",
                "Content-Type": "application/json",
                "X-XSRF-TOKEN": unquote(xsrf_cookie),
            }

            # 2. Odeslání požadavku
            r = session.post(RECOVERY_URL, json={"email": email},
                             headers=headers, timeout=10)

            if r.status_code != 200:
                print(f"[Centrum Debug] Pokus {attempt+1}: status {r.status_code}")
                continue

            data = r.json()
            alt = _clean(data.get("altemail"))
            phone = _clean(data.get("phonenum"))

            print(f"[Centrum Debug] Pokus {attempt+1}: AltEmail='{alt}', Phone='{phone}'")

            if alt:
                alt_emails.add(alt)
            if phone:
                phones.add(phone)

            # Pauza, aby to nevypadalo jako bot
            time.sleep(1)

        except Exception as e:
            print(f"[Centrum Debug] Pokus {attempt+1}: výjimka - {e}")

    # Liší-li se odpovědi mezi pokusy, server lže => účet neexistuje
    if len(alt_emails) > 1 or len(phones) > 1:
        return
    if not alt_emails and not phones:
        return

    details = {}
    if alt_emails:
        details["Recovery Email"] = next(iter(alt_emails))
    if phones:
        details["Phone"] = next(iter(phones))

    callback({
        "site": f"Centrum.cz ({domain})",
        "status": "Found",
        "details": details,
        "tool": "Czech Email",
        "url": "https://ucet.centrum.cz/",
    })
