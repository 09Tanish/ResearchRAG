import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { Shell, type Context } from "../src/components/shell";

const user = { id: "member", display_name: "Ada" };

function render(context: Context) {
  return renderToStaticMarkup(
    <Shell section="library" context={context}><h1>Document library</h1></Shell>
  );
}

test("navigation targets the active workspace and uses a plain GET switch", () => {
  const spaces: Context["spaces"] = [
    { id: "first", name: "Field notes", role: "viewer" },
    { id: "second", name: "Lab", role: "editor" },
  ];
  const html = render({ user, spaces, active: spaces[1] });
  for (const page of ["dashboard", "library", "collections", "account", "profile"]) {
    expect(html).toContain('href="/' + page + '?workspace=second"');
  }
  expect(html).not.toContain("?workspace=first");
  expect(html).toContain('action="/library"');
  expect(html).toContain('aria-current="page"');
  expect(html).toContain('href="#content"');
});

test("no selected workspace exposes only profile and workspace settings", () => {
  const html = render({ user, spaces: [] });
  expect(html).toContain('href="/account"');
  expect(html).toContain('href="/profile"');
  expect(html).not.toContain('href="/library');
  expect(html).not.toContain('href="/dashboard');
});

test("refresh preserves workspace scope and rejects external destinations", async () => {
  const { destination } = await import("../src/app/session/destination");
  const path = "/library?workspace=team&document=draft";
  expect(destination(path)).toBe(path);
  for (const value of ["//example.com", "https://example.com", "/account/../session", "/session", null]) {
    expect(destination(value)).toBe("/account");
  }
});
