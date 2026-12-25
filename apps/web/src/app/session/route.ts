import { readForm } from "../forms";
import { destination } from "./destination";
import { NextRequest, NextResponse } from "next/server";
import { auth, origin, prefix, profile, secure } from "../identity";

function redirect(path: string) {
  const response = NextResponse.redirect(new URL(path, origin), 303);
  response.headers.set("Cache-Control", "private, no-store");
  return response;
}

function cookie(response: NextResponse, name: string, value: string, maxAge: number) {
  response.cookies.set(prefix + name, value, {
    httpOnly: true, secure, sameSite: "strict", path: "/", maxAge,
  });
}

function clear(path: string) {
  const response = redirect(path);
  for (const name of ["access", "refresh"]) cookie(response, name, "", 0);
  return response;
}

async function provider(path: string, body?: object, token?: string, method = "POST") {
  return fetch(auth + path, {
    method, cache: "no-store", redirect: "error", signal: AbortSignal.timeout(12000),
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...(process.env.AUTH_API_KEY ? { apikey: process.env.AUTH_API_KEY } : {}),
    },
    body: body && JSON.stringify(body),
  });
}

export async function POST(request: NextRequest) {
  const form = await readForm(request, origin, secure);
  if (form instanceof Response) return form;

  const action = form.get("action");
  const email = String(form.get("email") ?? "").trim();
  const password = String(form.get("password") ?? "");
  const token = String(form.get("code") ?? "");
  const access = request.cookies.get(prefix + "access")?.value;
  const refresh = request.cookies.get(prefix + "refresh")?.value;
  const fail = () => redirect("/?error=invalid");
  const rotate = () => provider("/token?grant_type=refresh_token", { refresh_token: refresh });
  try {
    if (action === "logout") {
      let result = access && await provider("/logout?scope=local", undefined, access);
      if ((!result || result.status === 401) && refresh) {
        const rotated = await rotate();
        if (rotated.ok) result = await provider("/logout?scope=local", undefined, (await rotated.json()).access_token);
      }
      return clear(result && result.ok ? "/" : "/?error=logout");
    }
    if (action === "recover") {
      await provider("/recover", { email });
      return redirect("/?mode=reset");
    }
    if (action === "reset") {
      if (password.length < 12) return fail();
      const verified = await provider("/verify", { email, token, type: "recovery" });
      if (!verified.ok) return fail();
      const session = await verified.json();
      const updated = await provider("/user", { password }, session.access_token, "PUT");
      await provider("/logout?scope=global", undefined, session.access_token);
      return clear(updated.ok ? "/?reset=done" : "/?error=invalid");
    }
    let result: Response;
    switch (action) {
      case "signup":
        result = await provider("/signup", { email, password });
        return result.ok ? redirect("/?mode=verify") : fail();
      case "verify":
        result = await provider("/verify", { email, token, type: "signup" });
        break;
      case "login":
        result = await provider("/token?grant_type=password", { email, password });
        break;
      case "refresh":
        if (!refresh) return clear("/");
        result = await rotate();
        break;
      default: return fail();
    }
    if (!result.ok) return action === "refresh" ? clear("/") : fail();
    const session = await result.json();
    if (!session.access_token || !session.refresh_token || !(await profile(session.access_token)).ok) return fail();
    const response = redirect(action === "refresh" ? destination(form.get("destination")) : "/account");
    cookie(response, "access", session.access_token, session.expires_in);
    cookie(response, "refresh", session.refresh_token, 7 * 86400);
    return response;
  } catch {
    return action === "logout" ? clear("/?error=logout") : redirect("/?error=service");
  }
}
