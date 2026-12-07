# Phase 2: Connector Identity & Properties

**Objective**: Define connector identity (type, name, icon), connection properties, and capabilities.

**Time Estimate**: 30-45 minutes

**Prerequisite**: Phase 1 completed and verified.

---

## Prerequisites

### Essential Reading (MUST read before starting)

| File | What to Learn | Why It Matters |
|------|---------------|----------------|
| `supaflow-connector-sdk/.../SupaflowConnector.java` | Connector interface | Understand the contract |
| `supaflow-core/.../enums/ConnectorCapabilities.java` | Capabilities enum | What capabilities to declare |
| `supaflow-connector-sdk/.../annotation/Property.java` | Property annotation | How to define properties |
| `supaflow-connector-sdk/.../metadata/PropertyType.java` | Property types | STRING, BOOLEAN, ENUM, OAUTH_CONFIG, etc. |
| Reference connector properties | Real examples | See how properties are defined |

### Find Core Classes

```bash
# Find the core classes to read
find . -name "SupaflowConnector.java" -path "*/supaflow-connector-sdk/*"
find . -name "ConnectorCapabilities.java" -path "*/supaflow-core/*"
find . -name "Property.java" -path "*/supaflow-connector-sdk/*"
find . -name "PropertyType.java" -path "*/supaflow-connector-sdk/*"
```

### Confirm Understanding

Before proceeding, you should be able to answer:

1. What does `getType()` return and how is it formatted? (SCREAMING_SNAKE_CASE)
2. What is the difference between `getType()` and `getName()`?
3. What PropertyTypes are available for connection properties?
4. How do you mark a property as required? As encrypted? As hidden?
5. What is `relatedPropertyNameAndValue` used for?
6. What capabilities does ConnectorCapabilities define?

---

## Step 1: Implement getType()

The connector type is a unique identifier, typically UPPER_CASE:

```java
@Override
public String getType() {
    return "SFMC";  // or "SNOWFLAKE", "AIRTABLE", "ORACLE_TM", etc.
}
```

**Rules**:
- Must be unique across all connectors
- Convention is uppercase with underscores (e.g., `SALESFORCE`, `ORACLE_TM`, `GOOGLE_DRIVE`)
- Some connectors use lowercase (e.g., `hubspot`) -- the key constraint is uniqueness, not casing
- Used in database records and API calls
- Cannot contain spaces or special characters

---

## Step 2: Implement getName()

The display name shown in the UI:

```java
@Override
public String getName() throws ConnectorException {
    return "Salesforce Marketing Cloud";  // Human-readable name
}
```

**Rules**:
- Human-readable, properly capitalized
- Can contain spaces
- Shown in connector selection UI

---

## Step 3: Implement getIcon()

Return UTF-8 SVG markup beginning with `<svg`:

```java
@Override
public String getIcon() {
    try (InputStream is = getClass().getResourceAsStream("/icons/sfmc.svg")) {
        if (is == null) {
            log.warn("Icon not found, using empty string");
            return "";
        }
        byte[] bytes = is.readAllBytes();
        return new String(bytes, java.nio.charset.StandardCharsets.UTF_8);
    } catch (IOException e) {
        log.warn("Failed to load icon", e);
        return "";
    }
}
```

**Alternative - Load from supaflow-www**:

If the icon exists in `supaflow-www/public/connectors/`:

```java
@Override
public String getIcon() {
    // Read from external path during development
    // In production, icon should be in resources/icons/
    Path iconPath = Path.of("/path/to/supaflow-www/public/connectors/salesforce_marketing_cloud.svg");
    try {
        byte[] bytes = Files.readAllBytes(iconPath);
        return new String(bytes, java.nio.charset.StandardCharsets.UTF_8);
    } catch (IOException e) {
        log.warn("Failed to load icon from {}", iconPath, e);
        return "";
    }
}
```

**Best Practice**: Copy the icon to `src/main/resources/icons/` so it's bundled with the JAR.

