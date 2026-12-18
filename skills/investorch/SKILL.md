---
name: investorch
description: Discover the InvestOrch Core CLI, locate an instance, inspect or change investment defaults, diagnose local data, and plan an offline migration or verified backup.
metadata:
  version: "1.0.0"
---

# InvestOrch Core

Use the public CLI for local investment data and configuration. Keep the selected instance and executable explicit, especially during upgrades.

## Discover before writing

```sh
investorch version --json
investorch --help
investorch doctor --root "$ROOT" --json
```

Set `ROOT` to the absolute directory supplied or verified for this task. Core defaults to `~/.investorch` when no root is specified. Check the actual executable and data paths before relying on that default.

For this collection, verify a successful version reply, `data.version` in the stable 0.4.x line, `schema_version=1`, `data.portfolio_schema_version=6` and the required entries in `data.capabilities`. For an absent executable, use the [installation and settings guide](references/configuration.md). Check the relevant command's `--help` if the installed interface differs.

## Choose the scope

- For existing data, read `investorch config show --root "$ROOT" --json` and check `data.workspace_dir`, `data.state_dir` and `data.portfolio_db`. Use [paths and defaults](references/configuration.md) to distinguish a one-run experiment from a persistent change.
- Initialize only a confirmed new instance. On an older installation, missing database or ambiguous paths, follow [offline maintenance](references/maintenance.md). Do not create a fresh Ledger to suppress a warning.
- Consult the matching investment workflow for portfolio facts, strategy simulation or observation script authoring. A strategy binding identifies source and parameters. It confers no execution authority.
- Core needs no model credentials. Keep secrets and raw configuration files out of reports. A Core backup excludes host state. Check the manifest before using it for recovery.

## Interpret replies

For new business commands, add `--root "$ROOT" --json` after the final subcommand. Parse one JSON document from stdout and capture stderr separately. On success check `ok=true`, then use `data`. On failure read `error.code`, `message`, `details` and `retryable`. Resolve invalid input (2), unavailable resources or migration (3), conflicts (4) or engine/data failures (5) before retrying. Exit 1 or an interrupted command can leave the write outcome uncertain. Read back durable facts before another attempt.

The [maintenance guide](references/maintenance.md) covers commands that retain their own report shapes.
