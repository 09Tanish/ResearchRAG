import { api } from "../identity";

export type Role = "owner" | "admin" | "editor" | "viewer";
export type Workspace = { id: string; name: string; role: Role };
export type Member = { user_id: string; display_name: string; role: Role };

export function request(token: string, path = "", method = "GET", body?: object) {
  return fetch(api + "/api/v1/workspaces" + path, {
    method, cache: "no-store", redirect: "error", signal: AbortSignal.timeout(8000),
    headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
    body: body && JSON.stringify(body),
  });
}