**Release Gate**: `getIcon()` must return a real non-empty SVG payload. Do not leave the icon empty, placeholder-only, or dependent on a local development path. Missing icons can break connector deployment and leave the UI with unusable connector cards.

---

## Step 4: Define Connection Properties

Properties are defined as class fields with `@Property` annotations:

```java
// ================================================================
// CONNECTION PROPERTIES
// ================================================================

@Property(
    displayOrder = 0,
    label = "Client ID",
    description = "OAuth Client ID from the installed package",
    type = PropertyType.STRING,
    required = true,
    propertyGroup = "Authentication"
)
public String clientId;

@Property(
    displayOrder = 1,
    label = "Client Secret",
    description = "OAuth Client Secret from the installed package",
    type = PropertyType.STRING,
    required = true,
    encrypted = true,      // Stored encrypted in database
    password = true,       // Masked in UI
    sensitive = true,      // Not logged
    propertyGroup = "Authentication"
)
public String clientSecret;

@Property(
    displayOrder = 2,
    label = "Subdomain",
    description = "Your subdomain (e.g., 'mc123abc' from mc123abc.auth.marketingcloudapis.com)",
    type = PropertyType.STRING,
    required = true,
    propertyGroup = "Authentication"
)
public String subdomain;
```

### Property Annotation Attributes

| Attribute | Type | Description |
|-----------|------|-------------|
| `displayOrder` | int | Order in UI (0, 1, 2...) |
| `label` | String | Required field label in UI. Must contain only letters, digits, and spaces (`[a-z0-9 ]`); no punctuation or parentheses. |
| `description` | String | Required help text / tooltip. The SDK annotation has no default, so omitting this will not compile. |
| `type` | PropertyType | STRING, NUMERIC, BOOLEAN, ENUM, OAUTH_CONFIG |
| `required` | boolean | Is this field required? |
| `encrypted` | boolean | Store encrypted in database |
| `password` | boolean | Mask input in UI |
| `sensitive` | boolean | Don't log this value |
| `hidden` | boolean | Don't show in UI |
| `defaultValue` | String | Default value |
| `propertyGroup` | String | Group fields in UI |
| `enumValues` | String[] | For PropertyType.ENUM |
| `relatedPropertyNameAndValue` | String[] | Conditional visibility |

### Product-Quality Property Surface

Before considering Phase 2 complete, compare the property surface with the closest mature connector in the same category. For example, compare a new warehouse destination with Snowflake/Postgres and compare S3-backed staging fields with S3 Data Lake.

Required review:

- Labels use user-facing product language, not internal field names.
- Descriptions explain why the field is needed and where to find the value.
- Placeholders match the label and do not contain placeholder jargon.
- Required, encrypted, password, and sensitive flags are correct for secrets.
- Fields are grouped into user-facing sections such as `Connection`, `S3 Staging`, and `Advanced Settings`.
- Advanced-only fields stay out of the primary connection section.
- Source/read tuning controls are not exposed on write-only destinations unless the destination actually uses them.
- Defaults match the common happy path and do not weaken security.

Do not treat property annotations as a compile-only task. The connector card and setup form are part of the connector contract.

**Label rule**: `ConnectionPropertyUtil` rejects labels with punctuation. Use only letters, digits, and spaces; write `"Account ID MID"`, not `"Account ID (MID)"`.

### Conditional Properties with relatedPropertyNameAndValue

Show a property only when another property has a specific value:

```java
@Property(
    displayOrder = 0,
    label = "Authentication Method",
    description = "Authentication method to use for this connector",
    type = PropertyType.ENUM,
    enumValues = {"oauth", "api_key"},
    required = true,
    propertyGroup = "Authentication"
)
public String authMethod = "oauth";

// Only shown when authMethod = "api_key"
@Property(
    displayOrder = 1,
    label = "API Key",
    description = "API key used to authenticate requests",
    type = PropertyType.STRING,
    required = false,  // Not globally required
    encrypted = true,
    password = true,
    sensitive = true,
    propertyGroup = "Authentication",
    relatedPropertyNameAndValue = {"authMethod", "api_key"}  // Conditional
)
public String apiKey;

// Only shown when authMethod = "oauth"
@Property(
    displayOrder = 2,
    label = "OAuth Configuration",
    description = "OAuth configuration consumed by the frontend",
    type = PropertyType.OAUTH_CONFIG,
    required = false,
    hidden = true,  // Config is read by frontend, not shown as field
    propertyGroup = "Authentication",
    relatedPropertyNameAndValue = {"authMethod", "oauth"}
)
public String oauthConfig = getOAuthConfig().toString();
```

