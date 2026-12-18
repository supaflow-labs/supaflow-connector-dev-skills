"""Guard host isolation and scaffold prerequisites in both authoring guides."""
import re
import shlex
import unittest
from pathlib import Path


class ConnectorPreflightTests(unittest.TestCase):
    root = Path(__file__).resolve().parents[1]
    guides = (
        "public/build-supaflow-connector/SKILL.md",
        "skills/build-supaflow-connector/references/STANDALONE_CLI_GUIDE.md",
    )

    def test_local_runtime_matches_the_agent_and_authoring_guides(self):
        for path in (*self.guides, "public/manage-supaflow-agent/SKILL.md"):
            with self.subTest(guide=path):
                text = (self.root / path).read_text()
                self.assertIn("Node.js 20+", text)
                self.assertIn("Supaflow CLI 0.13.0", text)

    def test_no_shell_stops_before_lookup(self):
        for path in self.guides:
            with self.subTest(guide=path):
                gate = (self.root / path).read_text().split("supaflow connectors --help", 1)[0]
                self.assertIn("No shell on the intended machine? Stop immediately", gate)
                self.assertIn("Do not look up tools, accounts, workspaces, connectors or catalogs", gate)
                self.assertIn("only separately requested hosted tasks", gate)

    def test_offline_check_uses_installed_interpreter_before_scaffolding(self):
        for path in self.guides:
            with self.subTest(guide=path):
                text = (self.root / path).read_text()
                preflight = text[:text.index("supaflow connectors init ./")]
                for item in ("supaflow connectors --help", "Skip `supaflow connectors list`",
                             "uv --version", "dist/connectors/toolchain.json", "requiresPython",
                             "projectRequiresPython", "--requires-python"):
                    self.assertIn(item, preflight)
                probe = re.search(r"`(uv python find [^`]+)`", preflight)
                self.assertIsNotNone(probe)
                args = shlex.split(probe.group(1))
                self.assertCountEqual(args[3:-2], [
                    "--no-project", "--system", "--no-python-downloads",
                    "--offline", "--no-config", "--no-cache",
                ])
                self.assertEqual(args[-2], "--")
                self.assertTrue(args[-1], "Discovery must use a Python version range")
                self.assertIn("--version", preflight[probe.end():])

    def test_require_successful_readiness_before_scaffold_in_either_guide(self):
        gates = []
        for path in self.guides:
            text = (self.root / path).read_text()
            preflight = text[:text.index("supaflow connectors init ./")]
            check = preflight.index("supaflow connectors doctor --help")
            decision = preflight.index("Scaffolding blocked", check)
            gates.append(preflight[check:preflight.index("\n\n", decision)])
        self.assertEqual(gates[0], gates[1], "The two readiness checks drifted")
        doctor, fallback = gates[0].split("uv python find ", 1)
        self.assertIn("supaflow connectors doctor --prerequisites --json", doctor)
        self.assertIn("ready: true", doctor)
        self.assertIn("exit code 0", doctor)
        self.assertRegex(doctor, r"(?i)(never|do not) (retry|fall back)")
        blocked = fallback.split("Scaffolding blocked", 1)[1].lower()
        self.assertIn("stop", blocked)
        self.assertIn("template", blocked)
