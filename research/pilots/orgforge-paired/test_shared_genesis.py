"""Exercise shared genesis admission before placing any model calls."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from shared_genesis import check_launch, cli_shim, environment, freeze
from study import InvalidStudy, encode


class SharedGenesisControls(unittest.TestCase):
    def test_exact_manifest_and_runtime_single_use(self):
        with TemporaryDirectory() as root:
            root = Path(root)
            original = root / "native"
            stage = root / "attempt"
            expected = {"source": str(original), "model": "gpt-6.2-sol",
                        "reasoning_effort": "low", "input_sha256": "a" * 64}
            with patch("shared_genesis.manifest", return_value=expected):
                fingerprint = freeze(root, original, stage)
                self.assertEqual(check_launch(root, stage, fingerprint), (expected, original))
                with self.assertRaisesRegex(InvalidStudy, "replace an existing"):
                    freeze(root, original, stage)
                with self.assertRaisesRegex(InvalidStudy, "digest does not match"):
                    check_launch(root, stage, "b" * 64)
                (stage / "runtime").mkdir()
                with self.assertRaisesRegex(InvalidStudy, "only once"):
                    check_launch(root, stage, fingerprint)

    def test_provider_swap_and_changed_manifest_are_refused(self):
        with TemporaryDirectory() as root:
            root = Path(root)
            stage = root / "attempt"
            expected = {"source": str(root / "native"), "model": "gpt-6.2-sol"}
            with patch("shared_genesis.manifest", return_value=expected):
                fingerprint = freeze(root, root / "native", stage)
            with patch("shared_genesis.manifest", return_value=expected | {"model": "qwen"}):
                with self.assertRaisesRegex(InvalidStudy, "runtime, or audit changed"):
                    check_launch(root, stage, fingerprint)
            (stage / "manifest.json").write_bytes(encode(expected | {"model": "qwen"}))
            with self.assertRaisesRegex(InvalidStudy, "digest does not match"):
                check_launch(root, stage, fingerprint)

    def test_runtime_environment_drops_api_credentials_and_proxies(self):
        with TemporaryDirectory() as root, patch.dict(os.environ, {
            "OPENAI_API_KEY": "synthetic-test-key", "CODEX_API_KEY": "synthetic-test-key",
            "HTTP_PROXY": "http://example.invalid", "HTTPS_PROXY": "http://example.invalid",
        }):
            runtime = Path(root)
            environment(runtime, "orgforge_aster_paired_fixture_genesis")
            self.assertTrue(all(key not in os.environ for key in (
                "OPENAI_API_KEY", "CODEX_API_KEY", "HTTP_PROXY", "HTTPS_PROXY")))
            self.assertEqual(os.environ["CREWAI_STORAGE_DIR"], str(runtime / "crewai"))
            self.assertIn("127.0.0.1:27031/", os.environ["MONGO_URI"])
            self.assertEqual(os.environ["CREWAI_DISABLE_TELEMETRY"], "true")

    def test_cli_shim_admits_only_account_and_disables_host_tools(self):
        with TemporaryDirectory() as root:
            shim = cli_shim(Path(root))
            content = shim.read_text()
            self.assertIn('forced_login_method="chatgpt"', content)
            self.assertIn('--disable plugins', content)
            self.assertIn('--disable shell_tool', content)
            self.assertIn('--disable unified_exec', content)
            self.assertIn('--disable computer_use', content)
            self.assertIn('[ "$1" = exec ]', content)


if __name__ == "__main__":
    unittest.main(verbosity=2)