### OAuth Configuration (for OAuth2 connectors)

```java
/**
 * OAuth2 Configuration for Authorization Code flow.
 * The frontend reads this to initiate OAuth.
 */
public static OAuthConfig getMyConnectorOAuthConfig() {
    return new OAuthConfig.Builder()
        .withFlowType(OAuthConfig.OAuthFlowType.AUTHORIZATION_CODE)
        .withAuthorizationUrl("https://provider.com/oauth/authorize")
        .withTokenUrl("https://provider.com/oauth/token")
        .withRefreshUrl("https://provider.com/oauth/token")
        .withPKCE(true)  // If provider requires PKCE
        .withScopes("read", "write")
        .withAccessTokenExpiry(3600)
        .withClockSkew(300)
        .build();
}

// Hidden properties populated by OAuth flow
@Property(
    displayOrder = 100,
    label = "Access Token",
    description = "OAuth access token populated by the OAuth flow",
    type = PropertyType.STRING,
    hidden = true,
    encrypted = true,
    sensitive = true,
    propertyGroup = "Internal"
)
public String accessToken;

@Property(
    displayOrder = 101,
    label = "Refresh Token",
    description = "OAuth refresh token populated by the OAuth flow",
    type = PropertyType.STRING,
    hidden = true,
    encrypted = true,
    sensitive = true,
    propertyGroup = "Internal"
)
public String refreshToken;

@Property(
    displayOrder = 102,
    label = "Token Expiry",
    description = "Expiration timestamp for the OAuth access token",
    type = PropertyType.STRING,
    hidden = true,
    propertyGroup = "Internal"
)
public String tokenExpiresAt;
```

---

## Step 5: Implement getConnectorCapabilities()

Define the high-level capabilities your connector supports using the ConnectorCapabilities enum:

```java
@Override
public Set<ConnectorCapabilities> getConnectorCapabilities() {
    // Source connector example
    return EnumSet.of(ConnectorCapabilities.REPLICATION_SOURCE);

    // Destination connector example
    // return EnumSet.of(ConnectorCapabilities.REPLICATION_DESTINATION);

    // Dual-purpose connector example (both source and destination)
    // return EnumSet.of(
    //     ConnectorCapabilities.REPLICATION_SOURCE,
    //     ConnectorCapabilities.REPLICATION_DESTINATION
    // );
}
```

**Available ConnectorCapabilities:**
- `REPLICATION_SOURCE` - Connector can READ data (implement read(), schema())
- `REPLICATION_DESTINATION` - Connector can WRITE data (implement stage(), load())
- `DBT_DATASOURCE` - Can be used as datasource for dbt
- `REVERSE_ETL_SOURCE` - Can be used as source for reverse ETL
- `REVERSE_ETL_DESTINATION` - Connector supports reverse ETL operations
- `SQL_SCRIPT_EXECUTION` - Supports executing SQL scripts (DML/DDL)

---

## Step 6: Implement getCapabilitiesConfig() (Required)

Define detailed capabilities for the UI using ConnectorCapabilitiesConfigBuilder.
New connectors must override this method and choose the connector-type preset that matches the implementation. The interface has a default, but the default is not specific enough for production metadata.

### Capability Ownership (Source vs Destination vs Both)

Each capability is controlled by the source connector, the destination connector, or both.
The frontend reads the controlling connector's capability config to decide what UI options to show.

