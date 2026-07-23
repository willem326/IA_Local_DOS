from __future__ import annotations

import unittest
from unittest.mock import patch

from ia_local_dos.providers.usage import fetch_openai_org_usage


class UsageTests(unittest.TestCase):
    @patch("ia_local_dos.providers.usage._get_json")
    def test_usage_groups_models_and_costs(self, get_json) -> None:
        get_json.side_effect = [
            {
                "data": [
                    {
                        "results": [
                            {
                                "model": "gpt-5.4-mini-2026-01-01",
                                "input_tokens": 120,
                                "output_tokens": 30,
                                "num_model_requests": 2,
                            },
                            {
                                "model": "gpt-5.4",
                                "input_tokens": 80,
                                "output_tokens": 20,
                                "num_model_requests": 1,
                            },
                        ]
                    }
                ]
            },
            {"data": [{"results": [{"amount": {"currency": "usd", "value": 1.25}}]}]},
        ]
        result = fetch_openai_org_usage(
            "admin-key",
            {
                "L1": {"label": "L1", "limit": 1_000, "models": ["gpt-5.4"]},
                "L2": {"label": "L2", "limit": 2_000, "models": ["gpt-5.4-mini"]},
            },
        )
        self.assertEqual(result["total_tokens"], 250)
        self.assertEqual(result["requests"], 3)
        self.assertEqual(result["quotas"]["L1"]["used"], 100)
        self.assertEqual(result["quotas"]["L2"]["used"], 150)
        self.assertEqual(result["cost_usd"], 1.25)


if __name__ == "__main__":
    unittest.main()
