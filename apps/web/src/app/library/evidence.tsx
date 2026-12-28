"use client";

import { importText } from "./import-text";
import { useState, useSyncExternalStore } from "react";

const subscribe = () => () => {};
type Hit = {document_id:string; title:string; revision:number; position:number; content:string};
export function Evidence({workspace, documentId}:{workspace:string; documentId?:string}) {
  const ready = useSyncExternalStore(subscribe, () => true, () => false);
  const [text,setText] = useState("");
  const [message,setMessage] = useState("");
  const [busy,setBusy] = useState(false);
  const [hits,setHits] = useState<Hit[]>([]);
  return <section className="panel evidence">
    <h2>{documentId ? "Index document text" : "Ask this workspace"}</h2>
    <form onSubmit={async event=>{
      event.preventDefault();
      setBusy(true); setHits([]); setMessage("");
      const body = new URLSearchParams({workspace,text});
      if (documentId) body.set("document",documentId);
      try {
        const response = await fetch("/library/evidence",{method:"POST",body,redirect:"error"});
        if (!response.ok) throw Error();
        const data = await response.json();
        setHits(data.citations ?? []);
        setMessage(documentId ? "Indexed revision " + data.revision + ". Earlier citations remain available." : data.answer);
      } catch {
        setMessage("Could not confirm the result. Check access, text length and connectivity.");
      } finally {setBusy(false);}
    }}>
      {documentId && <label>Import PDF, plain text or Markdown
        <input type="file" accept=".txt,.md,.pdf" disabled={!ready || busy} onChange={async e=>{
          const file=e.target.files?.[0];
          if (!file) return;
          setText(""); setMessage(""); setBusy(true);
          try {
            const value=await importText(file);
            if(value.length>12000 || value.includes("\0")) throw Error();
            setText(value);
          } catch {setMessage("Choose UTF-8 text or a searchable PDF up to 5 MB and 40 pages. Text must fit 12,000 characters.");} finally {setBusy(false);}
        }}/>
      </label>}
      <label>{documentId ? "New revision (up to 12,000 characters)" : "Question"}
        <textarea required disabled={!ready || busy} rows={documentId ? 6 : 2} maxLength={documentId ? 12000 : 400}
          value={text} onChange={e=>setText(e.target.value)} />
      </label>
      <button disabled={busy || !text.trim()}>{busy ? "Working…" : documentId ? "Index revision" : "Find evidence"}</button>
    </form>
    <p role="status">{message}</p>
    {hits.map((hit,i)=><details key={hit.document_id+":"+hit.position}>
      <summary>[{i+1}] {hit.title} · Revision {hit.revision}, passage {hit.position+1}</summary>
      <blockquote>{hit.content}</blockquote>
      <a href={"/library?workspace="+workspace+"&document="+hit.document_id}>Open document</a>
    </details>)}
  </section>;
}
