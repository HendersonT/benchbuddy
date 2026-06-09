from __future__ import annotations

from uuid import uuid4

import pytest

from src.domain.wiki.entities import WikiSuggestion, extract_wiki_links
from src.domain.wiki.services import WikiService
from tests.fakes.wiki import FakeEntityLinkRepository, FakeEntitySearch


def test_extract_wiki_links_basic():
    md = "Used [[p109]] today; also [[PEI Transfection]] worked."
    assert extract_wiki_links(md) == ["p109", "PEI Transfection"]


def test_extract_wiki_links_dedup_case_insensitive():
    md = "[[p109]] then [[P109]] later"
    assert extract_wiki_links(md) == ["p109"]


def test_extract_wiki_links_pipe_alias_keeps_target_only():
    md = "see [[p109|the construct]] and [[Grace|her]]"
    assert extract_wiki_links(md) == ["p109", "Grace"]


def test_extract_wiki_links_ignores_empty_and_nested():
    md = "[[]] then [[ ]] then [[a]]"
    assert extract_wiki_links(md) == ["a"]


@pytest.mark.asyncio
async def test_sync_links_resolves_when_target_exists():
    plasmid_id = uuid4()
    search = FakeEntitySearch(
        [WikiSuggestion(type="plasmid", id=plasmid_id, name="p109")]
    )
    links = FakeEntityLinkRepository()
    svc = WikiService(search, links)

    journal_id = uuid4()
    rows = await svc.sync_links_from_markdown(
        "journal", journal_id, "Today I made [[p109]]."
    )

    assert len(rows) == 1
    assert rows[0].target_type == "plasmid"
    assert rows[0].target_id == plasmid_id
    assert rows[0].target_text == "p109"


@pytest.mark.asyncio
async def test_sync_links_persists_unresolved_with_null_target():
    search = FakeEntitySearch([])
    links = FakeEntityLinkRepository()
    svc = WikiService(search, links)

    rows = await svc.sync_links_from_markdown(
        "journal", uuid4(), "Talked to [[Bob From Accounting]]"
    )

    assert len(rows) == 1
    assert rows[0].target_type is None
    assert rows[0].target_id is None
    assert rows[0].target_text == "Bob From Accounting"


@pytest.mark.asyncio
async def test_sync_links_replaces_previous():
    pid_a = uuid4()
    pid_b = uuid4()
    search = FakeEntitySearch(
        [
            WikiSuggestion(type="plasmid", id=pid_a, name="p109"),
            WikiSuggestion(type="plasmid", id=pid_b, name="p154"),
        ]
    )
    links = FakeEntityLinkRepository()
    svc = WikiService(search, links)
    journal_id = uuid4()

    await svc.sync_links_from_markdown("journal", journal_id, "[[p109]]")
    await svc.sync_links_from_markdown("journal", journal_id, "[[p154]]")

    outgoing = await links.list_outgoing("journal", journal_id)
    assert len(outgoing) == 1
    assert outgoing[0].target_id == pid_b


@pytest.mark.asyncio
async def test_suggest_orders_exact_then_prefix_then_substring():
    search = FakeEntitySearch(
        [
            WikiSuggestion(type="plasmid", id=uuid4(), name="contains-pei-mid"),
            WikiSuggestion(type="protocol", id=uuid4(), name="PEI"),
            WikiSuggestion(type="protocol", id=uuid4(), name="PEI Transfection"),
        ]
    )
    svc = WikiService(search, FakeEntityLinkRepository())
    out = await svc.suggest("pei")
    assert [h.name for h in out] == ["PEI", "PEI Transfection", "contains-pei-mid"]


@pytest.mark.asyncio
async def test_resolve_returns_none_when_not_found():
    svc = WikiService(FakeEntitySearch([]), FakeEntityLinkRepository())
    assert await svc.resolve("Nope") is None
