"""The public connector workflow must cover every offline authoring step."""
import unittest
from pathlib import Path


class PublicOfflineCommands(unittest.TestCase):
    def test_offline_sequence_includes_lock_and_manifest_regeneration(self):
        root = Path(__file__).resolve().parents[1]
        skill = (root / "public/build-supaflow-connector/SKILL.md").read_text()
        instructions = next(line for line in skill.splitlines() if "add `--offline`" in line)
        for command in ("init", "check", "test", "lock", "manifest generate", "build"):
            with self.subTest(command=command):
                self.assertIn(f"`{command}`", instructions)
