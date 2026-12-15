# AI Usage Log

This working log records AI assistance used in the project. Prompt records are
condensed rather than verbatim; enter the original prompts in the assessment's
required Google Sheet.

| Task | AI tool | Prompt record | AI contribution | How checked | Correct? |
| --- | --- | --- | --- | --- | --- |
| 1 | ChatGPT | Asked for Phase 1 only: implement the assessment schema, seed data, Q1–Q5, hashed seed passwords, public API, verification and commit; stop before Phase 2. | Drafted the schema, seed statements, SQL queries, Flask endpoints and tests. | Ran pytest, compared Q1–Q5 with expected rows, and checked API responses and slot availability. | Yes, after test-driven corrections |
| 2 | ChatGPT | Asked to reread the PDF and implement Task 2 only: registration/login/logout/me, signed sessions, access decorators, booking APIs, validation, ownership, conflict checks, server-side prices and tests; commit and push. | Added auth and booking routes, validation and ownership checks, pricing integration and tests. | Reread Task 2 and pricing instructions; ran the full pytest suite, including Phase 1 tests. | Yes, after reviewing response shapes and rerunning tests |
| 3 | ChatGPT | Asked to read the PDF and implement Task 3 only in HTML, CSS and vanilla JavaScript, with required IDs, auth and booking flows, responsive layout, error handling, environment settings and no Phase 4 work. | Added the Flask home route, responsive UI, safe DOM rendering, API interactions and production settings. | Reread Task 3; checked DOM IDs and script order with Flask's test client; ran JavaScript syntax checks and pytest. | Yes, after correcting message refresh behavior |
| 4 | ChatGPT | Asked to preserve the starter pricing files, implement the quote API, fix the six specified bugs with failing tests and individual commits, add Node tests, BUGS.md and GitHub Actions, and stop before Task 5. | Added and verified the quote API; each pricing bug has its own targeted test and fix commit. | Reread Task 4; confirmed each targeted test failed before its fix and passed after; ran the full suite: 40 pytest and 4 Node tests. Workflow result is pending the first GitHub Actions run. | Locally verified; workflow pending |