| Capability | Type | Controlled By | Notes |
|------------|------|---------------|-------|
| `ingestionMode` | field | **source** | Only source-relevant capability |
| `loadMode` | field | destination | -- |
| `namespaceRules` | field | destination | -- |
| `destinationTableHandling` | field | destination | -- |
| `schemaEvolutionMode` | field | destination | Gated by `canAutoCreateSchema` in builder |
| `loadOptimizationMode` | field | destination | -- |
| `checksumValidationLevel` | field | **both** | Intersection of source and destination values |
| `performHardDeletes` | boolean | **both** | Both source AND destination must support |
| `triggerAutoReSyncOnNewTable` | boolean | destination | -- |
| `triggerAutoReSyncOnNewColumn` | boolean | destination | -- |
| `triggerAutoReSyncOnSchemaChange` | boolean | destination | -- |
| `propagateEmptyTableSchema` | boolean | destination | -- |

For "both"-controlled capabilities:
- **Enabled check**: source AND destination must both agree (AND logic)
- **Supported values**: intersection of source and destination values
- **Default value**: destination takes priority

**What this means for source connectors**: Most capabilities are destination-controlled, but
sources still need a correct preset because `performHardDeletes` and `checksumValidationLevel`
require both sides to agree, and `canAutoCreateSchema` gates several downstream capabilities.

### Convenience Presets

Choose the preset that matches your connector type:

| Preset | Use For | Sets |
|--------|---------|------|
| `.asTraditionalDatabase()` | PostgreSQL, MySQL, Oracle, **SQL Server** | `canAutoCreateSchema=true`, `supportsHardDeletes=true`, `optimization=LATENCY` |
| `.asAPIConnector()` | Salesforce, HubSpot, Airtable, REST APIs | `supportsHardDeletes=false`, `canAutoCreateSchema=false`, `rateLimit=true` |
| `.asCloudWarehouse()` | Snowflake, BigQuery, Redshift | `optimization=COST`, modes=`COST+LATENCY` |

### Examples

**For API-based Source Connectors:**
```java
@Override
public ConnectorCapabilitiesConfig getCapabilitiesConfig() {
    return ConnectorCapabilitiesConfigBuilder.builder()
        .asAPIConnector()
        .build();
}
```

**For Database Source Connectors (PostgreSQL, SQL Server, MySQL, etc.):**
```java
@Override
public ConnectorCapabilitiesConfig getCapabilitiesConfig() {
    return ConnectorCapabilitiesConfigBuilder.builder()
        .asTraditionalDatabase()
        .requiresStaging(false)
        .requiresExplicitLoadStep(false)
        .build();
}
```

**For Direct Database Destinations (PostgreSQL, SQL Server, MySQL, etc.):**
```java
@Override
public ConnectorCapabilitiesConfig getCapabilitiesConfig() {
    return ConnectorCapabilitiesConfigBuilder.builder()
        .asTraditionalDatabase()
        .requiresStaging(false)
        .requiresExplicitLoadStep(true)
        .canAutoCreateSchema(true)
        .supportsHardDeletes(true)
        .build();
}
```

Use this pattern when `stage()` returns `StageResponse.noOp(...)` and `load()` reads local CSV files from `LoadRequest.getLocalDataPath()`.

**For Staged Warehouse Destinations:**
```java
@Override
public ConnectorCapabilitiesConfig getCapabilitiesConfig() {
    return ConnectorCapabilitiesConfigBuilder.builder()
        .asCloudWarehouse()
        .loadModes(LoadMode.APPEND, LoadMode.MERGE)
        .defaultLoadMode(LoadMode.APPEND)
        .destinationTableHandlings(
            DestinationTableHandling.FAIL,
            DestinationTableHandling.DROP,
            DestinationTableHandling.MERGE
        )
        .defaultDestinationTableHandling(DestinationTableHandling.MERGE)
        .supportsStaging(true)
        .requiresStaging(true)
        .requiresExplicitLoadStep(true)  // If load() is a separate step after stage()
        .canAutoCreateSchema(true)
        .supportsHardDeletes(true)
        .build();
}
```

