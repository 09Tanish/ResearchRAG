import { readForm } from "../../forms";
import { NextRequest, NextResponse } from "next/server";
import { api, origin, prefix, secure } from "../../identity";

export async function POST(req: NextRequest) {
  const form = await readForm(req, origin, secure);
  if (form instanceof Response) return form;

  const url = new URL("/profile", origin);
  const workspace = form.get("workspace");
  if (typeof workspace === "string" && workspace) url.searchParams.set("workspace", workspace);
  const token = req.cookies.get(prefix + "access")?.value;
  const result = token && await fetch(api + "/api/v1/me", {
    method: "PATCH", cache: "no-store", redirect: "error", signal: AbortSignal.timeout(6000),
    headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
    body: JSON.stringify({display_name: form.get("display_name")}),
  }).catch(() => null);
  url.searchParams.set("status", result && result.ok ? "saved" : "failed");
  return NextResponse.redirect(url, 303);
}
