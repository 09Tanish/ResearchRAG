// @vitest-environment node
import { expect, test } from "vitest";
import { readForm } from "../src/app/forms";

const origin = "https://app.example";
function submit(body: string, headers: Record<string, string> = {}) {
  return readForm(new Request(origin, {
    method: "POST", body,
    headers: { origin, "content-type": "application/x-www-form-urlencoded; charset=UTF-8", ...headers },
  }), origin, true);
}

test("accepts same-origin forms with encoded values", async () => {
  const form = await submit("name=A%2BB+C");
  expect(form instanceof URLSearchParams && form.get("name")).toBe("A+B C");
});

test.each([
  [{ origin: "https://other.example" }, 403],
  [{ "content-type": "application/x-www-form-urlencoded-fake" }, 403],
  [{ "content-length": "16385" }, 413],
] as const)("rejects invalid headers %o", async (headers, status) => {
  expect(await submit("", headers)).toMatchObject({ status });
});

test("counts bytes when the length is missing", async () => {
  expect(await submit("é".repeat(8193))).toMatchObject({ status: 413 });
});
