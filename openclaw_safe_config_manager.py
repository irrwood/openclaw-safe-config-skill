#!/usr/bin/env python3
"""
openclaw_safe_config_manager.py
--------------------------------

This script provides a safe way to modify OpenClaw’s configuration file
(`openclaw.json`). It writes updates to a temporary file, validates the
resulting JSON and optionally checks against a provided schema before
atomically replacing the original file. It also creates timestamped
backups to ease manual rollback and locks the config file during the
operation to prevent concurrent writes.
"""

import argparse
import json
import os
import shutil
import tempfile
import time
from contextlib import contextmanager

try:
    import jsonschema  # type: ignore
except ImportError:
    jsonschema = None  # type: ignore


@contextmanager
def acquire_lock(lock_path: str):
    """
    Acquire an exclusive lock on a file. The lock file will remain until the
    context exits. Uses fcntl on POSIX systems; Windows users may need
    another mechanism.

    Args:
        lock_path: Path to the lock file.
    """
    import fcntl

    # open the lock file (create if absent)
    lock_file = open(lock_path, 'a')
    fcntl.flock(lock_file, fcntl.LOCK_EX)
    try:
        yield lock_file
    finally:
        fcntl.flock(lock_file, fcntl.LOCK_UN)
        lock_file.close()


def load_json(path: str):
    """Load JSON from a file, raising on any error."""
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def write_json(path: str, obj) -> None:
    """
    Write a Python object as JSON to a file, using two‑space indentation and
    appending a trailing newline. Raises any IOError.
    """
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f, indent=2)
        f.write('\n')


def set_nested(d: dict, key_path: str, value: str) -> None:
    """
    Set a nested value on a dict given a dot‑separated key path. If
    intermediate dictionaries do not exist they will be created. The value
    string is parsed as JSON if possible; otherwise it is stored as a plain
    string.

    Examples:

        set_nested(cfg, 'gateway.port', '8080')
        set_nested(cfg, 'models.providers.openai.api_key', '"sk-..."')

    Args:
        d: The dictionary to mutate.
        key_path: Dot‑separated key path (e.g. "gateway.port").
        value: The value to set (string). Will be parsed using `json.loads`
               to support numbers, booleans and JSON objects.
    """
    keys = key_path.split('.')
    target = d
    for k in keys[:-1]:
        if k not in target or not isinstance(target[k], dict):
            target[k] = {}
        target = target[k]
    # try to parse the value using json
    try:
        parsed = json.loads(value)
    except Exception:
        parsed = value
    target[keys[-1]] = parsed


def main() -> None:
    """
    Entry point for the CLI.
    """
    parser = argparse.ArgumentParser(
        description=(
            "Safely update OpenClaw configuration files. Either supply a new "
            "JSON file with --input or specify one or more --set KEY=VALUE "
            "assignments to update existing fields."
        )
    )
    parser.add_argument(
        '--config', required=True,
        help='Path to the openclaw.json file to modify.'
    )
    parser.add_argument(
        '--input',
        help='Path to JSON file containing the full configuration to write.'
    )
    parser.add_argument(
        '--set', action='append', metavar='KEY=VALUE',
        help='Set a specific configuration key (dot notation). Repeatable.'
    )
    parser.add_argument(
        '--schema', help='Path to a JSON schema file for validation.'
    )
    parser.add_argument(
        '--backup-dir',
        help=(
            'Directory where backups should be written. Defaults to a "backups" '
            'directory next to the target config file.'
        )
    )
    parser.add_argument(
        '--no-backup', action='store_true',
        help='Skip creating a backup of the current config (not recommended).'
    )
    args = parser.parse_args()

    config_path = os.path.expanduser(args.config)
    if args.input and args.set:
        parser.error("--input and --set cannot be used together.")
    if not args.input and not args.set:
        parser.error("Either --input or --set must be provided.")

    # Determine backup directory
    if args.backup_dir:
        backup_dir = os.path.expanduser(args.backup_dir)
    else:
        backup_dir = os.path.join(os.path.dirname(config_path), 'backups')
    os.makedirs(backup_dir, exist_ok=True)

    # Acquire a file lock to prevent concurrent writes
    lock_path = config_path + '.lock'
    with acquire_lock(lock_path):
        # Load existing configuration
        if os.path.exists(config_path):
            try:
                current_config = load_json(config_path)
            except Exception as exc:
                print(f"Error reading existing configuration: {exc}")
                raise SystemExit(1)
        else:
            current_config = {}

        # Construct new configuration
        if args.input:
            input_path = os.path.expanduser(args.input)
            try:
                new_config = load_json(input_path)
            except Exception as exc:
                print(f"Failed to parse JSON from input file: {exc}")
                raise SystemExit(1)
        else:
            # Start with a copy of current config and apply key=value assignments
            new_config = json.loads(json.dumps(current_config))
            for assignment in args.set:
                if '=' not in assignment:
                    parser.error(f"Invalid syntax for --set: {assignment}")
                key, value = assignment.split('=', 1)
                set_nested(new_config, key, value)

        # Validate JSON by round‑tripping
        try:
            json.dumps(new_config)
        except Exception as exc:
            print(f"Constructed configuration is not valid JSON: {exc}")
            raise SystemExit(1)

        # Optional schema validation
        if args.schema:
            if jsonschema is None:
                print(
                    "jsonschema is not installed. Install it with 'pip install jsonschema' "
                    "or omit --schema."
                )
                raise SystemExit(1)
            schema_path = os.path.expanduser(args.schema)
            try:
                schema = load_json(schema_path)
            except Exception as exc:
                print(f"Failed to load schema: {exc}")
                raise SystemExit(1)
            try:
                jsonschema.validate(instance=new_config, schema=schema)
            except jsonschema.exceptions.ValidationError as exc:
                print(f"Schema validation failed: {exc}")
                raise SystemExit(1)

        # Backup current config
        if not args.no_backup and os.path.exists(config_path):
            timestamp = time.strftime('%Y%m%d-%H%M%S')
            backup_filename = f"openclaw.json.{timestamp}.bak"
            backup_path = os.path.join(backup_dir, backup_filename)
            try:
                shutil.copy2(config_path, backup_path)
                print(f"Backup created at {backup_path}")
            except Exception as exc:
                print(f"Failed to create backup: {exc}")
                raise SystemExit(1)

        # Write new configuration to a temporary file in the same directory
        dir_name = os.path.dirname(config_path)
        fd, temp_path = tempfile.mkstemp(dir=dir_name, prefix='.openclaw_json_tmp', suffix='.json')
        os.close(fd)
        try:
            write_json(temp_path, new_config)
            # Atomically replace the original file
            os.replace(temp_path, config_path)
        finally:
            # Clean up if something goes wrong and the temp file still exists
            if os.path.exists(temp_path):
                os.unlink(temp_path)
        print("Configuration updated successfully.")


if __name__ == '__main__':
    main()