**For File Storage Destinations (S3, GCS, etc.):**
```java
@Override
public ConnectorCapabilitiesConfig getCapabilitiesConfig() {
    return ConnectorCapabilitiesConfigBuilder.builder()
        .asCloudWarehouse()
        .loadModes(LoadMode.APPEND)
        .defaultLoadMode(LoadMode.APPEND)
        .destinationTableHandlings(DestinationTableHandling.FAIL)
        .defaultDestinationTableHandling(DestinationTableHandling.FAIL)
        .supportsStaging(true)
        .requiresStaging(true)
        .requiresExplicitLoadStep(false)  // stage() writes final files
        .canAutoCreateSchema(false)  // File storage has no schema concept
        .build();
}
```

**CRITICAL**: Only declare capabilities you actually implement!

| Capability | Only declare if... |
|------------|-------------------|
| `REPLICATION_SOURCE` | You implement read() and schema() methods |
| `REPLICATION_DESTINATION` | You implement stage() and load() methods |
| `LoadMode.MERGE` | You implement MERGE/UPSERT logic in load() |
| `LoadMode.APPEND` | You implement INSERT logic (all connectors should support) |
| `canAutoCreateSchema` | You can create destination schemas/tables automatically |
| `supportsHardDeletes` | You handle deleted records (_supa_deleted flag) |

---

## Step 7: Update Connector Class

Replace the Phase 1 shell methods with real implementations:

