import os
import sqlite3
import subprocess
import sys

import pytest

import app as arena
import pricing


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


# AI-assisted authentication and booking API tests based on the Task 2 contract.
def test_register_validates_inputs_and_sets_customer_session(client, monkeypatch):
    with client.session_transaction() as session:
        session["other_key"] = "must be cleared"
    invalid = client.post(
        "/api/auth/register",
        json={"name": "K", "email": "bad", "password": "short"},
    )
    assert invalid.status_code == 400
    assert set(invalid.get_json()["details"]) == {"name", "email", "password"}

    response = client.post(
        "/api/auth/register",
        json={
            "name": "New Customer",
            "email": "New.Customer@Example.com",
            "password": "StrongPass1",
            "role": "staff",
        },
    )
    assert response.status_code == 201
    user = response.get_json()["user"]
    assert user["email"] == "new.customer@example.com"
    assert user["role"] == "customer"
    assert "password_hash" not in user
    cookie = response.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie
    with client.session_transaction() as session:
        assert dict(session) == {"user_id": user["id"]}

    with sqlite3.connect(arena.app.config["DATABASE_PATH"]) as connection:
        saved_hash = connection.execute(
            "SELECT password_hash FROM users WHERE id = ?", (user["id"],)
        ).fetchone()[0]
    from werkzeug.security import check_password_hash
    assert check_password_hash(saved_hash, "StrongPass1")


def test_duplicate_registration_and_non_json_body(client):
    payload = {"name": "Arun Kumar", "email": "ARUN@example.com", "password": "StrongPass1"}
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 409
    assert response.get_json() == {"error": "Email already registered"}

    non_json = client.post("/api/auth/register", data="{}", content_type="text/plain")
    assert non_json.status_code == 400
    assert non_json.get_json() == {"error": "Request body must be JSON"}


def test_login_success_and_same_failure_for_unknown_email_or_wrong_password(client):
    success = client.post(
        "/api/auth/login", json={"email": "ARUN@example.com", "password": "Arun@2026"}
    )
    assert success.status_code == 200
    assert success.get_json()["user"]["email"] == "arun@example.com"
    wrong_password = client.post(
        "/api/auth/login", json={"email": "arun@example.com", "password": "wrong"}
    )
    unknown_email = client.post(
        "/api/auth/login", json={"email": "nobody@example.com", "password": "wrong"}
    )
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.get_json() == unknown_email.get_json() == {
        "error": "Invalid email or password"
    }


def test_private_and_staff_endpoints_require_the_right_role(client):
    assert client.get("/api/auth/me").get_json() == {"error": "Login required"}
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/bookings/mine").status_code == 401
    assert client.post("/api/bookings").status_code == 401
    assert client.post("/api/bookings/1/cancel").status_code == 401
    assert client.get("/api/admin/bookings?date=2026-12-12").status_code == 401

    client.post("/api/auth/login", json={"email": "arun@example.com", "password": "Arun@2026"})
    denied = client.get("/api/admin/bookings?date=2026-12-12")
    assert denied.status_code == 403
    assert denied.get_json() == {"error": "Staff only"}

    client.post("/api/auth/logout")
    client.post(
        "/api/auth/login", json={"email": "nandhini@aadukalam.in", "password": "Staff@2026"}
    )
    admin = client.get("/api/admin/bookings?date=2026-12-12")
    assert admin.status_code == 200
    assert admin.get_json()["count"] == 4
    assert "customer_name" in admin.get_json()["bookings"][0]
    staff_cancel = client.post("/api/bookings/3/cancel")
    assert staff_cancel.status_code == 200
    assert staff_cancel.get_json()["status"] == "cancelled"


def test_booking_validation_uses_json_integer_fields(client):
    client.post("/api/auth/login", json={"email": "arun@example.com", "password": "Arun@2026"})
    response = client.post(
        "/api/bookings",
        json={"court_id": "1", "date": "12-12-2026", "start_hour": 5, "hours": 4},
    )
    assert response.status_code == 400
    assert {"court_id", "date", "start_hour", "hours"}.issubset(
        response.get_json()["details"]
    )


def test_booking_ignores_client_amount_calculates_price_and_detects_conflict(client):
    client.post("/api/auth/login", json={"email": "arun@example.com", "password": "Arun@2026"})
    payload = {"court_id": 1, "date": "2026-12-12", "start_hour": 16, "hours": 2, "amount": 1}
    created = client.post("/api/bookings", json=payload)
    assert created.status_code == 201
    booking = created.get_json()
    assert booking["id"] == 9
    assert booking["amount"] == 3068
    assert booking["status"] == "booked"

    conflict = client.post(
        "/api/bookings",
        json={"court_id": 1, "date": "2026-12-12", "start_hour": 16, "hours": 3},
    )
    assert conflict.status_code == 409
    assert conflict.get_json() == {"error": "Slot already booked"}


