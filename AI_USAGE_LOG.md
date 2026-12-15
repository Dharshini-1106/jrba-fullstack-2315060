# AI Usage Log (local draft)

The prompt column below contains verbatim excerpts from the user's longer phase instructions, not reconstructed prompts. The original full requests remain in the chat history; copy each full prompt into the assessment Google Sheet as required. Verification records describe checks actually run in this repository.

| # | Task | Prompt excerpt (verbatim) | AI assistance | How checked | Result |
| --- | --- | --- | --- | --- | --- |
| 1 | Task 1 – Database and public API | “PHASE 1 – DATABASE AND PUBLIC API” / “Implement: Three tables: users, courts and bookings.” | Helped implement the SQLite schema, sample data, SQL queries, database initialization, and public endpoints. | Compared Q1–Q5 and sample rows with the PDF; exercised the APIs and ran the phase test suite. | Correct after verification. |
| 2 | Task 2 – Authentication and booking | “Read the assessment PDF again and implement Task 2 only.” | Helped implement registration, login, signed sessions, booking APIs, ownership checks, and server-side pricing. | Ran pytest, including login failures, duplicate registration, 401/403/409 behavior, cancellation ownership, and Phase 1 coverage. | Correct after test-driven corrections. |
| 3 | Task 3 – Frontend | “Read the assessment PDF and implement Task 3 only.” | Helped build the HTML/CSS/vanilla JavaScript booking page and connect it to the API. | Checked the required DOM IDs and script order with Flask tests; reviewed safe DOM rendering and ran pytest. | Correct after correcting message refresh behavior. |
| 4 | Task 4 – Quote contract | “Implement GET `/api/quote` exactly as specified in the assessment PDF.” | Helped connect the quote UI and endpoint using `start_hour` and server-side amounts. | Added endpoint and Node tests; tested validation, response fields, assessment price examples, and UI helper fields. | Correct after the tests caught the URL and summary field mismatches. |
| 5 | Task 4 – Pricing bugs | “For every bug: 1. Identify the root cause. 2. Write a failing test that reproduces it. 3. Run the test and confirm it fails for the expected reason. 4. Fix only that bug.” | Helped diagnose T1–T6 and make isolated test-first fixes. | Ran one targeted regression test before and after each fix; ran the full suite after each change. | Correct after six separate fix commits. |
| 6 | Task 4 – Integration and CI | “Add at least 12 meaningful pytest tests. Add at least 4 Node tests using the built-in `node:test` module. Add the customer journey integration tests in `tests/test_flow.py`.” | Helped retain the customer journey coverage, document the fixes, and configure GitHub Actions. | Locally verified 40 pytest and 4 Node tests; checked the Actions run for the workflow commit. | Correct; the recorded Actions run completed green. |

## Reflection

1. AI helped most with drafting the API and test cases across the browser/server boundary.
2. A quote URL parameter mismatch and a total-field mismatch produced validation failure and `₹NaN`; targeted tests caught both before finalizing the fixes.
3. Next time I will preserve the exact full prompts in the AI log as I work and verify each generated change immediately in the relevant test or browser flow.
