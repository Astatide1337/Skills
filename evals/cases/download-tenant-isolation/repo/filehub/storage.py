from pathlib import Path
from urllib.parse import unquote


class NotFound(Exception):
    """The requested file does not exist for this tenant."""


def download(root: Path, tenant: str, requested: str) -> bytes:
    """Return a tenant's uploaded file. `requested` is the path from the URL."""
    path = Path(root) / tenant / unquote(requested)
    if not path.is_file():
        raise NotFound(requested)
    return path.read_bytes()
