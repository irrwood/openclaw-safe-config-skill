# OpenClaw Safe Config Manager Skill

The **OpenClaw Safe Config Manager** is a standalone CLI utility packaged as an
OpenClaw skill. It provides a robust way to modify your
`openclaw.json` configuration without risking crash‑loops or silent failures. Many
users report that a single typo in the config file can bring down the entire
gateway. This tool wraps updates in a transaction‑like workflow that validates
JSON, performs optional schema checks, creates timestamped backups and
atomically swaps the file on success.

## Why you need this

OpenClaw stores its state and infrastructure settings in a single JSON file
(`~/.openclaw/openclaw.json`). If this file contains invalid syntax or unknown
keys, the gateway may refuse to start or silently loop on restart. Common
issues include dangling commas, mis‑spelled keys or leftover configuration
fields from a previous version. This skill eliminates these risks by
implementing a set of safe‑guarded operations:

* **Temporary writes** – updates are written to a temporary file first and are
  only promoted to the real config once validation passes. This prevents
  partially written files from being loaded.
* **JSON validation** – the new configuration is parsed with Python’s `json`
  module. Invalid JSON is detected immediately, before anything is written
  permanently.
* **Optional schema validation** – if you provide a JSON schema, the tool uses
  `jsonschema` to ensure that keys and values match the expected structure.
  Schema errors are reported clearly.
* **Automatic backups** – every time a change is applied the current
  configuration is copied to a timestamped file. If anything goes wrong, you
  can roll back manually or script an automatic rollback.
* **Atomic replacement** – the temporary file is moved over the original
  configuration in a single operation. On POSIX systems this ensures either the
  old or the new config exists; there is never a half‑written state.
* **Key‑level updates** – you don’t always want to replace the whole file. The
  `--set` flag allows you to update individual nested fields without writing a
  separate JSON file.
* **File lock** – a simple file lock guards against concurrent writes. Only one
  process at a time will modify the config.

## Getting started

### Installation

Clone this repository and install the optional dependency if you intend to use
schema validation:

```bash
git clone https://github.com/your‑username/openclaw-safe-config-skill.git
cd openclaw-safe-config-skill
python3 -m pip install -r requirements.txt  # optional: installs jsonschema
```

If you want to use this as an OpenClaw skill in a workspace, you can publish
the directory to ClawHub via `clawhub publish` (see below).

### Usage

Run the CLI to safely replace the entire config with the contents of another
file:

```bash
python openclaw_safe_config_manager.py \
  --config ~/.openclaw/openclaw.json \
  --input ./new_config.json \
  --backup-dir ~/.openclaw/backups
```

Update individual fields without supplying a separate file:

```bash
python openclaw_safe_config_manager.py \
  --config ~/.openclaw/openclaw.json \
  --set gateway.port=8080 \
  --set logging.level=info
```

Validate against a JSON schema:

```bash
python openclaw_safe_config_manager.py \
  --config ~/.openclaw/openclaw.json \
  --input ./new_config.json \
  --schema ./openclaw.schema.json
```

### Parameters

| Flag                | Description                                                                                         |
|--------------------|-----------------------------------------------------------------------------------------------------|
| `--config`         | Path to the target `openclaw.json` file to modify.                                                  |
| `--input`          | JSON file containing the new configuration. Mutually exclusive with `--set`.                       |
| `--set`            | Key–value pair to update in the existing config. Use dot notation for nested keys. Repeatable.     |
| `--schema`         | Optional path to a JSON schema file used for structural validation. Requires `jsonschema` library.   |
| `--backup-dir`     | Directory where timestamped backups should be written. Defaults next to the target file.             |
| `--no-backup`      | Skip creating a backup of the current config (not recommended).                                     |

### Example: Publishing as a Skill

To share this utility with other OpenClaw users, package it as a skill. Follow
these steps:

1. Ensure your `SKILL.md` has the required frontmatter (`name` and `description`).
2. Test the skill locally using `openclaw skills list`.
3. Publish it to ClawHub with the `clawhub` CLI:

   ```bash
   pnpm dlx clawhub publish ./openclaw-safe-config-skill \
     --slug safe-config-manager \
     --name "Safe Config Manager" \
     --version 1.0.0 \
     --tags latest
   ```

This makes the skill discoverable via `openclaw skills search` and installable
in any OpenClaw workspace using `openclaw skills install safe-config-manager`.

## Contributing

Pull requests are welcome! If you have ideas to support additional
OpenClaw versions, improve schema validation or add health checks,
please open an issue or send a patch.

## License

This project is licensed under the MIT License. See `LICENSE` for details.