# Phase 7: Write Operations (Structured Destination Connectors)

**Objective**: Implement destination connector capabilities: stage(), load(), executeSqlScript(), mapToTargetObject(), and getCapabilitiesConfig().

**Time Estimate**: 120-180 minutes

**Prerequisite**: Phase 1 and Phase 2 completed, plus the applicable source/JDBC setup. This phase is ONLY for connectors that support being a structured destination (database, warehouse, or file/lake destination), not source-only connectors and not activation/API destinations.

---

## Table of Contents

- [Required Methods for Destination Connectors (Do Not Skip)](#required-methods-for-destination-connectors-do-not-skip)
- [Prerequisites](#prerequisites)
- [Cancellation in Stage/Load (Required)](#cancellation-in-stageload-required)
- [Understanding the Destination Flow](#understanding-the-destination-flow)
- [Understanding Key Enums](#understanding-key-enums)
- [Step 1: Implement getCapabilitiesConfig()](#step-1-implement-getcapabilitiesconfig)
- [Step 2: Implement mapToTargetObject()](#step-2-implement-maptotargetobject)
- [Step 3: Implement stage()](#step-3-implement-stage)
- [Step 4: Implement load()](#step-4-implement-load)
- [Step 5: Implement executeSqlScript()](#step-5-implement-executesqlscript)
- [Step 5.5: Propagating Sync Metadata (syncTime, sync_id) Critical](#step-55-propagating-sync-metadata-synctime-sync_id-critical)
- [Step 5.5.1: Preserve the Shared System-Field Contract](#step-551-preserve-the-shared-system-field-contract)
- [Step 6: Update ConnectorCapabilities](#step-6-update-connectorcapabilities)
- [Step 7: Warehouse Destination Maturity Gate](#step-7-warehouse-destination-maturity-gate)
- [Gate Verification](#gate-verification)
- [Common Mistakes to Avoid](#common-mistakes-to-avoid)

---

## Required Methods for Destination Connectors (Do Not Skip)

Even destination-only connectors must implement identifier formatting methods because the pipeline calls them during mapping before stage/load.

**Required:**
- `getCapabilitiesConfig()`
- `mapToTargetObject(...)`
- `stage(...)`
- `load(...)`
- `getIdentifierFormatter()`
- `getIdentifierQuoteString()`
- `getIdentifierSeparator()`
- `getFullyQualifiedSchemaName(...)`
- `getFullyQualifiedTableName(...)`

**Optional:**
- `executeSqlScript(...)` (implement if connector supports SQL; otherwise throw `UnsupportedOperationException`)

**Destination-only connectors may keep these as UnsupportedOperationException:**
- `read(...)`
- `validateReadRequest(...)`
- `identifyCursorFields(...)`

**JDBC destination note:** `BaseJdbcConnector` already implements `getIdentifierFormatter()`, `getFullyQualifiedSchemaName(...)`, and `getFullyQualifiedTableName(...)` using connector-specific quote/separator/catalog/schema settings. For JDBC destinations, read those inherited methods and the Postgres direct database implementation before adding private mapping helpers.

---

## Prerequisites

### Essential Reading (MUST read before starting)

**CRITICAL**: You MUST read these SDK classes before implementing destination operations.

| File | What to Learn | Why It Matters |
|------|---------------|----------------|
| `supaflow-connector-sdk/.../SupaflowConnector.java` | Interface definition | All methods you must implement |
| `supaflow-connector-sdk/.../model/StageRequest.java` | Stage request structure | Inputs for staging data |
| `supaflow-connector-sdk/.../model/StageResponse.java` | Stage response structure | What to return after staging |
| `supaflow-connector-sdk/.../model/LoadRequest.java` | Load request structure | Inputs for loading data |
| `supaflow-connector-sdk/.../model/LoadResponse.java` | Load response structure | What to return after loading |
| `supaflow-connector-sdk/.../model/SqlScriptRequest.java` | SQL script request | Inputs for SQL execution |
| `supaflow-connector-sdk/.../model/SqlScriptResponse.java` | SQL script response | What to return after execution |
| `supaflow-connector-sdk/.../util/ConnectorCapabilitiesConfigBuilder.java` | Capabilities builder | How to define connector capabilities |
| `supaflow-connector-postgres/.../PostgresConnector.java` | Direct database reference | JDBC destination with no external staging |
| `supaflow-connector-snowflake/.../SnowflakeConnector.java` | Staged warehouse reference | Warehouse destination with stage + load |

### Find and Read SDK Classes

```bash
PLATFORM_ROOT="<platform-root>"
REFERENCE_DESTINATION_CONNECTOR="${REFERENCE_DESTINATION_CONNECTOR:-postgres}"

# MUST read these files before proceeding
find "$PLATFORM_ROOT" -name "StageRequest.java" -path "*/supaflow-connector-sdk/*" -exec cat {} \;
find "$PLATFORM_ROOT" -name "StageResponse.java" -path "*/supaflow-connector-sdk/*" -exec cat {} \;
find "$PLATFORM_ROOT" -name "LoadRequest.java" -path "*/supaflow-connector-sdk/*" -exec cat {} \;
find "$PLATFORM_ROOT" -name "LoadResponse.java" -path "*/supaflow-connector-sdk/*" -exec cat {} \;
find "$PLATFORM_ROOT" -name "SqlScriptRequest.java" -path "*/supaflow-connector-sdk/*" -exec cat {} \;
find "$PLATFORM_ROOT" -name "ConnectorCapabilitiesConfigBuilder.java" -path "*/supaflow-connector-sdk/*" -exec cat {} \;

# Read the destination connector reference that matches your target pattern.
# Use postgres for direct JDBC database destinations such as SQL Server.
# Use snowflake for staged warehouse destinations.
grep -A 100 "public StageResponse stage(" \
  "$PLATFORM_ROOT"/connectors/supaflow-connector-"$REFERENCE_DESTINATION_CONNECTOR"/src/main/java/**/*.java
grep -A 100 "public LoadResponse load(" \
  "$PLATFORM_ROOT"/connectors/supaflow-connector-"$REFERENCE_DESTINATION_CONNECTOR"/src/main/java/**/*.java
```

If no destination reference connector exists locally, follow this phase strictly and validate with all destination checks, including maturity and packaging gates, before handoff.

### Confirm Understanding

Before proceeding, you MUST be able to answer:

1. What is the difference between `stage()` and `load()`?
2. What does `LoadMode` contain? (APPEND, MERGE, OVERWRITE, TRUNCATE_AND_LOAD)
3. What is `DestinationTableHandling`? (FAIL, DROP, MERGE)
4. What is `mapToTargetObject()` used for?
5. How does `ConnectorCapabilitiesConfigBuilder` work?
6. What is the `SqlScriptResultProcessor` lifecycle?

---

## Cancellation in Stage/Load (Required)

- Check cancellation during file uploads, batch writes, and any long-running loops.
- For JDBC-based destinations, register/clear statements around COPY/MERGE/DDL queries.
- Do not retry `ConnectorException.ErrorType.CANCELLED`.
- If using executor shutdown waits, poll frequently (1-5s) and honor cancellation immediately.

---

## Understanding the Destination Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                        EXECUTOR                                  │
│                                                                  │
│  1. Calls read() on SOURCE connector                            │
│  2. Writes data to local CSV files                              │
│  3. Calls mapToTargetObject() on DESTINATION connector          │
│  4. Calls stage() to upload data, or receive no-op for direct DB│
│  5. Calls load() to load data into final tables                 │
│  6. May call executeSqlScript() for custom operations           │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    DESTINATION CONNECTOR                         │
│                                                                  │
│  mapToTargetObject(): Map source schema to target format        │
│  stage():   Upload CSV files, or no-op for direct DB load       │
│  load():    Load local/staged data, then apply load mode        │
│  executeSqlScript(): Execute arbitrary SQL                      │
│                                                                  │
│  getCapabilitiesConfig(): Define what the connector supports    │
└─────────────────────────────────────────────────────────────────┘
```

---

## Understanding Key Enums

### LoadMode (How to handle data loading)

| Mode | Description | Use Case |
|------|-------------|----------|
| `APPEND` | Insert all rows (may have duplicates) | Append-only logs, events |
| `MERGE` | Upsert based on primary key | Typical transactional sync |
| `OVERWRITE` | Drop and recreate table | Full refresh |
| `TRUNCATE_AND_LOAD` | Truncate then insert | Full refresh, keep schema |

### DestinationTableHandling (First run behavior)

| Mode | Description | When to Use |
|------|-------------|-------------|
| `FAIL` | Error if table exists | Strict mode |
| `DROP` | Drop existing table | Clean slate |
| `MERGE` | Merge with existing | Preserve data |

---

## Step 1: Implement getCapabilitiesConfig()

This defines what your connector supports and is used by the UI to show/hide options.

Choose the capability shape that matches the destination implementation. Do not copy the staged warehouse settings into a direct JDBC database destination.

### Direct JDBC Database Destination (Postgres, SQL Server)

```java
@Override
public ConnectorCapabilitiesConfig getCapabilitiesConfig() {
    return ConnectorCapabilitiesConfigBuilder.builder()
        .asTraditionalDatabase()
        .requiresStaging(false)
        .requiresExplicitLoadStep(true)
        .canAutoCreateSchema(true)
        .supportsHardDeletes(true)
        // Include only if the connector's CSV loader supports this marker.
        .supportedNullIf(List.of("\\N"))
        .build();
}
```

For this pattern, `stage()` returns `StageResponse.noOp(...)`; `load()` reads `request.getLocalDataPath()` directly.

### Staged Warehouse/File Destination

```java
@Override
public ConnectorCapabilitiesConfig getCapabilitiesConfig() {
    return ConnectorCapabilitiesConfigBuilder.builder()
        // Connector type preset
        .asCloudWarehouse()  // OR .asTraditionalDatabase() OR .asAPIConnector()

        // Load modes this connector supports
        .loadModes(LoadMode.APPEND, LoadMode.MERGE, LoadMode.OVERWRITE, LoadMode.TRUNCATE_AND_LOAD)
        .defaultLoadMode(LoadMode.MERGE)

        // Destination table handling options
        .destinationTableHandlings(DestinationTableHandling.FAIL, DestinationTableHandling.DROP, DestinationTableHandling.MERGE)
        .defaultDestinationTableHandling(DestinationTableHandling.MERGE)

        // Schema capabilities
        .canAutoCreateSchema(true)
        .schemaEvolutionModes(SchemaEvolutionMode.ALLOW_ALL, SchemaEvolutionMode.COLUMN_LEVEL_ONLY)
        .defaultSchemaEvolutionMode(SchemaEvolutionMode.ALLOW_ALL)

        // Staging (for cloud warehouses/file destinations that upload first)
        .supportsStaging(true)
        .requiresStaging(true)  // Set to true if staging is mandatory
        .requiresExplicitLoadStep(true)

        // Other capabilities
        .supportsHardDeletes(true)
        .canPropagateEmptySchema(true)

        // Performance features
        .supportsParallelization(true)
        .supportsCheckpointing(false)

        .build();
}
```

### Convenience Presets

```java
// Cloud data warehouse (Snowflake, BigQuery, Redshift)
.asCloudWarehouse()
// Sets: optimization=COST, modes=COST+LATENCY

// Traditional database (PostgreSQL, SQL Server, MySQL, Oracle)
.asTraditionalDatabase()
// Sets: canAutoCreateSchema=true, hardDeletes=true, optimization=LATENCY

// API-based connector (Salesforce, HubSpot)
.asAPIConnector()
// Sets: hardDeletes=false, canAutoCreateSchema=false, rateLimit=true
```

---

## Step 2: Implement mapToTargetObject()

Maps source object metadata to destination-compatible format.

### Critical Requirements

**YOU MUST:**
1. Apply `NamespaceRules` for schema/table/column names (includes pipeline prefix)
2. Preserve `customAttributes` from source object (connector-specific metadata, not sync metadata)
3. Validate and quote the resulting identifiers according to the destination's distinct
   catalog/schema/table/column rules

**YOU MUST NOT:**
1. Add tracking columns (`_supa_synced`, `_supa_deleted`, `_supa_index`, `_supa_id`,
   `_supa_job_id`)
   - The platform's writer/schema mapper adds these automatically
   - Adding them here will cause duplicates and break schema generation

2. Ignore `NamespaceRules` parameters
   - Pipeline prefix MUST be applied via NamespaceRules
   - Ignoring this causes tables to have wrong names in destination

### Identifier Preservation, Validation, and Collision Safety

Identifier handling has separate responsibilities. Keep them separate:

1. Source discovery returns raw, unquoted identifiers.
2. `NamespaceRules` applies the user-selected namespace policy.
3. The destination validates the result for that identifier class and quotes it when rendering
   SQL.

Under `MIRROR_SOURCE`, preserve every source identifier the destination legally supports. Do not
lowercase, transliterate, strip a leading underscore, or add a prefix merely to avoid quoting.
Quoting is a SQL-rendering mechanism, however; it does not make an invalid dataset, schema,
catalog, bucket, stage, or API resource ID valid. If an unquotable resource namespace is invalid,
fail with a validation error that points the user to an explicit normalizing rule such as
`FIVETRAN_NAMING` or to a valid configured default.

Any lossy transformation must satisfy all of these:

- It is required by the destination or explicitly requested by `NamespaceRules`.
- Null, blank, and empty normalized results are rejected; never fabricate `_`, `n`, or another
  placeholder resource name.
- Collisions are resolved or rejected within the correct scope. For example, if `_sales` and
  `n_sales` would both become `n_sales`, do not silently route both source schemas to one dataset.
- Length truncation uses a stable suffix/hash and the destination's unit (characters versus UTF-8
  bytes).
- Reserved-prefix handling cannot collide with an existing legal identifier.

Test resource namespaces separately from quoted table/column names because destinations often
apply different grammars and length limits to each class.

**File-based destinations (S3, GCS, etc.)**
- Use `NamespaceRules.getSchemaName()` and `getTableName()` even if the destination has no schema.
- Put schema in the **path prefix** (and Glue database, if applicable), not in the file name.
- Use schema + table as distinct path segments; do not concatenate schema/table into a single identifier.
- If a catalog is involved (Glue, Hive, etc.), use the computed schema as the database name and the table name as the table.

```java
@Override
public ObjectMetadata mapToTargetObject(ObjectMetadata sourceObj,
                                        NamespaceRules namespaceRules,
                                        ObjectMetadata existingMappedObj) throws ConnectorException {

    // Step 1: Resolve target catalog/schema/table names using namespace rules
    String targetCatalog = namespaceRules.getDatabaseName(
        getType().toUpperCase(),  // "SNOWFLAKE", "POSTGRES", etc.
        getIdentifierQuoteString(),
        isIdentifierCaseSensitive(),
        getDefaultCatalog(),
        getDefaultSchema(),
        sourceObj.getCatalog(),
        sourceObj.getSchema()
    );

    if (targetCatalog == null) {
        targetCatalog = getDefaultCatalog();
    }

    String targetSchema = namespaceRules.getSchemaName(
        getType().toUpperCase(),
        getIdentifierQuoteString(),
        isIdentifierCaseSensitive(),
        getDefaultCatalog(),
        getDefaultSchema(),
        sourceObj.getCatalog(),
        sourceObj.getSchema()
    );

    if (targetSchema == null) {
        targetSchema = getDefaultSchema();
    }

    String targetTableName = namespaceRules.getTableName(
        getIdentifierFormatter().getKeywordProvider().getReservedKeywords(),
        getType().toUpperCase(),
        getIdentifierQuoteString(),
        isIdentifierCaseSensitive(),
        getDefaultCatalog(),
        getDefaultSchema(),
        sourceObj.getCatalog(),
        sourceObj.getSchema(),
        sourceObj.getName()
    );

    if (targetTableName == null) {
        throw new ConnectorException(
            "Table name is null after applying namespace rules for source: " + sourceObj.getName(),
            ConnectorException.ErrorType.VALIDATION_ERROR
        );
    }

    // Step 2: Apply connector-specific naming conventions
    // (e.g., Snowflake uppercases unquoted identifiers)
    targetCatalog = applyNamingConvention(targetCatalog);
    targetSchema = applyNamingConvention(targetSchema);
    targetTableName = applyNamingConvention(targetTableName);

    // Step 3: Create target ObjectMetadata
    ObjectMetadata mappedObj = new ObjectMetadata();
    mappedObj.setCatalog(targetCatalog);
    mappedObj.setSchema(targetSchema);
    mappedObj.setName(targetTableName);
    mappedObj.setDescription(sourceObj.getDescription());
    mappedObj.setType(sourceObj.getType());
    mappedObj.setSkipped(sourceObj.getSkipped());
    mappedObj.setSkippedReason(sourceObj.getSkippedReason());
    mappedObj.setSelected(sourceObj.getSelected());
    mappedObj.setPrimaryKeyLocked(sourceObj.getPrimaryKeyLocked());
    mappedObj.setCursorFieldLocked(sourceObj.getCursorFieldLocked());

    // Preserve connector-specific metadata
    if (sourceObj.getCustomAttributes() != null) {
        mappedObj.setCustomAttributes(new HashMap<>(sourceObj.getCustomAttributes()));
    }

    // Step 4: Set fully qualified name
    setFullyQualifiedNames(mappedObj, targetCatalog, targetSchema, targetTableName);

    // Step 5: Map each field
    List<FieldMetadata> mappedFields = new ArrayList<>();
    if (sourceObj.getFields() != null) {
        for (FieldMetadata sourceField : sourceObj.getFields()) {
            FieldMetadata mappedField = mapToTargetField(
                sourceObj, namespaceRules, sourceField, targetTableName, existingMappedObj
            );
            mappedFields.add(mappedField);
        }
    }
    mappedObj.setFields(mappedFields);

    // Step 6: Populate formatted names for DDL generation
    populateFormattedNames(mappedObj);

    return mappedObj;
}

/**
 * Maps a source field to target field with proper naming and type conversion.
 */
private FieldMetadata mapToTargetField(ObjectMetadata sourceObj,
                                       NamespaceRules namespaceRules,
                                       FieldMetadata sourceField,
                                       String targetTableName,
                                       ObjectMetadata existingMappedObj) throws ConnectorException {

    // Get target column name from namespace rules
    String targetColumnName = namespaceRules.getColumnName(
        getIdentifierFormatter().getKeywordProvider().getReservedKeywords(),
        getType().toUpperCase(),
        getIdentifierQuoteString(),
        isIdentifierCaseSensitive(),
        getDefaultCatalog(),
        getDefaultSchema(),
        sourceObj.getCatalog(),
        sourceObj.getSchema(),
        sourceObj.getName(),
        sourceField.getName()
    );

    if (targetColumnName == null) {
        throw new ConnectorException(
            "Column name is null after applying namespace rules for: " + sourceField.getName(),
            ConnectorException.ErrorType.VALIDATION_ERROR
        );
    }

    // Apply naming convention
    targetColumnName = applyNamingConvention(targetColumnName);

    // Create mapped field
    FieldMetadata mappedField = new FieldMetadata();
    mappedField.setName(targetColumnName);
    mappedField.setDescription(sourceField.getDescription());
    mappedField.setSelected(sourceField.getSelected());
    mappedField.setNillable(sourceField.getNillable());
    mappedField.setPrimaryKey(sourceField.getPrimaryKey());
    mappedField.setSourcePrimaryKey(sourceField.getSourcePrimaryKey());
    mappedField.setPrimaryKeyCapable(sourceField.getPrimaryKeyCapable());
    mappedField.setCursorField(sourceField.getCursorField());
    mappedField.setSourceCursorField(sourceField.getSourceCursorField());
    mappedField.setCursorCapable(sourceField.getCursorCapable());
    mappedField.setFilterable(sourceField.getFilterable());

    // Map canonical type (may widen if existing field has wider type)
    CanonicalType targetType = sourceField.getCanonicalType();
    if (existingMappedObj != null) {
        FieldMetadata existingField = existingMappedObj.getField(targetColumnName);
        if (existingField != null &&
            TypeHierarchy.isSubtypeOf(sourceField.getCanonicalType(), existingField.getCanonicalType())) {
            targetType = existingField.getCanonicalType();
        }
    }
    mappedField.setCanonicalType(targetType);

    // Map to connector-specific data type. This is a connector-private helper,
    // not a BaseJdbcConnector hook. Follow PostgresDataTypeMapper's static pattern.
    String nativeType = {Name}DataTypeMapper.mapFromCanonicalType(
        targetType, sourceField.getPrecision(), sourceField.getScale());
    mappedField.setOriginalDataType(nativeType);

    // Copy precision/scale
    mappedField.setPrecision(sourceField.getPrecision());
    mappedField.setScale(sourceField.getScale());

    return mappedField;
}

// Implement {Name}DataTypeMapper.mapFromCanonicalType(...) in the connector module,
// or call the existing connector-specific mapper directly if one already exists.
```

### Destination Physical Nullability Contract

`FieldMetadata.nillable` describes the source. It is not a destination `NOT NULL` instruction.
Supaflow destination data columns are physically nullable, including source primary keys and other
fields discovered as non-nullable. Build both staging and target DDL with nullable data fields, and
add new columns to existing warehouse tables as nullable.

This is required because:

- Staging can receive sparse hard-delete tombstones that contain only identity/system fields.
- A source can later relax `NOT NULL`; the destination must accept the first real null without a
  constraint migration.
- Warehouses commonly reject adding a required column to a populated table.

System fields may follow an established destination-specific shared convention, but connector code
must not infer data-column constraints from source nullability. Add a regression that starts with
`FieldMetadata.setNillable(false)` and inspects both the stage and target physical schemas.

Do not add a compatibility path solely for tables created by an unreleased development revision.
If a released connector or an explicit adopted-table contract can leave required physical columns,
then add and test a real relaxation/compatibility path; otherwise keep the implementation focused
on the final create/evolution contract.

---

## Step 3: Implement stage()

For direct JDBC database destinations, `stage()` is a no-op because `load()` reads local CSV files directly from `LoadRequest.getLocalDataPath()`.

```java
@Override
public StageResponse stage(StageRequest request) throws ConnectorException {
    return StageResponse.noOp("Direct database load - no staging required");
}
```

For staged warehouse/file destinations, upload data files to a staging location (cloud storage, internal stage, etc.) and return the actual stage location for `load()`.

```java
@Override
public StageResponse stage(StageRequest request) throws ConnectorException {
    try {
        String stageLocation = uploadToStage(
            request.getLocalDataPath(),
            request.getMetadataMapping(),
            request.getFileFormat(),
            request.getCallback()
        );
        return StageResponse.success(stageLocation);
    } catch (Exception e) {
        log.error("Failed to stage data", e);
        throw new ConnectorException(
            "Stage failed: " + e.getMessage(),
            e,
            ConnectorException.ErrorType.IO_ERROR
        );
    }
}

/**
 * Implementation-specific staging logic.
 * Returns the stage location path for use in load().
 */
protected String uploadToStage(String localDataPath,
                               PipelineMetadataMappingAndSourceMetadataCatalog metadataMapping,
                               FileFormat fileFormat,
                               ConnectorCallback callback) throws Exception {

    // Example for Snowflake:
    // 1. Create internal stage if doesn't exist
    // 2. PUT files from localDataPath to stage
    // 3. Return stage path (e.g., "@MY_STAGE/pipeline_123/")

    // Example for S3-backed destinations:
    // 1. Upload files to S3 bucket
    // 2. Return S3 path (e.g., "s3://bucket/prefix/")

    throw new UnsupportedOperationException("uploadToStage must be implemented");
}
```

### For Connectors That Don't Need Staging

If your connector loads directly from local files (no staging area):

```java
@Override
public StageResponse stage(StageRequest request) throws ConnectorException {
    // No staging needed - load() will read directly from localDataPath
    return StageResponse.noOp("Direct load mode - no staging required");
}
```

Do not return `StageResponse.success("No data to stage")` for a direct database destination. A success response with a string argument represents a stage location; use `StageResponse.noOp(...)` when no stage exists.

---

## Step 4: Implement load()

Loads data into target tables. Direct JDBC database destinations read local CSV files from `request.getLocalDataPath()`. Staged warehouse/file destinations read from `request.getStageLocation()`.

```java
@Override
public LoadResponse load(LoadRequest request) throws ConnectorException {
    try {
        // DDL-only mode: just create/alter tables, no data load
        if (request.isDdlOnly()) {
            executeDdl(request.getMetadataMapping());
            return LoadResponse.success("DDL executed");
        }

        // Zero rows: create empty table structure
        if (request.isZeroRows()) {
            createEmptyTable(request.getMetadataMapping());
            return LoadResponse.success("Empty table created");
        }

        // Check if we have staged data
        if (request.getStageLocation() != null && !request.getStageLocation().isEmpty()) {
            // COPY INTO path (from staging)
            executeCopyInto(
                request.getStageLocation(),
                request.getMetadataMapping(),
                request.getFileFormat(),
                request.getCallback(),
                request.isZeroRows(),
                request.isDdlOnly()
            );

            // Then execute MERGE to final table
            executeMerge(
                request.getLoadMode(),
                request.getDestinationTableHandlingMode(),
                request.getMetadataMapping(),
                request.getCallback()
            );

            return LoadResponse.success("COPY + MERGE executed");

        } else if (request.getLocalDataPath() != null) {
            // Direct load path (from local files)
            return executeDirectLoad(
                request.getLocalDataPath(),
                request.getLoadMode(),
                request.getDestinationTableHandlingMode(),
                request.getMetadataMapping(),
                request.getCallback()
            );

        } else {
            throw new ConnectorException(
                "Neither stageLocation nor localDataPath provided",
                ConnectorException.ErrorType.VALIDATION_ERROR
            );
        }

    } catch (Exception e) {
        log.error("Load failed", e);
        throw new ConnectorException(
            "Load failed: " + e.getMessage(),
            e,
            ConnectorException.ErrorType.SQL_ERROR
        );
    }
}
```

### Direct JDBC Database Load (Postgres Pattern)

Use this pattern for SQL Server-style database destinations:

1. Validate `metadataMapping`, `callback`, `fileFormat`, and `localDataPath`.
2. Handle `request.isDdlOnly()` and `request.isZeroRows()` before requiring data files.
3. Populate formatted names on the mapped target metadata.
4. Create schema and an in-database staging table.
5. Discover only `success_part_*.csv.gz` under `request.getLocalDataPath()`.
6. Bulk-load those local files into the staging table.
7. Set tracking columns from `request.getSyncTime()` and `request.getJobDetailsId()`.
8. Execute the requested `LoadMode` and `DestinationTableHandling`.
9. Drop staging tables in a `finally` block.

Do not implement SQL Server destination loading as an external-stage upload unless the connector actually uses an external stage. SQL Server should adapt the Postgres direct-load structure to SQL Server DDL, bulk insert/copy mechanics, and `MERGE` syntax.

### Execute COPY INTO (Cloud Warehouses)

```java
/**
 * Executes COPY INTO from stage to staging table.
 */
protected void executeCopyInto(String stageLocation,
                               PipelineMetadataMappingAndSourceMetadataCatalog metadataMapping,
                               FileFormat fileFormat,
                               ConnectorCallback callback,
                               boolean zeroRows,
                               boolean isDdlOnly) throws Exception {

    ObjectMetadata objectMetadata = metadataMapping.getMappedMergedSourceMetadata();

    // 1. Create staging table (clone of target structure)
    String stageTableName = createStageTable(objectMetadata);

    // 2. Skip COPY if no data
    if (zeroRows) {
        log.info("No data to load - created empty staging table");
        callback.update(new CallbackStatusDto(
            0L, 0L, 0L, 0L, null, 0L, null, null, null, null,
            System.currentTimeMillis(), System.currentTimeMillis(),
            null, "Created empty staging table", null, CallbackStatus.ENDED
        ));
        return;
    }

    // 3. Create file format
    String fileFormatName = createFileFormat(objectMetadata, fileFormat);

    // 4. Execute COPY INTO
    String copyIntoSql = buildCopyIntoSql(objectMetadata, stageTableName, fileFormatName, stageLocation);
    executeStatement(copyIntoSql);

    // 5. Report progress
    callback.update(new CallbackStatusDto(
        /* rowsParsed, rowsLoaded, errors, files, etc. */
        "COPY INTO completed", null, CallbackStatus.ENDED
    ));
}
```

### Execute MERGE (Final Load)

```java
/**
 * Executes MERGE from staging table to target table.
 */
protected void executeMerge(LoadMode loadMode,
                            DestinationTableHandling destinationTableHandlingMode,
                            PipelineMetadataMappingAndSourceMetadataCatalog metadataMapping,
                            ConnectorCallback callback) throws Exception {

    ObjectMetadata stageMetadata = metadataMapping.getMappedMergedSourceMetadata();
    ObjectMetadata expectedDestMetadata = metadataMapping.getMappedLastAppliedSourceMetadata();

    boolean isFirstRun = expectedDestMetadata == null;
    boolean targetExists = checkTableExists(stageMetadata);

    List<String> sqlStatements = new ArrayList<>();

    if (!targetExists) {
        // First time: rename staging table to target
        sqlStatements.addAll(buildRenameQuery(stageMetadata));
    } else {
        // Target exists: apply load mode
        switch (loadMode) {
            case OVERWRITE:
                sqlStatements.addAll(buildDropAndRenameQuery(stageMetadata));
                break;

            case TRUNCATE_AND_LOAD:
                sqlStatements.add("TRUNCATE TABLE " + getFullyQualifiedName(stageMetadata));
                sqlStatements.add(buildInsertSql(stageMetadata));
                break;

            case APPEND:
                sqlStatements.add(buildInsertSql(stageMetadata));
                break;

            case MERGE:
                sqlStatements.add(buildMergeSql(stageMetadata));
                break;
        }
    }

    // Execute all SQL statements
    for (String sql : sqlStatements) {
        executeStatement(sql);
    }

    // Cleanup staging table (if not renamed)
    if (targetExists && loadMode != LoadMode.OVERWRITE) {
        dropStageTable(stageMetadata);
    }

    callback.update(new CallbackStatusDto(
        "MERGE completed", null, CallbackStatus.ENDED
    ));
}
```

---

## Step 5: Implement executeSqlScript()

Executes arbitrary SQL scripts against the database.

**Note**: For JDBC-based connectors, `BaseJdbcConnector` provides a complete implementation. You typically don't need to override this unless you have special requirements.

```java
@Override
public SqlScriptResponse executeSqlScript(SqlScriptRequest request) throws ConnectorException {
    // For JDBC connectors: use super implementation
    return super.executeSqlScript(request);

    // For non-JDBC connectors: implement custom logic
}
```

### Custom Implementation (Non-JDBC)

```java
@Override
public SqlScriptResponse executeSqlScript(SqlScriptRequest request) throws ConnectorException {
    if (request == null || request.getScriptContent() == null || request.getProcessor() == null) {
        throw new ConnectorException(
            "Invalid request: scriptContent and processor are required",
            ConnectorException.ErrorType.VALIDATION_ERROR
        );
    }

    long startTime = System.currentTimeMillis();
    int statementsExecuted = 0;
    SqlScriptResultProcessor processor = request.getProcessor();

    try {
        // Parse SQL into individual statements
        List<String> statements = parseSqlStatements(request.getScriptContent());

        for (int i = 0; i < statements.size(); i++) {
            String statement = statements.get(i);
            int statementIndex = i + 1;

            try {
                processor.onStatementStart(statementIndex, statement);
                long statementStartTime = System.currentTimeMillis();

                if (isSelectStatement(statement)) {
                    // Stream SELECT results through processor
                    executeSelectAndStream(statement, statementIndex, processor);
                } else {
                    // Execute DML/DDL
                    int rowsAffected = executeDmlDdl(statement);
                    long executionTime = System.currentTimeMillis() - statementStartTime;
                    processor.onStatementComplete(statementIndex, rowsAffected, executionTime);
                }

                statementsExecuted++;

            } catch (Exception e) {
                log.error("Statement {} failed: {}", statementIndex, e.getMessage());
                processor.onStatementError(statementIndex, e);

                SqlScriptProcessingResult result = processor.onScriptComplete(false);
                return SqlScriptResponse.builder()
                    .success(false)
                    .statementsExecuted(statementsExecuted)
                    .errorMessage("Statement " + statementIndex + " failed: " + e.getMessage())
                    .processingResult(result)
                    .build();
            }
        }

        SqlScriptProcessingResult result = processor.onScriptComplete(true);
        long totalTime = System.currentTimeMillis() - startTime;

        return SqlScriptResponse.success(totalTime, statementsExecuted, result);

    } catch (Exception e) {
        log.error("Script execution failed", e);
        SqlScriptProcessingResult result = processor.onScriptComplete(false);
        return SqlScriptResponse.builder()
            .success(false)
            .errorMessage("Script failed: " + e.getMessage())
            .processingResult(result)
            .build();
    }
}
```

---

## Step 5.5: Propagating Sync Metadata (syncTime, sync_id) Critical

### The Problem

Destination connectors need to use the **SAME** sync metadata as ingestion:
- **syncTime**: The ingestion cutoff timestamp for the job
- **sync_id**: The job ID for tracking which sync wrote which data
  - `syncTime` is derived from `SyncStateRequest.cutoffTime` (persisted in endState) and passed to stage/load by the pipeline.

**ANTI-PATTERN**: Using `Instant.now()` or `UUID.randomUUID()` creates inconsistency:
```java
// WRONG - Different time than ingestion
Instant syncTime = Instant.now();  // Will be different in stage() vs load()

// WRONG - Not the actual job ID
String syncId = UUID.randomUUID().toString();  // Random, not job_id
String syncId = jobContext.toString();  // Object reference, not ID
```

### The Solution: Use request.syncTime + request.jobDetailsId

The pipeline sets `syncTime` and `jobDetailsId` on both `StageRequest` and `LoadRequest`. Treat them as required where the destination writes partition metadata or tracking columns. Do not compute your own sync time or sync ID in the connector.

```java
@Override
public StageResponse stage(StageRequest request) throws ConnectorException {
    Instant syncTime = request.getSyncTime();
    if (syncTime == null) {
        throw new ConnectorException("syncTime is required in StageRequest",
            ConnectorException.ErrorType.VALIDATION_ERROR);
    }
    String syncId = request.getJobDetailsId();
    if (syncId == null || syncId.isBlank()) {
        throw new ConnectorException("jobDetailsId is required in StageRequest",
            ConnectorException.ErrorType.VALIDATION_ERROR);
    }

    // Use this syncTime for:
    // - Partition values (year/month/day/hour)
    // - _supa_synced column value
    // - File timestamps
}

@Override
public LoadResponse load(LoadRequest request) throws ConnectorException {
    Instant syncTime = request.getSyncTime();
    if (syncTime == null) {
        throw new ConnectorException("syncTime is required in LoadRequest",
            ConnectorException.ErrorType.VALIDATION_ERROR);
    }
    String syncId = request.getJobDetailsId();
    if (syncId == null || syncId.isBlank()) {
        throw new ConnectorException("jobDetailsId is required in LoadRequest",
            ConnectorException.ErrorType.VALIDATION_ERROR);
    }

    // Use for Glue partitions, table metadata, MERGE conditions, etc.
}
```

#### 2. Getting sync_id

```java
private String getSyncId(LoadRequest request) throws ConnectorException {
    String syncId = request.getJobDetailsId();
    if (syncId == null || syncId.isBlank()) {
        throw new ConnectorException("jobDetailsId is required in LoadRequest",
            ConnectorException.ErrorType.VALIDATION_ERROR);
    }
    return syncId;
}
```

#### 3. Using in Partitions/Metadata

```java
// Example: S3 partitions
String year = String.format("%04d", syncTime.atZone(ZoneOffset.UTC).getYear());
String month = String.format("%02d", syncTime.atZone(ZoneOffset.UTC).getMonthValue());
String day = String.format("%02d", syncTime.atZone(ZoneOffset.UTC).getDayOfMonth());
String hour = String.format("%02d", syncTime.atZone(ZoneOffset.UTC).getHour());

String s3Path = String.format("%s/year=%s/month=%s/day=%s/hour=%s/sync_id=%s/",
    basePrefix, year, month, day, hour, syncId);

// Example: Glue catalog partition
Map<String, String> partitionValues = new HashMap<>();
partitionValues.put("YEAR", year);
partitionValues.put("MONTH", month);
partitionValues.put("DAY", day);
partitionValues.put("HOUR", hour);
partitionValues.put("SYNC_ID", syncId);
```

### Why This Matters

Without consistent sync metadata:
- Partitions have inconsistent timestamps
- `_supa_synced` doesn't match actual sync time
- `_supa_job_id` is detached from the job, so data lineage is lost
- Incremental syncs may skip or duplicate data

---

## Step 5.5.1: Preserve the Shared System-Field Contract

The production writer owns all five system fields:

| Field | Required meaning |
|-------|------------------|
| `_supa_synced` | Request sync time |
| `_supa_deleted` | Shared hard-delete marker |
| `_supa_index` | Shared deterministic input order |
| `_supa_id` | Shared SDK identity derived from effective primary keys |
| `_supa_job_id` | Request job details ID |

Destination code maps and loads these fields but MUST NOT generate different values or redefine
their semantics. Do not copy a hashing algorithm into the loader. Build integration input through
the production `RecordWritePlan` and writer/system-field enrichment path.

Live IT must assert:

1. all five fields appear exactly once in the physical destination schema;
2. each has the destination's expected physical type;
3. a known row has the exact sync time, delete marker, input index, shared `_supa_id`, and job ID;
4. append, merge/update, and hard-delete paths retain the same identity rules.

Schema-only assertions are insufficient because drift usually occurs while enriching or loading
values rather than while constructing metadata.

---

## Step 5.6: CSV File Discovery in stage() or load() Critical

### The Problem

The platform writes CSV files with a specific naming convention, but the pattern is not obvious. Staged warehouse/file destinations usually discover these files in `stage()`. Direct JDBC database destinations discover them in `load()`.

### Platform CSV Naming Convention

The executor writes TWO types of CSV files to `localDataPath`:

| File Pattern | Contents | Usage |
|--------------|----------|-------|
| `success_part_*.csv.gz` | Successfully processed records | Upload these to destination |
| `error_part_*.csv.gz` | Records that failed processing | DO NOT upload these |

**ANTI-PATTERN**: Looking for `<table_name>_*.csv`:
```java
// WRONG - This pattern doesn't match platform output
filter(p -> p.getFileName().toString().startsWith(tableName + "_"))
```

### The Solution

```java
@Override
public StageResponse stage(StageRequest request) throws ConnectorException {
    Path localDataPath = Paths.get(request.getLocalDataPath());

    // Find success CSV files - use correct pattern
    List<Path> csvFiles;
    try (Stream<Path> paths = Files.walk(localDataPath)) {
        csvFiles = paths
            .filter(Files::isRegularFile)
            .filter(p -> {
                String filename = p.getFileName().toString();
                // CORRECT - Match platform naming
                return filename.startsWith("success_part_") && filename.endsWith(".csv.gz");
            })
            .collect(Collectors.toList());
    }

    if (csvFiles.isEmpty()) {
        log.info("No data files to stage");
        return StageResponse.noOp("No data files to stage");
    }

    log.info("Found {} CSV files to stage", csvFiles.size());

    // Process each CSV file
    String stageLocation = buildStageLocation(request);
    for (Path csvFile : csvFiles) {
        checkCancellation("file upload");
        uploadToStaging(csvFile, stageLocation, request);
    }

    return StageResponse.success(stageLocation);
}
```

### Alternative: Pattern Matching

```java
// Using glob pattern
PathMatcher matcher = FileSystems.getDefault()
    .getPathMatcher("glob:**/success_part_*.csv.gz");

List<Path> csvFiles = Files.walk(localDataPath)
    .filter(matcher::matches)
    .collect(Collectors.toList());
```

### Why This Matters

Without correct CSV discovery:
- `stage()` finds no files, uploads nothing
- Load fails silently (no data in staging area)
- Tests pass with simplified filenames but production fails
- Error records get uploaded to destination

---

## Step 5.7: CSV Parsing Must Honor CsvFileFormat (If You Parse Locally)

If the destination reads CSV files locally (e.g., S3/GCS converting CSV → Parquet),
you MUST use the `CsvFileFormat` from `StageRequest.getFileFormat()` to configure parsing.

**Required handling:**
- `skipHeader` (number of header rows; CursorTracking writes 2 rows)
- `fieldDelimiter`
- `fieldOptionallyEnclosedBy` (quote char)
- `escape`
- `trimSpace`
- `skipBlankLines`
- `nullIf` and `emptyFieldAsNull`
- `binaryFormat` (BASE64 vs raw bytes)

**Do NOT** auto-detect header rows or delimiters. The pipeline already sets a canonical CSV format.

---

## Step 6: Update ConnectorCapabilities

Update `getConnectorCapabilities()` to include destination capability:

```java
@Override
public Set<ConnectorCapabilities> getConnectorCapabilities() {
    return EnumSet.of(
        ConnectorCapabilities.REPLICATION_SOURCE,      // Can be a source
        ConnectorCapabilities.REPLICATION_DESTINATION  // Can be a destination
    );
}
```

---

## Step 7: Warehouse Destination Maturity Gate

Passing the structural destination checks is not enough for a warehouse destination. Before handing off for broad source-to-destination smoke tests, prove the behaviors below with unit tests plus live IT where the behavior depends on the warehouse engine.

### Required Live IT Matrix

For cloud warehouse destinations, create live integration tests that cover:

1. **All load modes**
   - `LoadMode.APPEND`: duplicate primary keys remain duplicated.
   - `LoadMode.MERGE`: existing primary keys update and new keys insert.
   - `LoadMode.TRUNCATE_AND_LOAD`: target data is cleared then replaced.
   - `LoadMode.OVERWRITE`: target table is recreated and loaded.

2. **First-run destination table handling**
   - `DestinationTableHandling.FAIL`: existing target table fails before destructive changes.
   - `DestinationTableHandling.DROP`: existing target table is dropped/recreated.
   - `DestinationTableHandling.MERGE`: existing target table is reused/merged.

3. **Row accounting and error artifacts**
   - Assert `LoadResponse.successCount` and `LoadResponse.errorCount`.
   - Assert callback status row counts, not only the returned response.
   - Merely collecting `CallbackStatusDto` objects is not evidence. Assert the terminal callback's
     input, success, and error counts.
   - Force at least one row-level load error in moderate mode and verify the error file contents.
     Merely setting `errorPath` is not evidence; read the produced artifact and assert the rejected
     row and error details.
   - Force the same bad row in strict mode and verify load fails before the final merge.

4. **Schema evolution**
   - Initial table creation.
   - Add-column DDL, proving the new physical field is nullable even when source metadata says
     `nillable=false`.
   - Type widening/type-change path.
   - Dropped-column behavior for load modes that recreate tables.
   - Zero-row and DDL-only paths.

5. **Type parity**
   - Use a dedicated `*AllTypes*IT` so a generic `CanonicalType` reference cannot masquerade as
     coverage.
   - Send every canonical type through the production writer, stage, and load path; read values
     back from the destination and compare exact values.
   - Cover nulls, maximum supported decimal precision/scale, microsecond-or-better temporal
     precision where supported, Unicode/control characters, and explicit binary bytes.
   - Compare parsed JSON values for objects, arrays, and scalars; textual wrapper equality does
     not catch double serialization.
   - For a hybrid JDBC connector, perform readback through the connector source path as well as
     physical destination assertions so actual driver value shapes are exercised.
   - Maintain a separate discovery-mapping test for canonical-to-native and native-to-canonical
     mappings. Document honest widenings/collapses such as `INT -> INT64 -> LONG`; value stability
     does not imply canonical-type identity.

6. **Stage file handling**
   - Production file names: `success_part_*` with the expected extension for the writer format.
   - Multiple files.
   - Compressed files if the connector enables compression.
   - Empty non-zero load rejection and zero-row load success.

7. **Merge edge cases**
   - Same-batch duplicate primary keys with a deterministic winner. Partition stage rows by
     `_supa_id`; order by selected business cursor fields descending, then `_supa_synced`
     descending, then `_supa_index` descending. Without cursor fields, use `_supa_synced` then
     `_supa_index`.
   - Prove the generated SQL ordering in a unit test and execute the live merge path with
     duplicate identities. This avoids warehouse-specific multi-match failures and cross-
     connector winner drift.
   - Hard-delete markers if `supportsHardDeletes(true)`.
     Write `_supa_deleted=true` through the production path and query the destination to prove the
     target row is absent. SQL text containing a delete clause is not live behavior evidence.
   - Windowed replace if the connector exposes replacement windows.

8. **Concurrent cold-schema first load**
   - Run at least two first-load objects into the same brand-new schema in parallel.
   - Assert all loads succeed and no duplicate namespace/key error escapes (for example, `pg_namespace` duplicate-key races).
   - Make schema/table creation idempotent, serialized, or retryable. Do not rely on sequential local smoke tests to catch this.

9. **Identifier contract**
   - Prove legal quoted identifiers, including leading digits/underscores and destination-supported
     spaces, punctuation, or Unicode.
   - Prove invalid and empty resource namespaces fail without creating a fallback namespace.
   - Prove lossy normalization cannot silently collapse two source namespaces/tables/columns.
   - Exercise the production writer and stage/load format. DDL/DML acceptance alone does not prove
     that JSONL, CSV, Parquet, COPY, or load-job schema handling accepts the same names.

10. **Asynchronous job recovery, when the destination exposes jobs**
    - Deterministic ID reattachment before submit.
    - Duplicate/already-exists recovery with bounded read-after-write visibility polling.
    - Ambiguous submit recovery without advancing to a new attempt.
    - Terminal quota/configuration failures versus transient operation-specific retries.
    - Cancellation propagation and opt-in timeout behavior.

### Destination Physical Design Preservation

Warehouse users may manually add physical design to optimize load and query performance. Do not infer destination-specific hints from source metadata unless the product explicitly defines those hints. Instead, preserve user-owned design already present on the destination when a load path recreates the table.

Examples:

- Redshift: preserve existing `DISTKEY` and `SORTKEY` on `OVERWRITE`, first-run `DROP`, or other drop-before-rename paths.
- Warehouses with clustering/partitioning: preserve supported clustering or partition hints when the destination table already has them.

The live test must create user-owned physical design, execute the destructive path, and read the
design back afterward. A connector-created default clustering/partition key, or the mere presence
of physical-design code, does not prove preservation.

If a preserved key column no longer exists in the new schema, skip that specific key with a warning. Do not fail the sync solely because an optional physical-design hint points at a removed or unsupported column.

### External Stage Ownership, Security, and Test Cost

For warehouses that load through object storage, make the staging trust boundary an explicit
design decision before coding:

- Prefer a customer-provided bucket/container when files contain customer data. This lets the
  customer retain IAM, encryption/CMEK, retention, audit, and network controls.
- Scope permissions to the configured bucket and job-specific prefix. Do not require project-wide
  storage administration.
- Use collision-resistant job prefixes and delete staged objects after terminal success or
  failure. Configure a short lifecycle backstop for process interruption or explicitly retained
  failure diagnostics. Live IT must assert normal-path prefix cleanup and exercise a failed load:
  either assert immediate prefix cleanup or assert the documented retained-diagnostics state and
  bounded lifecycle. Unit tests must validate any required lifecycle rule.
- Do not silently fall back to a Supaflow-managed bucket. A managed option requires a separate
  documented ownership, encryption, retention, incident-response, and deletion model.
- Bound live-test spend with provider-native controls: maximum bytes billed/query, test-scoped job
  timeout, table/dataset expiration, narrow fixtures, and deterministic cleanup. A test timeout is
  not a reason to introduce a finite production default; if the connector exposes a timeout, keep
  unlimited behavior as `0` unless the platform defines another convention.

Record the required data-warehouse and object-storage permissions separately so users can apply
least privilege.

### Side-Effect-Free Connection and Setup Validation

Routine connector `init()` runs at the start of pipeline jobs. Keep it cheap and side-effect-free:

- Validate destination-role requirements even when the same connector can also be a source.
- Validate the exact namespace produced by `NamespaceRules` and used by `load()`, not a raw
  pre-normalization/default value that the data path never uses.
- Do not create a dataset/schema/table to make validation pass, and do not let a typo become a new
  customer resource.
- Do not run a full upload/load/delete write probe on every sync. If the product has a distinct
  user-invoked connection-test flow, a write probe may run there only with explicit temporary
  names, guaranteed cleanup, cancellation, and an established no-leak policy.
- Preserve authentication, permission, validation, transient, and cancellation error
  classifications. Do not wrap every runtime exception as `PERMISSION_ERROR`.

Metadata-only checks may confirm resource existence, location, and readable permissions. Actual
load remains the authoritative write-permission check unless a dedicated connection-test API
supports a scoped probe.

### Restart-Safe Asynchronous Warehouse Jobs

When load/query operations are asynchronous jobs, retries must be idempotent across process
restarts:

1. Derive a deterministic job ID from the Supaflow job ID, target, phase, and attempt.
2. Fetch that ID before submitting.
3. On duplicate/already-exists, attach to the existing job. Poll the same ID with bounded backoff
   because the create response and read visibility can race.
4. On an ambiguous submit failure, keep recovering or resubmitting the same attempt ID; do not
   advance merely because the client lost the response.
5. Advance to a new attempt only after the prior job reached a terminal, genuinely retriable
   vendor state.

Keep retry policy operation-scoped. A quota reason that merits a short retry around a metadata
update may be a terminal daily quota for load/query jobs. Test HTTP/status code plus vendor reason
instead of adding every observed string to one shared set.

Use the runtime cancellation supplier in every poller, including any dedicated connection-test
probe. Production job timeouts should be opt-in (`0` means unlimited) unless a platform-wide
policy says otherwise. If a timeout cancels a deterministic job, surface a terminal timeout; a
retriable error would reattach to the cancelled ID on the next platform retry and can wedge the
sync.

### Retry Classification for JDBC Destinations

`BaseJdbcConnector` retries broad SQLState classes for connection and transaction failures. JDBC warehouse destinations must review those defaults and override `isRetryableException(SQLException)` when the destination has terminal errors that should not be retried.

Required examples to consider:

- User cancellation or statement timeout.
- Warehouse resource/usage limit that disables execution until configuration changes.
- Permission, object-not-found, or invalid SQL errors.
- Concurrent creation conflicts during cold schema/table setup. These are transient and should remain retryable or be avoided with serialized/idempotent DDL.

Add tests for the classifier. Do not rely on live smoke tests to discover retry loops.

### Operational Logging

Full smoke matrices are only useful if failures are diagnosable from job logs. Add INFO/WARN logs for:

- Stage summary: target table, file count, bytes, compression, stage location.
- Load/COPY success: stage table, warehouse query id if available, loaded rows, error rows, file count.
- Load/COPY failure: SQL state/code/message, stage location, query id if available, error artifact path.
- Final transaction plan: load mode, table handling, first-run/target-exists flags, statement count.
- Failing transaction statement: statement index/total and an abbreviated SQL string.

Do not log credentials, passwords, tokens, role external IDs, or raw connection strings.

### Packaging and Product Surface

Before release, compare the new connector with the closest mature connector POM and property surface:

- The connector POM is registered in the parent reactor.
- The POM has the same local-agent deployment step used by mature Java connectors (`exec-maven-plugin` with `deploy-local-connector`).
- Provided JDBC drivers are copied to the local deployment `jars/` directory.
- The connector has a real icon from resources or an embedded SVG.
- Connection properties have product-quality labels, help text, placeholders, groups, defaults, and sensitive/encrypted flags.
- Advanced-only settings stay in an advanced group; do not expose inherited read-only tuning controls on a write-only destination.
- Connector dependency changes regenerate notices with the license-download audit.

Run the verifier after this gate:

```bash
bash "$SKILL_ROOT/scripts/verify_connector.sh" "$CONNECTOR_NAME" "$PLATFORM_ROOT"
```

---

## Direct Database Reference Implementation Summary

The PostgreSQL connector uses direct local CSV loading:

```
1. stage()
   └── StageResponse.noOp(...) because there is no external stage

2. load()
   ├── DDL-only / zero-row handling
   ├── discover success_part_*.csv.gz from localDataPath
   ├── bulk-load local CSV into an in-database staging table
   ├── update tracking columns with request.syncTime + request.jobDetailsId
   └── execute LoadMode-specific merge/insert/overwrite SQL

3. Cleanup
   └── Drop staging table
```

Use this pattern for SQL Server destination work, adapting only the SQL Server-specific parts.

---

## Staged Warehouse Reference Implementation Summary

The Snowflake connector uses a three-phase approach:

```
1. stage()
   └── uploadToStage() → PUT files to @stage

2. load()
   ├── executeCopyInto() → COPY INTO staging_table FROM @stage
   └── executeMerge()    → MERGE/INSERT INTO target_table FROM staging_table

3. Cleanup
   └── Drop staging table
```

Key helper classes:
- `SnowflakeLoader`: Handles file uploads, COPY INTO, DDL generation
- `SnowflakeIdentifierUtils`: Formats identifiers with proper quoting
- `DataTypeMapper`: Maps canonical types to Snowflake types

---

## Gate Verification

### Automated Checks

```bash
# 1. Compile from the platform root with reactor dependencies
cd <platform-root>
mvn -pl connectors/supaflow-connector-{name} -am compile

# 2. Run verification script
bash <skill-root>/scripts/verify_connector.sh {name} <platform-root>
```

### Expected Verification Results

| Check | Expected Result |
|-------|-----------------|
| CHECK 16 | ✓ Destination capabilities configuration |
| CHECK 17 | ✓ mapToTargetObject applies NamespaceRules and does not add tracking columns |
| CHECK 18 | ✓ load() implementation uses request metadata/callback and local or staged data |
| CHECK 19 | ✓ stage() implementation or direct-load no-op |
| CHECK 20-23 | ✓ Direct database, staged warehouse/file, or activation-specific load checks |
| CHECK 24 | ✓ Destination integration tests exist |
| CHECK 27 | ✓ Cancellation support for long-running stage/load/DDL work |
| Final state | All applicable source/shared and destination checks should pass |

### Manual Checklist

| Check | Verification |
|-------|--------------|
| ☐ getCapabilitiesConfig() returns valid config | Code review |
| ☐ mapToTargetObject() handles namespace rules | Code review |
| ☐ mapToTargetObject() maps all fields | Code review |
| ☐ mapToTargetField() sets correct types | Code review |
| ☐ stage() returns valid StageResponse | Code review |
| ☐ load() handles all LoadModes | Code review |
| ☐ load() handles DDL-only and zero-rows | Code review |
| ☐ Dedicated live all-types test proves exact write/read values and discovery widenings | Test |
| ☐ All five `_supa_*` fields have exact live schema and value assertions | Test |
| ☐ MERGE dedup ordering is cursor → sync time → input index | SQL unit test + live merge |
| ☐ Identifier preservation/validation/collision behavior is proved through production load | Unit + live IT |
| ☐ Source non-nullability never creates required staging/target data fields | Unit + live IT |
| ☐ Async jobs reattach safely and classify retries/timeouts per operation | Unit + live IT |
| ☐ Routine init/validation creates no customer datasets, schemas, tables, or probe files | Unit + live IT |
| ☐ External stage ownership, least privilege, cleanup, and test cost limits are explicit | Design + IT |
| ☐ executeSqlScript() works (if JDBC) | Test |
| ☐ ConnectorCapabilities includes DESTINATION | Code review |
| ☐ Identifier formatter methods implemented (no UnsupportedOperationException) | Code review |
| ☐ getIdentifierQuoteString/getIdentifierSeparator match naming rules | Code review |

### Unit Tests (Naming/Paths)

Add lightweight unit tests for naming and path generation (no live services):

1. **NamespaceRules mapping**
   - `mapToTargetObject()` uses `NamespaceRules.getSchemaName()` and `getTableName()`
   - `MIRROR_SOURCE` preserves legal names exactly
   - Invalid/blank resource namespaces fail instead of receiving a fabricated fallback
   - Every lossy normalization path resolves or rejects collisions
2. **File destination paths**
   - Base path includes configured prefix + schema + table
   - Schema is a distinct path segment (not concatenated into file name)
3. **Catalog mapping (Glue/Hive)**
   - Computed schema name is used as database/catalog name
   - Table name remains the mapped table name

### Verification Commands

```bash
# Check for destination capability
grep -n "REPLICATION_DESTINATION" src/main/java/**/*.java

# Check for stage implementation
grep -n "public StageResponse stage" src/main/java/**/*.java

# Check for load implementation
grep -n "public LoadResponse load" src/main/java/**/*.java

# Check for mapToTargetObject
grep -n "public ObjectMetadata mapToTargetObject" src/main/java/**/*.java

# Check for capabilities config
grep -n "getCapabilitiesConfig" src/main/java/**/*.java
```

---

## Common Mistakes to Avoid

| Mistake | Why It's Wrong | Correct Approach |
|---------|----------------|------------------|
| **Not implementing getCapabilitiesConfig()** | UI won't show correct options | Define all supported capabilities |
| **Ignoring namespace rules** | Wrong table/column names | Always use namespace rules for naming |
| **Not handling LoadMode.MERGE** | Duplicates on every sync | Implement proper MERGE logic |
| **Skipping DDL-only handling** | Schema propagation fails | Handle isDdlOnly() flag |
| **Using fake stage locations for direct DB destinations** | load() takes the wrong path | Return `StageResponse.noOp(...)` when no stage exists |
| **Generating sync_id in the connector** | Data lineage is detached from the job | Use `request.getJobDetailsId()` |
| **Not cleaning up staging tables** | Orphaned tables accumulate | Drop staging tables after load |
| **Hardcoding or silently sanitizing identifiers** | Reserved-word failures or namespace collisions | Apply NamespaceRules, validate by identifier class, and quote |
| **Propagating source NOT NULL** | Sparse deletes and relaxed schemas fail | Keep physical destination data columns nullable |
| **Non-idempotent async job retries** | Duplicate work or cancelled-job retry wedges | Deterministic IDs, get-first, duplicate attach, operation-scoped retries |
| **Creating resources during routine validation** | Typos leak resources and every sync pays probe cost | Keep init side-effect-free; scope probes to explicit test flow |
| **Not setting DESTINATION capability** | Connector won't show as destination | Add to getConnectorCapabilities() |

---

## Dual Source/Destination Connectors

For connectors that can be both source and destination (like PostgreSQL or SQL Server):

1. Implement ALL source methods (Phases 1-6)
2. Implement ALL destination methods (Phase 7)
3. Return BOTH capabilities:

```java
@Override
public Set<ConnectorCapabilities> getConnectorCapabilities() {
    return EnumSet.of(
        ConnectorCapabilities.REPLICATION_SOURCE,
        ConnectorCapabilities.REPLICATION_DESTINATION
    );
}
```

---

## Next Steps

Once all verification checks pass:
1. Write integration tests for destination operations
2. Test with real data flows (source → your destination)
3. Verify MERGE, APPEND, OVERWRITE modes work correctly
4. Test schema evolution scenarios

---

## Appendix: SQL Generation Helpers

### Build MERGE Statement

```java
private String buildMergeSql(ObjectMetadata stageMetadata, ObjectMetadata targetMetadata) {
    String targetFqn = getFullyQualifiedName(targetMetadata);
    String stageFqn = getFullyQualifiedName(stageMetadata) + "_STAGE";
    String deduplicatedSource = buildDeduplicatedSourceSql(stageFqn, stageMetadata);

    // Get primary key fields for join condition
    List<String> pkFields = stageMetadata.getFields().stream()
        .filter(field -> Boolean.TRUE.equals(field.getPrimaryKey()))
        .map(FieldMetadata::getFormattedName)
        .collect(Collectors.toList());

    if (pkFields.isEmpty()) {
        throw new ConnectorException(
            "No primary key fields defined for MERGE",
            ConnectorException.ErrorType.CONFIGURATION_ERROR
        );
    }

    // Build ON clause
    String onClause = pkFields.stream()
        .map(pk -> "target." + pk + " = source." + pk)
        .collect(Collectors.joining(" AND "));

    // Build UPDATE SET clause (all non-PK fields)
    String updateClause = stageMetadata.getFields().stream()
        .filter(f -> !Boolean.TRUE.equals(f.getPrimaryKey()))
        .map(f -> f.getFormattedName() + " = source." + f.getFormattedName())
        .collect(Collectors.joining(", "));

    // Build INSERT columns and values
    String insertColumns = stageMetadata.getFields().stream()
        .map(FieldMetadata::getFormattedName)
        .collect(Collectors.joining(", "));

    String insertValues = stageMetadata.getFields().stream()
        .map(f -> "source." + f.getFormattedName())
        .collect(Collectors.joining(", "));

    return String.format(
        "MERGE INTO %s AS target " +
        "USING (%s) AS source " +
        "ON (%s) " +
        "WHEN MATCHED THEN UPDATE SET %s " +
        "WHEN NOT MATCHED THEN INSERT (%s) VALUES (%s)",
        targetFqn, deduplicatedSource, onClause, updateClause, insertColumns, insertValues
    );
}
```

`buildDeduplicatedSourceSql(...)` must select one row per `_supa_id` using the connector's window
syntax and the required cursor → `_supa_synced` → `_supa_index` ordering. Do not feed a raw stage
table to `MERGE`; BigQuery and other warehouses can reject multiple source matches, while engines
that accept them may choose a nondeterministic winner.
