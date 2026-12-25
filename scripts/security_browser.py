"""Check the local HTTP boundary without sending real credentials."""

import secrets
import subprocess

from playwright.sync_api import sync_playwright

origin = "http://localhost:3000"
marker = secrets.token_hex(16)
with sync_playwright() as driver:
    http = driver.request.new_context()
    page = http.get(origin)
    assert page.ok and page.headers["x-frame-options"] == "DENY"
    assert page.headers["referrer-policy"] == "same-origin"
    assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
    for path in ("/session", "/profile/update", "/account/manage", "/library/manage"):
        for source, body, status in (
            ("https://other.example", marker, 403),
            (origin, "x" * 16385, 413),
        ):
            result = http.post(origin + path, headers={"Origin": source}, form={"name": body})
            assert result.status == status, (path, result.status)
    api = http.get(
        "http://localhost:8000/api/v1/me?probe=" + marker,
        headers={"Authorization": "Bearer " + marker},
    )
    assert api.status == 401 and marker not in api.text()
    assert "no-store" in api.headers["cache-control"]
    http.dispose()

logs = subprocess.check_output(
    ["docker", "compose", "--env-file", ".local.env", "logs", "api", "web"],
    stderr=subprocess.STDOUT,
)
assert marker.encode() not in logs, "Sensitive probe found in service logs"
print("HTTP security checks passed")
