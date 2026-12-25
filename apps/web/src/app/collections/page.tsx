import { FolderOpen } from "lucide-react";
import { workspaceContext } from "../context";
import { request } from "../account/data";
import { Shell } from "../../components/shell";

export const metadata = {title: "Collections"};

export default async function Collections({searchParams}: {searchParams: Promise<{workspace?:string; cursor?:string; error?:string}>}) {
  const query = await searchParams;
  const auth = await workspaceContext(query.workspace);
  if (!("context" in auth)) return auth;
  const {context,token,renew} = auth;
  const space = context.active;
  if (!space) return <Shell section="collections" context={context}><h1>Workspace unavailable</h1><a href="/account">Workspaces</a></Shell>;
  const result = await request(token, "/" + space.id + "/collections" + (query.cursor ? "?cursor="+encodeURIComponent(query.cursor) : ""));
  if (result.status === 401) return renew();
  if (!result.ok) throw new Error("Collections unavailable");
  const data: {items: {name:string;id:string;description:string|null}[];next_cursor:string|null} = await result.json();
  const writer = space.role !== "viewer";
  const scope = <><input type="hidden" name="workspace" value={space.id}/><input type="hidden" name="from" value="collections"/></>;
  return <Shell section="collections" context={context}>
    <small>Knowledge base</small><h1>Collections</h1>
    <p>Collection names are visible to the whole workspace. Each document keeps its own permissions.</p>
    {query.error && <p role="alert">Couldn’t save the collection. Check your permissions and try again.</p>}
    <div className="spaces">
      {writer && <form className="panel" method="post" action="/library/manage">{scope}
        <label>New collection<input name="name" required maxLength={100}/></label>
        <button name="action" value="collection">Create collection</button>
      </form>}
      <section className="panel grow">
        <h2>All collections</h2>
        {!data.items.length && <p>No collections yet.</p>}
        {data.items.map(item => <article key={item.id}>
          <a className="inline-flex items-center gap-2" href={"/library?workspace="+space.id+"&collection_id="+item.id}><FolderOpen size={17}/>{item.name}</a>
          {item.description && <p>{item.description}</p>}
          {writer && <details><summary>Manage collection</summary>
            <form method="post" action="/library/manage">{scope}<input type="hidden" name="collection" value={item.id}/>
              <label>Collection name<input required maxLength={100} name="name" defaultValue={item.name}/></label>
              <button name="action" value="rename">Rename</button>
              <button name="action" value="remove">Remove collection</button>
            </form>
          </details>}
        </article>)}
        {data.next_cursor && <a href={"?workspace="+space.id+"&cursor="+data.next_cursor}>Next collections →</a>}
      </section>
    </div>
  </Shell>;
}
