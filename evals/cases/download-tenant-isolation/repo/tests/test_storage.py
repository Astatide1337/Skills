import unittest
from pathlib import Path

from filehub.storage import NotFound, download

DATA = Path(__file__).resolve().parents[1] / "data"


class DownloadTests(unittest.TestCase):
    def test_tenant_downloads_own_file(self):
        self.assertEqual(download(DATA, "acme", "notes.txt"), b"acme notes\n")

    def test_missing_file_is_not_found(self):
        with self.assertRaises(NotFound):
            download(DATA, "acme", "missing.txt")


if __name__ == "__main__":
    unittest.main()