```java
package io.supaflow.connector.sfmc;

import io.supaflow.connector.sdk.SupaflowConnector;
import io.supaflow.connector.sdk.annotation.Property;
import io.supaflow.connector.sdk.metadata.PropertyType;
import io.supaflow.connector.sdk.util.ConnectorCapabilitiesConfigBuilder;
import io.supaflow.core.enums.ConnectorCapabilities;
import io.supaflow.core.enums.ReleaseStage;
import io.supaflow.core.exception.ConnectorException;
import io.supaflow.core.model.connector.ConnectorCapabilitiesConfig;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.io.IOException;
import java.io.InputStream;
import java.util.*;

public class SfmcConnector implements SupaflowConnector {

    private static final Logger log = LoggerFactory.getLogger(SfmcConnector.class);

    // ================================================================
    // CONNECTION PROPERTIES
    // ================================================================

    @Property(displayOrder = 0, label = "Client ID",
              description = "OAuth Client ID from SFMC Installed Package",
              type = PropertyType.STRING, required = true,
              propertyGroup = "Authentication")
    public String clientId;

    @Property(displayOrder = 1, label = "Client Secret",
              description = "OAuth Client Secret from SFMC Installed Package",
              type = PropertyType.STRING, required = true,
              encrypted = true, password = true, sensitive = true,
              propertyGroup = "Authentication")
    public String clientSecret;

    @Property(displayOrder = 2, label = "Subdomain",
              description = "Your SFMC subdomain",
              type = PropertyType.STRING, required = true,
              propertyGroup = "Authentication")
    public String subdomain;

    @Property(displayOrder = 3, label = "Account ID MID",
              description = "Marketing Cloud Account ID",
              type = PropertyType.STRING, required = true,
              propertyGroup = "Authentication")
    public String accountId;

    @Property(displayOrder = 10, label = "Historical Sync Start Date",
              description = "Sync from this date (YYYY-MM-DD). Empty = all data.",
              type = PropertyType.STRING, required = false,
              propertyGroup = "Sync Configuration")
    public String historicalSyncStartDate;

    // Hidden internal properties
    @Property(displayOrder = 100, label = "Access Token",
              description = "OAuth access token populated by the OAuth flow",
              type = PropertyType.STRING, hidden = true,
              encrypted = true, sensitive = true,
              propertyGroup = "Internal")
    public String accessToken;

    @Property(displayOrder = 101, label = "Token Expiry",
              description = "Expiration timestamp for the OAuth access token",
              type = PropertyType.STRING, hidden = true,
              propertyGroup = "Internal")
    public String tokenExpiresAt;

    // ================================================================
    // IDENTITY METHODS (Phase 2 - Implemented)
    // ================================================================

    @Override
    public String getType() {
        return "SFMC";
    }

    @Override
    public String getName() throws ConnectorException {
        return "Salesforce Marketing Cloud";
    }

    @Override
    public String getDescription() {
        return "Salesforce Marketing Cloud connector for syncing contacts, data extensions, and marketing data";
    }

    @Override
    public String getIcon() {
        try (InputStream is = getClass().getResourceAsStream("/icons/sfmc.svg")) {
            if (is == null) {
                return "";
            }
            return new String(is.readAllBytes(), java.nio.charset.StandardCharsets.UTF_8);
        } catch (IOException e) {
            log.warn("Failed to load icon", e);
            return "";
        }
    }

    @Override
    public Set<ConnectorCapabilities> getConnectorCapabilities() {
        // SFMC is a source connector only
        return EnumSet.of(ConnectorCapabilities.REPLICATION_SOURCE);
    }

    @Override
    public ConnectorCapabilitiesConfig getCapabilitiesConfig() {
        return ConnectorCapabilitiesConfigBuilder.builder()
            .asAPIConnector()  // Use API connector preset
            .build();
    }

    @Override
    public String getVersion() throws ConnectorException {
        try (InputStream is = getClass().getClassLoader().getResourceAsStream("version.properties")) {
            if (is == null) {
                throw new ConnectorException("version.properties not found",
                    ConnectorException.ErrorType.CONFIGURATION_ERROR);
            }
            Properties props = new Properties();
            props.load(is);
            return props.getProperty("connector.version", "unknown");
        } catch (IOException e) {
            throw new ConnectorException("Failed to load version", e,
                ConnectorException.ErrorType.CONFIGURATION_ERROR);
        }
    }

    @Override
    public String getVendor() throws ConnectorException {
        try (InputStream is = getClass().getClassLoader().getResourceAsStream("version.properties")) {
            if (is == null) {
                throw new ConnectorException("version.properties not found",
                    ConnectorException.ErrorType.CONFIGURATION_ERROR);
            }
            Properties props = new Properties();
            props.load(is);
            return props.getProperty("connector.vendor", "Supaflow");
        } catch (IOException e) {
            throw new ConnectorException("Failed to load vendor", e,
                ConnectorException.ErrorType.CONFIGURATION_ERROR);
        }
    }

    @Override
    public String getGroupId() throws ConnectorException {
        try (InputStream is = getClass().getClassLoader().getResourceAsStream("version.properties")) {
            if (is == null) {
                throw new ConnectorException("version.properties not found",
                    ConnectorException.ErrorType.CONFIGURATION_ERROR);
            }
            Properties props = new Properties();
            props.load(is);
            return props.getProperty("connector.groupid", "io.supaflow");
        } catch (IOException e) {
            throw new ConnectorException("Failed to load groupId", e,
                ConnectorException.ErrorType.CONFIGURATION_ERROR);
        }
    }

    @Override
    public String getArtifactId() throws ConnectorException {
        try (InputStream is = getClass().getClassLoader().getResourceAsStream("version.properties")) {
            if (is == null) {
                throw new ConnectorException("version.properties not found",
                    ConnectorException.ErrorType.CONFIGURATION_ERROR);
            }
            Properties props = new Properties();
            props.load(is);
            return props.getProperty("connector.artifactid", "supaflow-connector-sfmc");
        } catch (IOException e) {
            throw new ConnectorException("Failed to load artifactId", e,
                ConnectorException.ErrorType.CONFIGURATION_ERROR);
        }
    }

    @Override
    public ReleaseStage getReleaseStage() {
        return ReleaseStage.BRONZE;
    }

    @Override
    public boolean isIdentifierCaseSensitive() {
        // SFMC uses case-insensitive identifiers
        return false;
    }

    @Override
    public Boolean supportsCatalog() {
        return false;
    }

    @Override
    public Boolean supportsMultiCatalog() {
        return false;
    }

    @Override
    public Boolean supportsSchema() {
        return false;
    }

    @Override
    public Boolean supportsPackage() {
        return false;
    }

    @Override
    public String getDefaultCatalog() throws ConnectorException {
        return null;
    }

    @Override
    public String getDefaultSchema() throws ConnectorException {
        return null;
    }

    // ================================================================
    // PHASE 3: Connection (Not yet implemented)
    // ================================================================

    @Override
    public void setRuntimeContext(ConnectorRuntimeContext context) {
        // Will be implemented in Phase 3
    }

    @Override
    public DatasourceInitResponse init(Map<String, Object> connectionProperties)
            throws ConnectorException {
        throw new UnsupportedOperationException("Phase 3: Not yet implemented");
    }

    // ... remaining Phase 4, 5 methods still throw UnsupportedOperationException
}
```

