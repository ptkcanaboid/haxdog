import core

SITE = "Twitter"

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Linux; Android 8.1.0; motorola one Build/OPKS28.63-18-3; wv) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/70.0.3538.80 "
        "Mobile Safari/537.36 Instagram 72.0.0.21.98 Android "
        "(27/8.1.0; 320dpi; 720x1362; motorola; motorola one; deen_sprout; qcom; pt_BR; 132081645)"
    ),
    "Accept-Language": "en-GB,en-US;q=0.9,en;q=0.8",
}

EMAIL_ENDPOINT = "https://api.twitter.com/i/users/email_available.json"


def check(email, callback):
    try:
        r = core.safe_request(
            "GET",
            EMAIL_ENDPOINT,
            headers=DEFAULT_HEADERS,
            params={"email": email},
            cache=False,
        )
        if r.status_code != 200:
            return

        json_body = r.json()
        message = json_body.get("msg", "")
        if not json_body.get("valid") and not json_body.get("taken"):
            return

        if json_body.get("taken"):
            callback({
                "site": SITE,
                "status": "Found",
                "details": message or "email is registered",
                "tool": "Native Email",
                "url": "https://twitter.com/",
            })
    except Exception:
        pass
