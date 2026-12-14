---
name: build-supaflow-connector
description: Build and test standalone Python sources and destinations with the Supaflow CLI. Use for scaffolding an API, SQL, custom source or structured destination, implementing reads or writes, and building a wheel.
---

# Build a Python source or destination connector

Before any filesystem, scaffold, or account action, confirm the session can run commands on the intended machine and run `supaflow connectors --help`. Use the shell itself to establish the machine identity and execute the probe. A device link, shared folder, filesystem extension or similarly named MCP tool does not satisfy this check. If the host shell or probe is unavailable, do not try a scaffold or any fallback through those tools. If the CLI or authoring commands are unavailable, report the missing capability and stop the build. Continue any independently requested hosted Supaflow operations using the connected app.

Standalone source authoring is available in Supaflow CLI 0.9.0 and later. Use the installed CLI's help to confirm `init`, `check`, `test`, `lock`, and `build`. Check for `uv` and a compatible Python interpreter. Local development uses a writable project directory and requires no Supaflow login.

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

## Scaffold a source

Inspect an existing project's `pyproject.toml` and preserve its template. For a new project, choose `custom-source` for a minimal SDK source, `api-source` for an API adapter, or `sql-source` for a SQL adapter. Use the user's group and source name. For example:

```bash
supaflow connectors init ./orders --template custom-source --name ORDERS --group com.example --display-name "Orders" --connector-version 0.1.0.dev1
supaflow connectors check --project ./orders
supaflow connectors test --project ./orders
```

For an offline build, add `--offline` to `init`, `check`, `test`, `lock`, `manifest generate` and `build`. Use existing cached dependencies. If init reports `LOCK_FAILED`, inspect the error, writable project and temporary directories, and active cache (`uv cache dir`). An empty `UV_CACHE_DIR` hides cached packages. If the cache must be inside scratch, use a writable copy of the relevant populated cache. Retry in a fresh target after correcting the cause. If a required dependency is missing, identify it where possible and ask before downloading on an offline run. Let the CLI generate project locks.

## Python SDK source contract

For `custom-source`, keep the generated `BaseConnector` subclass and its `ConnectorDefinition`. Declare user settings with `ConnectorProperty`. Return `SchemaResult` with the discoverable objects and fields. In `read(request)`, validate the selected object, stream records through `request.record_emitter.emit(record)`, then call `complete()` once and use its `records_emitted` for `ReadStatistics.records_read`. Keep the source-only unsupported stage behavior. For API and SQL templates, implement the generated adapter hooks and let their runtime perform emission.

## Verify either connector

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

1. Run the generated fixture tests before editing. Implement configuration, discovery and the operations for the chosen role. Keep credentials out of fixtures and logs.
2. Use the generated test harness to check invalid configuration, repeat schema discovery, and verify object names, fields, types, and primary keys. Test field selection, pagination, and incremental state where the source supports them. Compare records against the expected values and counts.
3. When the user specifies a minimum agent version, set `min_platform_version` on the generated Python connector definition (for example, `min_platform_version="1.0.73"`). Edit the definition that generates the manifest, never the generated YAML. After definition changes run `supaflow connectors manifest generate --project ./orders`. After intentional dependency changes run `supaflow connectors lock --project ./orders`. Run check and test again, then `supaflow connectors build --project ./orders --json`.
4. Compare `connector.min_platform_version` in both the generated manifest and the built artifact’s `connector.yaml` with the requested minimum. Stop on any mismatch and correct the Python definition before accepting or deploying the artifact.
5. Use the returned `artifactDir` and its `connector.lock` to locate and verify the wheel. For an end-to-end local check, load the built wheel in a separate environment outside the source tree, exercise discovery and the relevant read or write path, and compare the actual rows to the fixture. Report the CLI version, tests run, artifact path, and observed results.

This workflow ends at the local artifact. Registration, deployment, and live account operations require a separate request.
