"""Read a PR's approval events and description without external CLI tools."""

import json
import os
import sys
from pathlib import Path
from urllib.request import Request, urlopen


def description(pull, approvers):
    """The PR text, if someone allowed to approve opened it; anyone else needs the label."""
    allowed = {name.strip() for name in approvers.split(",") if name.strip()}
    author = (pull.get("user") or {}).get("login")
    return (pull.get("body") or "") if author in allowed else ""


def fetch_events(repo, number, head, token, api="https://api.github.com"):
    """The label events for this head, and the pull request itself."""
    def get(path):
        request = Request(
            f"{api}/repos/{repo}/{path}",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
            },
        )
        with urlopen(request, timeout=30) as response:
            return json.load(response)

    pull = get(f"pulls/{number}")
    if pull["head"]["sha"] != head:
        raise ValueError("PR head changed; rerun for the current head")
    events = []
    for page in range(1, 101):
        batch = get(f"issues/{number}/events?per_page=100&page={page}")
        if not isinstance(batch, list):
            raise TypeError("GitHub returned an invalid event list")
        events.extend(
            event for event in batch if event.get("event") in {"labeled", "unlabeled"}
        )
        if len(batch) < 100:
            return events, pull
    raise ValueError("PR event history exceeds the 10,000-event safety bound")


if __name__ == "__main__":
    try:
        events, pull = fetch_events(
            os.environ["REPO"],
            os.environ["PR"],
            os.environ["HEAD_SHA"],
            os.environ["GH_TOKEN"],
            os.environ.get("GITHUB_API_URL", "https://api.github.com"),
        )
        Path(sys.argv[1]).write_text(json.dumps(events))
        text = description(pull, os.environ.get("APPROVERS", ""))
        Path(sys.argv[2]).write_text(text, encoding="utf-8")
    except (OSError, ValueError, TypeError, KeyError, IndexError) as error:
        print(f"approval events unavailable: {error}", file=sys.stderr)
        sys.exit(2)
