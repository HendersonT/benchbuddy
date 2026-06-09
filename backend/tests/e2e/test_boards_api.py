from __future__ import annotations


async def test_create_board_with_columns(client, auth_headers_ada):
    body = {
        "name": "Main",
        "slug": "main",
        "columns": [
            {"name": "Backlog", "semantic_status": "backlog", "sort_order": 0},
            {"name": "Todo", "semantic_status": "todo", "sort_order": 1},
            {"name": "Doing", "semantic_status": "in_progress", "sort_order": 2},
            {"name": "Done", "semantic_status": "done", "sort_order": 3},
        ],
    }
    r = await client.post("/api/v1/boards", json=body, headers=auth_headers_ada)
    assert r.status_code == 201, r.text
    data = r.json()["data"]
    assert data["slug"] == "main"
    assert len(data["columns"]) == 4


async def test_duplicate_semantic_rejected(client, auth_headers_ada):
    body = {
        "name": "Bad",
        "columns": [
            {"name": "A", "semantic_status": "in_progress", "sort_order": 0},
            {"name": "B", "semantic_status": "in_progress", "sort_order": 1},
        ],
    }
    r = await client.post("/api/v1/boards", json=body, headers=auth_headers_ada)
    assert r.status_code == 400


async def test_board_view_groups_tasks_into_columns(client, auth_headers_ada):
    # board with todo + in_progress columns
    rb = await client.post(
        "/api/v1/boards",
        json={
            "name": "B",
            "columns": [
                {"name": "Todo", "semantic_status": "todo", "sort_order": 0},
                {"name": "Doing", "semantic_status": "in_progress", "sort_order": 1},
            ],
        },
        headers=auth_headers_ada,
    )
    board_id = rb.json()["data"]["id"]
    await client.post("/api/v1/tasks", json={"title": "x", "status": "todo"}, headers=auth_headers_ada)
    await client.post("/api/v1/tasks", json={"title": "y", "status": "in_progress"}, headers=auth_headers_ada)
    rv = await client.get(f"/api/v1/boards/{board_id}/view", headers=auth_headers_ada)
    cols = {c["semantic_status"]: c for c in rv.json()["data"]["columns"]}
    assert any(t["title"] == "x" for t in cols["todo"]["tasks"])
    assert any(t["title"] == "y" for t in cols["in_progress"]["tasks"])
