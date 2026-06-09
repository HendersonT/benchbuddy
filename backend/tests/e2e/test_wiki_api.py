from __future__ import annotations

import pytest

from tests.e2e.conftest import AGENT_USER_ID

pytestmark = pytest.mark.asyncio


async def _create_plasmid(client, name: str) -> str:
    resp = await client.post(
        "/api/v1/plasmids",
        json={"name": name, "description": "", "creator": "test"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]["id"]


async def _create_journal_entry(client, *, title: str, content: str) -> str:
    resp = await client.post(
        "/api/v1/journal",
        json={
            "title": title,
            "content": content,
            "author_id": str(AGENT_USER_ID),
            "tags": [],
            "status": "draft",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]["id"]


async def test_suggestions_returns_typeahead_hits(client):
    await _create_plasmid(client, "p109")
    await _create_plasmid(client, "p154")

    resp = await client.get("/api/v1/wiki/suggestions", params={"q": "p1"})
    assert resp.status_code == 200
    names = [h["name"] for h in resp.json()["data"]]
    assert "p109" in names
    assert "p154" in names
    assert all(h["type"] == "plasmid" for h in resp.json()["data"])


async def test_resolve_returns_exact_match(client):
    pid = await _create_plasmid(client, "p109")
    resp = await client.get("/api/v1/wiki/resolve", params={"text": "p109"})
    assert resp.status_code == 200
    hit = resp.json()["data"]
    assert hit["type"] == "plasmid"
    assert hit["id"] == pid


async def test_resolve_is_case_insensitive(client):
    pid = await _create_plasmid(client, "p109")
    resp = await client.get("/api/v1/wiki/resolve", params={"text": "P109"})
    assert resp.json()["data"]["id"] == pid


async def test_resolve_returns_null_when_not_found(client):
    resp = await client.get("/api/v1/wiki/resolve", params={"text": "nonexistent"})
    assert resp.status_code == 200
    assert resp.json()["data"] is None


async def test_backlinks_endpoint_rejects_unknown_type(client):
    resp = await client.get("/api/v1/wiki/backlinks/garbage/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 400


async def test_backlinks_returns_empty_for_unlinked_entity(client):
    pid = await _create_plasmid(client, "p109")
    resp = await client.get(f"/api/v1/wiki/backlinks/plasmid/{pid}")
    assert resp.status_code == 200
    assert resp.json()["data"] == []


async def test_journal_create_extracts_wiki_links_into_backlinks(client):
    pid = await _create_plasmid(client, "p109")
    eid = await _create_journal_entry(
        client, title="Day 1", content="Made [[p109]] today."
    )

    resp = await client.get(f"/api/v1/wiki/backlinks/plasmid/{pid}")
    assert resp.status_code == 200
    rows = resp.json()["data"]
    assert len(rows) == 1
    assert rows[0]["source_type"] == "journal"
    assert rows[0]["source_id"] == eid
    assert rows[0]["target_text"] == "p109"


async def test_journal_update_replaces_wiki_links(client):
    pid_a = await _create_plasmid(client, "p109")
    pid_b = await _create_plasmid(client, "p154")
    eid = await _create_journal_entry(
        client, title="Day 1", content="Made [[p109]] today."
    )

    resp = await client.patch(
        f"/api/v1/journal/{eid}",
        json={"content": "Switched to [[p154]] instead."},
    )
    assert resp.status_code == 200

    a = (await client.get(f"/api/v1/wiki/backlinks/plasmid/{pid_a}")).json()["data"]
    b = (await client.get(f"/api/v1/wiki/backlinks/plasmid/{pid_b}")).json()["data"]
    assert a == []
    assert len(b) == 1
    assert b[0]["source_id"] == eid