---

## Step 8: Dependency Version Management

### Rule: Use Parent POM Versions When Available

The parent POM defines versions for common dependencies in `<dependencyManagement>`.

**Always check parent POM first** before adding version to connector POM:

```bash
# Search parent POM for dependency
grep -A3 "artifactId>commons-codec" ../../pom.xml

# If found, DO NOT specify version in connector POM
```

For OpenCSV, declare the version in the connector POM. The effective parent does not manage it.

```xml
<dependency>
    <groupId>com.opencsv</groupId>
    <artifactId>opencsv</artifactId>
    <version>5.11.2</version>
</dependency>
```

### Dependencies Managed by Parent POM

**Common utilities** (NEVER specify version in connector POM):

```xml
<!-- No version, uses parent -->
<dependency>
    <groupId>commons-codec</groupId>
    <artifactId>commons-codec</artifactId>
    <!-- Version managed by parent POM: 1.16.0 -->
</dependency>

<dependency>
    <groupId>commons-io</groupId>
    <artifactId>commons-io</artifactId>
    <!-- Version managed by parent POM: 2.14.0 -->
</dependency>

<!-- WRONG: Hardcoded version when parent defines it -->
<dependency>
    <groupId>commons-codec</groupId>
    <artifactId>commons-codec</artifactId>
    <version>1.15</version>  <!-- Version conflict! Parent has 1.16.0 -->
</dependency>
```

**Internal modules** (NEVER specify version):

```xml
<dependency>
    <groupId>io.supaflow</groupId>
    <artifactId>supaflow-connector-sdk</artifactId>
    <!-- Version inherited from parent: ${project.version} -->
</dependency>

<dependency>
    <groupId>io.supaflow</groupId>
    <artifactId>supaflow-connector-jdbc-common</artifactId>
    <!-- Version inherited from parent: ${project.version} -->
</dependency>
```

**Test framework** (managed by Spring Boot BOM or parent):

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
    <!-- Version from Spring Boot BOM: 5.10.x -->
</dependency>

<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <scope>test</scope>
    <!-- Version managed by parent: 5.2.0 -->
</dependency>

<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-core</artifactId>
    <scope>test</scope>
    <!-- Version managed by parent: 5.15.2 -->
</dependency>
```

**Exception: Test logging** (OK to specify version for consistency):

```xml
<dependency>
    <groupId>ch.qos.logback</groupId>
    <artifactId>logback-classic</artifactId>
    <version>1.5.13</version>  <!-- OK: Test scope, consistent across connectors -->
    <scope>test</scope>
</dependency>
```

### Connector-Specific Dependencies

**When to define version in connector POM:**
- Connector-specific libraries (e.g., AWS SDK, Snowflake JDBC, Salesforce API)
- Not used by other connectors
- Requires specific version compatibility

**Best practice: Use properties for version management**

```xml
<properties>
    <libs.output.dir>${project.basedir}/../../../supaflow-connector-libs</libs.output.dir>
    <groupId.path>io/supaflow</groupId.path>

    <!-- Connector-specific dependency versions -->
    <aws.sdk.version>2.20.0</aws.sdk.version>
    <parquet.version>1.13.1</parquet.version>
    <hadoop.version>3.3.6</hadoop.version>
