import { workspaceContext } from "../context";
import { Shell } from "../../components/shell";
import { Button } from "../../components/ui/button";

export const metadata = {title: "Profile"};
export default async function Profile({searchParams}: {searchParams: Promise<{workspace?:string; status?:string}>}) {
  const query = await searchParams;
  const auth = await workspaceContext(query.workspace);
  if (!("context" in auth)) return auth;
  const {context} = auth;
  const {user,active} = context;
  return <Shell section="profile" context={context}>
    <small>Personal settings</small><h1>Profile</h1>
    <form method="post" action="/profile/update" className="panel max-w-xl">
      <h2>Account details</h2>
      {query.status === "saved" && <p role="status">Display name saved.</p>}
      {query.status === "failed" && <p role="alert">Couldn’t update your profile. Refresh and try again.</p>}
      <input type="hidden" name="workspace" value={active?.id ?? ""}/>
      <label>Display name<input name="display_name" defaultValue={user.display_name} minLength={1} maxLength={80} required autoComplete="name"/></label>
      <p>Share this member ID with a workspace administrator to join a workspace.<code>{user.id}</code></p>
      <Button className="justify-self-start">Save changes</Button>
    </form>
  </Shell>;
}
