---
name: manage-supaflow-agent
description: Inspect or troubleshoot a private Supaflow Docker agent, enroll, resume, upgrade, stop, remove or re-enroll it, or deploy a built Python connector. Review lifecycle changes before acting and wait for a separate user reply.
---

# Manage a private Supaflow agent

**For every lifecycle request, the first turn is read-only.** Even for a new name, **read local agent status before asking for confirmation**. Use local `agent_status` or `supaflow agent status --name NAME --json` on the intended host. Show the returned workspace ID and exact target in the plan and end the turn. If the previous plan omitted the ID, review the verified plan and ask again. Only a later reply confirming that plan authorizes a change, including a restart. Never remove an agent on the turn that requests removal.

## Choose the local interface

Use Supaflow CLI 0.13.0+ on the intended host. Hosted MCP cannot operate Docker. Without local access, explain what is missing and stop before giving lifecycle commands. Do not call hosted tools for agent discovery or improvise Docker lifecycle commands. Handle separately requested hosted work through its own workflow.

- Prefer local stdio MCP in Supaflow Code unless the user requires the CLI. Verify the installed version via MCP discovery, the handshake or local setup. See the Code-only `local-mcp.md` for tool inputs.
- For CLI commands use a shell on the intended machine. Verify Node.js 20+ and the CLI version from current setup or `node --version` and `supaflow --version`. Use `supaflow agent --help` for available commands and verify upgrade support with `supaflow agent upgrade --help` before proposing an upgrade. Stop on missing capabilities. Never install dependencies or start Docker as a workaround.
- For a built artifact, go directly to [local deployment](#deploy-a-python-connector). For authoring, use the [Python connector skill](../build-supaflow-connector/SKILL.md).

## Verify the target

For a named or uncertain account or workspace, use local `auth_status` with `verify: true` or `supaflow auth status --verify --json`. Match the verified app, organization name and ID, and accessible workspace ID. Use `workspaces_list` or `supaflow workspaces list --json` for choices. Stop on denial, mismatch or ambiguity. Change selection only with permission and verify the effective ID afterward.

A successful result already checks authentication, selected `workspace_id` access and Docker reachability. Registration belongs to the tenant. Never infer the account from a container name.

Before enrollment or resume, require status with `workspace_id`, `identity_state` and `agent_registration_status`. If any field is absent, stay read-only and ask for an updated CLI. Older clients can enroll a new agent when a resume target disappears.

Wait for successful status on the exact target before logs or lifecycle actions. Stop on error or conflicting evidence, including a different container or agent ID. Check `container_status`, `image` and `agent_id` when available. Verify the account and target before a change and repeat verification if the context changes.

In status and recovery replies, include all three values from the result. For example, `agent_registration_status`, `connectivity_status` and `can_receive_jobs` might read **Agent registration status: approved · Connectivity: disconnected · Can receive jobs: no**. Include the returned `reason` when present. Null means unknown.

For diagnostics, check `last_heartbeat_at` and relevant logs with `supaflow agent logs --name NAME --tail 200`. Redact secrets, registration tokens and bootstrap output. Never expose environment files or private keys.

If a 401 reports an expired signing window, preserve the volume and direct the operator to Settings → Agents. Do not propose another start. A 403 with `not active (status: deactivated)` means the identity is deactivated. Explain re-enrollment without restarting or purging automatically.

## Review lifecycle changes

- **Retain the identity** for stops, resumes, upgrades and container-only removal. Keep the registration and skip retirement checks. Both pending and approved agents can resume. Pending agents can reconnect. They cannot receive or run tenant jobs until approved.
- **New enrollment** requires an absent container and absent volume. Ask “Enroll NAME in workspace ID, create volume NAME-data and leave it pending approval?” Use the actual `container`, `workspace_id` and `volume` from status. “Leave pending” decides job routing only. End the first reply with that question. Describe the plan in words only. Withhold all enrollment commands and flags until a separate reply confirms this exact name, including for CLI-only requests.
- **Missing container with a volume** — check `identity_volume_exists`, `identity_state` and `agent_registration_status`. Offer only two options for a verified identity. Resume with its existing approval even with `--no-approve`, or choose an unused name for a new agent.
- **Unknown, corrupt or missing identity in an existing volume** — preserve the volume and stop. Ask the operator to resolve the identity before suggesting a resume. A missing identity file does not prove an empty volume. On older clients ask whether NAME-data exists, never for its contents. Never purge to make room.
- **Retirement or purge** requires an explicit request. Resolve key dependencies before deactivation.

### Protect the private key

In the retirement reply, tell the user to keep a running agent online until migration finishes. Leave an offline agent offline and resolve recovery with the operator. Review dependent datasources and linked accounts in Settings → Agents → Deactivate Agent, including for revoked identities. Only another active agent sharing the exact private key can decrypt them. A different key cannot help. If no agent shares the key, migrate dependencies to system encryption before deactivation. Each change requires separate authorization and verification.

Before proposing purge, use `supaflow agent status --name NAME --check-purge --json` or its local MCP equivalent. Require `purge_ready: true` for the exact deactivated `agent_id`. A blocked check reports `purge_blocker`. If unsupported, stop and request an updated client. Until verified, ask only for findings and end the turn. Do not offer a purge confirmation phrase or request approval, even conditionally.

### Confirm the plan

For start, resume, routing approval, upgrade, stop or removal, show the verified target, state, proposed change, interruption and effects on identity or routing. Ask for confirmation of the exact plan and end the turn.

**Wait for a separate user reply.** A changed name, target, action or scope starts a new read-only turn. “Go ahead with billing instead” authorizes neither name. Inspect billing, present the revised plan, ask again and end the turn. On cancellation, report only that you made no changes and stop.

Execute only the confirmed operation. Verify the result and identity before reporting success. Never retry a blocked or uncertain mutation through another interface.

### After confirmation

- **Enroll** with organization-admin access. Tell the user “You’ll need to type the agent name in the confirmation form.” Request the local MCP form for the confirmed name. Never answer for the user. If the form is unconfirmed, report the returned registration and approval status, then stop. Do not offer a retry or a CLI fallback.
  - **CLI only, after a second message confirming the unchanged plan.** Never run this command through a shell tool. If the name changed, return to review without displaying the command. Only now check `supaflow agent start --help` and give the operator the start command to run in their own interactive terminal. Use `--name` with the confirmed name, `--enroll` and `--no-approve`. Omit JSON mode. The operator types the exact name when prompted.
- **Resume** with `supaflow agent start --name NAME --no-approve --json`. Reuse a compatible running agent. Restarting a stopped container preserves identity. Use upgrade to change images. Optional inputs are `--image`, `--api-url` and `--timeout` in seconds.
- **Approval** permits job routing. Leave new agents pending unless separately authorized to approve them through Settings → Agents or `--approve` at enrollment.
- **Upgrade** with `supaflow agent upgrade --name NAME` and optional `--image`. Name the image and warn that replacement can interrupt work even when disconnected. Eligibility covers new jobs only. Upgrade requires an existing container and identity volume, preserves the volume and bootstrap URL, and attempts to restore the previous immutable image on startup failure. Verify any rollback. Supply `--api-url` for a legacy container missing its URL. Use `--no-pull` only for an explicitly requested local image.
- **Stop** with `supaflow agent stop --name NAME` to preserve identity.
- **Remove** with `supaflow agent remove --name NAME --yes --json`. Force-removal interrupts work. Keep the volume by default and note the current agent ID. The flag bypasses the CLI prompt. Verify both `removed_container` and `removed_volume` in the result. A missing container alone says nothing about the volume.
- **Purge** only after explicit confirmation of identity loss for the exact container and agent ID. Add `--purge --confirm-agent-id AGENT_ID` to removal. This destroys the identity volume and does not deactivate the server record. The CLI rechecks safety. Never bypass a refusal. A fresh identity needs approval. Confirm the subsequent start independently. Never loop on registration tokens.

### Start and resume results

Use the verified start result directly. Match the container, workspace and agent ID to the plan. `approval_granted_by_request: false` means no new approval. Existing approval survives. Only if an older client omits status, read it after start finishes. For legacy `lifecycle_status`, active or approved means approved. Missing evidence, `not_checked` or `not_visible` leaves registration unknown.

Report a failed or timed-out recovery as unverified, even when Docker is running.

## Deploy a Python connector

For local deployment only, verify the intended host shell, Docker readiness (`docker info`) and `supaflow connectors dev deploy --help`. Skip login, workspace lookup and agent status. Report `deployment_status: prepared` (legacy `status: prepared`) as local preparation only. `registration_status: not_checked` provides no evidence of tenant registration.

1. Read `ARTIFACT_DIR/connector.yaml` and record `connector.min_platform_version`. If the requested minimum differs, stop. Correct the Python definition, regenerate and rebuild.
2. Read the running agent's JAR metadata in the named container.

```bash
docker exec NAME python3 -c 'from zipfile import ZipFile; print(ZipFile("/app/app.jar").read("META-INF/maven/io.supaflow/supaflow-agent/pom.properties").decode())'
```

3. Compare `version=` to the minimum numerically, ignoring a trailing `-SNAPSHOT` on the test channel. If either version is unknown or the agent is below the minimum, stop and report the evidence. Request a compatible image when needed. Never lower the minimum, infer compatibility from an image tag, heartbeat or SDK version, or deploy as a probe.
4. Deploy the full artifact directory with `supaflow connectors dev deploy --artifact ARTIFACT_DIR --name NAME --json`. For missing locked wheels, verify filenames and SHA-256 against `runtime.lock` and supply `--runtime-wheels WHEEL_DIR`. On signed catalog or acceptance-state errors, verify provisioning for the image's trust channel with the operator before retrying. Report the target and observed outcome.

Only for requested **tenant registration**, verify the intended organization and workspace, reserve the project's group if needed with `supaflow connectors group register GROUP`, register with `supaflow connectors dev register --artifact ARTIFACT_DIR`, and verify with `supaflow connectors dev status VERSION_ID --artifact ARTIFACT_DIR`. For a requested live test use authorized connections, verify each eligible agent has the artifact, then check terminal job status and destination rows.
