import re

import core

SITE = "Zuzino"
DOMAINS = ["zuzino.sk"]

AJAX_URL = "https://www.zuzino.sk/includes/ajax_handle.php"
FORGOT_PASSWORD_URL = "https://www.zuzino.sk/registracia/stratene-heslo/"
ACTION_USER = "is_registered"

# Kde se v HTML stránky může nacházet CSRF token.
_TOKEN_PATTERNS = [
    re.compile(
        r'<meta[^>]+name=["\'](?:csrf-token|XSRF-TOKEN|_token)["\']'
        r'[^>]+content=["\']([^"\']+)',
        re.IGNORECASE,
    ),
    re.compile(
        r'<input[^>]+name=["\'](?:csrf_token|_token|XSRF-TOKEN)["\']'
        r'[^>]+value=["\']([^"\']+)',
        re.IGNORECASE,
    ),
    re.compile(r'[a-f0-9]{64}', re.IGNORECASE),
]


def _clean_email(value):
    """Základní normalizace: oříznutí mezer a lowercase."""
    email = (value or "").strip().lower()
    return email


def _extract_token(html):
    """Pokusí se najít CSRF/XSRF token ve zdrojáku stránky."""
    if not html:
        return None
    for pattern in _TOKEN_PATTERNS:
        m = pattern.search(html)
        if m:
            return m.group(1)
    return None


def _fetch_registration(email):
    """Pošle 'is_registered' POST a vrátí parsovaný JSON (nebo None)."""
    headers = {
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "Origin": "https://www.zuzino.sk",
        "Referer": FORGOT_PASSWORD_URL,
        "X-Requested-With": "XMLHttpRequest",
    }

    # Zahřeje session (cookies) a zkusí získat CSRF token.
    token = None
    try:
        page = core.safe_request("GET", FORGOT_PASSWORD_URL)
        if page.status_code == 200:
            token = _extract_token(page.text)
    except Exception:
        pass

    if token:
        headers["X-XSRF-TOKEN"] = token

    body = {
        "no_css": "1",
        "no_html": "1",
        "no_vm_html": "1",
        "no_menu": "1",
        "ajax_call": "2",
        "controller": "User",
        "action": ACTION_USER,
        "email": email,
    }

    r = core.safe_request("POST", AJAX_URL, headers=headers, data=body)
    if r.status_code != 200:
        return None
    try:
        return r.json()
    except Exception:
        return None


def check(email, callback):
    """Ohlásí hit jen když API odpoví registered=true. msg ignoruje."""
    address = _clean_email(email)
    if not address or "@" not in address:
        return

    data = _fetch_registration(address)
    if not isinstance(data, dict):
        return

    reg = data.get("data") or {}
    if reg.get("registered") is not True:
        return

    callback({
        "site": SITE,
        "status": "Found",
        "details": {"Status": "Registered"},
        "tool": "Native Check",
        "url": FORGOT_PASSWORD_URL,
    })
