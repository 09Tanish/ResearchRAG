# Collections and document drafts

All endpoints use Bearer authentication under
`/api/v1/workspaces/{wid}`. The server resolves membership inside the request
transaction. Mutations share the workspace lock with membership changes.
PostgreSQL row-level security filters document rows and collection links.
A collection is a workspace-wide label. Its name and description are visible
to every member, so keep sensitive information out of those fields.

| Resource | Methods | Contract |
|---|---|---|
| /collections | GET, POST | List or create with name and optional description |
| /collections/{cid} | GET, PATCH, DELETE | Read, rename with optional description, or remove |
| /documents | GET, POST | List or create with title and optional visibility |
| /documents/{did} | GET, PATCH, DELETE | Read, change title or visibility, or soft-delete |
| /collections/{cid}/documents/{did} | PUT, DELETE | Assign or unassign without changing access |
| /documents/{did}/permissions | GET | List explicit grants for a creator-managed draft |
| /documents/{did}/permissions/{uid} | PUT, DELETE | Set permission to read or edit, or revoke |

Creation returns 201. Reads and metadata patches return 200. Link, grant and
delete operations return 204. The API returns 404 for inaccessible records
and unknown IDs, 403 for forbidden operations on visible resources, 409 for
incompatible sharing choices and 422 for malformed input. Workspace ownership
does not override document privacy.

List endpoints return items and next_cursor. Reuse next_cursor as cursor with
the same filters. Pages use ascending UUID order and limit 1–100 (default 25).
The q filter matches a literal case-insensitive substring of name or title.
Documents additionally support collection_id, visibility and created_by.
Every page rechecks current access. A cursor grants no access on its own.

## Authorization

- Active members can read workspace drafts. Private drafts are visible only
  to the creator. Restricted drafts require creator status or a direct grant.
- Editors, admins and owners can manage shared collections and create drafts.
  Removing a collection removes assignments only.
- Only the creator with a writing role may change visibility, manage grants,
  organize a draft or delete it. An edit grant permits title changes only.
  A viewer can never edit, including after demotion from a writing role.
- Changing visibility clears grants. Removing membership clears grants for
  that user. Revocation applies to the next request. Previously rendered text
  stays visible until the browser navigates or reloads.
- Deleted drafts remain stored for retention and are excluded from library
  queries. This milestone provides no permanent purge or restore endpoint.

Revision 0008 checks direct grants at the database boundary. Revision 0009
records the recipient of explicit grant changes alongside actor, document,
action and timestamp. Historical records can have a null recipient.
Audit events commit in the same transaction as the corresponding change.
