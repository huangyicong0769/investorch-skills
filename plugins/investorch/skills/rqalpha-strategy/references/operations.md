# Backtest CLI

Use `investorch version --json`. Check `ok=true`, stable `data.version` in `>=0.5.0,<0.6`, schema 1 on both the envelope and `data`, and the `service`, `config`, `backtest` and `backtest_tasks` capabilities. If unavailable, review supplied material only and state what remains unverified. `ROOT` is the absolute instance directory. `WORKSPACE` comes from `data.workspace_dir` in the configuration response. `SKILL_DIR` is the directory containing this Skill.

## Select the environment

Run `investorch service status --root "$ROOT" --json` and `investorch doctor --root "$ROOT" --json`. A business read can start the shared service. A new shell reuses an existing service even after activating another Python environment. Compare the client, service, configured worker, last observation and queue. A version mismatch needs a coordinated service restart. Keep other users' tasks running unless authorized to interrupt them.

The agent prepares the worker Python, compatible Core and RQAlpha versions, strategy dependencies, settings and market data. For an authorized switch, set `backtest.python_executable` to the absolute Python executable through `investorch config set` with a JSON string. Reset the key for the service default. Check `config show` and the worker metadata from the next submitted run. A task retains the interpreter selected when accepted. Never substitute the current shell's interpreter for failed worker evidence.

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

For new runs, check the original arguments in `data.request.submitted`, resolved defaults in `data.request.runtime` and the worker's actual interpreter and versions in `data.worker`. Compare `data.worker.strategy_sha256` with the saved entry and `data.request.strategy_sha256`. Legacy runs may lack those observations. Compare `data.request.runtime` with the original `data.runtime` and the saved request. Read `data.engine_runtime` and its saved JSON, especially `modules`, `config`, `stock_cost` and `etf_cost`. Check `data.diagnostics.status`, warnings, errors and `preview_truncated`. Reconcile any differences with the [engine checks](runtime.md#engine-checks). Verify positions and fills as described in the example before running the second case.

```sh
investorch backtest run momentum-example/momentum60.py --start 2025-01-01 --end 2025-12-31 --initial-cash 100000 --benchmark 000300.XSHG --root "$ROOT" --json
```

Repeat the readback on the new run ID. For a separate experiment use `--parameters FILE` with a JSON object read relative to the caller's directory. Strategy paths stay workspace-relative. Omitted or null fields inherit defaults. Explicit false and zero take effect for this invocation.

## Track a long run

The normal `backtest run` submits and waits. For a long case, add `--detach` to that same invocation once. Save the absolute Root, `data.run_id`, submission inputs and `data.status`. Submission success means the job was accepted. The entry source snapshot, resolved Core settings and selected worker are fixed at submission. Check external dependencies and data at execution. To continue from another session, use the same Root and run ID.

```sh
investorch backtest list --root "$ROOT" --json
investorch backtest status "$RUN_ID" --root "$ROOT" --json
investorch backtest wait "$RUN_ID" --timeout 30 --root "$ROOT" --json
```

Read `data.status` from `status` or a completed `wait`. The run's `status.json` records the task state. Compare the selected `data.python_executable` with `data.worker.python_executable` once observed. Use `show` to retrieve results. After a lost receipt, inspect `data.runs` and use `show` to compare original inputs, timestamps and available artifacts. If identity remains uncertain, report it and avoid duplicates. On `BACKTEST_QUEUE_FULL`, report the rejection and check capacity before trying again.

| Status | Next step |
| --- | --- |
| `QUEUED`, `RUNNING` | Wait or return the identifier. Timeout, Ctrl+C or a disconnect ends only this wait. |
| `SUCCEEDED` | Review `backtest show` and the actual worker, engine, fills and diagnostics. |
| `FAILED` | Preserve the diagnostic and any paths returned. Check interpreter, dependencies, settings, data and source. |
| `CANCELLED`, `INTERRUPTED` | Inspect partial artifacts. An unexpected service exit leaves unfinished runs interrupted on recovery. There is no automatic replay. |

For explicit cancellation of this task only, use `investorch backtest cancel "$RUN_ID" --root "$ROOT" --json`. Read back the terminal state. The run can finish before cancellation takes effect. For older runs with no task status, use `backtest show` directly. A report review never needs a new run.

## Failure

Capture stderr separately from the single JSON reply on stdout. On a nonzero exit, read `error.code` and the safe message. If a run directory was allocated, retain `error.details.run_id` and `error.details.artifacts`. Inspect that run's diagnostics, request, source and native log. A failed run may have a null summary. Parameter or path validation can fail before any run directory exists. Fix the specific cause or record the blocker before repeating the original case.
