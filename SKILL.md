---
name: safe_config_manager
description: Safely updates OpenClaw configuration files with atomic writes, validation and backup to prevent crash loops.
user-invocable: true
metadata:
  openclaw:
    os: ["darwin", "linux"]
    requires:
      bins: ["python"]
---

# Safe Config Manager

The **Safe Config Manager** skill enables OpenClaw agents to modify the
`openclaw.json` file without risking startup failures. Users often report
gateway crash‑loops when a configuration contains a syntax error, unknown
key or mismatched value. This skill wraps your update in a safety harness.

## What it does

When invoked, the skill:

1. Reads the existing `openclaw.json` and writes a timestamped backup.
2. Accepts either a complete new configuration (`--input`) or individual
   key–value assignments (`--set key=value`). Nested keys may be expressed with
   dot notation (for example, `gateway.port=8080`).
3. Parses the resulting configuration as JSON to catch syntax errors early.
4. Optionally validates against a JSON schema if provided. This prevents
   introducing unknown keys or invalid values.
5. Writes the configuration to a temporary file and atomically replaces the
   original file after validation succeeds.
6. Protects the configuration with a file lock so concurrent writes do not
   corrupt the file.

## Usage within an agent

In an agent workflow, you can call the CLI directly. Here are common
scenarios:

- **Replace the entire config**: Supply a JSON file that contains the
  desired configuration.

  ```bash
  python openclaw_safe_config_manager.py \
    --config ~/.openclaw/openclaw.json \
    --input ./new_config.json \
    --backup-dir ~/.openclaw/backups
  ```

- **Update a field**: Provide one or more `--set` flags to change nested
  values without generating a new file.

  ```bash
  python openclaw_safe_config_manager.py \
    --config ~/.openclaw/openclaw.json \
    --set models.providers.openai.api_key="sk-..." \
    --set gateway.port=8080
  ```

- **Validate against a schema**: Pass a JSON schema file for structural
  validation (requires the `jsonschema` package).

  ```bash
  python openclaw_safe_config_manager.py \
    --config ~/.openclaw/openclaw.json \
    --input ./new_config.json \
    --schema ./openclaw.schema.json
  ```

## Note

This skill does not automatically restart the gateway or roll back on
OpenClaw boot failures. You should implement your own health check and
rollback logic if you require fully automated recovery. The `backup-dir`
option makes manual recovery easy.