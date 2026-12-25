# Offline maintenance

## Diagnose the selected instance

Use an absolute `ROOT`. These commands return top-level `scope`, `checks` and `exit_code`. Exit 0 means healthy or disabled checks, 1 means a warning or unknown result and 2 means a detected error. Inspect each check independently. Missing market data and an unsafe portfolio database have different consequences.

```sh
investorch doctor --root "$ROOT" --json
investorch upgrade check --root "$ROOT" --json
```

Only a confirmed new, empty root should receive `investorch init --root "$ROOT" --json`. If existing history appears lost, stop and identify the correct copy. Keep writers closed during migration, backup and recovery.

## Adopt an older instance

1. For an authorized rehearsal, preserve a private copy of the stopped root, including database sidecars, credential files, custom data, deployment history, migration archives and the corresponding old software. Rehearse the upgrade on a separate disposable copy. Set `COPY` to that copy's absolute path.
2. Run `investorch migrate instance --root "$COPY" --dry-run --json`. Verify the proposed workspace and state paths, database version, counts and reported exclusions. Resolve conflicting paths or unknown results before proceeding.
3. With authorization, run `investorch migrate instance --root "$COPY" --json` to create the business configuration. Check the effective configuration and ensure no host credentials were copied. Database migration is a separate operation.
4. Run `investorch migrate portfolio --root "$COPY" --dry-run`. This command keeps its migration report format. Inspect `safe` and the source version. Stop on an unknown schema, unsafe deployment or a WAL state that prevents read-only inspection. Preserve sidecars and do not force a migration. Version 6 needs no upgrade.
5. Only for an older database with safe preflight and approval, run `investorch migrate portfolio --root "$COPY"`. Check the report, archived files, portfolio and Ledger counts, balances, attribution and bindings against the baseline. An explicitly verified database can also be inspected independently via `migrate portfolio --database FILE --dry-run`.

Exercise recovery before scheduling the actual cutover. Preserve any new facts by operation ID and sequence if a rollback becomes necessary after writes. Keep the current instance and the old copy intact.

## Create and verify a Core backup

For a scope question, explain the contents and exclusions below without creating an archive. For an authorized backup, stop writers. Set `OUT` to a private directory outside the root. Choose a new filename. The following commands return backup reports directly. Inspect the manifest, warnings, scope and exclusions. Check `verified` after verification.

```sh
investorch backup create --root "$ROOT" --output "$OUT/core.zip"
investorch backup verify "$OUT/core.zip"
```

The Core archive contains business settings, the portfolio database and selected workspace files. Use `--exclude-artifacts` only when omitting generated artifacts is intended. Host state and migration archives require separate coverage. Core excludes market bundles. Fetch the public RQAlpha bundle again when needed. Preserve any user-curated data separately. ZIP files are unencrypted and the workspace can contain sensitive user documents. Never assume automatic exclusions cover every secret.

Verify an archive before recovery. For an authorized restore, choose an empty `DEST` outside the instance. Run `investorch backup restore "$OUT/core.zip" --destination "$DEST"` and check `restored` and the manifest. Compare the restored IDs, balances, holdings, Ledger and files with the original. Keep the current root untouched until the recovered copy has passed readback.
