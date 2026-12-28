import os

import psycopg
from httpx import AsyncClient

from .support import Account, Suite, create
from .support import pytestmark as database_marks

pytestmark = database_marks


async def setup(client: AsyncClient, accounts: list[Account]) -> str:
    w = await create(client, accounts[0])
    for member, role in zip(accounts[1:], ["admin", "editor", "viewer"], strict=True):
        res = await client.post(
            w + "/members",
            headers=accounts[0][1],
            json={"user_id": member[0], "role": role},
        )
        assert res.status_code == 204
    return w


async def test_permissions(suite: Suite) -> None:
    client, accounts = suite
    owner, admin, editor, viewer = accounts
    w = await setup(client, accounts)
    docs = w + "/documents"
    res = await client.post(docs, headers=editor[1], json={"title": "Private"})
    assert res.status_code == 201 and res.json()["visibility"] == "private"
    doc = docs + "/" + res.json()["id"]
    for account in (owner, admin, viewer):
        assert (await client.get(doc, headers=account[1])).status_code == 404
        assert (await client.get(docs, headers=account[1])).json()["items"] == []
        assert (await client.delete(doc, headers=account[1])).status_code == 404
    grant = doc + "/permissions/" + admin[0]
    read = {"permission": "read"}
    edit = {"permission": "edit"}
    assert (await client.put(grant, headers=editor[1], json=read)).status_code == 409
    assert (
        await client.patch(doc, headers=editor[1], json={"visibility": "restricted"})
    ).status_code == 200
    assert (await client.put(grant, headers=editor[1], json=read)).status_code == 204
    assert (await client.get(doc, headers=admin[1])).json()["can_edit"] is False
    assert (
        await client.patch(doc, headers=admin[1], json={"title": "bad"})
    ).status_code == 403
    assert (await client.put(grant, headers=editor[1], json=edit)).status_code == 204
    assert (
        await client.patch(doc, headers=admin[1], json={"title": "edited"})
    ).status_code == 200
    assert (
        await client.patch(doc, headers=admin[1], json={"visibility": "workspace"})
    ).status_code == 403
    assert (await client.put(grant, headers=admin[1], json=edit)).status_code == 403
    assert (await client.delete(doc, headers=admin[1])).status_code == 403
    assert (await client.get(doc + "/permissions", headers=admin[1])).status_code == 403
    assert (await client.get(doc + "/permissions", headers=editor[1])).json() == [
        {"user_id": admin[0], "permission": "edit"}
    ]
    assert (await client.delete(grant, headers=editor[1])).status_code == 204
    assert (await client.get(doc, headers=admin[1])).status_code == 404
    other = doc + "/permissions/" + viewer[0]
    assert (await client.put(other, headers=editor[1], json=edit)).status_code == 409
    assert (await client.put(other, headers=editor[1], json=read)).status_code == 204
    assert (await client.get(doc, headers=viewer[1])).status_code == 200
    assert (
        await client.patch(doc, headers=editor[1], json={"visibility": "private"})
    ).status_code == 200
    assert (await client.get(doc, headers=viewer[1])).status_code == 404
    assert (await client.get(doc + "/permissions", headers=editor[1])).json() == []
    assert (await client.delete(doc, headers=editor[1])).status_code == 204
    assert (await client.get(doc, headers=editor[1])).status_code == 404
    assert (await client.get(docs, headers=editor[1])).json()["items"] == []
    with psycopg.connect(os.environ["RR_TEST_ADMIN"]) as db:
        assert db.execute(
            "SELECT actor_id::text,recipient_id::text FROM rr.audit_logs WHERE resource_id=%s AND action='document.revoked'",
            (res.json()["id"],),
        ).fetchall() == [(editor[0], admin[0])]
        actions = {
            r[0]
            for r in db.execute(
                "SELECT action FROM rr.audit_logs WHERE resource_id=%s",
                (res.json()["id"],),
            )
        }
        assert {
            "document.granted_read",
            "document.granted_edit",
            "document.revoked",
            "document.visibility_changed",
            "document.deleted",
        } <= actions


