"""branex docs: the guides, as pages on your machine, linked to each other."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from branex.cli import main


class TestDocs(unittest.TestCase):
    def test_the_guides_become_linked_pages(self):
        with tempfile.TemporaryDirectory() as d:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["docs", "--out", d]), 0)
            page = (Path(d) / "Builders-Guide.html").read_text(encoding="utf-8")
            self.assertIn("<title>BraneX Builder's Guide</title>", page)
            self.assertIn('href="UI-Guide.html"', page)
            self.assertNotIn(".md)", page)
            self.assertIn("customer:auth0|64ab", page)
            for n in ("UI-Guide", "Build-Your-UI", "Build-With-A-Model"):
                self.assertTrue((Path(d) / f"{n}.html").is_file(), n)


if __name__ == "__main__":
    unittest.main()
