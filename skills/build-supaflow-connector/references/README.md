# Connector Development Skills

This directory contains standalone CLI and platform-repository workflows for building Supaflow connectors.

For a standalone Python source or structured destination, start with [STANDALONE_CLI_GUIDE.md](STANDALONE_CLI_GUIDE.md). The platform phases, verifier commands, and platform-root requirements in this reference apply only to the platform workflow.

## Codex Quick Start (Codex-Specific)

This section is specific to Codex local skills. Do not assume these install/trigger steps apply to other coding agents.

### 1) Install the skill locally in Codex

```bash
mkdir -p ~/.codex/skills
SKILL_SRC="/absolute/path/to/build-supaflow-connector"
rsync -a "$SKILL_SRC"/ ~/.codex/skills/build-supaflow-connector/
```

Example with this repo:

```bash
rsync -a /path/to/supaflow-connector-dev-skills/skills/build-supaflow-connector/ ~/.codex/skills/build-supaflow-connector/
```

Install a real directory with `rsync`; do not use a symlink. Some Codex skill
registries do not index symlinked skill directories. Validate the installed
copy and start a new session after every skill update.

### 2) Start a new Codex session

Codex loads installed skills at session start. Open a new chat/session after copying the skill.

### 3) Trigger the skill in prompt

Use either syntax:

- `$build-supaflow-connector`
- `Use the build-supaflow-connector skill`

### 4) Standalone CLI prompt (copy/paste)

```text
Use $build-supaflow-connector.

workflow: standalone-cli
project_root: /absolute/path/to/my-source
connector_name: MY_SOURCE
group_id: com.acme
template: custom-source
version: 0.1.0.dev1
Start with the generated MVP and run its lifecycle tests before extending it.
Do not register or deploy until requested.
```

No platform clone is needed. For Claude Code use `/build-supaflow-connector`
with the same inputs. For an existing platform connector, use the platform
example below instead.

### 5) Platform prompt example (copy/paste)

```text
Use $build-supaflow-connector.

platform_root: /absolute/path/to/supaflow-platform
connector_name: stripe
connector_mode: source
auth_type: API key
api_surface: objects=customers,invoices,charges; pagination=cursor; rate_limit=100 req/sec; cursor_fields=created
test_credentials: STRIPE_API_KEY
```

## Skill Documents

| Phase | File | Purpose | Gate Checks |
|-------|------|---------|-------------|
| Standalone | `STANDALONE_CLI_GUIDE.md` | CLI source and destination authoring, tests, registration, local deployment | CLI check/test/build; authorized E2E |
| 1 | `PHASE_1_PROJECT_SETUP.md` | Project structure, pom.xml, shell class | 9, 14, 25 |
| 2 | `PHASE_2_CONNECTOR_IDENTITY.md` | getType, getName, properties, capabilities | 4, 5, 6, 11, 26 |
| 3 | `PHASE_3_CONNECTION_AUTH.md` | setRuntimeContext, init, OAuth | 7, 10 |
| 4 | `PHASE_4_SCHEMA_DISCOVERY.md` | schema(), ObjectMetadata, FieldMetadata | 3.5, 12, 13 |
| 5 | `PHASE_5_READ_OPERATIONS.md` | read(), SyncStateRequest, RecordProcessor | 1, 2, 3, 8 |
| 6 | `PHASE_6_INTEGRATION_TESTING.md` | IT tests, verification | 15, conditional 15.5 |
| 7 | `PHASE_7_WRITE_OPERATIONS.md` | Structured destinations: database/warehouse/file stage(), load() | 16-24, 27 |
| 8 | `PHASE_8_ACTIVATION_TARGETS.md` | API destinations: activation mappings | 3, 12 |
| - | `ANTI_PATTERNS.md` | Common mistakes to avoid | All |
| JDBC | `JDBC_CONNECTOR_GUIDE.md` | **Replaces phases 3-5 for JDBC connectors** | JDBC-specific |
| Python/dlt | `PYTHON_DLT_CONNECTOR_GUIDE.md` | **Replaces Java phases 1-6 for Python/dlt sources** | Python field-selection and read-harness gates |

