import { NextRequest, NextResponse } from "next/server";
import { request } from "../../account/data";
import { readForm } from "../../forms";
import { origin, prefix, secure } from "../../identity";

const uuid = /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i;
export async function POST(req: NextRequest) {
  const form = await readForm(req, origin, secure, 128 * 1024);
  if (form instanceof Response) return form;
  const token = req.cookies.get(prefix + "access")?.value;
  const wid = form.get("workspace") ?? "";
  const did = form.get("document");
  if (!token || !uuid.test(wid) || (did !== null && !uuid.test(did)))
    return new Response(null, {status: 403});
  try {
    const result = did
      ? await request(token, "/" + wid + "/documents/" + did + "/content", "PUT", {content: form.get("text")})
      : await request(token, "/" + wid + "/ask", "POST", {question: form.get("text")});
    if (!result.ok) return new Response(null, {status:result.status});
    return NextResponse.json(await result.json(), {headers:{"Cache-Control":"private, no-store"}});
  } catch {
    return new Response(null, {status:503});
  }
}
