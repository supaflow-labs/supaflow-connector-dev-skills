# Standalone Python Sources and Destinations

Use this workflow for a connector in its own Python project, with the Supaflow
CLI owning scaffolding, locks, tests and builds. Both Claude Code
(`/build-supaflow-connector`) and Codex (`$build-supaflow-connector`) use this same
guide. Do not apply the platform phases, Maven commands, Java stub requirements,
or `verify_connector.sh` to a standalone project.

## Establish Inputs and Scope

**No shell on the intended machine? Stop immediately.** Explain that building requires a shell there. Do not look up tools, accounts, workspaces, connectors or catalogs, inspect files, or attempt a build through another integration. A linked device, shared folder or MCP connection alone cannot establish host access. Continue only separately requested hosted tasks through their own authorization checks.

With shell access, establish the machine identity in the target shell and run `supaflow connectors --help` there before inspecting files.

Use supplied values and inspect an existing project's `pyproject.toml` before
asking for missing information:

- `workflow`: optional selection hint, `standalone-cli` for this guide.
- `project_root`: new directory to create, or the existing standalone project.
- `connector_name`: canonical local name, such as `MVP_RECORDS`.
- `group_id`: the intended lowercase group, such as `com.acme`, or the
  organization's existing group. Reservation is needed only at registration.
- `template`: `custom-destination`, `custom-source` (SDK-only MVP), `api-source`, or `sql-source`.
- `version`: a development version such as `0.1.0.dev1` for a new project.
- For a real integration: authentication, objects, fields, pagination, rate
  limits and incremental behavior; credential variable names, never values.
- Only for a requested live test: organization/workspace, running Docker agent
  container, accessible destination/project, and expected source rows.

Choose `custom-source` for the minimal SDK example unless the user's source needs
one of the higher-level adapters. Existing projects keep their chosen template.
For a structured destination use the destination instructions below.

## Prerequisites

Keep readiness checks read-only and offline. Skip `supaflow connectors list` because it reads the authenticated catalog. Before scaffolding or reporting readiness, check `supaflow connectors doctor --help` if `doctor` is available.

- For default Python requirements on a CLI listing `--prerequisites`, run `supaflow connectors doctor --prerequisites --json`. Require exit code 0 and `ready: true` for uv and Python. Never retry a failed check via another method.
- Only for older CLIs without this option or a custom `--requires-python`, check `uv --version` and find an installed interpreter satisfying both the CLI’s `dist/connectors/toolchain.json` range `requiresPython` and the project range (default `projectRequiresPython`). For CLI 0.12.0 defaults, run `uv python find --no-project --system --no-python-downloads --offline --no-config --no-cache -- '>=3.14,<3.15'`. Verify the returned interpreter with `--version`.

If any prerequisite fails or remains unverified, lead with **Scaffolding blocked**. Give the observed result and any known requirement, then stop. A listed template only establishes CLI support. Never install or scaffold during a readiness check.

- Node.js 18+ and Supaflow CLI 0.9.0 or later. Run
  `supaflow connectors --help`; confirm `init`, `check`, `test`, `lock`, and
  `build` exist. If missing, report that the installed CLI lacks the required
  authoring commands; do not edit its feature flag or invent a command.
- Use `connectors doctor` on an existing project for diagnostics.
  Do not install the old all-in-one package as a substitute for the selected SDK/runtime.
