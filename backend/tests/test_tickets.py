"""
Test suite for the ticketing API: CRUD endpoints, comments, and the
status-transition lifecycle rules (resolved_at stamping, closed-ticket
reopen guard).
"""


def _create_ticket(client, **overrides):
    payload = {
        "title": "Test ticket",
        "description": "Something broke",
        "priority": "medium",
        "category": "other",
        "requester_name": "Test User",
    }
    payload.update(overrides)
    resp = client.post("/api/tickets", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


class TestCreateTicket:
    def test_create_ticket_success(self, client):
        data = _create_ticket(client, title="Printer not working", category="printer_issue")
        assert data["title"] == "Printer not working"
        assert data["status"] == "open"
        assert data["category"] == "printer_issue"
        assert data["resolved_at"] is None
        assert "id" in data

    def test_create_ticket_missing_required_field(self, client):
        resp = client.post("/api/tickets", json={"title": "No requester"})
        assert resp.status_code == 422

    def test_create_ticket_defaults(self, client):
        resp = client.post(
            "/api/tickets",
            json={"title": "Minimal ticket", "requester_name": "Someone"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["priority"] == "medium"
        assert data["category"] == "other"
        assert data["status"] == "open"


class TestListTickets:
    def test_list_tickets_empty(self, client):
        resp = client.get("/api/tickets")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_tickets_returns_created(self, client):
        _create_ticket(client, title="Ticket A")
        _create_ticket(client, title="Ticket B")
        resp = client.get("/api/tickets")
        assert resp.status_code == 200
        titles = {t["title"] for t in resp.json()}
        assert titles == {"Ticket A", "Ticket B"}

    def test_filter_by_status(self, client):
        t1 = _create_ticket(client, title="Open ticket")
        t2 = _create_ticket(client, title="Will be resolved")
        client.patch(f"/api/tickets/{t2['id']}", json={"status": "resolved"})

        resp = client.get("/api/tickets", params={"status": "resolved"})
        assert resp.status_code == 200
        results = resp.json()
        assert len(results) == 1
        assert results[0]["id"] == t2["id"]

    def test_filter_by_priority_and_category(self, client):
        _create_ticket(client, title="Low priority printer", priority="low", category="printer_issue")
        _create_ticket(client, title="High priority vpn", priority="high", category="vpn_access")

        resp = client.get("/api/tickets", params={"priority": "high", "category": "vpn_access"})
        assert resp.status_code == 200
        results = resp.json()
        assert len(results) == 1
        assert results[0]["title"] == "High priority vpn"


class TestGetTicket:
    def test_get_ticket_success(self, client):
        created = _create_ticket(client)
        resp = client.get(f"/api/tickets/{created['id']}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == created["id"]
        assert data["comments"] == []

    def test_get_ticket_not_found(self, client):
        resp = client.get("/api/tickets/does-not-exist")
        assert resp.status_code == 404


class TestUpdateTicket:
    def test_update_priority_and_assignee(self, client):
        created = _create_ticket(client)
        resp = client.patch(
            f"/api/tickets/{created['id']}",
            json={"priority": "high", "assignee_name": "Tier 1 - A. Chen"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["priority"] == "high"
        assert data["assignee_name"] == "Tier 1 - A. Chen"
        # status untouched
        assert data["status"] == "open"

    def test_update_not_found(self, client):
        resp = client.patch("/api/tickets/nope", json={"priority": "high"})
        assert resp.status_code == 404

    def test_status_transition_open_to_in_progress(self, client):
        created = _create_ticket(client)
        resp = client.patch(f"/api/tickets/{created['id']}", json={"status": "in_progress"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "in_progress"

    def test_resolving_ticket_sets_resolved_at(self, client):
        created = _create_ticket(client)
        assert created["resolved_at"] is None

        resp = client.patch(f"/api/tickets/{created['id']}", json={"status": "resolved"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "resolved"
        assert data["resolved_at"] is not None

    def test_reopening_resolved_ticket_clears_resolved_at(self, client):
        created = _create_ticket(client)
        client.patch(f"/api/tickets/{created['id']}", json={"status": "resolved"})

        resp = client.patch(f"/api/tickets/{created['id']}", json={"status": "open"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "open"
        assert data["resolved_at"] is None

    def test_cannot_reopen_closed_ticket_without_force(self, client):
        created = _create_ticket(client)
        client.patch(f"/api/tickets/{created['id']}", json={"status": "closed"})

        resp = client.patch(f"/api/tickets/{created['id']}", json={"status": "open"})
        assert resp.status_code == 409

        # Ticket should still be closed in the DB.
        check = client.get(f"/api/tickets/{created['id']}")
        assert check.json()["status"] == "closed"

    def test_can_reopen_closed_ticket_with_force_flag(self, client):
        created = _create_ticket(client)
        client.patch(f"/api/tickets/{created['id']}", json={"status": "closed"})

        resp = client.patch(
            f"/api/tickets/{created['id']}",
            json={"status": "in_progress", "force_reopen": True},
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "in_progress"

    def test_closing_directly_from_open_is_allowed(self, client):
        created = _create_ticket(client)
        resp = client.patch(f"/api/tickets/{created['id']}", json={"status": "closed"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "closed"

    def test_closing_twice_is_a_noop_transition(self, client):
        created = _create_ticket(client)
        client.patch(f"/api/tickets/{created['id']}", json={"status": "closed"})
        # Setting status to closed again (already closed) should not trigger
        # the reopen guard since the target status is still `closed`.
        resp = client.patch(f"/api/tickets/{created['id']}", json={"status": "closed"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "closed"


class TestDeleteTicket:
    def test_delete_ticket_success(self, client):
        created = _create_ticket(client)
        resp = client.delete(f"/api/tickets/{created['id']}")
        assert resp.status_code == 204

        check = client.get(f"/api/tickets/{created['id']}")
        assert check.status_code == 404

    def test_delete_ticket_not_found(self, client):
        resp = client.delete("/api/tickets/nope")
        assert resp.status_code == 404


class TestComments:
    def test_add_comment_success(self, client):
        created = _create_ticket(client)
        resp = client.post(
            f"/api/tickets/{created['id']}/comments",
            json={"author": "Tier 1 - A. Chen", "body": "Investigating the issue now."},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["author"] == "Tier 1 - A. Chen"
        assert data["ticket_id"] == created["id"]

    def test_comment_appears_in_ticket_detail(self, client):
        created = _create_ticket(client)
        client.post(
            f"/api/tickets/{created['id']}/comments",
            json={"author": "Tier 1", "body": "First note"},
        )
        client.post(
            f"/api/tickets/{created['id']}/comments",
            json={"author": "Tier 2", "body": "Second note"},
        )
        resp = client.get(f"/api/tickets/{created['id']}")
        comments = resp.json()["comments"]
        assert len(comments) == 2
        assert [c["body"] for c in comments] == ["First note", "Second note"]

    def test_add_comment_to_missing_ticket(self, client):
        resp = client.post(
            "/api/tickets/nope/comments",
            json={"author": "Someone", "body": "Hi"},
        )
        assert resp.status_code == 404

    def test_add_comment_validation_error(self, client):
        created = _create_ticket(client)
        resp = client.post(f"/api/tickets/{created['id']}/comments", json={"author": "", "body": ""})
        assert resp.status_code == 422


class TestHealthAndMetrics:
    def test_health_endpoint(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}

    def test_metrics_endpoint_exists(self, client):
        resp = client.get("/metrics")
        assert resp.status_code == 200


class TestFullLifecycle:
    """End-to-end lifecycle test mirroring the README walkthrough:
    create -> assign -> add note -> resolve -> close.
    """

    def test_full_ticket_lifecycle(self, client):
        created = _create_ticket(
            client,
            title="New employee needs VPN access",
            category="vpn_access",
            priority="medium",
            requester_name="HR - L. Fischer",
        )
        ticket_id = created["id"]
        assert created["status"] == "open"

        # Assign
        resp = client.patch(
            f"/api/tickets/{ticket_id}",
            json={"assignee_name": "Tier 2 - D. Patel", "status": "in_progress"},
        )
        assert resp.status_code == 200
        assert resp.json()["assignee_name"] == "Tier 2 - D. Patel"
        assert resp.json()["status"] == "in_progress"

        # Add a note
        resp = client.post(
            f"/api/tickets/{ticket_id}/comments",
            json={"author": "Tier 2 - D. Patel", "body": "Provisioned VPN profile, testing connectivity."},
        )
        assert resp.status_code == 201

        # Resolve
        resp = client.patch(f"/api/tickets/{ticket_id}", json={"status": "resolved"})
        assert resp.status_code == 200
        assert resp.json()["resolved_at"] is not None

        # Close
        resp = client.patch(f"/api/tickets/{ticket_id}", json={"status": "closed"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "closed"

        # Final state check via GET, including comment history
        final = client.get(f"/api/tickets/{ticket_id}").json()
        assert final["status"] == "closed"
        assert len(final["comments"]) == 1
        assert final["resolved_at"] is not None
