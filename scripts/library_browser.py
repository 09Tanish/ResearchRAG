"""Use independent GoTrue sessions against the development stack."""

import shutil

from playwright.sync_api import expect, sync_playwright
from browser_account import register

with sync_playwright() as driver:
    browser = driver.chromium.launch(executable_path=shutil.which("chromium"))
    owner = register(browser)
    guest = register(browser)
    uid = guest.locator("p code").inner_text()
    owner.get_by_label("New workspace").fill("Research")
    owner.locator("button[value=create]").click()
    owner.get_by_label("Existing member ID").fill(uid)
    owner.locator("select[name=role]").select_option("editor")
    owner.locator("button[value=add]").click()
    owner.get_by_text("Open document library", exact=False).click()
    library = owner.url
    owner.get_by_label("New collection").fill("Reports")
    owner.locator("button[value=collection]").click()
    owner.get_by_label("New draft").fill("Confidential")
    owner.locator("button[value=new]").click()
    owner.locator("button[value=link]").click()
    detail = owner.url
    expect(owner.locator("button[value=unlink]")).to_be_visible()
    guest.goto(library)
    guest.get_by_text("Reports", exact=True).click()
    expect(guest.get_by_text("Confidential")).to_have_count(0)
    guest.goto(detail)
    expect(guest.get_by_text("Library item unavailable")).to_be_visible()
    owner.get_by_label("Visibility", exact=True).select_option("restricted")
    owner.locator("button[value=visibility]").click()
    owner.get_by_label("Permission").select_option("edit")
    owner.locator("button[value=grant]").click()
    expect(owner.locator("button[value=revoke]")).to_be_visible()
    guest.reload()
    guest.get_by_label("Document title").fill("Revised")
    guest.locator("button[value=title]").click()
    expect(guest.get_by_role("heading", name="Revised")).to_be_visible()
    expect(guest.locator("button[value=visibility]")).to_have_count(0)
    owner.locator("button[value=revoke]").click()
    guest.get_by_label("Document title").fill("Stale")
    guest.locator("button[value=title]").click()
    expect(guest.get_by_text("Library item unavailable")).to_be_visible()
    owner.reload()
    expect(owner.get_by_role("heading", name="Revised")).to_be_visible()
    owner.locator("button[value=unlink]").click()
    owner.get_by_text("Delete document", exact=True).click()
    owner.locator("button[value=delete]").click()
    expect(owner.get_by_text("No visible documents", exact=False)).to_be_visible()
    owner.get_by_text("Manage collection").click()
    owner.locator("button[value=remove]").click()
    expect(owner.get_by_text("Reports", exact=True)).to_have_count(0)
    for page in (owner, guest):
        page.goto("http://localhost:3000/account")
        page.locator("button[value=logout]").click()
    browser.close()
    print("Library sharing, collection filtering, revocation and deletion passed")