**JDBC Connectors**: If the connector extends `BaseJdbcConnector` (uses a JDBC driver), follow `JDBC_CONNECTOR_GUIDE.md` instead of phases 3-5. The base class handles read(), schema(), cursor fields, SQL script execution, and cancellation. Source-only JDBC connectors implement source-only stubs. JDBC source+destination connectors then add Phase 7 using the Postgres direct-load pattern.

**Python/dlt Connectors**: If the connector lives under
`python/connectors/supaflow_connector_<name>/` and extends
`DeclarativeDltConnector`, follow `PYTHON_DLT_CONNECTOR_GUIDE.md`. The Python
track requires behavioral field-selection tests at the adapter, source, and
`ReadHarness` layers.

**Destination Phases**:
- **Phase 7**: For structured destinations that create/manage tables or files: direct JDBC databases (Postgres, SQL Server), staged warehouses (Snowflake, BigQuery), and file/lake destinations.
- **Phase 8**: For API destinations (Salesforce, HubSpot) - maps to existing objects, no DDL

## How to Use These Skills

### Cancellation Is Mandatory (Do This In Every Connector)

- Always capture the cancellation supplier from `ConnectorRuntimeContext` and pass it into clients/helpers.
- Check cancellation inside every long-running loop (pagination, per-record, retries/backoff, result iteration).
- JDBC connectors must register/clear statements for cancellation (`registerCurrentStatement` / `clearCurrentStatement`).
- Never swallow or retry `ConnectorException.ErrorType.CANCELLED`.

### For Agents Building Connectors

1. **Read phases sequentially** - Don't skip ahead
2. **Complete the current phase's gate verification** before proceeding to next phase
3. **Read prerequisite classes** listed at the start of each phase
4. **Check ANTI_PATTERNS.md** before and after implementation
5. **Run verification script** after each phase
6. **Apply manual quality guardrails** listed below before handing off

### Agent Instructions Template

```
Build a {ConnectorName} connector following the phased skill approach:

1. Read `references/ANTI_PATTERNS.md` first
2. Complete each phase in order:
   - Phase 1: Project Setup → Run gate verification
   - Phase 2: Identity & Properties → Run gate verification
   - Phase 3: Connection & Auth → Run gate verification
   - Phase 4: Schema Discovery → Run gate verification
   - Phase 5: Read Operations → Run gate verification
   - Phase 6: Integration Testing → Run gate verification
   - Phase 7: Write Operations (structured destinations like Postgres, SQL Server, Snowflake)
   - Phase 8: Activation Targets (API destinations like Salesforce)

3. For each phase:
   - Read the ESSENTIAL READING section first
   - Read the actual core class files listed
   - Implement following the examples
   - Run gate verification before proceeding; fix current-phase check failures and treat later-phase failures as expected until those phases are complete

4. Build a connector-specific implementation prompt from your target API and connector mode (source, destination-database, destination-warehouse, destination-activation, hybrid).

5. Final verification: bash <skill-root>/scripts/verify_connector.sh {name} {platform-root}
   All applicable final-state checks must pass (source checks, setup/dependency/cancellation checks, and destination implementation, maturity, and packaging checks if applicable).

DO NOT proceed to next phase until the current phase's listed checks pass.
Show gate verification output before moving on.
```

## Verification Script

```bash
# Run platform-connector verification using the installed skill package
bash ./scripts/verify_connector.sh {connector-name} {platform-root}

# Optional: export once instead of passing root each time
export SUPAFLOW_PLATFORM_ROOT={platform-root}
bash ./scripts/verify_connector.sh {connector-name}

# Expected for final-state verification: all applicable checks pass.
# During phased work, only the phase's listed checks are expected to be clean.
# Destination connectors also run implementation, maturity, and packaging gates.
```

## Directory Structure

