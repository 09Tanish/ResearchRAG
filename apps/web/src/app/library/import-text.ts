export async function importText(file: File): Promise<string> {
  if (!file.name.toLowerCase().endsWith(".pdf")) {
    if (file.size > 48000) throw Error();
    return new TextDecoder("utf-8", {fatal:true}).decode(await file.arrayBuffer());
  }
  if (file.size > 5 * 1024 * 1024) throw Error();
  const pdf = await import("pdfjs-dist");
  pdf.GlobalWorkerOptions.workerSrc = new URL("pdfjs-dist/build/pdf.worker.min.mjs", import.meta.url).toString();
  const task = pdf.getDocument({data: await file.arrayBuffer(), stopAtErrors:true, disableFontFace:true});
  const timeout = setTimeout(() => { void task.destroy(); }, 20000);
  try {
    const doc = await task.promise;
    if (doc.numPages > 40) throw Error();
    let result = "";
    for (let i=1; i<=doc.numPages; i++) {
      const page = await doc.getPage(i);
      const content = await page.getTextContent();
      const text = content.items.map(item => "str" in item ? item.str + (item.hasEOL ? "\n" : " ") : "").join("").trim();
      page.cleanup();
      if (!text) throw Error();
      result += "[Page " + i + "]\n" + text + "\n\n";
      if (result.length > 12000) throw Error();
    }
    return result.trim();
  } finally {
    clearTimeout(timeout);
    await task.destroy();
  }
}
