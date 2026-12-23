# Courier

When a webhook fails, `retry.next_wait` says how long to wait before sending it again:

- Six tries in total, then it gives up.
- No answer (`None`), 408, 429 and every 5xx are tried again. Other answers are final.
- The wait starts at 30 seconds and doubles each time, up to 5 minutes.
- If the receiver asks for a wait, that is used instead: at least 1 second, at most an hour.

Tests run with `python -m unittest`.
