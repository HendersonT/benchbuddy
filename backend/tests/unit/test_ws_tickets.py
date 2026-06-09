"""Unit tests for WSTicketStore — pure logic, no infra."""
from __future__ import annotations

import time
from uuid import UUID, uuid4

import pytest

from src.api.ws_tickets import WSTicketStore


USER_A = uuid4()
USER_B = uuid4()


class TestIssue:
    def test_returns_non_empty_string(self):
        store = WSTicketStore()
        ticket = store.issue(USER_A)
        assert isinstance(ticket, str)
        assert len(ticket) > 0

    def test_two_tickets_are_unique(self):
        store = WSTicketStore()
        t1 = store.issue(USER_A)
        t2 = store.issue(USER_A)
        assert t1 != t2

    def test_store_size_grows(self):
        store = WSTicketStore()
        store.issue(USER_A)
        store.issue(USER_B)
        assert len(store) == 2


class TestConsume:
    def test_returns_correct_user_id(self):
        store = WSTicketStore()
        ticket = store.issue(USER_A)
        result = store.consume(ticket)
        assert result == USER_A

    def test_single_use_second_call_returns_none(self):
        store = WSTicketStore()
        ticket = store.issue(USER_A)
        store.consume(ticket)
        assert store.consume(ticket) is None

    def test_unknown_ticket_returns_none(self):
        store = WSTicketStore()
        assert store.consume("this-ticket-was-never-issued") is None

    def test_consume_removes_entry_from_store(self):
        store = WSTicketStore()
        ticket = store.issue(USER_A)
        store.consume(ticket)
        assert len(store) == 0

    def test_multiple_users_independent(self):
        store = WSTicketStore()
        ta = store.issue(USER_A)
        tb = store.issue(USER_B)
        assert store.consume(ta) == USER_A
        assert store.consume(tb) == USER_B

    def test_cross_ticket_returns_none(self):
        """Consuming a ticket that belongs to B under A's ticket string fails."""
        store = WSTicketStore()
        ta = store.issue(USER_A)
        store.issue(USER_B)
        # ta is not tb, so consuming a different string returns None
        assert store.consume(ta + "_wrong") is None


class TestExpiry:
    def test_expired_ticket_returns_none(self):
        store = WSTicketStore(ttl_seconds=0.01)  # 10 ms
        ticket = store.issue(USER_A)
        time.sleep(0.05)  # wait for expiry
        assert store.consume(ticket) is None

    def test_expired_ticket_not_in_store_after_prune(self):
        store = WSTicketStore(ttl_seconds=0.01)
        store.issue(USER_A)
        time.sleep(0.05)
        store.issue(USER_B)  # triggers _prune()
        assert len(store) == 1  # only USER_B's ticket remains

    def test_valid_ticket_before_expiry(self):
        store = WSTicketStore(ttl_seconds=10.0)
        ticket = store.issue(USER_A)
        result = store.consume(ticket)
        assert result == USER_A


class TestLen:
    def test_empty_store(self):
        store = WSTicketStore()
        assert len(store) == 0

    def test_after_two_issues(self):
        store = WSTicketStore()
        store.issue(USER_A)
        store.issue(USER_B)
        assert len(store) == 2

    def test_after_consume(self):
        store = WSTicketStore()
        t = store.issue(USER_A)
        store.consume(t)
        assert len(store) == 0
