from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from ia_local_dos.config import (
    load_preferences,
    load_secrets,
    save_preferences,
    save_secret,
)


class ConfigPersistenceTests(unittest.TestCase):
    def test_secrets_are_preserved_when_adding_admin_key(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "secrets.env"
            save_secret(path, "OPENAI_API_KEY", "chat-key")
            save_secret(path, "OPENAI_ADMIN_KEY", "admin-key")
            content = path.read_text(encoding="utf-8")
            self.assertIn('OPENAI_API_KEY="chat-key"', content)
            self.assertIn('OPENAI_ADMIN_KEY="admin-key"', content)

    def test_preferences_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "preferences.json"
            expected = {"usage_onboarding_dismissed": True}
            save_preferences(expected, path)
            self.assertEqual(load_preferences(path), expected)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), expected)


if __name__ == "__main__":
    unittest.main()