```
build-supaflow-connector/
├── SKILL.md
├── agents/
│   └── openai.yaml
├── scripts/
│   └── verify_connector.sh
└── references/
    ├── README.md
    ├── PORTABILITY.md
    ├── PHASE_1_PROJECT_SETUP.md
    ├── PHASE_2_CONNECTOR_IDENTITY.md
    ├── PHASE_3_CONNECTION_AUTH.md
    ├── PHASE_4_SCHEMA_DISCOVERY.md
    ├── PHASE_5_READ_OPERATIONS.md
    ├── PHASE_6_INTEGRATION_TESTING.md
    ├── PHASE_7_WRITE_OPERATIONS.md
    ├── PHASE_8_ACTIVATION_TARGETS.md
    └── ANTI_PATTERNS.md
```

## Reference Connectors

| Connector | Pattern | Reference For |
|-----------|---------|---------------|
| `supaflow-connector-airtable` | OAuth2 + PAT | Dynamic schema, cursor tracking |
| `supaflow-connector-hubspot` | OAuth2 Auth Code | V2 architecture, YAML config |
| `supaflow-connector-oracle-tm` | Basic Auth | Time-based incremental sync |
| `supaflow-connector-salesforce` | OAuth2 + SOAP | Utility classes, bulk API |
| `supaflow-connector-postgres` | JDBC | **JDBC source+destination reference** (direct local CSV load, BaseJdbcConnector, convertToCanonicalValue, mapTypeByName) |
| `supaflow-connector-generic-jdbc` | JDBC | **JDBC source-only reference** (minimal BaseJdbcConnector subclass) |
| `supaflow-connector-snowflake` | JDBC + Stage | **Staged warehouse destination (Phase 7)** |
| `supaflow-connector-salesforce` | OAuth2 + SOAP | **Activation destination (Phase 8)** |
| `supaflow-connector-salesforce-marketing-cloud` | OAuth2 | SFMC patterns, REST + SOAP |

## Gate Verification Mapping

### Source and Shared Checks

| Check | What It Verifies | Phase |
|-------|-----------------|-------|
| 1 | RecordProcessor lifecycle | 5 |
| 2 | DatasourceInitResponse usage | 3, 5 |
| 3 | Required methods implementation | 5 |
| 3.5 | ObjectMetadata and FieldMetadata requirements | 4 |
| 4 | Version management | 2 |
| 5 | Connector capabilities | 2 |
| 6 | Property annotations | 2 |
| 7 | Connection management | 3 |
| 8 | Incremental sync implementation | 5 |
| 9 | Build configuration | 1 |
| 10 | OAuth implementation | 3 |
| 11 | Naming conventions | 2 |
| 12 | PK and cursor field identification | 4 |
| 13 | Cursor field setting invoked | 4 |
| 14 | Build artifacts not committed | 1 |
| 15 | Integration tests exist | 6 |
| 15.5 | Conditional JDBC source evidence: lossless nested/time projection and bulk metadata parity/performance | JDBC guide, 6 |
| 25 | Parent POM module registration | 1 |
| 26 | Dependency version management | 2 |
| 27 | Cancellation support | 3, 4, 5 |

### Python/dlt Source Checks

| Check | What It Verifies |
|-------|------------------|
| PY1 | Connector directly extends `DeclarativeDltConnector` |
| PY2 | `_create_source` accepts and consumes `selected_fields` |
| PY3 | Source/adapter unit tests prove deselected-field exclusion and incremental/token projection |
| PY4 | Live or `ReadHarness(selected_fields_factory=...)` sparse projection coverage exists |

### Destination Connector Checks (16-24.6)

Auto-detected when connector has `REPLICATION_DESTINATION` or `REVERSE_ETL_DESTINATION` capability.

| Check | What It Verifies | Phase |
|-------|-----------------|-------|
| 16 | Destination capabilities configuration | 7, 8 |
| 17 | mapToTargetObject() implementation | 7, 8 |
| 18 | load() implementation | 7, 8 |
| 19 | stage() implementation | 7, 8 |
| 20 | Direct CSV/COPY load (database) OR staging/COPY INTO (warehouse) OR activation_target (activation) | 7, 8 |
| 21 | MERGE/upsert implementation OR activation_target_field (activation) | 7, 8 |
| 22 | LoadMode handling OR merge_keys (activation) | 7, 8 |
| 23 | DDL/schema evolution OR error/success processors (activation) | 7, 8 |
| 24 | Destination integration tests | 7, 8 |
| 24.5 | Warehouse live IT maturity matrix plus behavioral evidence for all types, system fields, callback/error artifacts, schema evolution, deterministic merge/delete behavior, physical-design preservation, JSON readback, and external-stage cleanup/cost controls | 7 |
| 24.6 | Local-agent deployment packaging (`deploy-local-connector`, provided dependency copy) | 1, 7 |

