"""Every SDK file compiles with warnings as errors: what warns on one Python fails on the next."""
import unittest
import warnings
from pathlib import Path


class TestSource(unittest.TestCase):
    def test_every_file_compiles_without_a_warning(self):
        root = Path(__file__).resolve().parent.parent
        files = sorted((root / "src").rglob("*.py")) + sorted((root / "tests").glob("*.py"))
        self.assertGreater(len(files), 10)
        for f in files:
            with warnings.catch_warnings():
                warnings.simplefilter("error")
                compile(f.read_text(encoding="utf-8"), str(f), "exec")


if __name__ == "__main__":
    unittest.main()
