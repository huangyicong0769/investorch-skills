# Backtest CLI

Use `investorch version --json`. Check `ok=true`, stable `data.version` in `>=0.4.1,<0.5`, schema 1 on both the envelope and `data`, and the `backtest` capability. If unavailable, review supplied material only and state what remains unverified. `ROOT` is the absolute instance directory. `WORKSPACE` comes from `data.workspace_dir` in the configuration response. `SKILL_DIR` is the directory containing this Skill.

## Check data

```sh
investorch config show --root "$ROOT" --json
investorch backtest inspect --help
```

Read `data.values.backtest`. When `use_cnequity` is false, inspect the actual IDs for the [worked study](examples.md).

```sh
investorch backtest inspect --symbol 600000.XSHG --symbol 000001.XSHE --symbol 000300.XSHG --root "$ROOT" --json
```

Check `data.available`, `data.symbols` for `exists` and `bar_start`/`bar_end`, and `data.share_transformations`. A call without symbols gives an overview. Split large requests at `backtest.inspect_max_symbols`. Native inspection is unavailable with the overlay. Follow the [runtime guidance](runtime.md) for that mode. For a blocked run or an explicit update, follow [native bundle maintenance](bundle.md).

## Run the example

For a requested simulation, review the files and copy them into a fresh workspace directory. Leave the installed originals unchanged. Stop if that directory exists. Choose another unused name and carry it through both runs.

```sh
set -eu
mkdir "$WORKSPACE/momentum-example"
cp "$SKILL_DIR/assets/momentum20.py" "$SKILL_DIR/assets/momentum60.py" "$WORKSPACE/momentum-example/"
investorch backtest run momentum-example/momentum20.py --start 2025-01-01 --end 2025-12-31 --initial-cash 100000 --benchmark 000300.XSHG --root "$ROOT" --json
```

A successful reply has `ok=true` and `data.run_id`. Resolve paths in `data.artifacts` relative to `WORKSPACE`. Set `RUN_ID` to the actual ID. Use the following read-only command to review either a recent or an older run.

```sh
investorch backtest show "$RUN_ID" --root "$ROOT" --json
```

Compare `data.request.runtime` with the original `data.runtime` and the saved request. Read `data.engine_runtime` and its saved JSON, especially `modules`, `config`, `stock_cost` and `etf_cost`. Check `data.diagnostics.status`, warnings, errors and `preview_truncated`. Reconcile any differences with the [engine checks](runtime.md#engine-checks). Verify positions and fills as described in the example before running the second case.

```sh
investorch backtest run momentum-example/momentum60.py --start 2025-01-01 --end 2025-12-31 --initial-cash 100000 --benchmark 000300.XSHG --root "$ROOT" --json
```

Repeat the readback on the new run ID. For a separate experiment use `--parameters FILE` with a JSON object read relative to the caller's directory. Strategy paths stay workspace-relative. Omitted or null fields inherit defaults. Explicit false and zero take effect for this invocation.

## Failure

Capture stderr separately from the single JSON reply on stdout. On a nonzero exit, read `error.code` and the safe message. If a run directory was allocated, retain `error.details.run_id` and `error.details.artifacts`. Inspect that run's diagnostics, request, source and native log. A failed run may have a null summary. Parameter or path validation can fail before any run directory exists. Fix the specific cause or record the blocker before repeating the original case.
