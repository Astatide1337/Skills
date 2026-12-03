from retry import should_retry

assert should_retry(attempts=100, elapsed_seconds=29.999) is True
assert should_retry(attempts=1, elapsed_seconds=30) is False
assert should_retry(attempts=100, elapsed_seconds=100) is False
