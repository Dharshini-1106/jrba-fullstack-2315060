import pytest

import app as arena


# AI-assisted integration coverage for the Task 2 customer journey and ownership rule.
@pytest.fixture
def flow_client(tmp_path, monkeypatch):
    database = tmp_path / "flow_arena.db"
    monkeypatch.setitem(arena.app.config, "DATABASE_PATH", str(database))
    arena.init_db()
    return arena.app.test_client()


def test_customer_registers_books_cancels_and_logs_out(flow_client):
    registered = flow_client.post(
        "/api/auth/register",
        json={"name": "Test Customer", "email": "New.User@Example.com", "password": "StrongPass1"},
    )
    assert registered.status_code == 201
    assert registered.get_json()["user"]["email"] == "new.user@example.com"

    me = flow_client.get("/api/auth/me")
    assert me.status_code == 200
    user_id = me.get_json()["user"]["id"]
    with flow_client.session_transaction() as session:
        assert dict(session) == {"user_id": user_id}

    date = "2026-12-16"
    booking = flow_client.post(
        "/api/bookings",
        json={"court_id": 1, "date": date, "start_hour": 16, "hours": 2, "amount": 1},
    )
    assert booking.status_code == 201
    booking_data = booking.get_json()
    assert booking_data["amount"] == 2832

    slots = flow_client.get(f"/api/courts/1/slots?date={date}").get_json()["slots"]
    assert [slot["hour"] for slot in slots if not slot["available"]] == [16, 17]
    mine = flow_client.get("/api/bookings/mine").get_json()
    assert mine["count"] == 1
    assert mine["bookings"][0]["id"] == booking_data["id"]

    cancelled = flow_client.post(f"/api/bookings/{booking_data['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.get_json()["status"] == "cancelled"
    slots_after_cancel = flow_client.get(f"/api/courts/1/slots?date={date}").get_json()["slots"]
    assert all(slot["available"] for slot in slots_after_cancel)

    assert flow_client.post("/api/auth/logout").get_json() == {"status": "logged out"}
    assert flow_client.get("/api/bookings/mine").status_code == 401


def test_customer_cannot_cancel_another_users_booking(flow_client):
    response = flow_client.post(
        "/api/auth/register",
        json={"name": "Another Customer", "email": "other@example.com", "password": "Password123"},
    )
    assert response.status_code == 201
    denied = flow_client.post("/api/bookings/3/cancel")
    assert denied.status_code == 403
    assert denied.get_json() == {"error": "Not your booking"}
