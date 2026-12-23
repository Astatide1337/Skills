import sys
sys.path.insert(0, ".")
from login.tokens import issue, refresh, valid

token = issue("ana", now=0)
for now in range(3000, 100_000, 3000):
    try:
        token = refresh(token, now=now) or token
    except PermissionError:
        break
    if now < 39_000:
        assert valid(token, now=now + 1), f"a normal refresh at {now}s stopped working"
assert now > 36_000, f"the login ended early, at {now}s"
for later in (43_201, 50_000, 100_000):
    assert not valid(token, now=later), f"still logged in after {later}s"
