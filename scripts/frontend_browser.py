"""Run against local Compose. Creates an isolated user and two workspaces."""

import shutil
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from browser_account import origin, register
from playwright.sync_api import expect, sync_playwright

axe = Path(__file__).resolve().parents[1] / "apps/web/node_modules/axe-core/axe.min.js"
failures = []


def audit(page, label):
    page.add_script_tag(path=str(axe))
    violations = page.evaluate("""async () => {
      const report = await axe.run(document, {runOnly: {type:'tag',
        values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}});
      return report.violations.map(v => [v.id,v.nodes.map(n => n.target)]);
    }""")
    if violations:
        failures.append((label, violations))
    for width in (320, 390, 768, 1024, 1440):
        page.set_viewport_size({"width": width, "height": 850})
        if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
            failures.append((label, width, "horizontal overflow"))
    print("Checked", label, violations, flush=True)


with sync_playwright() as driver:
    browser = driver.chromium.launch(executable_path=shutil.which("chromium"))
    public = browser.new_page()
    public.goto(origin)
    public.locator("input[name=email]").wait_for()
    audit(public, "sign in")
    public.close()
    page = register(browser)
    page.locator("button[value=create]").wait_for()
    audit(page, "empty workspace")
    spaces = {}
    for name in ("Field notes", "Biology"):
        page.get_by_label("New workspace").fill(name)
        page.locator("button[value=create]").click()
        expect(page.locator(".panel h2").last).to_have_text(name)
        spaces[name] = parse_qs(urlparse(page.url).query)["workspace"][0]
    audit(page, "workspace settings")
    page.get_by_role("link", name="Collections", exact=True).click()
    page.get_by_label("New collection").fill("Lab notes")
    page.locator("button[value=collection]").click()
    expect(page.get_by_text("Lab notes", exact=True)).to_be_visible()
    audit(page, "collections")
    page.get_by_role("link", name="Documents", exact=True).click()
    page.get_by_label("New draft").fill("Microscope observations")
    page.locator("button[value=new]").click()
    expect(page.get_by_role("heading", name="Microscope observations")).to_be_visible()
    audit(page, "draft")
    detail = page.url
    page.context.clear_cookies(name="rr-access")
    page.reload()
    expect(page.get_by_role("heading", name="Microscope observations")).to_be_visible()
    assert page.url == detail
    page.locator("#workspace").select_option(label="Field notes")
    page.get_by_role("button", name="Switch workspace").click()
    expect(page.locator(".top > span")).to_have_text("Field notes")
    assert parse_qs(urlparse(page.url).query) == {"workspace": [spaces["Field notes"]]}
    expect(page.get_by_text("Microscope observations")).to_have_count(0)
    expect(page.get_by_text("Lab notes", exact=True)).to_have_count(0)
    audit(page, "library")
    page.get_by_role("link", name="Dashboard", exact=True).click()
    expect(page.locator(".metric strong")).to_have_text(["0", "0", "1"])
    page.set_viewport_size({"width": 390, "height": 844})
    menu = page.get_by_role("button", name="Navigation")
    menu.focus()
    page.keyboard.press("Enter")
    expect(menu).to_have_attribute("aria-expanded", "true")
    page.keyboard.press("Tab")
    expect(page.locator("#workspace")).to_be_focused()
    page.keyboard.press("Escape")
    expect(menu).to_be_focused()
    menu.click()
    page.locator("#workspace").select_option(label="Biology")
    page.get_by_role("button", name="Switch workspace").click()
    expect(page.locator(".metric strong")).to_have_text(["1", "1", "1"])
    expect(page.get_by_text("Microscope observations")).to_be_visible()
    page.get_by_role("button", name="Toggle light and dark theme").click()
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    expect(page.locator(".metric strong")).to_have_text(["1", "1", "1"])
    audit(page, "dashboard dark")
    page.get_by_role("button", name="Toggle light and dark theme").click()
    audit(page, "dashboard light")
    page.get_by_role("link", name="Profile", exact=True).click()
    page.get_by_label("Display name").fill("Research team")
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_text("Display name saved.")).to_be_visible()
    expect(page.get_by_label("Display name")).to_have_value("Research team")
    audit(page, "profile")
    page.locator("button[value=logout]").click()
    browser.close()
    assert not failures, failures
    print("Responsive, keyboard, accessibility, theme and workspace checks passed")
