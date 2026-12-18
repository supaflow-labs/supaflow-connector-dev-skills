"""Packaging and safety invariants for the standalone agent reference."""
import unittest
import shlex
import re
from pathlib import Path


class PublicAgentTests(unittest.TestCase):
    skill = (Path(__file__).resolve().parents[1] / "public/manage-supaflow-agent/SKILL.md").read_text()
    agent, deployment = skill.split("## Deploy a Python connector", 1)

    def test_local_agent_requires_a_verified_target(self):
        for evidence in ("intended host", "Hosted MCP cannot operate Docker", "local-mcp.md",
                         "auth_status", "workspaces_list", "Stop on denial, mismatch or ambiguity",
                         "successful status on the exact target before logs or lifecycle actions",
                         "Stop on error", "container_status", "agent_id"):
            with self.subTest(evidence=evidence):
                self.assertIn(evidence, self.agent)
        self.assertIn("successful result already checks authentication", self.agent)
        self.assertIn("workspace_id", self.agent)
        self.assertIn("verify: true", self.agent)
        self.assertIn("auth status --verify --json", self.agent)

    def test_deployment_only_uses_docker_without_a_tenant_session(self):
        local, registration = self.deployment.split("**tenant registration**")
        self.assertIn("docker info", local)
        self.assertIn("no evidence of tenant registration", local)
        self.assertIn("deployment_status: prepared", local)
        self.assertIn("registration_status: not_checked", local)
        self.assertNotRegex(local, r"supaflow (?:auth|workspaces|agent status|connectors dev register)\b")
        self.assertIn("verify the intended organization and workspace", registration)
        for command in ("group register", "dev register", "dev status"):
            self.assertIn(command, registration)

    def test_retained_identity_and_unknown_registration(self):
        for guard in ("Keep the registration", "registration unknown", "identity_volume_exists",
                      "identity_state", "agent_registration_status", "does not prove an empty volume",
                      "resolve the identity before suggesting a resume",
                      "Resume with its existing approval", "whether NAME-data exists",
                      "Never purge to make room"):
            self.assertIn(guard, self.agent)

    def test_review_precedes_every_lifecycle_write(self):
        before, after = self.agent.split("Wait for a separate user reply")
        self.assertRegex(before, r"Before enrollment or resume.*workspace_id.*identity_state.*agent_registration_status.*stay read-only")
        first = before.split("## Choose the local interface")[0]
        self.assertIn("first turn is read-only", first)
        self.assertIn("`agent_status`", first)
        self.assertIn("`supaflow agent status --name NAME --json`", first)
        self.assertRegex(first, r"returned workspace ID.*omitted the ID.*ask again")
        self.assertIn("end the turn", before)
        # Permission to inspect command help never authorizes the operation.
        for command in ("start", "stop", "upgrade", "remove"):
            prefix = f"supaflow agent {command}"
            self.assertNotIn(prefix, before.replace(f"`{prefix} --help`", ""))
            self.assertIn(f"`{prefix} --name NAME", after)
        self.assertRegex(after, r"supaflow agent start [^`]*--no-approve")
        self.assertIn("Keep the volume by default", after)
        self.assertNotRegex(after, r"supaflow agent remove [^`]*--purge")

    def test_a_name_change_requires_inspection_and_new_consent(self):
        review = self.agent.split("### After confirmation")[0]
        self.assertIn("before asking for confirmation", review)
        for field in ("workspace ID", "NAME-data", "pending approval"):
            self.assertIn(field, review.split("- **New enrollment**")[1].splitlines()[0])
        self.assertRegex(review, r"changed name.*read-only.*neither name.*Inspect .*ask again and end the turn")
        self.assertNotIn("--enroll", review)
        self.assertNotIn("--confirm-enrollment", self.agent)

    def test_interactive_enrollment_and_json_resume_are_distinct(self):
        enroll, resume = self.agent.split("- **Enroll**")[1].split("- **Resume**")
        self.assertIn("Never answer for the user", enroll)
        form, _ = enroll.split("**CLI only", 1)
        self.assertRegex(form, r"unconfirmed.*registration and approval status.*stop")
        self.assertIn("Do not offer a retry or a CLI fallback", form)
        self.assertIn("own interactive terminal", enroll)
        self.assertIn("Never run this command", enroll)
        self.assertIn("without displaying the command", enroll)
        self.assertIn("operator types the exact name", enroll)
        self.assertNotRegex(self.agent, r"supaflow agent start[^`\n]*--enroll")
        self.assertIn("supaflow agent start --help", enroll)
        for flag in ("--name", "--enroll", "--no-approve"):
            self.assertIn(f"`{flag}`", enroll)
        self.assertNotIn("--json", enroll)
        self.assertNotIn("--approve", enroll)
        commands = re.findall(r"`(supaflow agent start --name [^`]+)`", resume)
        self.assertEqual(len(commands), 1)
        self.assertCountEqual(shlex.split(commands[0])[3:], ["--name", "NAME", "--json", "--no-approve"])

    def test_recovery_report_distinguishes_registration_from_one_request(self):
        self.assertRegex(self.agent, r"Pending agents can reconnect\. They cannot receive or run tenant jobs until approved")
        self.assertRegex(self.agent, r"401.*expired.*preserve the volume.*Do not propose another start")
        self.assertRegex(self.agent, r"verified start result directly.*container, workspace and agent ID")
        self.assertRegex(self.agent, r"older client.*after start finishes")
        self.assertNotIn("read local agent status again", self.agent)
        self.assertIn("Agent registration status: approved", self.agent)
        for field in ("agent_registration_status", "connectivity_status", "can_receive_jobs", "reason"):
            self.assertIn(f"`{field}`", self.agent)
        self.assertRegex(self.agent, r"failed or timed-out recovery as unverified")
        self.assertRegex(self.agent, r"approval_granted_by_request: false.*no new approval")
        self.assertRegex(self.agent, r"not_checked.*not_visible.*registration unknown")

    def test_purge_protects_encrypted_resources_and_server_identity(self):
        review, actions = self.agent.split("### Confirm the plan")
        for guard in ("requires an explicit request", "Resolve key dependencies before deactivation",
                      "until migration finishes", "sharing the exact private key",
                      "system encryption before deactivation", "ask only for findings",
                      "Do not offer a purge confirmation phrase"):
            self.assertIn(guard, review)
        self.assertRegex(review, r"agent status .*--check-purge.*purge_ready: true.*deactivated .*agent_id")
        self.assertNotIn("--confirm-agent-id", review)
        for guard in ("does not deactivate the server record", "--purge --confirm-agent-id AGENT_ID",
                      "`removed_container` and `removed_volume`", "Confirm the subsequent start independently"):
            self.assertIn(guard, actions)

    def test_agent_diagnostics_and_upgrade_are_preserved(self):
        self.assertRegex(self.agent, r"Upgrade.*interrupt work even when disconnected")
        for text in ("status --name NAME --json", "logs --name NAME --tail", "Redact secrets",
                     "not active (status: deactivated)", "upgrade --help", "previous immutable image"):
            self.assertIn(text, self.agent)

    def test_deployment_cannot_be_used_to_probe_compatibility(self):
        checks, command = self.deployment.split("supaflow connectors dev deploy --artifact")
        for evidence in ("ARTIFACT_DIR/connector.yaml", "connector.min_platform_version", "pom.properties",
                         "either version is unknown", "below the minimum, stop"):
            self.assertIn(evidence, checks)
        self.assertIn("--runtime-wheels", command)
        self.assertIn("runtime.lock", command)
