import { readForm } from "../../forms";
import { NextRequest, NextResponse } from "next/server";
import { origin, prefix, secure } from "../../identity";
import { request } from "../../account/data";

const uuid = /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i;

export async function POST(req: NextRequest) {
  const form = await readForm(req, origin, secure);
  if (form instanceof Response) return form;
  const token = req.cookies.get(prefix + "access")?.value;

  const action = form.get("action");
  const read = (key: string) => String(form.get(key) ?? "");
  const wid = read("workspace"), did = read("document"), cid = read("collection"), uid = read("member");
  const invalid = () => new Response(null, { status: 400 });
  if (!uuid.test(wid) || [did, cid, uid].some(id => id && !uuid.test(id))) return invalid();

  const back = new URL(read("from") === "collections" ? "/collections" : "/library", origin);
  back.searchParams.set("workspace", wid);
  function finish(error = "") {
    if (error) back.searchParams.set("error", error);
    const response = NextResponse.redirect(back, 303);
    response.headers.set("Cache-Control", "no-store");
    return response;
  }
  if (!token) return finish("expired");
  const docs = "/" + wid + "/documents";
  const groups = "/" + wid + "/collections";
  const name = read("name"), title = read("title"), visibility = read("visibility");
  let result: Response;
  try {
    switch (action) {
      case "new":
        result = await request(token, docs, "POST", { title, visibility });
        if (result.ok) back.searchParams.set("document", (await result.json()).id);
        break;
      case "collection":
        result = await request(token, groups, "POST", { name }); break;
      case "rename":
      case "remove":
        if (!cid) return invalid();
        result = action === "rename" ? await request(token, groups + "/" + cid, "PATCH", { name })
          : await request(token, groups + "/" + cid, "DELETE");
        break;
      default: {
        if (!did) return invalid();
        const doc = docs + "/" + did;
        if (action !== "delete") back.searchParams.set("document", did);
        switch (action) {
          case "title": result = await request(token, doc, "PATCH", { title }); break;
          case "visibility": result = await request(token, doc, "PATCH", { visibility }); break;
          case "delete": result = await request(token, doc, "DELETE"); break;
          case "link":
          case "unlink":
            if (!cid) return invalid();
            result = await request(token, groups + "/" + cid + "/documents/" + did, action === "link" ? "PUT" : "DELETE");
            break;
          case "grant":
          case "revoke": {
            if (!uid) return invalid();
            const path = doc + "/permissions/" + uid;
            result = action === "grant" ? await request(token, path, "PUT", { permission: read("permission") })
              : await request(token, path, "DELETE");
            break;
          }
          default: return invalid();
        }
      }
    }
    return finish(result.ok ? "" : String(result.status));
  } catch {
    return finish("unavailable");
  }
}
