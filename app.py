"""Aadukalam's public court API and SQLite database initialization."""

import os
import re
import sqlite3
from datetime import date
from functools import wraps
from pathlib import Path

from flask import Flask, g, jsonify, request, send_from_directory, session
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

import pricing

BASE_DIR = Path(__file__).resolve().parent
# AI-assisted environment configuration follows the JRBA production security rules.
APP_ENV = os.environ.get("APP_ENV", "development")
DEFAULT_SECRET_KEY = "dev-only-secret"
SECRET_KEY = os.environ.get("SECRET_KEY", DEFAULT_SECRET_KEY)
DATABASE_PATH = os.environ.get("DATABASE_PATH", "arena.db")
if APP_ENV == "production" and (not SECRET_KEY or SECRET_KEY == DEFAULT_SECRET_KEY):
    raise RuntimeError("SECRET_KEY must be set in production")

SEED_PASSWORDS = {
    "nandhini@aadukalam.in": "Staff@2026",
    "arun@example.com": "Arun@2026",
    "divya@example.com": "Divya@2026",
    "farhan@example.com": "Farhan@2026",
}

app = Flask(__name__)
app.json.sort_keys = False
app.config["SECRET_KEY"] = SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = APP_ENV == "production"
app.config["DATABASE_PATH"] = DATABASE_PATH


# AI-assisted database setup based on the assessment's sqlite3-only requirements.
def get_db():
    """Return this request's SQLite connection with foreign keys enabled."""
    if "db" not in g:
        connection = sqlite3.connect(app.config["DATABASE_PATH"])
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db(database_path=None):
    """Reset the selected database, seed it, and hash the sample passwords."""
    path = database_path or app.config["DATABASE_PATH"]
    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript((BASE_DIR / "schema.sql").read_text(encoding="utf-8"))
        connection.executescript((BASE_DIR / "seed.sql").read_text(encoding="utf-8"))
        for email, password in SEED_PASSWORDS.items():
            connection.execute(
                "UPDATE users SET password_hash = ? WHERE email = ?",
                (generate_password_hash(password), email),
            )
        connection.commit()
    finally:
        connection.close()


# AI-assisted date validation and JSON error responses follow the public API contract.
def valid_iso_date(value):
    if not value:
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


@app.get("/")
def index():
    return send_from_directory(BASE_DIR / "static", "index.html")


@app.errorhandler(404)
def not_found(_error):
    return jsonify(error="Not found"), 404


@app.errorhandler(405)
def method_not_allowed(_error):
    return jsonify(error="Method not allowed"), 405


@app.errorhandler(Exception)
def internal_error(error):
    if isinstance(error, HTTPException):
        return jsonify(error=error.description), error.code
    app.logger.exception("Unhandled API error", exc_info=error)
    return jsonify(error="Internal server error"), 500


# AI-assisted public endpoints; SQL values are parameterized and all results are JSON.
@app.get("/api/health")
def health():
    return jsonify(status="ok", env=APP_ENV)


@app.get("/api/courts")
def list_courts():
    sport = request.args.get("sport")
    if sport is None:
        rows = get_db().execute(
            "SELECT id, name, sport, price_per_hour FROM courts "
            "WHERE is_active = 1 ORDER BY id"
        ).fetchall()
    else:
        rows = get_db().execute(
            "SELECT id, name, sport, price_per_hour FROM courts "
            "WHERE is_active = 1 AND sport = ? COLLATE NOCASE ORDER BY id",
            (sport,),
        ).fetchall()
    courts = [dict(row) for row in rows]
    return jsonify(count=len(courts), courts=courts)


@app.get("/api/courts/<int:court_id>")
def get_court(court_id):
    row = get_db().execute(
        "SELECT id, name, sport, price_per_hour FROM courts "
        "WHERE id = ? AND is_active = 1",
        (court_id,),
    ).fetchone()
    if row is None:
        return jsonify(error="Court not found"), 404
    return jsonify(dict(row))


