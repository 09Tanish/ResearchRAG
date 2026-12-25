import { workspaceContext } from "../context";
import { Shell } from "../../components/shell";
import { request, type Member } from "./data";
export const metadata = { title: "Workspace settings" };

function roles(owner: boolean, current = "viewer") {
  return <select name="role" aria-label="Role" defaultValue={current}>
    <option value="viewer">Viewer</option>
    <option value="editor">Editor</option>
    {owner && <option value="admin">Admin</option>}
  </select>;
}

const post = { method: "post", action: "/account/manage" };

export default async function Account({ searchParams }: {
  searchParams: Promise<{ workspace?: string; error?: string }>;
}) {
  const query = await searchParams;
  const auth = await workspaceContext(query.workspace);
  if (!("context" in auth)) return auth;
  const { context, token, renew } = auth;
  const { user, spaces, active } = context;
  const owner = active?.role === "owner";
  const manage = owner || active?.role === "admin";
  const members = active && await request(token, "/" + active.id + "/members");
  if (members?.status === 401) return renew();
  const people: Member[] = members?.ok ? await members.json() : [];
  const scope = <input type="hidden" name="workspace" value={active?.id} />;
  return <Shell section="account" context={context}>
    <section>
      <small>Workspace settings</small>
      <h1>Workspaces</h1>
      <p>Your member ID <code>{user.id}</code></p>
      {query.error && <p role="alert">{query.error === "409" ? "Already a member." : "Change not saved. Check your permissions and input, then retry."}</p>}
      <div className="spaces">
        <aside className="panel">
          <h2>My workspaces</h2>
          {spaces.map(w => <a key={w.id} href={"/account?workspace=" + w.id} aria-current={active?.id === w.id ? "page" : undefined}>{w.name}</a>)}
          <form {...post}>
            <label>New workspace<input name="name" maxLength={100} required /></label>
            <button name="action" value="create">Create workspace</button>
          </form>
        </aside>
        {!active || !members?.ok ? <div className="panel">
          {query.workspace || active ? "Workspace unavailable." : <><h2>Create your first workspace</h2><p>Give your project a name to start organizing drafts and inviting members.</p></>}
        </div> : <div className="panel">
          <small>{active.role}</small>
          <h2>{active.name}</h2>
          <a href={"/library?workspace=" + active.id}>Open document library →</a>
          {manage && <form {...post}>{scope}
            <label>Workspace name<input name="name" defaultValue={active.name} required maxLength={100} /></label>
            <button name="action" value="rename">Rename</button>
          </form>}
          <h3>Members</h3>
          {people.map(person => <article key={person.user_id}>
            <strong>{person.display_name}</strong> · {person.role}
            <code>{person.user_id}</code>
            {manage && person.role !== "owner" && (owner || person.role !== "admin") &&
              <form {...post}>{scope}<input type="hidden" name="user_id" value={person.user_id} />
                {roles(owner, person.role)}
                <button name="action" value="change">Save role</button>
                <button name="action" value="remove">Remove</button>
              </form>}
          </article>)}
          {manage && <form {...post}>{scope}
            <label>Existing member ID<input name="user_id" required /></label>
            {roles(owner)}
            <button name="action" value="add">Add member</button>
          </form>}
          {owner && <details><summary>Delete workspace</summary>
            <form {...post}>{scope}
              <label><input type="checkbox" name="confirm" value="yes" required /> Remove access for everyone</label>
              <button name="action" value="delete">Confirm deletion</button>
            </form>
          </details>}
        </div>}
      </div>
    </section>
  </Shell>;
}
