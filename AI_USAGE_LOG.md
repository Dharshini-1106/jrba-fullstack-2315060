# AI Usage Log

This is a working record of AI assistance for the assessment. The prompt notes
below are condensed records, not verbatim transcripts. Continue updating this
log as later tasks are completed, then enter the exact prompts in the required
Google Sheet.

| Task | AI tool | Prompt record | AI contribution | How checked | Correct? |
| --- | --- | --- | --- | --- | --- |
| 4 | ChatGPT | Asked to preserve and record the supplied pricing starters, implement the quote API, reproduce and fix six specified bugs individually with failing tests and separate commits, add at least four Node tests, BUGS.md and GitHub Actions, and stop before Task 5. | Added the server quote endpoint, connected the page to it and began separate test-first fixes for each listed bug. | Reread the Task 4 PDF pages; ran all 33 current pytest cases and the initial Node starter test. | In progress |
| 1 | ChatGPT | Asked for Phase 1 only: implement the exact assessment schema, seed data, Q1–Q5, hashed seed passwords, health/courts/detail/slots APIs, JSON errors, verification and a commit; stop before Phase 2. | Drafted the schema, seed statements, SQL queries, Flask endpoints and tests. | Ran pytest, compared Q1–Q5 with expected rows, and checked API responses and slot availability. | Yes, after test-driven corrections |
| 2 | ChatGPT | Asked to reread the PDF and implement Task 2 only: authentication, signed sessions, access decorators, booking/mine/cancel/admin APIs, validation, ownership, overlap detection, server-side pricing and tests; run the full suite, commit and push. | Added auth and booking routes, validation and role/ownership checks, server-side quote integration and auth/booking/integration tests. | Reread Task 2 and the pricing starter in the PDF; ran all pytest tests, including Phase 1 regression tests. | Yes, after reviewing booking response shape and rerunning the suite |
| 3 | ChatGPT | Asked to read the assessment PDF and implement the Task 3 frontend only in HTML, CSS and vanilla JavaScript, with the exact DOM IDs, auth and booking flows, responsive layout, network/error handling, production environment settings, and no Phase 4 work. | Added the Flask home page route, responsive UI, safe DOM rendering, API interactions and environment-based production security. | Reread Task 3; checked required IDs and script order through Flask's test client; ran Node syntax checks and the complete pytest suite. | Yes, after correcting the message refresh behavior |