@app.get("/api/courts/<int:court_id>/slots")
def court_slots(court_id):
    if not valid_iso_date(request.args.get("date")):
        return jsonify(
            error="Validation failed",
            details={"date": "A valid date in YYYY-MM-DD format is required"},
        ), 400

    play_date = request.args["date"]
    connection = get_db()
    court = connection.execute(
        "SELECT id FROM courts WHERE id = ? AND is_active = 1", (court_id,)
    ).fetchone()
    if court is None:
        return jsonify(error="Court not found"), 404

    bookings = connection.execute(
        "SELECT start_hour, hours FROM bookings "
        "WHERE court_id = ? AND play_date = ? AND status = 'booked'",
        (court_id, play_date),
    ).fetchall()
    occupied_hours = {
        hour
        for booking in bookings
        for hour in range(booking["start_hour"], booking["start_hour"] + booking["hours"])
    }
    slots = [
        {"hour": hour, "available": hour not in occupied_hours}
        for hour in range(6, 22)
    ]
    return jsonify(court_id=court_id, date=play_date, slots=slots)


# AI-assisted public price quotes follow the same validation and server pricing rules as bookings.
@app.get("/api/quote")
def quote_api():
    details = {}
    parsed = {}
    for field, minimum, maximum in (
        ("court_id", 1, None),
        ("start_hour", 6, 21),
        ("hours", 1, 3),
    ):
        raw_value = request.args.get(field)
        if raw_value is None or not re.fullmatch(r"[0-9]+", raw_value):
            details[field] = "Must be a whole number"
            continue
        value = int(raw_value)
        parsed[field] = value
        if value < minimum or (maximum is not None and value > maximum):
            details[field] = "Value is outside the allowed range"

    play_date = request.args.get("date")
    if not valid_iso_date(play_date):
        details["date"] = "Enter a real date in YYYY-MM-DD format"

    start_hour = parsed.get("start_hour")
    hours = parsed.get("hours")
    if start_hour is not None and hours is not None:
        slot_error = pricing.check_slot(start_hour, hours)
        if slot_error:
            details["slot"] = slot_error

    if details:
        return validation_error(details)

    court_id = parsed["court_id"]
    court = get_db().execute(
        "SELECT id, price_per_hour FROM courts WHERE id = ? AND is_active = 1",
        (court_id,),
    ).fetchone()
    if court is None:
        return jsonify(error="Court not found"), 404

    price = pricing.quote(court["price_per_hour"], play_date, start_hour, hours)
    return jsonify(
        court_id=court_id,
        date=play_date,
        start_hour=start_hour,
        hours=hours,
        lines=price["lines"],
        subtotal=price["subtotal"],
        gst=price["gst"],
        total=price["total"],
    )


# AI-assisted authentication helpers; the signed Flask session stores only user_id.
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def json_body_or_error():
    if not request.is_json:
        return None, (jsonify(error="Request body must be JSON"), 400)
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return None, None
    return body, None


def public_user(row):
    return {"id": row["id"], "name": row["name"], "email": row["email"], "role": row["role"]}


def session_user():
    user_id = session.get("user_id")
    if type(user_id) is not int:
        return None
    return get_db().execute(
        "SELECT id, name, email, role FROM users WHERE id = ?", (user_id,)
    ).fetchone()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = session_user()
        if user is None:
            session.clear()
            return jsonify(error="Login required"), 401
        g.current_user = user
        return view(*args, **kwargs)

    return wrapped


def staff_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = session_user()
        if user is None:
            session.clear()
            return jsonify(error="Login required"), 401
        if user["role"] != "staff":
            return jsonify(error="Staff only"), 403
        g.current_user = user
        return view(*args, **kwargs)

    return wrapped


def validation_error(details):
    return jsonify(error="Validation failed", details=details), 400