- For organization operations, a Supaflow account, CLI authentication and the
  intended organization/workspace. Group reservation and registration require
  an organization administrator or personal-account owner. Use
  [existing CLI setup](https://www.supa-flow.io/docs/cli#enable-access-and-authenticate).
- For deployment, Docker access to the already-running target private agent,
  a compatible agent image, and its persistent storage. Link to the
  [Docker agent guide](https://www.supa-flow.io/docs/settings/agents#deploying-a-self-hosted-docker-agent)
  for enrollment, approval and lifecycle; do not duplicate them here.
- For an E2E test, the agent must reach the source, destination and any required
  dependency sources. Use existing approved fixtures or a sandbox, not a new
  disposable database. Have exact locked SDK/runtime wheels if absent on the
  agent. No runtime-wheel download command is implied by this skill.

Local authoring does not need a CLI login, reserved group, enrolled agent or
live credentials. Use the intended group in the project, but reserve it only
when the user's authorized task includes organization registration. Local
Docker deployment also needs no CLI login or registration.

## Scaffold and Prove the MVP

Use ordinary dependency resolution when downloads are allowed. For a local-only
dependency run, use `--offline` on init, check, test, lock, manifest generate and build. This requires
the selected toolchain and dependencies to be available locally. A working
`uv --version` alone does not establish that the required packages are present.

For a new project, use the CLI rather than hand-writing packaging or locks:

```bash
supaflow connectors init ./mvp-records --template custom-source \
  --name MVP_RECORDS --group com.acme --display-name "MVP Records" \
  --connector-version 0.1.0.dev1
supaflow connectors check --project ./mvp-records
supaflow connectors test --project ./mvp-records
```

Substitute the actual inputs. Do not run `init` over an existing project.
If init reports `LOCK_FAILED`, capture the exact error and check whether the
session can use its dependency cache and write its project and temporary
files. For an offline run, use `uv cache dir` in the same environment to
locate the active cache. Pointing `UV_CACHE_DIR` at an empty scratch directory
hides previously cached packages. If the cache must stay in scratch, use a
writable copy of the relevant existing cache. The error alone does not
identify the cause. Retry only after correcting
a prerequisite, using an unused target if the first attempt left files behind.
If offline resolution lacks a required package, report the missing dependency
when known. Obtain approval before switching to downloads on a restricted run.
Let the CLI generate the new project's locks.

## Build a structured destination

Confirm `supaflow connectors init --help` lists `custom-destination`. If absent,
report that this CLI needs a destination-capable release. The local stdio MCP
tool `connectors_init` accepts the same template when available.

```bash
supaflow connectors init ./orders --template custom-destination --name ORDERS --group com.example
supaflow connectors check --project ./orders
supaflow connectors test --project ./orders
```

Keep the SDK definition's `kind="destination"` and unsupported read behavior.
Declare the actual load modes, naming, staging, explicit load and evolution
policies. Replace temporary JSON lines with durable storage and implement
destination schema discovery. The test writer stores values as text. Validate
real types and nulls against the target. Keep managed provisioning and
credential issuance in the trusted platform runtime.

Use the generated `DestinationHarness` to exercise `map_target`, `stage_rows`
and `load_stage`. Test an existing target, name collisions, additive and rejected
schema changes, empty batches and unsupported writes. Check exact destination
rows and system columns after an append. Regenerate the manifest, refresh locks
after dependency changes and run check, test and build. Install the wheel with
its locked dependencies into a clean environment outside the checkout and
repeat the write and readback through the installed entry point.

## Implement a source

The SDK-only source starter declares a required `recordPrefix` property, discovers
`records` with an `id` primary key, and emits `example-1` and `example-2` when
configured with `example`. Run its generated tests before extending it.

Implement through the project's existing SDK/adapters and tests:

| Area | Required behavior and evidence |
|---|---|
| Definition and properties | Declare actual connection settings and capabilities. Test invalid required configuration without revealing credentials. |
| Connection test | `init` validates configuration/authentication and returns its result. Do not create customer tables or namespaces as a connection probe. |
| Discovery and refresh | `schema` returns the intended objects, fields, types and keys; exercise a second schema request. Use existing SDK/testkit schema validation. `SOURCE_KEY` is the wire identity strategy for source primary keys, not `SOURCE_PRIMARY_KEY`. |
| Source read | Read the discovered object and compare exact expected rows, not just counts. Respect field selection and cancellation; test incremental state only when implemented/advertised. |
| Role boundary | Keep the generated source-only unsupported write behavior. Do not require Java destination stubs or add no-op implementations just to satisfy the platform verifier. |

Edit `src/.../connector.py`, `source.py`, `schemas.py` and the fixture/tests
rather than generated artifact files. Use the generated `ConnectorHarness`
pattern and installed SDK interfaces; do not introduce another test framework,
custom loader, cache, scheduler or database admission checks.

Set any requested minimum agent version on the Python definition using `min_platform_version`. After definition changes, generate the manifest and check again:

```bash
supaflow connectors manifest generate --project ./mvp-records
supaflow connectors check --project ./mvp-records
supaflow connectors test --project ./mvp-records
```

After reviewing dependency edits, run `connectors lock --project ./mvp-records`
explicitly, then the checks/tests. Keep locks in the project. Use
`lock --upgrade-runtime` only when a runtime upgrade is requested. Ordinary
checks/builds do not repair locks or silently change dependencies. Live tests
are opt-in with `test --live`; keep fixture tests independent of real secrets.

```bash
supaflow connectors build --project ./mvp-records --json
```

Compare `connector.min_platform_version` in the generated and packaged `connector.yaml` against the requested value. Correct a mismatch in the Python definition, regenerate, and rebuild before deployment.

Use the returned `artifactDir`, not a guessed filename. Deploy the whole artifact
directory. Never lower compatibility requirements just to make an older agent
accept a new SDK. Use a compatible image and preserve integrity/policy checks.

## Local SDK regression checks

Check `supaflow connectors test --help` for `--suite` and run
`supaflow connectors doctor --project ./orders` with the actual project path.
The SDK suites require compatible testkit and toolchain packages (0.1.1 preview).
A CLI flag or a legacy pytest-only result does not establish SDK coverage.

Run `supaflow connectors test --project ./orders --json` before E2E. Inspect
`checks` or `error.checks`, pytest skips and failures. Report any `untested`
behavior even on success. Review `not_applicable` against declared capabilities.
The full run checks the installed wheel with available fixtures and runs
project pytest from source. Focused runs skip pytest. Use `--suite metadata`,
`projection`, `incremental`, `destination` or `schema-evolution` on source,
or `--suite wheel` on the installed package. Without fixtures, wheel success
can mean only import and construction. Local stdio MCP `connectors_test`
accepts the same `suite` names.

Keep `tests/connector_fixture.py` deterministic. Use disposable local data.
`--offline` controls dependency resolution and cannot prevent project code
from contacting a live service. Use `--live` separately without a suite
only for authorized project tests. Validate the agent runtime separately.

- **Source** — `local_source(work_dir)` yields config. Set
  `CONNECTOR_FIXTURE.sample_records_by_resource` to ordered rows. Include a
  non-key, non-cursor field so projection has something to drop. Cover
  repeated discovery, primary keys, cursor flags, unsupported fields and
  subset reads. Use `QUERY_CASES` for supported filters and limits and
  `STAGED_ROWS` for exact serialized values.
- **Incremental** — Supply `INCREMENTAL_CASES` for each incremental resource.
  Resume from the initial checkpoint and check an empty final window.
- **Destination** — `local_destination(work_dir)` yields `(config, readback)`.
  Read back mapped rows after supported writes and verify rejected writes
  left the target intact. Declare `RESET_TARGET` and `TYPE_CHANGE` expectations.

Both local hooks are context managers. For sources, key each optional case
mapping by resource. `QUERY_CASES` entries pair read options with expected
rows. `STAGED_ROWS` uses CSV text or `None` for each value.
`INCREMENTAL_CASES` entries are ordered triples of `SyncStateRequest`,
expected rows and `SyncStateResponse`. Carry the previous end cursor and
custom state into the next request.

For destinations, `readback(target)` returns dictionaries keyed by mapped
column names. Verify the declared modes (`APPEND`, `MERGE`, `OVERWRITE`,
`TRUNCATE_AND_LOAD` as applicable). Use `"accept"` or `"reject"` for
`RESET_TARGET` and for the STRING to LONG `TYPE_CHANGE` case when testing
schema evolution. Test target reset separately from overwrite.

## Register and Deploy Only Within the Requested Scope

A request to author or locally test a connector is not authorization to register,
deploy, start an agent, publish packages, or change production. Honor any existing
explicit authorization instead of asking again. Do not print API keys, tokens,
private keys, environment files, or raw credential-bearing logs.

When organization registration is requested:

```bash
supaflow auth status
supaflow workspaces list
supaflow workspaces select <workspace-name>
supaflow connectors group register com.acme --json
supaflow connectors dev register --artifact <artifactDir> --json
supaflow connectors dev status <version-id> --artifact <artifactDir> --json
```

One unique group belongs to the organization; repeating the same reservation is
safe, but changing to another group is rejected. It can cover multiple connector
names and vendor display names. Identity comes from group plus local name:
`com.acme` + `MVP_RECORDS` -> `COM_ACME__MVP_RECORDS`; do not add `CUSTOM_`.
Registration sends metadata and locks, makes the version tenant-specific, and
requires no agent. Save its returned type, version ID and artifact identity.

When local deployment is requested, independently of registration:

```bash
supaflow connectors dev deploy --artifact <artifactDir> --name <agent-container>
# If exact SDK/runtime wheels are absent on the agent:
supaflow connectors dev deploy --artifact <artifactDir> --name <agent-container> \
  --runtime-wheels <matching-wheel-directory>
```

Deployment copies/prepares local files without a login or tenant lookup. It does
not register the connector, start/restart the agent or change provisioning mode.
If multiple agents can execute jobs, deploy to each applicable agent. Registration
does not distribute wheels; a job arriving at an agent that still lacks its
custom artifact fails normally. Leave scheduling and routing unchanged.

## Authorized End-to-End Test

Reuse an existing approved private agent and fixtures. Create a datasource from
the registered type and verify its connection and discovered objects:

```bash
supaflow datasources init --connector <registered-type> --name "MVP Source" \
  --role SOURCE --output ./mvp-source.env
# Fill declared settings privately; recordPrefix=example for the unchanged MVP.
supaflow datasources create --from ./mvp-source.env --role SOURCE --json
supaflow datasources catalog <source-id> --refresh --output ./objects.json
```

Wait for discovery to complete; connection success alone is not schema success.
For destination tests use a known fixture source and a project bound to the new destination version. Create resources only within the authorized scope. Review object selections and the generated config before running:

```bash
supaflow pipelines init --source <source-id> --project <project-id> \
  --output ./pipeline-config.json
supaflow pipelines create --name "MVP Pipeline" --source <source-id> \
  --project <project-id> --config ./pipeline-config.json --objects ./objects.json --json
supaflow pipelines sync <pipeline-id> --json
supaflow jobs get <job-id> --json
```

Monitor to a terminal result; queued/running is not success. Check per-object
read/load metrics and query the destination to compare exact expected values
and detect missing/extra rows. Do not add a schedule just to test a sync.
Retain redacted commands and terminal logs, plus actual screenshots when requested.
Close task-owned temporary browsers/profiles and sessions when done; preserve
shared infrastructure, identities, volumes and unrelated user work. Restore any
temporarily changed pins or settings and identify remaining blockers honestly.

## Iteration and Completion

- For changed artifact bytes, bump the development version in `pyproject.toml`,
  regenerate the manifest, refresh dependency locks if needed, and test/build
  again. Do not overwrite a registered/deployed version with different bytes.
- Registration of a new version does not repin existing datasources. For a
  development iteration, create a new test datasource for that version unless
  an existing supported upgrade workflow is explicitly being used.
- Checkout recovery can remove locally deployed artifacts; deploy them again.
- Report the project/template/version, checks actually run, artifact directory,
  and remaining gaps. Report registration/deployment/E2E only if performed.
  Local unit tests do not prove agent compatibility or destination values.
- Do not publish SDK/connector packages or deploy to production unless the user
  separately requested those actions. Installing this skill enables no release.
