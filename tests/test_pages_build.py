import os
import unittest
from pathlib import Path
from unittest.mock import patch

from build_pages import OUT_DIR, build


class PagesBuildTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build()

    def test_pages_bundle_has_root_entrypoint_and_relative_assets(self):
        files = {
            path.relative_to(OUT_DIR).as_posix()
            for path in OUT_DIR.rglob("*")
            if path.is_file()
        }
        self.assertEqual(
            files,
            {
                ".nojekyll",
                "config.js",
                "css/edith.css",
                "index.html",
                "js/edith.js",
            },
        )

        html = (OUT_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="css/edith.css"', html)
        self.assertIn('<script src="config.js"></script>', html)
        self.assertIn('<script src="js/edith.js"></script>', html)
        self.assertNotIn("/static/", html)
        self.assertNotIn("url_for", html)

    def test_config_includes_the_configured_backend_url(self):
        with patch.dict(os.environ, {"EDITH_API_BASE": "https://edith-api.example/"}):
            build()

        config = (OUT_DIR / "config.js").read_text(encoding="utf-8")
        self.assertIn('window.EDITH_API_BASE = "https://edith-api.example";', config)


if __name__ == "__main__":
    unittest.main()
