import { Evidence } from "./evidence";
import { workspaceContext } from "../context";
import { Shell } from "../../components/shell";
import { request, type Member } from "../account/data";
export const metadata = { title: "Document library" };

type Collection = { id: string; name: string };
type Draft = {
  id: string; title: string; visibility: string; created_by: string;
  can_edit: boolean; can_manage: boolean; collection_ids: string[];
};
type Page<T> = { items: T[]; next_cursor: string | null };
type Grant = { user_id: string; permission: string };
type Query = { workspace?: string; document?: string; q?: string; visibility?: string;
  collection_id?: string; cursor?: string; groups?: string; error?: string };
const post = { method: "post", action: "/library/manage" };
const modes = ["private", "restricted", "workspace"].map(v => <option key={v}>{v}</option>);
const uuid = /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i;

export default async function Library({ searchParams }: {searchParams: Promise<Query>}) {
  const params = await searchParams;
  const auth = await workspaceContext(params.workspace);
  if (!("context" in auth)) return auth;
  const {context,token,renew} = auth;
  const space = context.active;
  const did = params.document;
  if (!space || (did && !uuid.test(did))) return <Shell section="library" context={context}><h1>Library unavailable</h1><a href="/account">Workspaces</a></Shell>;
  const wid = space.id;
  const root = "/" + wid;
  const base = "/library?workspace=" + wid;
  const filter = new URLSearchParams();
  for (const key of ["q", "visibility", "collection_id", "cursor"] as const) {
    if (params[key]) filter.set(key, params[key]);
  }
  const groups = new URLSearchParams();
  if (params.groups) groups.set("cursor", params.groups);
  const [collections, documents, detail] = await Promise.all([
    request(token, root + "/collections?" + groups),
    request(token, root + "/documents?" + filter),
    did ? request(token, root + "/documents/" + did) : null,
  ]);
  if ([collections, documents, detail].some(r => r?.status === 401)) return renew();
  if (!collections.ok || !documents.ok || (detail && !detail.ok)) {
    return <Shell context={context} section="library"><h1>Library item unavailable</h1><a href={base}>Go back</a></Shell>;
  }

  const writer = space.role !== "viewer";
  const folders: Page<Collection> = await collections.json();
  const drafts: Page<Draft> = await documents.json();
  const doc: Draft | null = detail && await detail.json();
  let members: Member[] = [], grants: Grant[] = [];
  if (doc?.can_manage && doc.visibility === "restricted") {
    const [people, access] = await Promise.all([
      request(token, root + "/members"), request(token, root + "/documents/" + doc.id + "/permissions"),
    ]);
    if (!people.ok || !access.ok) return <Shell context={context} section="library"><h1>Access unavailable</h1><a href={base}>Go back</a></Shell>;
    members = await people.json();
    grants = await access.json();
  }
  const scope = <input type="hidden" name="workspace" value={wid} />;
  const target = <>{scope}<input type="hidden" name="document" value={doc?.id} /></>;
  if (drafts.next_cursor) filter.set("cursor", drafts.next_cursor);
  return <Shell context={context} section="library">
    <section>
      <small>{doc ? "Document details" : "Knowledge base"}</small>
      <h1>Document library</h1>
      {!doc && <Evidence key={wid} workspace={wid}/> }
      {params.error && <p role="alert">Change could not be confirmed. Check access and refresh before retrying.</p>}
      <div className="spaces">
        <aside className="panel">
          <h2>Collections</h2>
          <a href={base}>All documents</a>
          {folders.items.map(c => <div key={c.id}>
            <a href={base + "&collection_id=" + c.id}>{c.name}</a>
            {writer && <details><summary>Manage collection</summary>
              <form {...post}>{scope}<input type="hidden" name="collection" value={c.id} />
                <input aria-label="Collection name" name="name" defaultValue={c.name} required maxLength={100} />
                <button name="action" value="rename">Rename</button>
                <button name="action" value="remove">Remove collection</button>
              </form>
              <p>Removing a collection keeps its documents.</p>
            </details>}
          </div>)}
          {folders.next_cursor && <a href={base + "&groups=" + folders.next_cursor + (doc ? "&document=" + doc.id : "")}>More collections →</a>}
          {writer && <form {...post}>{scope}
            <label>New collection<input name="name" required maxLength={100} /></label>
            <button name="action" value="collection">Create collection</button>
          </form>}
        </aside>
        {doc ? <div className="panel">
          <small>Draft · {doc.visibility}</small><h2>{doc.title}</h2>
          {doc.can_edit && <Evidence key={wid+doc.id} workspace={wid} documentId={doc.id}/> }
          {doc.can_edit && <form {...post}>{target}
            <label>Document title<input name="title" defaultValue={doc.title} required maxLength={250}/></label>
            <button name="action" value="title">Save title</button>
          </form>}
          {doc.can_manage && <>
            <h3>Access</h3>
            <p>Changing visibility clears individual grants. Workspace visibility shares with all active members.</p>
            <form {...post}>{target}
              <select aria-label="Visibility" name="visibility" defaultValue={doc.visibility}>{modes}</select>
              <button name="action" value="visibility">Save visibility</button>
            </form>
            {members.filter(m => m.user_id !== doc.created_by).map(m => {
              const grant = grants.find(g => g.user_id === m.user_id);
              return <article key={m.user_id}>
                <strong>{m.display_name}</strong> · {m.role}<code>{m.user_id}</code>
                <form {...post}>{target}<input type="hidden" name="member" value={m.user_id} />
                  <select name="permission" aria-label="Permission" defaultValue={grant?.permission ?? "read"}>
                    <option>read</option>{m.role !== "viewer" && <option>edit</option>}
                  </select>
                  <button name="action" value="grant">{grant ? "Update grant" : "Grant access"}</button>
                  {grant && <button name="action" value="revoke">Revoke</button>}
                </form>
              </article>;
            })}
            <h3>Organize</h3>
            {folders.items.map(c => {
              const linked = doc.collection_ids.includes(c.id);
              return <form key={c.id} {...post}>{target}<input type="hidden" name="collection" value={c.id} />
                {c.name}<button name="action" value={linked ? "unlink" : "link"}>{linked ? "Unassign" : "Assign"}</button>
              </form>;
            })}
            <details><summary>Delete document</summary>
              <form {...post}>{target}<button name="action" value="delete">Confirm deletion</button></form>
            </details>
          </>}
        </div> : <div className="panel">
          {writer && <form {...post}>{scope}
            <label>New draft<input id="draft" name="title" maxLength={250} required /></label>
            <select name="visibility" aria-label="Draft visibility">{modes}</select>
            <button name="action" value="new">Create draft</button>
          </form>}
          <form method="get">{scope}
            {params.collection_id && <input type="hidden" name="collection_id" value={params.collection_id}/>}
            <label>Search titles<input name="q" defaultValue={params.q} maxLength={250}/></label>
            <select name="visibility" aria-label="Filter visibility" defaultValue={params.visibility}>
              <option value="">All visibility</option>{modes}
            </select>
            <button>Filter</button>
          </form>
          {drafts.items.length === 0 && <p>No visible documents match this view. Try another filter or collection.</p>}
          {drafts.items.map(d => <article key={d.id}><a href={base + "&document=" + d.id}>{d.title}</a> · {d.visibility}</article>)}
          {drafts.next_cursor && <a href={base + "&" + filter}>Next documents →</a>}
        </div>}
      </div>
    </section>
    <footer>Drafts contain metadata only.</footer>
  </Shell>;
}