async def test_collections(suite: Suite) -> None:
    client, accounts = suite
    a, b, c, v = accounts
    w = await setup(client, accounts)
    docs = w + "/documents"
    groups = w + "/collections"
    for url, data in [(docs, {"title": "test"}), (groups, {"name": "test"})]:
        assert (await client.post(url, json=data, headers=v[1])).status_code == 403
    group = await client.post(
        groups, json={"name": "test", "description": "abc"}, headers=c[1]
    )
    cid = group.json()["id"]
    path = groups + "/" + cid
    renamed = await client.patch(path, json={"name": "new"}, headers=b[1])
    assert renamed.json()["description"] == "abc"
    assert (await client.get(groups + "?q=NEW", headers=v[1])).json()["items"] == [
        renamed.json()
    ]
    ids = []
    for vis in ("workspace", "private", "restricted"):
        doc = await client.post(
            docs, json={"title": vis, "visibility": vis}, headers=c[1]
        )
        did = doc.json()["id"]
        ids.append(did)
        link = path + "/documents/" + did
        assert (await client.put(link, headers=c[1])).status_code == 204
        assert (await client.put(link, headers=c[1])).status_code == 204
    query = docs + "?collection_id=" + cid
    assert len((await client.get(query, headers=c[1])).json()["items"]) == 3
    for account in (a, b, v):
        assert [
            d["id"]
            for d in (await client.get(query, headers=account[1])).json()["items"]
        ] == ids[:1]
    assert (
        await client.delete(path + "/documents/" + ids[0], headers=b[1])
    ).status_code == 403
    assert (
        await client.delete(path + "/documents/" + ids[0], headers=c[1])
    ).status_code == 204
    assert (await client.get(query, headers=v[1])).json()["items"] == []
    assert (await client.delete(path, headers=v[1])).status_code == 403
    assert (await client.delete(path, headers=a[1])).status_code == 204
    assert (await client.get(query, headers=c[1])).status_code == 404
    assert len((await client.get(docs, headers=c[1])).json()["items"]) == 3


async def test_cross_workspace(suite: Suite) -> None:
    client, (a, b, c, _) = suite
    w = await create(client, a)
    z = await create(client, a)
    assert (
        await client.post(
            z + "/members", headers=a[1], json={"user_id": b[0], "role": "editor"}
        )
    ).status_code == 204
    doc = (
        await client.post(
            w + "/documents",
            headers=a[1],
            json={"title": "A", "visibility": "restricted"},
        )
    ).json()
    cid = (
        await client.post(z + "/collections", headers=a[1], json={"name": "B"})
    ).json()["id"]
    did = doc["id"]
    foreign = z + "/documents/" + did
    for method, url, body in [
        ("GET", foreign, None),
        ("DELETE", foreign, None),
        ("PATCH", foreign, {"title": "wrong"}),
        ("PUT", foreign + "/permissions/" + b[0], {"permission": "read"}),
        (
            "PUT",
            w + "/documents/" + did + "/permissions/" + b[0],
            {"permission": "read"},
        ),
        ("PUT", z + "/collections/" + cid + "/documents/" + did, None),
        ("PUT", w + "/collections/" + cid + "/documents/" + did, None),
        ("GET", w + "/documents?collection_id=" + cid, None),
        ("DELETE", w + "/collections/" + cid, None),
    ]:
        assert (
            await client.request(method, url, json=body, headers=a[1])
        ).status_code == 404
    for url in (w + "/documents", w + "/collections"):
        assert (await client.get(url, headers=c[1])).status_code == 404
        assert (await client.get(url)).status_code == 401
    assert (await client.get(w + "/documents/" + did, headers=a[1])).json() == doc


async def test_filters(suite: Suite) -> None:
    client, accounts = suite
    a, b, _, _ = accounts
    docs = await setup(client, accounts) + "/documents"
    for body in (
        {"title": " "},
        {"title": "x", "created_by": b[0]},
        {"title": "x", "visibility": "public"},
    ):
        assert (await client.post(docs, json=body, headers=a[1])).status_code == 422
    ids = []
    for title in ("100%", "100%", "100A"):
        doc = (await client.post(docs, json={"title": title}, headers=a[1])).json()
        ids.append(doc["id"])
    params = {"q": "%", "visibility": "private", "created_by": a[0], "limit": "1"}
    page = (await client.get(docs, params=params, headers=a[1])).json()
    params["cursor"] = page["next_cursor"]
    second = (await client.get(docs, params=params, headers=a[1])).json()
    assert second["next_cursor"] is None
    assert [page["items"][0]["id"], second["items"][0]["id"]] == sorted(ids[:2])
    assert (await client.get(docs, params=params, headers=b[1])).json()["items"] == []
    assert (await client.get(docs + "?limit=101", headers=a[1])).status_code == 422


