"""Two independent browser contexts exercise the local workspace controls."""

import secrets


from mailpit import code


origin = "http://localhost:3000"


def register(browser):
    page = browser.new_page()
    page.set_default_timeout(25000)
    email = secrets.token_hex(10) + "@example.org"
    page.goto(origin + "/?mode=signup")
    page.get_by_label("Email").fill(email)
    page.get_by_label("New password").fill(secrets.token_hex(16))
    page.locator("button[value=signup]").click()
    page.get_by_label("Email").fill(email)
    page.get_by_label("Verification code").fill(code(email))
    page.locator("button[value=verify]").click()
    page.wait_for_url(origin + "/account")
    return page
