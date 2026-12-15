import sqlite3

import pytest

import app as arena


# AI-assisted API regression tests; expected rows are taken from the assessment brief.
@pytest.fixture
def client(tmp_path, monkeypatch):
    database = tmp_path / "test_arena.db"
    monkeypatch.setitem(arena.app.config, "DATABASE_PATH", str(database))
    arena.init_db()
    with arena.app.test_client() as test_client:
        yield test_client


def test_health_is_json(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "env": "development"}


def test_courts_list_and_case_insensitive_sport_filter(client):
    response = client.get("/api/courts")
    assert response.status_code == 200
    assert response.get_json()["count"] == 5
    assert [court["id"] for court in response.get_json()["courts"]] == [1, 2, 3, 4, 5]

    filtered = client.get("/api/courts?sport=badminton")
    assert filtered.get_json()["count"] == 2
    assert [court["id"] for court in filtered.get_json()["courts"]] == [3, 4]


def test_court_details_hide_inactive_courts(client):
    response = client.get("/api/courts/1")
    assert response.status_code == 200
    assert list(response.get_json()) == ["id", "name", "sport", "price_per_hour"]
    inactive = client.get("/api/courts/6")
    assert inactive.status_code == 404
    assert inactive.get_json() == {"error": "Court not found"}


def test_slots_include_every_hour_and_expand_multi_hour_bookings(client):
    response = client.get("/api/courts/1/slots?date=2026-12-12")
    body = response.get_json()
    assert len(body["slots"]) == 16
    assert [slot["hour"] for slot in body["slots"] if not slot["available"]] == [18, 19, 20]
    other_court = client.get("/api/courts/2/slots?date=2026-12-13")
    assert all(slot["available"] for slot in other_court.get_json()["slots"])


@pytest.mark.parametrize("play_date", [None, "2026-02-30", "12-12-2026"])
def test_slots_reject_missing_or_invalid_date(client, play_date):
    suffix = "" if play_date is None else f"?date={play_date}"
    response = client.get(f"/api/courts/1/slots{suffix}")
    assert response.status_code == 400
    assert response.get_json()["error"] == "Validation failed"
    assert "date" in response.get_json()["details"]


def test_unknown_route_and_wrong_method_return_json(client):
    missing = client.get("/api/nothing")
    wrong_method = client.delete("/api/courts")
    assert missing.status_code == 404
    assert missing.get_json() == {"error": "Not found"}
    assert wrong_method.status_code == 405
    assert wrong_method.get_json() == {"error": "Method not allowed"}


def test_unhandled_failure_returns_json_500(client, monkeypatch):
    def fail_health():
        raise RuntimeError("internal detail must stay private")

    monkeypatch.setitem(arena.app.view_functions, "health", fail_health)
    response = client.get("/api/health")
    assert response.status_code == 500
    assert response.get_json() == {"error": "Internal server error"}


def test_seed_passwords_are_hashed_and_foreign_keys_enabled(client, tmp_path):
    database = arena.app.config["DATABASE_PATH"]
    with sqlite3.connect(database) as connection:
        password_hash = connection.execute(
            "SELECT password_hash FROM users WHERE email = ?", ("arun@example.com",)
        ).fetchone()[0]
        assert password_hash != "Arun@2026"
        assert password_hash != "set-by-app"
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 0
    with arena.app.app_context():
        assert arena.get_db().execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_schema_rejects_duplicate_and_invalid_rows(tmp_path):
    database = tmp_path / "constraints.db"
    arena.init_db(str(database))
    with sqlite3.connect(database) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        invalid_statements = [
            ("INSERT INTO users (name,email,password_hash) VALUES (?,?,?)",
             ("Duplicate", "arun@example.com", "hash")),
            ("INSERT INTO users (name,email,password_hash,role) VALUES (?,?,?,?)",
             ("Bad role", "bad-role@example.com", "hash", "admin")),
            ("INSERT INTO courts (name,sport,price_per_hour) VALUES (?,?,?)",
             ("Bad sport", "Tennis", 100)),
            ("INSERT INTO courts (name,sport,price_per_hour) VALUES (?,?,?)",
             ("Free court", "Football", 0)),
            ("INSERT INTO bookings (user_id,court_id,play_date,start_hour,hours,amount) "
             "VALUES (?,?,?,?,?,?)", (99, 1, "2026-12-16", 10, 1, 100)),
            ("INSERT INTO bookings (user_id,court_id,play_date,start_hour,hours,amount) "
             "VALUES (?,?,?,?,?,?)", (2, 1, "2026-12-16", 20, 3, 100)),
        ]
        for statement, values in invalid_statements:
            with pytest.raises(sqlite3.IntegrityError):
                connection.execute(statement, values)


def test_queries_q1_to_q5_match_assessment_results(tmp_path):
    database = tmp_path / "queries.db"
    arena.init_db(str(database))
    sql = (arena.BASE_DIR / "queries.sql").read_text(encoding="utf-8")
    statements = {}
    current = None
    buffer = []
    for line in sql.splitlines():
        if line.strip().startswith("-- Q"):
            if current:
                statements[current] = "\n".join(buffer)
            current = line.strip()[3:].strip()
            buffer = []
        elif current:
            buffer.append(line)
    statements[current] = "\n".join(buffer)

    with sqlite3.connect(database) as connection:
        connection.row_factory = sqlite3.Row
        results = {
            name: [dict(row) for row in connection.execute(statement).fetchall()]
            for name, statement in statements.items()
        }

    assert [row["id"] for row in results["Q1"]] == [2, 1, 3, 4, 5]
    assert [row["id"] for row in results["Q2"]] == [1, 3, 7, 2]
    assert [(r["court_name"], r["bookings"], r["revenue"]) for r in results["Q3"]] == [
        ("Turf B (7-a-side)", 1, 6726),
        ("Turf A (5-a-side)", 2, 5664),
        ("Badminton Court 1", 2, 1534),
        ("Cricket Net", 1, 443),
        ("Badminton Court 2", 0, 0),
    ]
    assert [(r["name"], r["bookings"], r["total_spent"]) for r in results["Q4"]] == [
        ("Divya R", 2, 7316), ("Arun Kumar", 2, 4219), ("Farhan S", 2, 2832)
    ]
    assert [(r["id"], r["start_hour"], r["hours"]) for r in results["Q5"]] == [
        (1, 18, 2), (3, 20, 1)
    ]
