"""Authenticate the HTTPS reverse-proxy origin while keeping the listener local."""
import base64
import re
import secrets


def host_name(value):
    if not re.fullmatch(r"(?:[a-z0-9-]+\.)+ts\.net(?::[0-9]{1,5})?", value):
        raise ValueError("Use the host shown by Tailscale Serve, including its port if present")
    return value


class MobileAccess:
    def __init__(self, host):
        self.host = host_name(host)
        self.password = secrets.token_urlsafe(24)
        credential = base64.b64encode(("nexora:"+self.password).encode()).decode()
        self.authorization = "Basic "+credential

    def auth(self, value):
        return secrets.compare_digest(value.encode(),self.authorization.encode())