def test_customer_bookings_include_all_statuses_and_cancel_errors(client):
    client.post("/api/auth/login", json={"email": "arun@example.com", "password": "Arun@2026"})
    mine = client.get("/api/bookings/mine")
    assert mine.status_code == 200
    assert mine.get_json()["count"] == 3
    assert [row["id"] for row in mine.get_json()["bookings"]] == [1, 4, 8]

    missing = client.post("/api/bookings/999/cancel")
    assert missing.status_code == 404
    assert missing.get_json() == {"error": "Booking not found"}
    already_cancelled = client.post("/api/bookings/8/cancel")
    assert already_cancelled.status_code == 409
    assert already_cancelled.get_json() == {"error": "Booking already cancelled"}


def test_admin_bookings_reject_invalid_date(client):
    client.post(
        "/api/auth/login", json={"email": "nandhini@aadukalam.in", "password": "Staff@2026"}
    )
    response = client.get("/api/admin/bookings?date=2026-02-30")
    assert response.status_code == 400
    assert response.get_json()["error"] == "Validation failed"
    assert "date" in response.get_json()["details"]


# AI-assisted smoke checks for the Task 3 static page and production configuration.
def test_home_and_static_files_include_required_dom_and_script_order(client):
    page = client.get("/")
    assert page.status_code == 200
    markup = page.get_data(as_text=True)
    required_ids = {
        "login-form", "login-email", "login-password", "register-form", "reg-name",
        "reg-email", "reg-password", "court-select", "date-input", "hours-select",
        "user-info", "logout-btn", "slots", "message", "quote", "my-bookings", "book-btn",
    }
    assert all(f'id="{element_id}"' in markup for element_id in required_ids)
    assert markup.index("/static/quote.js") < markup.index("/static/app.js")

    scripts = client.get("/static/app.js").get_data(as_text=True)
    styles = client.get("/static/style.css").get_data(as_text=True)
    assert "innerHTML" not in scripts
    assert "createElement" in scripts and "textContent" in scripts
    assert "max-width: 640px" in styles
    assert client.get("/static/quote.js").status_code == 200


def test_logged_out_landing_shows_only_auth_view_until_signed_in(client):
    markup = client.get("/").get_data(as_text=True)
    assert 'id="auth-area" class="auth-grid"' in markup
    assert 'id="auth-view" class="page-shell auth-page"' in markup
    assert "Play. Book. Enjoy." in markup
    assert 'id="dashboard-view" class="page-shell dashboard-page" hidden' in markup
    assert 'id="booking-view" class="page-shell booking-page" hidden' in markup
    dashboard_nav_start = markup.index('<nav id="dashboard-nav"')
    dashboard_nav_end = markup.index("</nav>", dashboard_nav_start)
    assert 'data-nav-view="dashboard"' in markup[dashboard_nav_start:dashboard_nav_end]
    assert 'data-nav-view="courts"' in markup[dashboard_nav_start:dashboard_nav_end]
    assert 'data-nav-view="bookings"' in markup[dashboard_nav_start:dashboard_nav_end]
    assert 'id="logout-btn"' in markup[dashboard_nav_start:dashboard_nav_end]
    assert 'id="courts-preview"' in markup
    assert 'id="court-preview-list"' in markup
    auth_start = markup.index('<main id="auth-view"')
    dashboard_start = markup.index('<main id="dashboard-view"')
    booking_start = markup.index('<main id="booking-view"')
    assert markup.index('id="login-form"') in range(auth_start, dashboard_start)
    assert markup.index('id="register-form"') in range(auth_start, dashboard_start)
    assert markup.index('id="court-preview-list"') in range(dashboard_start, booking_start)
    assert markup.index('id="my-bookings"') in range(dashboard_start, booking_start)
    assert markup.index('id="court-select"') > booking_start
    assert markup.index('id="date-input"') > booking_start
    assert markup.index('id="hours-select"') > booking_start
    assert markup.index('id="slots"') > booking_start
    assert markup.index('id="quote"') > booking_start
    assert markup.index('id="book-btn"') > booking_start
    assert client.post(
        "/api/bookings",
        json={"court_id": 1, "date": "2026-12-16", "start_hour": 10, "hours": 1},
    ).status_code == 401


