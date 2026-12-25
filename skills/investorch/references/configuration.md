# Installation, paths and defaults

## Establish the executable

Check `command -v investorch` in the current process. If it fails, check a user-supplied executable by absolute path. A desktop task can have a different PATH from a login shell. If neither works, report which operations are unavailable. Do not silently install another copy or edit shell startup files.

If installation is requested, use an isolated Python 3.12–3.14 environment. For a reviewed local build, set `WHEEL` to the absolute path of its trusted wheel. Use a new destination for `ENV_DIR`. These steps leave existing command installations alone.

```sh
uv venv --python 3.12 "$ENV_DIR"
uv pip install --python "$ENV_DIR/bin/python" "$WHEEL"
"$ENV_DIR/bin/investorch" version --json
```

For a published version, substitute `'investorch>=0.4.1,<0.5'` for `"$WHEEL"`. For an offline install use local dependency wheels or a populated cache and uv's `--offline` option. Use the verified executable for the rest of the task. No separate chat client or model key is required.

## Locate business data

```sh
investorch config show --root "$ROOT" --json
investorch config schema --root "$ROOT" --json
investorch config show portfolio_tools.default_ledger_limit --root "$ROOT" --json
```

Read `data.values` for the effective business sections, `data.config_path` for the active `core.toml`, and `data.value` for a single dotted key. The instance root comes from the CLI or the default location. Old settings left in `investorch.toml` cannot override an adopted Core configuration.

| Setting | Resolution and purpose |
| --- | --- |
| `paths.workspace`, `paths.state` | Separate subdirectories under the root. The defaults are `workspace` and `state`. Preserve custom paths during adoption. |
| `backtest.rqalpha_bundle_dir` | Under the root, normally `.rqalpha/bundle`. Check data coverage before execution. |
| `backtest.artifact_dir` | Under the workspace, normally `backtests`. Returned artifact paths are workspace-relative. |
| `cnequity.config_path` | Optional data configuration under the root. Keep the referenced credentials private. |
| `portfolio_tools.default_ledger_limit`, `portfolio_tools.max_ledger_limit` | Positive integers. The default page size cannot exceed the maximum. |

Resolve the instance separately from the shell working directory and the directory containing this guide. Use the returned absolute paths, including any paths selected through links. An instance path change can select a different database. Treat moves as planned offline work and verify the original portfolio IDs and data afterward.

## Change a default only on request

Read the schema, the effective key and the configured bounds before writing. For example, if a user explicitly requests that future Ledger requests default to 50 entries, use the following sequence and verify `data.value` after the change.

```sh
investorch config set portfolio_tools.default_ledger_limit --value-json 50 --root "$ROOT" --json
investorch config show portfolio_tools.default_ledger_limit --root "$ROOT" --json
```

If the user asks to revert to the software default, use `investorch config reset portfolio_tools.default_ledger_limit --root "$ROOT" --json` and read the key again. Resetting a key removes its override. To restore a previous custom value, set that value explicitly.

For a single backtest, supply a JSON object with `backtest run --parameters FILE`. Omitted and null fields inherit defaults. False and zero override them. Do not change persistent defaults for one experiment. If another client is already running, check its effective values and restart requirements independently.