async def test_overview_is_scoped(suite: Suite) -> None:
    client, accounts = suite
    owner, admin, editor, _ = accounts
    w = await setup(client, accounts)
    other = await create(client, owner)
    assert (await client.get(other + "/overview", headers=admin[1])).status_code == 404
    for workspace, visibility in [
        (w, "private"),
        (w, "restricted"),
        (w, "workspace"),
        (other, "workspace"),
    ]:
        response = await client.post(
            workspace + "/documents",
            headers=owner[1],
            json={"title": visibility, "visibility": visibility},
        )
        assert response.status_code == 201
    await client.post(w + "/collections", headers=editor[1], json={"name": "Research"})
    summary = (await client.get(w + "/overview", headers=admin[1])).json()
    assert (
        summary["documents"] == 1
        and summary["members"] == 4
        and summary["collections"] == 1
    )
    assert [d["title"] for d in summary["recent"]] == ["workspace"]
    assert (await client.get(w + "/overview", headers=owner[1])).json()[
        "documents"
    ] == 3


async def test_owner_elsewhere_remains_viewer(suite: Suite) -> None:
    client, accounts = suite
    shared = await setup(client, accounts)
    viewer = accounts[-1]
    own = await create(client, viewer)
    headers = viewer[1] | {"X-Workspace-ID": own.split("/")[-1]}
    payload = {"title": "Owner only"}
    res = await client.post(own + "/documents", headers=headers, json=payload)
    assert res.status_code == 201
    for method in ("GET", "DELETE"):
        denied = await client.request(
            method, shared + "/documents/" + res.json()["id"], headers=headers
        )
        assert denied.status_code == 404
        assert payload["title"] not in denied.text
    assert (
        await client.post(shared + "/documents", headers=headers, json=payload)
    ).status_code == 403
    assert (
        await client.get(own + "/documents/" + res.json()["id"], headers=headers)
    ).status_code == 200


async def test_evidence(suite: Suite) -> None:
    client, accounts = suite
    owner, _, editor, viewer = accounts
    w = await setup(client, accounts)
    second = await create(client, owner)
    res = await client.post(
        w + "/documents", headers=owner[1], json={"title": "Survey"}
    )
    doc = "/documents/" + res.json()["id"]
    source = {"content": "A sample. Cobalt absorbs radiation."}
    question = {"question": "What absorbs radiation?"}
    for user in (viewer, editor):
        assert (
            await client.put(w + doc + "/content", headers=user[1], json=source)
        ).status_code == 404
    assert (
        await client.put(w + doc + "/content", headers=owner[1], json=source)
    ).json() == {"revision": 1, "passages": 1}
    for path, user in ((w, viewer), (second, owner)):
        assert (
            await client.post(path + "/ask", headers=user[1], json=question)
        ).json()["citations"] == []
        assert (
            await client.get(path + doc + "/sources/1/0", headers=user[1])
        ).status_code == 404
    await client.patch(w + doc, headers=owner[1], json={"visibility": "workspace"})
    assert (
        await client.put(w + doc + "/content", headers=viewer[1], json=source)
    ).status_code == 403
    result = (await client.post(w + "/ask", headers=viewer[1], json=question)).json()
    assert result["answer"] == "Cobalt absorbs radiation. [1]"
    assert result["citations"][0]["content"] == source["content"]
    await client.put(
        w + doc + "/content", headers=owner[1], json={"content": "Superseded."}
    )
    assert (await client.post(w + "/ask", headers=viewer[1], json=question)).json()[
        "citations"
    ] == []
    assert (
        await client.get(w + doc + "/sources/1/0", headers=viewer[1])
    ).json() == result["citations"][0]
    await client.delete(w + doc, headers=owner[1])
    assert (
        await client.get(w + doc + "/sources/1/0", headers=viewer[1])
    ).status_code == 404