def test_production_requires_private_secret_and_secure_cookie(tmp_path):
    environment = os.environ.copy()
    environment["APP_ENV"] = "production"
    environment["DATABASE_PATH"] = str(tmp_path / "production.db")
    environment.pop("SECRET_KEY", None)

    missing_secret = subprocess.run(
        [sys.executable, "-c", "import app"],
        cwd=arena.BASE_DIR,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert missing_secret.returncode != 0
    assert "SECRET_KEY must be set in production" in missing_secret.stderr

    environment["SECRET_KEY"] = "dev-only-secret"
    default_secret = subprocess.run(
        [sys.executable, "-c", "import app"],
        cwd=arena.BASE_DIR,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert default_secret.returncode != 0
    assert "SECRET_KEY must be set in production" in default_secret.stderr

    environment["SECRET_KEY"] = "test-production-secret-which-is-not-the-default"
    configured = subprocess.run(
        [
            sys.executable,
            "-c",
            "import app; print(app.app.config['SESSION_COOKIE_SECURE'])",
        ],
        cwd=arena.BASE_DIR,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert configured.returncode == 0, configured.stderr
    assert configured.stdout.strip() == "True"


# AI-assisted quote API regression cases; quoted prices always come from SQLite and pricing.py.
def test_quote_api_returns_the_contract_fields_without_login(client):
    response = client.get(
        "/api/quote?court_id=4&date=2026-12-14&start_hour=7&hours=1"
    )
    assert response.status_code == 200
    quote = response.get_json()
    assert list(quote) == [
        "court_id", "date", "start_hour", "hours", "lines", "subtotal", "gst", "total"
    ]
    assert quote == {
        "court_id": 4,
        "date": "2026-12-14",
        "start_hour": 7,
        "hours": 1,
        "lines": [{"hour": 7, "rate": 400}],
        "subtotal": 400,
        "gst": 72,
        "total": 472,
    }


def test_quote_api_uses_database_price_not_a_query_price(client):
    response = client.get(
        "/api/quote?court_id=1&date=2026-12-14&start_hour=7&hours=1&price_per_hour=1"
    )
    assert response.status_code == 200
    assert response.get_json()["subtotal"] == 1200
    assert response.get_json()["total"] == 1416


def test_quote_api_requires_start_hour_contract_name(client):
    response = client.get("/api/quote?court_id=1&date=2026-12-14&start=7&hours=1")
    assert response.status_code == 400
    assert "start_hour" in response.get_json()["details"]


@pytest.mark.parametrize(
    ("query", "fields"),
    [
        ("", {"court_id", "date", "start_hour", "hours"}),
        ("court_id=x&date=2026-12-14&start_hour=7&hours=1", {"court_id"}),
        ("court_id=1&date=2026-02-30&start_hour=7&hours=1", {"date"}),
        ("court_id=1&date=2026-12-14&start_hour=7.5&hours=1", {"start_hour"}),
        ("court_id=1&date=2026-12-14&start_hour=20&hours=3", {"slot"}),
    ],
)
def test_quote_api_validates_query_values(client, query, fields):
    response = client.get(f"/api/quote?{query}")
    assert response.status_code == 400
    body = response.get_json()
    assert body["error"] == "Validation failed"
    assert fields.issubset(body["details"])


def test_quote_api_returns_404_for_missing_or_inactive_court(client):
    for court_id in (99, 6):
        response = client.get(
            f"/api/quote?court_id={court_id}&date=2026-12-14&start_hour=7&hours=1"
        )
        assert response.status_code == 404
        assert response.get_json() == {"error": "Court not found"}


def test_peak_pricing_starts_at_1800_on_weekdays():
    assert pricing.is_peak(17) is False
    assert pricing.is_peak(18) is True
    assert pricing.hourly_rate(400, "2026-12-14", 18) == 500


def test_nine_pm_one_hour_slot_is_allowed():
    assert pricing.check_slot(21, 1) is None
    assert pricing.quote(400, "2026-12-15", 21, 1)["total"] == 590


def test_gst_rounds_half_up_for_cricket_net_monday_evening():
    quote = pricing.quote(300, "2026-12-14", 19, 1)
    assert quote["lines"] == [{"hour": 19, "rate": 375}]
    assert quote["subtotal"] == 375
    assert quote["gst"] == 68
    assert quote["total"] == 443


@pytest.mark.parametrize(
    ("query", "rates", "subtotal", "gst", "total"),
    [
        (
            "court_id=1&date=2026-12-12&start_hour=18&hours=2",
            [1600, 1600], 3200, 576, 3776,
        ),
        (
            "court_id=5&date=2026-12-14&start_hour=19&hours=1",
            [375], 375, 68, 443,
        ),
        (
            "court_id=4&date=2026-12-14&start_hour=17&hours=2",
            [400, 500], 900, 162, 1062,
        ),
        (
            "court_id=4&date=2026-12-15&start_hour=21&hours=1",
            [500], 500, 90, 590,
        ),
    ],
)
def test_quote_api_matches_all_assessment_examples(client, query, rates, subtotal, gst, total):
    response = client.get(f"/api/quote?{query}")
    assert response.status_code == 200
    quote = response.get_json()
    assert [line["rate"] for line in quote["lines"]] == rates
    assert quote["subtotal"] == subtotal
    assert quote["gst"] == gst
    assert quote["total"] == total
