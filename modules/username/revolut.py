import json

import core

SITE = "Revolut"
DOMAINS = ["revolut.com", "revolut.me"]

PROFILE_URL = "https://revolut.me/{handle}"
API_URL = "https://revolut.me/api/web-profile/{handle}"

_ENRICH_CACHE = {}


def _clean_slug(value):
    """Normalize a username / URL into a bare handle."""
    slug = (value or "").strip().rstrip("/")
    slug = slug.split("/")[-1]

    if "@" in slug:
        slug = slug.split("@")[0]
    return slug.strip()


def _parse_profile(data):
    """Map the Revolut web-profile JSON into friendly details."""
    details = {}
    avatar_url = None

    if not isinstance(data, dict):
        return details, avatar_url

    name = " ".join(
        x for x in (data.get("firstName"), data.get("lastName")) if x
    ).strip()
    if name:
        details["Name"] = name

    if data.get("country"):
        details["Country"] = data["country"]
    if data.get("baseCurrency"):
        details["Currency"] = data["baseCurrency"]
    if data.get("plan"):
        details["Plan"] = data["plan"]

    if data.get("mobilePaymentTypes"):
        details["Mobile payments"] = ", ".join(data["mobilePaymentTypes"])
    if data.get("paymentMethods"):
        details["Methods"] = ", ".join(data["paymentMethods"])

    # Some profiles may expose an avatar; keep it optional.
    for key in ("avatarUrl", "avatar_url", "pictureUrl", "profilePictureUrl"):
        if data.get(key):
            avatar_url = data[key]
            break

    return details, avatar_url


def _fetch_profile(handle):
    url = API_URL.format(handle=handle)
    r = core.safe_request("GET", url)
    if r.status_code != 200:
        return r.status_code, None
    try:
        return r.status_code, r.json()
    except Exception:
        return r.status_code, None


def check(username, callback):
    handle = _clean_slug(username)
    if not handle:
        return

    status, data = _fetch_profile(handle)
    if status != 200 or not isinstance(data, dict) or not data:
        return

    # Sanity check: the API should echo back the requested username.
    if data.get("username", "").lower() != handle.lower():
        return

    details, avatar_url = _parse_profile(data)
    if not details:
        details = {"Status": "Profile exists"}

    result = {
        "site": SITE,
        "status": "Found",
        "details": details,
        "tool": "Native Check",
        "url": PROFILE_URL.format(handle=handle),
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

    status, data = _fetch_profile(handle)
    result = {}
    if status == 200 and isinstance(data, dict):
        custom_data, image_url = _parse_profile(data)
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
