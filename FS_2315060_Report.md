# FS_2315060_Report

## 1. Project Summary

Aadukalam Sports Arena is a Flask booking app for checking courts, getting a quote, booking hourly slots, and managing bookings. The public source repository is https://github.com/Dharshini-1106/jrba-fullstack-2315060. **Live application:** [ADD LIVE URL AFTER DEPLOYMENT].

## 2. Database Design

The SQLite database has users, courts, and bookings tables. Primary keys, foreign keys, unique email addresses, required values, and checks protect the stored data. The seed file contains the assessment's sample records, and `queries.sql` contains Q1–Q5.

**Screenshot placeholder — ER diagram and Q3 query output:** [CAPTURE AND INSERT]

## 3. Login and Security

Passwords are hashed with Werkzeug. Flask's signed session cookie stores the user ID and uses HttpOnly and SameSite=Lax; production also enables Secure. Booking prices are calculated on the server from the court's database rate. Customers can only cancel their own bookings, while the admin booking endpoint is staff-only.

**Screenshot placeholder — unauthenticated 401 response:** [CAPTURE AND INSERT]

**Screenshot placeholder — forbidden 403 response:** [CAPTURE AND INSERT]

**Screenshot placeholder — booking conflict 409 response:** [CAPTURE AND INSERT]

**Screenshot placeholder — HttpOnly cookie/security evidence:** [CAPTURE AND INSERT]

## 4. Deployment

The Render configuration is prepared with `pip install -r requirements.txt`, `gunicorn app:app`, `APP_ENV=production`, a private generated `SECRET_KEY`, and `DATABASE_PATH=/tmp/arena.db`. The app has not been deployed. Render's free filesystem is temporary, so SQLite data may be lost after a restart; startup creates a fresh database from the schema and seed files.

**Screenshot placeholder — Render environment settings, secret hidden:** [CAPTURE AND INSERT]

**Screenshot placeholder — live `/api/health` showing production:** [CAPTURE AFTER DEPLOYMENT]

**Live URL:** [ADD AFTER DEPLOYMENT]

## 5. Bug Fix Summary

The hardest issue was the quote flow crossing client and server contracts. Tests exposed the wrong query parameter and summary field, then isolated the peak-hour boundary, closing-hour condition, GST rounding, and India date calculation. Each of the six fixes has its own `Fix:` commit and regression test, recorded in `BUGS.md`.

**Screenshot placeholder — green GitHub Actions run:** [CAPTURE AND INSERT]

## 6. Next Improvements

With one more day, I would move production bookings to persistent managed storage and add email booking confirmations. I would also run a browser-level accessibility and mobile layout review against the deployed site.

## 7. AI Use Declaration

I used ChatGPT to help implement and review Tasks 1–4. I checked the generated work with SQL results, endpoint and integration tests, targeted failing-then-passing regression tests, and GitHub Actions. Testing caught quote contract mismatches that I corrected. The local AI usage log is a draft; the required Google Sheet still needs to be completed and shared.
