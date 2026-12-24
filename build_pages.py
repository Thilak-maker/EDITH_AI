"""Build a static, secret-free frontend bundle for GitHub Pages into ./docs."""
import json
import os
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEMPLATES_DIR = ROOT / "templates"
STATIC_DIR = ROOT / "static"
OUT_DIR = ROOT / "docs"


def build() -> None:
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    (OUT_DIR / "css").mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "js").mkdir(parents=True, exist_ok=True)

    # Copy static assets only (no backend source, no .env, no DB)
    shutil.copy2(STATIC_DIR / "css" / "edith.css", OUT_DIR / "css" / "edith.css")
    shutil.copy2(STATIC_DIR / "js" / "edith.js", OUT_DIR / "js" / "edith.js")

    # Public frontend config (NO API keys or PINs!)
    api_base = os.environ.get("EDITH_API_BASE", "").strip().rstrip("/")
    (OUT_DIR / "config.js").write_text(
        "// Set this to your separately hosted HTTPS EDITH backend URL.\n"
        "// Example: window.EDITH_API_BASE = 'https://your-edith-backend.onrender.com';\n"
        f"window.EDITH_API_BASE = {json.dumps(api_base)};\n",
        encoding="utf-8",
    )

    # Transform Flask Jinja url_for tags into relative paths for GitHub Pages
    html = (TEMPLATES_DIR / "index.html").read_text(encoding="utf-8")
    html = re.sub(
        r"\{\{\s*url_for\('static',\s*filename='([^']+)'\)\s*\}\}",
        r"\1",
        html,
    )
    # Inject config.js right before js/edith.js
    html = html.replace(
        '<script src="js/edith.js"></script>',
        '<script src="config.js"></script>\n  <script src="js/edith.js"></script>',
    )
    (OUT_DIR / "index.html").write_text(html, encoding="utf-8")
    (OUT_DIR / ".nojekyll").write_text("", encoding="utf-8")

    print(f"GitHub Pages static build complete: {OUT_DIR}")


if __name__ == "__main__":
    build()
