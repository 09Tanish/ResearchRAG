import { ArrowRight, Files, FolderOpen, FileText, Users, Plus } from "lucide-react";
import { workspaceContext } from "../context";
import { request } from "../account/data";
import { Shell } from "../../components/shell";
import { Button } from "../../components/ui/button";

export const metadata = {title: "Dashboard"};
type Overview = {
  documents: number; collections: number; members: number;
  recent: {id: string; title: string; created_at: string; visibility: string}[];
};

export default async function Dashboard({searchParams}: {searchParams: Promise<{workspace?:string}>}) {
  const auth = await workspaceContext((await searchParams).workspace);
  if (!("context" in auth)) return auth;
  const {context, token, renew} = auth;
  const space = context.active;
  if (!space) return <Shell section="dashboard" context={context}><h1>Choose a workspace</h1><a href="/account">Workspace settings</a></Shell>;
  const result = await request(token, "/" + space.id + "/overview");
  if (result.status === 401) return renew();
  if (!result.ok) throw new Error("Overview unavailable");
  const data: Overview = await result.json();
  const query = "?workspace=" + space.id;
  const metrics = [
    ["Documents", data.documents, Files, "/library"],
    ["Collections", data.collections, FolderOpen, "/collections"],
    ["Members", data.members, Users, "/account"],
  ] as const;
  return <Shell section="dashboard" context={context}>
    <small>Workspace overview</small>
    <div className="page-heading">
      <h1>Dashboard</h1>
      {space.role !== "viewer" && <Button asChild><a href={"/library"+query+"#draft"}><Plus size={17}/>New draft</a></Button>}
    </div>
    <div className="metrics">
      {metrics.map(([label, count, Icon, href]) => <a key={label} className="metric" href={href+query}>
        <span className="tile"><Icon size={20}/></span>
        <span>{label}<strong>{count}</strong></span><ArrowRight size={16}/>
      </a>)}
    </div>
    <section className="panel recent">
      <div className="page-heading"><h2>Recently created</h2><a href={"/library"+query}>View library →</a></div>
      {data.recent.length === 0 && <div className="empty">
        <span className="tile"><Files /></span><h3>No documents yet</h3>
        <p>{space.role === "viewer" ? "Drafts shared with you will appear here." : "Create your first draft in the document library."}</p>
      </div>}
      {data.recent.map(doc => <a key={doc.id} className="record" href={"/library"+query+"&document="+doc.id}>
        <FileText size={19}/><strong>{doc.title}</strong><span className="badge">{doc.visibility}</span>
        <time dateTime={doc.created_at}>{new Date(doc.created_at).toLocaleDateString("en-US",{month:"short",day:"numeric",year:"numeric",timeZone:"UTC"})}</time>
      </a>)}
    </section>
  </Shell>;
}
