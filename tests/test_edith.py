import unittest

import app as edith_app
from backend import database, language


class EdithTestSuite(unittest.TestCase):
    def setUp(self):
        edith_app.app.config["TESTING"] = True
        self.client = edith_app.app.test_client()
        database.init_db()
        database.clear_messages()

    def test_language_detection(self):
        self.assertEqual(language.detect_language("Edith, enna panra?"), "tanglish")
        self.assertEqual(language.detect_language("Inniku enna date?"), "tanglish")
        self.assertEqual(language.detect_language("Chrome open pannu."), "tanglish")
        self.assertEqual(language.detect_language("Explain this in Tanglish."), "tanglish")
        self.assertEqual(language.detect_language("இன்று என்ன தேதி?"), "tamil")
        self.assertEqual(language.detect_language("What is the weather today?"), "english")

    def test_auth_required_and_pin_security(self):
        # Unauthenticated chat must be blocked
        r = self.client.post("/api/chat", json={"message": "hello"})
        self.assertEqual(r.status_code, 401)

        # Wrong PIN denied
        r = self.client.post("/api/auth/login", json={"pin": "0000"})
        self.assertEqual(r.status_code, 401)
        self.assertFalse(r.get_json()["ok"])

        # Correct PIN accepted
        r = self.client.post("/api/auth/login", json={"pin": "2607"})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.get_json()["ok"])

        # Verify PIN is NOT exposed in public config
        cfg = r.get_json()["config"]
        self.assertNotIn("2607", str(cfg))
        self.assertNotIn("pin", str(cfg).lower())

        # Logout locks again
        r = self.client.post("/api/auth/logout")
        self.assertEqual(r.status_code, 200)
        r = self.client.post("/api/chat", json={"message": "hello"})
        self.assertEqual(r.status_code, 401)

    def test_commands_and_conversations(self):
        self.client.post("/api/auth/login", json={"pin": "2607"})

        cases = [
            ("Edith, enna panra?", "tanglish", None),
            ("Inniku enna date?", "tanglish", "get_date"),
            ("Time enna?", "tanglish", "get_time"),
            ("Chrome open pannu.", "tanglish", "open_chrome"),
            ("Notepad open pannu.", "tanglish", "open_notepad"),
            ("Calculator open pannu.", "tanglish", "open_calculator"),
            ("YouTube open pannu.", "tanglish", "open_youtube"),
            ("Google la Python tutorial search pannu.", "tanglish", "google_search"),
            ("Enaku Python kathukudu.", "tanglish", None),
            ("வணக்கம் EDITH", "tamil", None),
            ("Hello EDITH", "english", None),
            ("delete file important.txt", "english", "sensitive_blocked"),
        ]

        for msg, expected_lang, expected_action in cases:
            r = self.client.post("/api/chat", json={"message": msg, "dry_run": True})
            self.assertEqual(r.status_code, 200, f"Failed for: {msg}")
            data = r.get_json()
            self.assertTrue(data["ok"])
            self.assertEqual(data["language"], expected_lang, f"Wrong lang for: {msg}")
            if expected_action:
                self.assertEqual(data.get("action"), expected_action, f"Wrong action for: {msg}")
            self.assertTrue(len(data["reply"]["content"]) > 0)

    def test_reminders_and_clear_chat(self):
        self.client.post("/api/auth/login", json={"pin": "2607"})

        # Create reminder
        r = self.client.post("/api/chat", json={"message": "Enaku oru reminder create pannu: drink water"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["action"], "create_reminder")

        # List reminders
        r = self.client.get("/api/reminders")
        self.assertEqual(r.status_code, 200)
        reminders = r.get_json()["reminders"]
        self.assertTrue(any("drink water" in item["text"].lower() for item in reminders))

        # Delete created reminder
        rid = reminders[0]["id"]
        r = self.client.delete(f"/api/reminders/{rid}")
        self.assertEqual(r.status_code, 200)

        # Clear chat
        r = self.client.post("/api/history/clear")
        self.assertEqual(r.status_code, 200)
        r = self.client.get("/api/history")
        self.assertEqual(len(r.get_json()["messages"]), 0)

    def test_settings_roundtrip(self):
        self.client.post("/api/auth/login", json={"pin": "2607"})
        r = self.client.post("/api/settings", json={"speech_lang": "ta-IN", "voice_rate": "1.2"})
        self.assertEqual(r.status_code, 200)
        r = self.client.get("/api/settings")
        s = r.get_json()["settings"]
        self.assertEqual(s["speech_lang"], "ta-IN")
        self.assertEqual(s["voice_rate"], "1.2")

    def test_index_renders_without_pin_leak(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        html = r.get_data(as_text=True)
        self.assertIn("E.D.I.T.H.", html)
        self.assertNotIn("2607", html)

    def test_health_endpoint_is_public_and_checks_database(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json(), {"ok": True, "status": "ok"})

    def test_cors_allows_only_configured_origins(self):
        # Allowed origin gets echoed back with credentials
        r = self.client.get("/api/auth/status", headers={"Origin": "https://thilak-maker.github.io"})
        self.assertEqual(r.headers.get("Access-Control-Allow-Origin"), "https://thilak-maker.github.io")
        self.assertEqual(r.headers.get("Access-Control-Allow-Credentials"), "true")
        self.assertIn("Origin", r.headers.get("Vary", ""))

        preflight = self.client.options(
            "/api/auth/login",
            headers={"Origin": "https://thilak-maker.github.io"},
        )
        self.assertEqual(preflight.status_code, 200)
        self.assertEqual(
            preflight.headers.get("Access-Control-Allow-Origin"),
            "https://thilak-maker.github.io",
        )
        self.assertEqual(preflight.headers.get("Access-Control-Allow-Credentials"), "true")

        # Disallowed origin must NOT get CORS header
        r = self.client.get("/api/auth/status", headers={"Origin": "https://evil.example.com"})
        self.assertIsNone(r.headers.get("Access-Control-Allow-Origin"))

    def test_database_path_uses_environment_override(self):
        import os
        import subprocess
        import sys
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temp_dir:
            expected_path = Path(temp_dir) / "edith.db"
            env = os.environ.copy()
            env["EDITH_DB_PATH"] = str(expected_path)
            result = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "from backend.config import Config; print(Config.DB_PATH)",
                ],
                check=True,
                capture_output=True,
                env=env,
                text=True,
            )

        self.assertEqual(Path(result.stdout.strip()), expected_path)

    def test_cookie_config_local_and_cross_site(self):
        import importlib
        import os
        from backend import config as cfg_mod

        orig = os.environ.get("CROSS_SITE_COOKIES")
        try:
            # Local mode (false/unset)
            os.environ["CROSS_SITE_COOKIES"] = "false"
            importlib.reload(cfg_mod)
            importlib.reload(edith_app)
            self.assertEqual(edith_app.app.config["SESSION_COOKIE_SAMESITE"], "Lax")
            self.assertFalse(edith_app.app.config["SESSION_COOKIE_SECURE"])

            # Cross-site HTTPS mode (true)
            os.environ["CROSS_SITE_COOKIES"] = "true"
            importlib.reload(cfg_mod)
            importlib.reload(edith_app)
            self.assertEqual(edith_app.app.config["SESSION_COOKIE_SAMESITE"], "None")
            self.assertTrue(edith_app.app.config["SESSION_COOKIE_SECURE"])
        finally:
            if orig is None:
                os.environ.pop("CROSS_SITE_COOKIES", None)
            else:
                os.environ["CROSS_SITE_COOKIES"] = orig
            importlib.reload(cfg_mod)
            importlib.reload(edith_app)


if __name__ == "__main__":
    unittest.main()
