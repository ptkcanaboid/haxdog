import json
import re

import core

SITE = "PayPal"
DOMAINS = ["paypal.com", "paypal.me"]

PAYPALME_URL = "https://www.paypal.com/paypalme/{handle}"
DEFAULT_PROFILE_URL = "https://www.paypal.me/{handle}"

_STATE_KEY = "recipientSlugDetails"

_OG_TITLE_RE = re.compile(
    r'<meta\s+property="og:title"\s+content="([^"]*)"',
    re.IGNORECASE,
)
_OG_IMAGE_RE = re.compile(
    r'<meta\s+property="og:image"\s+content="([^"]*)"',
    re.IGNORECASE,
)

_TITLE_SUFFIX_RE = re.compile(
    r"\s*(?:Geld mit|Send money with|Envoyer de l'argent avec|"
    r"Envia dinero con|Invia denaro con|Envie dinheiro com)\s+PayPal\.Me.*$",
    re.IGNORECASE,
)

_ENRICH_CACHE = {}

def _clean_slug(value):

    slug = (value or "").strip().rstrip("/")
    slug = slug.split("/")[-1]

    if "@" in slug:
        slug = slug.split("@")[0]
    return slug.strip()

def _extract_json_by_key(html, key):

    i = html.find('"%s"' % key)
    if i == -1:
        return None
    j = html.find("{", i)
    if j == -1:
        return None

    depth = 0
    in_str = False
    esc = False
    for k in range(j, len(html)):
        c = html[k]
        if esc:
            esc = False
            continue
        if in_str:
            if c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return html[j:k + 1]
    return None

def _parse_profile(html):

    data = {}
    avatar_url = None

    raw = _extract_json_by_key(html, _STATE_KEY)
    if raw:
        try:
            payload = json.loads(raw)
            info = payload.get("slugDetails", {}).get("userInfo") or {}
            if isinstance(info, dict):
                if info.get("displayName"):
                    data["Name"] = info["displayName"]
                elif info.get("givenName") or info.get("familyName"):
                    data["Name"] = " ".join(
                        x for x in (info.get("givenName"), info.get("familyName"))
                        if x
                    )
                if info.get("displayAddress"):
                    data["Location"] = info["displayAddress"]
                if info.get("primaryCurrencyCode"):
                    data["Currency"] = info["primaryCurrencyCode"]
                if info.get("displayEmail"):
                    data["Email"] = info["displayEmail"]
                if info.get("displayMobilePhone"):
                    data["Phone"] = info["displayMobilePhone"]
                if info.get("instagramUsername"):
                    data["Instagram"] = (
                        "https://www.instagram.com/" + info["instagramUsername"]
                    )
                if info.get("facebookUrl"):
                    data["Facebook"] = info["facebookUrl"]
                if info.get("twitterHandle"):
                    data["Twitter"] = "https://twitter.com/" + info["twitterHandle"]
                if info.get("website"):
                    data["Website"] = info["website"]
                if info.get("profilePhotoUrl"):
                    avatar_url = info["profilePhotoUrl"]
        except (json.JSONDecodeError, TypeError, AttributeError):
            pass

    if not avatar_url:
        m = _OG_IMAGE_RE.search(html)
        if m:
            avatar_url = m.group(1)
    if not data:
        m = _OG_TITLE_RE.search(html)
        if m:
            title = m.group(1)
            title = _TITLE_SUFFIX_RE.sub("", title).strip()
            if title and "PayPal.Me" not in title:
                data["Name"] = title

    return data, avatar_url

def _fetch_profile(handle):

    url = PAYPALME_URL.format(handle=handle)
    r = core.safe_request("GET", url)
    return r.status_code, r.text

def check(username, callback):

    handle = _clean_slug(username)
    if not handle:
        return

    status, html = _fetch_profile(handle)
    if status != 200:
        return

    details, avatar_url = _parse_profile(html)
    if not details:
        details = {"Status": "Profile exists"}

    result = {
        "site": SITE,
        "status": "Found",
        "details": details,
        "tool": "Native Check",
        "url": DEFAULT_PROFILE_URL.format(handle=handle),
    }
    if avatar_url:
        result["avatar_url"] = avatar_url

    callback(result)

def enrich(url):

    handle = _clean_slug(url)
    if not handle:
        return {}

    if url in _ENRICH_CACHE:
        return _ENRICH_CACHE[url]

    status, html = _fetch_profile(handle)
    result = {}
    if status == 200:
        custom_data, image_url = _parse_profile(html)
        ab = None
        if image_url:
            try:
                ab = core.safe_request("GET", image_url).content
            except Exception:
                pass
        result = {
            "api_data": custom_data,
            "avatar_bytes": ab,
            "avatar_url": image_url,
        }

    _ENRICH_CACHE[url] = result
    return result
