"""Compile SDK-sensitive fragments from the authoring guides with javac.

Pass the current platform core/SDK class directories and their dependencies as
one classpath argument. All generated sources and classes stay in a temp dir.
"""
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

REFERENCES = Path(__file__).resolve().parents[1] / "skills/build-supaflow-connector/references"


def fragment(file, pattern):
    matches = re.findall(pattern, (REFERENCES / file).read_text(), re.MULTILINE | re.DOTALL)
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one example in {file} for {pattern!r}")
    return matches[0]


def compile_examples(classpath):
    anti = "ANTI_PATTERNS.md"
    activation = "PHASE_8_ACTIVATION_TARGETS.md"
    init = fragment(anti, r"(public DatasourceInitResponse init\([^\n]+\{\n    JsonNode info;.*?\n})")
    lookback = fragment(anti, r"(if \(!isInitialSync && cursorPosition != null\) \{\n    // Use the connector.*?\n})")
    helper = fragment(anti, r"(private String applyLookback\(.*?\n})")
    naming = fragment(anti, r"// CORRECT\n(String targetName = namespaceRules\.getTableName\(.*?dest\.setName\(targetName\);)")
    callbacks = re.findall(r"new CallbackStatusDto\(\s+null, null, successCount[^()]*?CallbackStatus\.\w+\s*\)",
                           (REFERENCES / activation).read_text(), re.DOTALL)
    if len(callbacks) != 2:
        raise ValueError("Expected progress and completion callback examples")
    # Compile the getter assignment against FieldMetadata to check the wire type.
    lookup_type = fragment(activation, r"private ([^;\n]+) activationLookup;")
    error_type = fragment(activation, r'e,\s*(ConnectorException\.ErrorType\.\w+)\s*\);\n    }\n}\n\n/\*\*')
    attrs = fragment("PHASE_4_SCHEMA_DISCOVERY.md", r'(String apiType = [^;]*object\.getCustomAttributes\(\)\.get\("api_type"\);)')
    parent = fragment("PHASE_5_READ_OPERATIONS.md", r"(child\.setParentTableName\([^;]+;\s*child\.setParentControlledIncremental\([^;]+;)")
    source = f"""
import java.io.IOException;
import java.time.Instant;
import java.util.Map;
import java.util.List;
import java.util.Set;
import com.fasterxml.jackson.databind.JsonNode;
import io.supaflow.core.exception.ConnectorException;
import io.supaflow.core.model.datasource.DatasourceInitResponse;
import io.supaflow.core.model.metadata.*;
import io.supaflow.connector.sdk.callback.*;
import io.supaflow.connector.sdk.naming.NamespaceRules;

abstract class Examples {{
    interface Api {{ JsonNode get(String path, String token) throws IOException; }}
    interface Tokens {{ String getAccessToken() throws IOException; }}
    Api api;
    Tokens tokenManager;
    abstract String getName();
    {init}
    void cursor(boolean isInitialSync, String cursorPosition, long lookbackTimeSeconds, String url) {{
        {lookback}
    }}
    {helper}
    void name(NamespaceRules namespaceRules, Set<String> keywords, String connectorType,
              String quoteString, boolean caseSensitive, String defaultCatalog, String defaultSchema,
              ObjectMetadata sourceObj, ObjectMetadata dest) {{ {naming} }}
    void callbacks(long successCount, long errorCount) {{
        CallbackStatusDto progress = {callbacks[0]};
        CallbackStatusDto end = {callbacks[1]};
    }}
    void metadata(FieldMetadata field, ObjectMetadata object) {{
        {lookup_type} lookups = field.getActivationLookup();
        {attrs}
        ConnectorException.ErrorType failure = {error_type};
    }}
    void parent(ObjectMetadata child, String parentTableName) {{
        {parent}
    }}
}}
"""
    with TemporaryDirectory() as directory:
        path = Path(directory) / "Examples.java"
        path.write_text(source)
        subprocess.run(["javac", "-proc:none", "-cp", classpath, str(path)], check=True)


if __name__ == "__main__":
    compile_examples(sys.argv[1])