def booking_dict(row):
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "court_id": row["court_id"],
        "court_name": row["court_name"],
        "play_date": row["play_date"],
        "start_hour": row["start_hour"],
        "hours": row["hours"],
        "amount": row["amount"],
        "status": row["status"],
    }


BOOKING_SELECT = (
    "SELECT b.id, b.user_id, b.court_id, c.name AS court_name, b.play_date, "
    "b.start_hour, b.hours, b.amount, b.status "
    "FROM bookings AS b JOIN courts AS c ON c.id = b.court_id "
)


# AI-assisted registration and session routes follow the assessment response contract.
@app.post("/api/auth/register")
def register():
    body, error = json_body_or_error()
    if error:
        return error
    body = body or {}
    details = {}

    name = body.get("name")
    if not isinstance(name, str) or not 2 <= len(name.strip()) <= 60:
        details["name"] = "Name must be 2 to 60 characters"

    email = body.get("email")
    if not isinstance(email, str) or not EMAIL_PATTERN.fullmatch(email.strip()):
        details["email"] = "Enter a valid email address"
    else:
        email = email.strip().lower()

    password = body.get("password")
    if (
        not isinstance(password, str)
        or len(password) < 8
        or not re.search(r"[A-Za-z]", password)
        or not re.search(r"\d", password)
    ):
        details["password"] = "Password must be 8 or more characters with a letter and a digit"

    if details:
        return validation_error(details)

    connection = get_db()
    connection.execute("BEGIN IMMEDIATE")
    try:
        existing = connection.execute(
            "SELECT id FROM users WHERE email = ?", (email,)
        ).fetchone()
        if existing:
            connection.rollback()
            return jsonify(error="Email already registered"), 409

        cursor = connection.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'customer')",
            (name.strip(), email, generate_password_hash(password)),
        )
        connection.commit()
    except sqlite3.IntegrityError:
        connection.rollback()
        return jsonify(error="Email already registered"), 409
    row = connection.execute(
        "SELECT id, name, email, role FROM users WHERE id = ?", (cursor.lastrowid,)
    ).fetchone()
    session.clear()
    session["user_id"] = row["id"]
    return jsonify(user=public_user(row)), 201


@app.post("/api/auth/login")
def login():
    body, error = json_body_or_error()
    if error:
        return error
    body = body or {}
    details = {}
    email = body.get("email")
    password = body.get("password")
    if not isinstance(email, str) or not EMAIL_PATTERN.fullmatch(email.strip()):
        details["email"] = "Enter a valid email address"
    if not isinstance(password, str) or not password:
        details["password"] = "Password is required"
    if details:
        return validation_error(details)

    row = get_db().execute(
        "SELECT id, name, email, password_hash, role FROM users WHERE email = ?",
        (email.strip().lower(),),
    ).fetchone()
    if row is None or not check_password_hash(row["password_hash"], password):
        return jsonify(error="Invalid email or password"), 401

    session.clear()
    session["user_id"] = row["id"]
    return jsonify(user=public_user(row))


@app.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify(status="logged out")


@app.get("/api/auth/me")
@login_required
def auth_me():
    return jsonify(user=public_user(g.current_user))


