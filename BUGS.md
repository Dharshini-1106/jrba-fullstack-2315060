# Task 4 Pricing Bugs

| Bug ID | Original problem | Root cause | Fix implemented | Test used to verify the fix | Corresponding commit hash |
| --- | --- | --- | --- | --- | --- |
| T1 | Every quote returned “Validation failed.” | The browser sent `start`, but the API contract requires `start_hour`. | Changed `buildQuoteUrl()` to send `start_hour`. | Node: `buildQuoteUrl uses the API contract's start_hour parameter` | `03134813e4343b846f6fdbbac107a006b9d8d161` |
| T2 | Quote summary displayed ₹NaN. | `quoteSummary()` read `total_amount`; the API returns `total`. | Read `quote.total` when formatting the summary. | Node: `quoteSummary reads the total field returned by the API` | `afcbf381da8f09ae30f22d49a39e450683bc5b7e` |
| T3 | Weekday 18:00 pricing used the normal rate. | `is_peak()` used `hour > PEAK_FROM`, excluding 18:00. | Changed the threshold check to `hour >= PEAK_FROM`. | Pytest: `test_peak_pricing_starts_at_1800_on_weekdays` | `7069274dba83f78f279565255368baf0aa8ce0bf` |
| T4 | A 21:00 start for one hour was rejected. | `check_slot()` rejected `start_hour + hours == CLOSE_HOUR`. | Reject only when the booking ends after closing. | Pytest: `test_nine_pm_one_hour_slot_is_allowed` | `e16a1b28aab1817e1db41e0decab8cf4576143d7` |
| T5 | GST on a ₹375 subtotal was ₹67 instead of ₹68. | Converting GST to `int` truncated 67.5 rather than rounding half up. | Use integer half-up rounding for whole rupees. | Pytest: `test_gst_rounds_half_up_for_cricket_net_monday_evening` | `728c83608cead226440a5a859370538feb50a35f` |
| T6 | The date box showed yesterday after midnight in India. | `todayISO()` sliced a UTC ISO date rather than using the India calendar date. | Format the date in `Asia/Kolkata`. | Node: `todayISO uses the Asia/Kolkata calendar date` | `2ce37abf5485a4e8c5055ee9ccc4eae439cb5388` |
