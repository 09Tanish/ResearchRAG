"""Exercise the local stack with an isolated Mailpit address and Chromium."""

import secrets
import shutil
from mailpit import code

from playwright.sync_api import sync_playwright

origin = "http://localhost:3000"
email = secrets.token_hex(12) + "@example.org"
password = secrets.token_hex(16)


with sync_playwright() as driver:
    browser = driver.chromium.launch(executable_path=shutil.which("chromium"))
    page = browser.new_page()
    page.set_default_timeout(20000)

    def submit(action, **fields):
        for name, value in fields.items():
            page.locator(f'input[name="{name}"]').fill(value)
        page.locator(f'button[value="{action}"]').click()
        if "error=" in page.url:
            raise RuntimeError(action + " failed")

    assert (
        page.request.post(
            origin + "/session",
            headers={"Origin": "https://untrusted.example"},
            form={"action": "logout"},
        ).status
        == 403
    )
    page.goto(origin + "/account")
    page.wait_for_url(origin + "/")
    page.goto(origin + "/?mode=signup")
    submit("signup", email=email, password=password)
    submit("verify", email=email, code=code(email))
    page.wait_for_url(origin + "/account")
    jar = page.context.cookies()
    assert all(
        c["httpOnly"] and c["sameSite"] == "Strict"
        for c in jar
        if c["name"].startswith("rr-")
    )
    assert "rr-access" not in page.evaluate("document.cookie")
    page.context.clear_cookies(name="rr-access")
    page.reload()
    page.locator("button[value=logout]").wait_for()
    assert next(
        c["value"] for c in page.context.cookies() if c["name"] == "rr-refresh"
    ) != next(c["value"] for c in jar if c["name"] == "rr-refresh")
    print("Registration, verification and refresh passed", flush=True)
    token = next(c["value"] for c in page.context.cookies() if c["name"] == "rr-access")

    def profile_status():
        return page.request.get(
            "http://localhost:8000/api/v1/me",
            headers={"Authorization": "Bearer " + token},
        ).status

    assert profile_status() == 200
    submit("logout")
    assert profile_status() == 401, "Logged-out session still accepted"
    assert not any(c["name"].startswith("rr-") for c in page.context.cookies())
    submit("login", email=email, password=password)
    submit("logout")
    page.goto(origin + "/?mode=recover")
    submit("recover", email=email)
    old_password = password
    password = secrets.token_hex(16)
    submit("reset", email=email, password=password, code=code(email))
    page.locator('input[name="email"]').fill(email)
    page.locator('input[name="password"]').fill(old_password)
    page.locator('button[value="login"]').click()
    page.locator("[role=alert]").wait_for()
    submit("login", email=email, password=password)
    page.wait_for_url(origin + "/account")
    submit("logout")
    print("Sign-in, logout, recovery and password change passed")
    browser.close()
