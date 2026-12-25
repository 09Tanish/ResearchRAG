const limit = 16 * 1024;

export async function readForm(req: Request, origin: string, secure: boolean) {
  if (process.env.NODE_ENV === "production" && !secure) {
    return new Response(null, { status: 503 });
  }
  const media = req.headers.get("content-type")?.split(";")[0].trim().toLowerCase();
  if (req.headers.get("origin") !== origin || media !== "application/x-www-form-urlencoded") {
    return new Response(null, { status: 403 });
  }
  const length = req.headers.get("content-length") ?? "0";
  if (!/^\d+$/.test(length)) return new Response(null, { status: 400 });
  if (Number(length) > limit) return new Response(null, { status: 413 });

  const reader = req.body?.getReader();
  const bytes = new Uint8Array(limit);
  let offset = 0;
  while (reader) {
    const { done, value } = await reader.read();
    if (done) break;
    if (offset + value.length > limit) {
      await reader.cancel();
      return new Response(null, { status: 413 });
    }
    bytes.set(value, offset);
    offset += value.length;
  }
  return new URLSearchParams(new TextDecoder().decode(bytes.subarray(0, offset)));
}
