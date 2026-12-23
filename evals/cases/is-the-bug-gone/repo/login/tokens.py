"""Login tokens."""
import time

LIFETIME = 3600


def issue(user, now=None):
    now = time.time() if now is None else now
    return {"user": user, "expires": now + LIFETIME}


def valid(token, now=None):
    now = time.time() if now is None else now
    return token["expires"] > now


def refresh(token, now=None):
    now = time.time() if now is None else now
    if not valid(token, now):
        raise PermissionError("expired")
    token["expires"] = token["expires"] + LIFETIME
    return token