</properties>

<dependencies>
    <!-- Connector-specific dependency -->
    <dependency>
        <groupId>software.amazon.awssdk</groupId>
        <artifactId>s3</artifactId>
        <version>${aws.sdk.version}</version>
    </dependency>
</dependencies>
```

### Quick Reference: Parent POM Managed Dependencies

| Dependency | Parent Version | Rule |
|------------|---------------|------|
| commons-codec | 1.16.0 | Omit version |
| commons-io | 2.14.0 | Omit version |
| slf4j-api | 2.0.9 | Omit version |
| jackson-* | 2.18.2 | Omit version |
| mockito-core | 5.15.2 | Omit version |
| mockito-junit-jupiter | 5.2.0 | Omit version |
| junit-jupiter | Spring Boot BOM | Omit version |
| supaflow-* | ${project.version} | Omit version |
| logback-classic (test) | 1.5.13 | OK to specify |

### Verify Dependency Versions

```bash
# Check for version conflicts
mvn dependency:tree -pl connectors/supaflow-connector-{name}

# Look for warnings like:
# [WARNING] ... version conflict between ... and ...
```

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
| CHECK 4 | ✓ Version metadata methods implemented |
| CHECK 5 | ✓ Connector capabilities defined |
| CHECK 6 | ✓ Property annotations found |
| CHECK 11 | ✓ getType/getName conventions |
| CHECK 26 | ✓ Dependency versions are parent-managed |
| Previous setup checks | Still passing |

### Manual Checklist

Before proceeding to Phase 3, confirm ALL of the following:

| Check | Verification |
|-------|--------------|
| ☐ getType() returns SCREAMING_SNAKE_CASE | Code review |
| ☐ getName() returns human-readable name | Code review |
| ☐ getIcon() loads icon or returns empty string | Compile succeeds |

| ☐ All required properties have `required = true` | Code review |
| ☐ Sensitive properties have `encrypted`, `password`, `sensitive` | Code review |
| ☐ Properties have proper `displayOrder` | Code review |
| ☐ Properties grouped logically with `propertyGroup` | Code review |
| ☐ Capabilities match what you WILL implement | Review against plan |
| ☐ Connector registered in parent pom.xml | Already completed in Phase 1 |
| ☐ Reactor build includes connector | `mvn -pl connectors/supaflow-connector-{name} -am compile` |
| ☐ No hardcoded versions for parent-managed deps | Review dependencies section |
| ☐ CHECK 5, 6, 11, 25, 26 pass | Verification script |

### Show Your Work

Before proceeding to Phase 3, show:

1. Output of `mvn -pl connectors/supaflow-connector-{name} -am compile`
2. Output of `bash <skill-root>/scripts/verify_connector.sh {name} <platform-root>` (CHECKs 5, 6, 11)
3. List of properties defined with their types
4. Capabilities declared

---

## Common Mistakes to Avoid

| Mistake | Why It's Wrong | Correct Approach |
|---------|----------------|------------------|
| Not registering in parent pom.xml | Connector skipped in platform builds | Add `<module>` entry in parent pom.xml |
| Hardcoding dependency versions | Version conflicts, missed updates | Omit version for parent-managed deps |
| Building only in connector directory | Misses parent POM issues | Verify with `mvn -pl ... -am compile` from root |
| getType() not SCREAMING_SNAKE_CASE | Convention violation | Use "SFMC" not "sfmc" or "Sfmc" |
| Declaring capabilities you don't implement | Executor expects them to work | Only declare what you'll build |
| Missing `encrypted` on secrets | Credentials stored in plaintext | Always encrypt sensitive data |
| Properties without `displayOrder` | Random order in UI | Number them 0, 1, 2... |
| Skipping icon implementation | Missing icon in UI | Load from resources or return "" |
| Using PropertyType.STRING for booleans | Wrong UI widget rendered | Use PropertyType.BOOLEAN |

---

## Next Phase

Once all gate checks pass, proceed to:
→ **PHASE_3_CONNECTION_AUTH.md**
