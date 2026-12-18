# Portfolio CLI

Use InvestOrch Core 0.4.x with response schema 1. Run `investorch version --json` and check `data.capabilities` for `portfolio`. Use `investorch portfolio --help` and the selected subcommand's `--help` for exact options. In the examples, `ROOT` is the absolute instance directory. `P` and `Q` are IDs selected from discovery.

## Read the current record

```sh
investorch portfolio list --include-archived --root "$ROOT" --json
investorch portfolio show "$P" --root "$ROOT" --json
investorch portfolio ledger "$P" --limit 50 --root "$ROOT" --json
```

`data.portfolios` carries the metadata summaries. The optional `--query` narrows discovery. `show` returns `data.portfolio` and `data.state`. `ledger` returns the newest N entries in ascending audit order. Read `data.returned`, `data.total` and `data.has_older`. The default and maximum are `portfolio_tools.default_ledger_limit` and `portfolio_tools.max_ledger_limit`. Use `investorch config show KEY --root "$ROOT" --json` to read either.

## Lifecycle

The following are separate operations. Choose only the one requested and supply the same `--root "$ROOT" --json` options.

| Command after `investorch portfolio` | Use |
| --- | --- |
| `create --name Core --base-currency CNY` | Read the new `data.portfolio.portfolio_id`. Creation leaves the Ledger empty. |
| `update "$P" --description "Long horizon"` | Set specific metadata. Omission leaves a field unchanged. Use the explicit clearing option to remove it. |
| `archive "$P"` | Freeze a portfolio and retain its history. |
| `restore "$P"` | Reactivate an archived portfolio. |

To bind a strategy on create or update, pass `--strategy-path strategies/example.py --strategy-params params.json`. Give a workspace-relative strategy path and a JSON object file read from the caller's directory. Check `data.portfolio.strategy_binding`. Do not combine a field value with its clearing flag.

## Economic inputs

After `investorch portfolio` provide the action and ID, or the source and destination IDs for transfers. Then supply `--input FILE --root "$ROOT" --json`. A file holds one JSON object. Use `--input -` for stdin. IDs belong in the command, except for a correction's `target_entry_id`. The CLI assigns audit fields, including `source="cli"`.

The following is the write step for the [worked example](examples.md). Use it only with the verified facts and authorization for that example.

```sh
investorch portfolio trade "$P" --input - --root "$ROOT" --json <<'JSON'
{"code":"600000","market":"XSHG","side":"BUY","quantity":"100","price":"10.00","commission":"5.00","tax":"0","other_fee":"0","effective_at":"2025-01-02T10:00:00+08:00"}
JSON
```

Other inputs below illustrate individual shapes. Supply `effective_at` for historical facts.

| Action and ID arguments | JSON object |
| --- | --- |
| `initialize "$P"` | `{"cash":"10000.00","positions":[{"code":"600000","market":"XSHG","quantity":"100","total_cost":null}]}` |
| `cash-flow "$P"` | `{"amount":"-100.00"}` |
| `income "$P"` | `{"gross_amount":"24","tax":"0","other_fee":"0","code":"600000","market":"XSHG"}` |
| `adjust-cash "$P"` | `{"resulting_amount":"8995.00","reason":"Statement balance"}` |
| `adjust-position "$P"` | `{"code":"600000","market":"XSHG","resulting_quantity":"100","resulting_total_cost":"1005","reason":"Statement position"}` |
| `correct "$P"` | `{"target_entry_id":"actual-entry-id","reason":"Correct withdrawal","replacement":{"type":"cash_flow","amount":"-90"}}` |
| `transfer-cash "$P" "$Q"` | `{"amount":"250.00"}` |
| `transfer-position "$P" "$Q"` | `{"code":"600000","market":"XSHG","quantity":"100","transferred_cost":"1005.00"}` |

A replacement uses `type` plus the corresponding fields for `opening_cash` (amount), `opening_position` (one position), `trade`, `cash_flow`, `income`, `cash_adjustment` or `position_adjustment`. The correction reason and a replacement adjustment's reason describe different events. A missing correction time preserves the target's economic time.

## Readback and errors

On exit zero with `ok=true`, read `data.operation_id`, `data.entries` and `data.states`. Run `show` and `ledger` again for all affected IDs. Compare each new summary with the full matching Ledger payload and state. Check that both transfer entries share the operation ID. With `ok=false`, inspect `error.code` and `error.retryable`. Correct invalid input before retrying. On an interrupted response or unclear commit, first inspect the Ledger and current state.
