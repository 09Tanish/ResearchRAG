import "server-only";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import type { Context } from "../components/shell";
import { prefix, profile } from "./identity";
import { request, type Workspace } from "./account/data";
import Renew from "./account/renew";

export async function workspaceContext(id?: string) {
  const jar = await cookies();
  function renew() {
    if (jar.has(prefix + "refresh")) return <Renew />;
    redirect("/");
  }
  const token = jar.get(prefix + "access")?.value;
  if (!token) return renew();
  const [response, list] = await Promise.all([profile(token), request(token)]);
  if (response.status === 401 || list.status === 401) return renew();
  if (!response.ok || !list.ok) throw new Error("Account unavailable");
  const spaces: Workspace[] = await list.json();
  const active = id ? spaces.find(w => w.id === id) : spaces[0];
  const context: Context = { user: await response.json(), spaces, active };
  return { token, context, renew };
}