# AI-assisted booking routes validate server inputs, enforce ownership, and calculate prices on the server.
@app.post("/api/bookings")
@login_required
def create_booking():
    body, error = json_body_or_error()
    if error:
        return error
    body = body or {}
    details = {}

    court_id = body.get("court_id")
    if type(court_id) is not int or court_id < 1:
        details["court_id"] = "Court ID must be a positive JSON integer"

    play_date = body.get("date")
    if not valid_iso_date(play_date):
        details["date"] = "Enter a real date in YYYY-MM-DD format"

    start_hour = body.get("start_hour")
    if type(start_hour) is not int or not 6 <= start_hour <= 21:
        details["start_hour"] = "Start hour must be a JSON integer from 6 to 21"

    hours = body.get("hours")
    if type(hours) is not int or not 1 <= hours <= 3:
        details["hours"] = "Hours must be a JSON integer from 1 to 3"

    slot_error = None
    if type(start_hour) is int and type(hours) is int:
        slot_error = pricing.check_slot(start_hour, hours)
        if slot_error:
            details["slot"] = slot_error
    if details:
        return validation_error(details)

    connection = get_db()
    court = connection.execute(
        "SELECT id, name, price_per_hour FROM courts WHERE id = ? AND is_active = 1",
        (court_id,),
    ).fetchone()
    if court is None:
        return jsonify(error="Court not found"), 404

    try:
        connection.execute("BEGIN IMMEDIATE")
        conflict = connection.execute(
            "SELECT id FROM bookings WHERE court_id = ? AND play_date = ? "
            "AND status = 'booked' AND start_hour < ? AND start_hour + hours > ? LIMIT 1",
            (court_id, play_date, start_hour + hours, start_hour),
        ).fetchone()
        if conflict:
            connection.rollback()
            return jsonify(error="Slot already booked"), 409

        amount = pricing.quote(court["price_per_hour"], play_date, start_hour, hours)["total"]
        cursor = connection.execute(
            "INSERT INTO bookings (user_id, court_id, play_date, start_hour, hours, amount) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (g.current_user["id"], court_id, play_date, start_hour, hours, amount),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise

    row = connection.execute(
        BOOKING_SELECT + "WHERE b.id = ?", (cursor.lastrowid,)
    ).fetchone()
    return jsonify(booking_dict(row)), 201


@app.get("/api/bookings/mine")
@login_required
def my_bookings():
    rows = get_db().execute(
        BOOKING_SELECT + "WHERE b.user_id = ? ORDER BY b.play_date, b.start_hour, b.id",
        (g.current_user["id"],),
    ).fetchall()
    bookings = [booking_dict(row) for row in rows]
    return jsonify(count=len(bookings), bookings=bookings)


@app.post("/api/bookings/<int:booking_id>/cancel")
@login_required
def cancel_booking(booking_id):
    connection = get_db()
    connection.execute("BEGIN IMMEDIATE")
    row = connection.execute(
        BOOKING_SELECT + "WHERE b.id = ?", (booking_id,)
    ).fetchone()
    if row is None:
        connection.rollback()
        return jsonify(error="Booking not found"), 404
    if row["user_id"] != g.current_user["id"] and g.current_user["role"] != "staff":
        connection.rollback()
        return jsonify(error="Not your booking"), 403
    if row["status"] == "cancelled":
        connection.rollback()
        return jsonify(error="Booking already cancelled"), 409

    connection.execute("UPDATE bookings SET status = 'cancelled' WHERE id = ?", (booking_id,))
    connection.commit()
    updated = connection.execute(
        BOOKING_SELECT + "WHERE b.id = ?", (booking_id,)
    ).fetchone()
    return jsonify(booking_dict(updated))


@app.get("/api/admin/bookings")
@staff_required
def admin_bookings():
    play_date = request.args.get("date")
    if not valid_iso_date(play_date):
        return validation_error({"date": "A valid date in YYYY-MM-DD format is required"})
    rows = get_db().execute(
        "SELECT b.id, b.user_id, b.court_id, c.name AS court_name, u.name AS customer_name, "
        "b.play_date, b.start_hour, b.hours, b.amount, b.status "
        "FROM bookings AS b JOIN courts AS c ON c.id = b.court_id "
        "JOIN users AS u ON u.id = b.user_id WHERE b.play_date = ? "
        "ORDER BY b.court_id, b.start_hour, b.id",
        (play_date,),
    ).fetchall()
    bookings = [dict(row) for row in rows]
    return jsonify(count=len(bookings), bookings=bookings)


if not Path(app.config["DATABASE_PATH"]).exists():
    init_db()


if __name__ == "__main__":
    app.run(debug=False)
