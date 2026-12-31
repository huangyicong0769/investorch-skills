# Service lifecycle and offline maintenance

## Diagnose the selected instance

Use an absolute `ROOT`. These commands return top-level `scope`, `checks` and `exit_code`. Exit 0 means healthy or disabled checks, 1 means a warning or unknown result and 2 means a detected error. Inspect each check independently. Missing market data and an unsafe portfolio database have different consequences.

```sh
investorch doctor --root "$ROOT" --json
investorch upgrade check --root "$ROOT" --json
```

Only a confirmed new, empty root should receive `investorch init --root "$ROOT" --json`. If existing history appears lost, stop and identify the correct copy. Keep writers closed during migration, backup and recovery.

## Stop or restart safely

Read `investorch service status --root "$ROOT" --json` first. Check the service identity, client and service versions, worker information, running and queued counts. An unreachable service or a version mismatch needs investigation. Never delete a lock or endpoint to make another service start. During shutdown, follow progress with `service status`.

| Situation | Action with the same Root |
| --- | --- |
| Already stopped, offline work next | Go straight to maintenance. A portfolio read, `backtest list` or `config show` would start the service again. |
| Idle, authorized to stop | Use `investorch service stop --root "$ROOT" --json`. The default refuses to stop with active or queued tasks. |
| Active work | If authorized to drain the queue, use `investorch service stop --wait --root "$ROOT" --json`. It stops new business and finishes accepted tasks. Otherwise leave the service running. |
| Intentional interruption | Use `--force` only with authorization to cancel **all** pending and running tasks on this Root. For one task use `backtest cancel RUN_ID` with that task's authorization. |
| Switch service interpreter or apply restart-required settings | Use the intended environment's `investorch service restart --root "$ROOT" --json`. The same stop options apply. Confirm the service version and interpreter after restart. |

For an authorized external change to `core.toml`, first run `investorch config reload --root "$ROOT" --json` while online. Check validation and the reported restart requirements before scheduling downtime. Changing only the worker interpreter uses a hot setting. See [paths and defaults](configuration.md).

## Upgrade Core

1. Record the intended Root, active versions, portfolio IDs, balances, recent operations and important run IDs. Arrange a maintenance window with other users. Stop clients that can write directly, including pre-service Core installations. They may ignore the new lock.
2. Stop the old service if present. Confirm it is stopped, then create and verify an offline backup. Preserve the previous software and the separate host settings and data needed for rollback.
3. Install the approved build and matching worker dependencies. Check the new client version and `upgrade check`. Migrate only where required, still offline.
4. Run `investorch service start --root "$ROOT" --json` in the intended environment. Verify `service status` and `doctor`, then read back the same portfolio IDs, history and saved runs. Investigate unexplained differences before writing.
5. For rollback, stop the service and preserve the current instance first. Test the previous software against a separate verified copy. Never replace new business facts or task artifacts with an older backup.

## Adopt an older instance

1. For an authorized rehearsal, preserve a private copy of the stopped root, including database sidecars, credential files, custom data, deployment history, migration archives and the corresponding old software. Rehearse the upgrade on a separate disposable copy. Set `COPY` to that copy's absolute path.
2. Run `investorch migrate instance --root "$COPY" --dry-run --json`. Verify the proposed workspace and state paths, database version, counts and reported exclusions. Resolve conflicting paths or unknown results before proceeding.
3. With authorization, run `investorch migrate instance --root "$COPY" --json` to create the business configuration. Check the migration report and ensure no host credentials were copied. Keep the service stopped for any database migration.
4. Run `investorch migrate portfolio --root "$COPY" --dry-run`. This command keeps its migration report format. Inspect `safe` and the source version. Stop on an unknown schema, unsafe deployment or a WAL state that prevents read-only inspection. Preserve sidecars and do not force a migration. Version 6 needs no upgrade.
5. Only for an older database with safe preflight and approval, run `investorch migrate portfolio --root "$COPY"`. Check the report, archived files, portfolio and Ledger counts, balances, attribution and bindings against the baseline. An explicitly verified database can also be inspected independently via `migrate portfolio --database FILE --dry-run`.

Exercise recovery before scheduling the actual cutover. Preserve any new facts by operation ID and sequence if a rollback becomes necessary after writes. Keep the current instance and the old copy intact.

## Create and verify a Core backup

For a scope question, explain the contents and exclusions below without creating an archive. For an authorized backup, stop writers and verify the service has stopped. Instance initialization, migration, backup and restore require exclusive access. Verifying an independent archive needs only the archive. Set `OUT` to a private directory outside the root. Choose a new filename. The following commands return backup reports directly. Inspect the manifest, warnings, scope and exclusions. Check `verified` after verification.

```sh
investorch backup create --root "$ROOT" --output "$OUT/core.zip"
investorch backup verify "$OUT/core.zip"
```

The Core archive contains business settings, the portfolio database and selected workspace files. Use `--exclude-artifacts` only when omitting generated artifacts is intended. Runtime endpoints, service tokens, service logs and market bundles are excluded. Host state and migration archives require separate coverage. Fetch the public RQAlpha bundle again when needed. Preserve any user-curated data separately. ZIP files are unencrypted and the workspace can contain sensitive user documents. Never assume automatic exclusions cover every secret.

Verify an archive before recovery. For an authorized restore, choose an empty `DEST` outside the instance. Run `investorch backup restore "$OUT/core.zip" --destination "$DEST"` and check `restored` and the manifest. Compare the restored IDs, balances, holdings, Ledger and files with the original. Keep the current root untouched until the recovered copy has passed readback.
