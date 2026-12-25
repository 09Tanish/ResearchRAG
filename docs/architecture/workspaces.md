# Workspace management

The account page selects a workspace through the workspace query parameter.
A full navigation fetches uncached summaries and the selected member list.
The server accepts only an ID from that user's current list for rendering.
A stale or inaccessible selection shows an unavailable message. Already rendered
content remains visible until navigation or reload. The next API request checks
current membership even when the token is still valid.

## API

Use Bearer authentication under /api/v1/workspaces. Names are trimmed and
must contain 1–100 characters. The API assigns immutable UUID-based slugs.
Member IDs are internal profile UUIDs. A user receives one on first sign-in.

| Method and relative path | Request | Success |
|---|---|---|
| GET / | — | 200 active workspace summaries |
| POST / | name | 201 new workspace with owner role |
| GET /{wid} | — | 200 id, name, slug, role |
| PATCH /{wid} | name | 200 updated summary |
| DELETE /{wid} | — | 204 soft deletion |
| GET /{wid}/members | — | 200 active user IDs, display names and roles |
| POST /{wid}/members | user_id, role | 204 add or reactivate |
| PATCH /{wid}/members/{uid} | role | 204 change role |
| DELETE /{wid}/members/{uid} | — | 204 revoke access |

Use the base path without a trailing slash for listing and creation.
Invalid sessions return 401. An inaccessible workspace returns the same 404
as an unknown ID. Insufficient privileges return 403. Duplicate membership
returns 409. Unexpected fields and invalid roles return 422.

## Permissions

| Action | Owner | Admin | Editor | Viewer |
|---|---|---|---|---|
| View workspace and active roster | Yes | Yes | Yes | Yes |
| Rename | Yes | Yes | No | No |
| Manage editors and viewers | Yes | Yes | No | No |
| Grant or change admin role | Yes | No | No | No |
| Delete workspace | Yes | No | No | No |

The owner cannot be removed or demoted. A revoked admin requires owner action
to reactivate. Rejoining does not restore revoked explicit document grants.

## Database contract

Migration 0007 adds two fixed-search-path functions. rr.my_workspaces() reads
only active summaries for the verified actor. rr.member_names() requires active
membership in the current scope. Neither grants direct access to other profiles.
The application sets rr.workspace transaction-locally. Workspace mutations take
a transaction advisory lock before reading current permissions. This serializes
membership changes through the API. PostgreSQL RLS independently enforces roles.

The owner trigger and workspace.created audit event commit with creation.
Other events include workspace.renamed, workspace.deleted, member.added,
member.role_changed and member.removed. Member events identify the affected
user. Deletion records its audit event before the workspace becomes inaccessible.
Failed mutations roll back their events. Use make test-db for the real PostgreSQL
integration suite including an injected audit failure.
