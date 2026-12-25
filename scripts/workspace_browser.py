import shutil

from playwright.sync_api import expect, sync_playwright
from browser_account import register

with sync_playwright() as driver:
    browser = driver.chromium.launch(executable_path=shutil.which("chromium"))
    owner = register(browser)
    guest = register(browser)
    uid = guest.locator("p code").inner_text()
    for name in ("Alpha", "Beta"):
        owner.get_by_label("New workspace").fill(name)
        owner.locator("button[value=create]").click()
        expect(owner.locator(".panel h2").last).to_have_text(name)
    private = owner.url
    owner.get_by_role("link", name="Alpha").click()
    shared = owner.url
    assert private != shared
    owner.get_by_label("Workspace name").fill("Team")
    owner.locator("button[value=rename]").click()
    owner.get_by_label("Existing member ID").fill(uid)
    owner.locator("button[value=add]").click()
    expect(owner.locator("article")).to_have_count(2)
    guest.goto(private)
    expect(guest.get_by_text("Workspace unavailable.")).to_be_visible()
    expect(guest.get_by_text("Beta")).to_have_count(0)
    guest.goto(shared)
    expect(guest.locator("button[value=rename]")).to_have_count(0)
    owner.locator("article select").select_option("admin")
    owner.locator("button[value=change]").click()
    guest.reload()
    expect(guest.locator("button[value=rename]")).to_be_visible()
    expect(guest.locator("summary")).to_have_count(0)
    owner.locator("button[value=remove]").click()
    guest.get_by_label("Workspace name").fill("Stale edit")
    guest.locator("button[value=rename]").click()
    expect(guest.get_by_text("Workspace unavailable.")).to_be_visible()
    owner.reload()
    expect(owner.locator(".panel h2").last).to_have_text("Team")
    owner.locator("summary").click()
    owner.locator("input[type=checkbox]").check()
    owner.locator("button[value=delete]").click()
    expect(owner.locator(".panel h2").last).to_have_text("Beta")
    for page in (guest, owner):
        page.locator("button[value=logout]").click()
    browser.close()
    print(
        "Workspace switching, isolation, role changes, stale edit and deletion passed"
    )