**Note**: Destination connectors must also implement identifier formatting methods from Phase 4 (`getIdentifierFormatter`, `getIdentifierQuoteString`, `getIdentifierSeparator`, `getFullyQualifiedSchemaName`, `getFullyQualifiedTableName`). The pipeline uses them during mapping even for file-based destinations.

## Manual Quality Guardrails (Required)

These are mandatory in addition to `verify_connector.sh`:

1. **API contract freshness**
   - All examples use `read(ReadRequest)` (not legacy multi-arg signatures).
   - `SyncStateRequest.getCursorPosition()` is treated as `List<IncrementalField>`, never as a scalar string.
   - Source schema discovery sets `sourcePrimaryKey` and `sourceCursorField`; it does not set effective `primaryKey` or `cursorField` directly.

2. **Incremental-window correctness**
   - Any time-based source that can express an exclusive upper bound uses a deterministic
     `[previousCutoff, currentCutoff)` window, including JDBC connectors.
   - JDBC connectors explicitly opt into the base cutoff-time hook; inheriting the base
     count-at-boundary fallback is not sufficient when the database supports `cursor < cutoff`.
   - Cutoff end state stores `value=currentCutoff` with the count contract of the selected SDK helper; result maximums and
     boundary counts do not control advancement.
   - Empty initial baselines return no end cursor and remain initial; empty subsequent
     incremental windows advance to `currentCutoff`.
   - No index-based cursor extraction (`getCursorPosition().get(0)`) in generic templates.

3. **JDBC source fidelity and catalog scale**
   - Lossy nested/temporal JDBC wrappers are repaired in a shared source projection hook before
     ResultSet extraction; live IT asserts named nested fields and exact temporal precision.
   - SQL chunking, JDBC fetch hints, driver protocol pages, and native transport batches/streams
     are reviewed separately against the pinned driver.
   - Bulk metadata preserves the legacy contract and has a bulk-only catalog-scale test with
     object-set parity, positive field coverage, query/time budgets, and an opt-in legacy baseline.

4. **Schema inference consistency**
   - Sample-based schema discovery documents the SDK path: `RecordSupplier -> SchemaGenerator -> SchemaInferenceResult`.
   - If connector-specific heuristics exist, they are documented as post-inference reconciliation, not ad-hoc type guessing everywhere.

5. **Integration test oracle quality**
   - Incremental IT separately validates empty-initial cursor suppression and empty-subsequent
     cursor advancement, in addition to lower/upper bounds.
   - Record mapping IT validates schema-to-record field coverage, not just non-empty reads.
   - Sparse field-selection IT asserts both presence and absence and exercises initial plus incremental request shapes.

6. **Warehouse destination maturity**
   - Live IT proves all load modes, destination table handling, additive and type-change schema evolution, callback row counts, read-back error artifacts, all-type/binary handling, and stage file discovery. Holding callbacks in a list or setting `errorPath` is not evidence.
   - Drop/recreate paths preserve destination-owned physical design where applicable.
   - JDBC destinations review retry classification and log enough stage/query/statement context for smoke-test debugging.
   - A dedicated all-types IT stages, loads, reads back, and exactly compares every canonical
     value; generic `CanonicalType` usage is not coverage.
   - Live IT asserts schema and values for all five `_supa_*` fields.
   - MERGE SQL deterministically chooses same-batch winners by cursor, `_supa_synced`, then
     `_supa_index`.
   - Externally staged warehouses define customer-vs-managed storage ownership, least-privilege
     access, encryption responsibility, normal/failure-path prefix cleanup, and provider-native
     test-spend limits.
