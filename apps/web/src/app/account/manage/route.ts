import { readForm } from "../../forms";
import { NextRequest, NextResponse } from "next/server";
import { origin, prefix, secure } from "../../identity";
import { request } from "../data";

const uuid = /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i;

function back(id = "", error = "") {
  const url = new URL("/account", origin);
  if (id) url.searchParams.set("workspace", id);
  if (error) url.searchParams.set("error", error);
  const response = NextResponse.redirect(url, 303);
  response.headers.set("Cache-Control", "no-store");
  return response;
}

export async function POST(req: NextRequest) {
  const form = await readForm(req, origin, secure);
  if (form instanceof Response) return form;
  const token = req.cookies.get(prefix + "access")?.value;
  if (!token) return back("", "expired");

  const action = form.get("action");
  const id = String(form.get("workspace"));
  const user = String(form.get("user_id")).trim();
  const name = form.get("name");
  const role = form.get("role");
  if (action !== "create" && !uuid.test(id)) return back("", "invalid");
  const path = "/" + id;
  let result: Response;
  try {
    switch (action) {
      case "create": result = await request(token, "", "POST", { name }); break;
      case "rename": result = await request(token, path, "PATCH", { name }); break;
      case "delete":
        if (form.get("confirm") !== "yes") return back(id, "invalid");
        result = await request(token, path, "DELETE"); break;
      case "add":
        result = await request(token, path + "/members", "POST", { user_id: user, role }); break;
      case "change":
      case "remove":
        if (!uuid.test(user)) return back(id, "invalid");
        result = await request(token, path + "/members/" + user, action === "remove" ? "DELETE" : "PATCH", { role });
        break;
      default: return back("", "invalid");
    }
    if (!result.ok) return back(action === "create" ? "" : id, String(result.status));
    if (action === "create") return back((await result.json()).id);
    return back(action === "delete" ? "" : id);
  } catch {
    return back("", "unavailable");
  }
}
