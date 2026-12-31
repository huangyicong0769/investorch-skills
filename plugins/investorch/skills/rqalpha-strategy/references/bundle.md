# Maintain the native RQAlpha bundle

Refresh the configured official daily data when requested or when a backtest needs a missing or newer release. Keep maintenance outside the strategy. For a coverage check, report review, offline run or pinned snapshot, use the data as supplied.

## Identify the gap

Use the [CLI checks](operations.md) on the intended instance. Record `data.rqalpha_bundle_dir`, the stock overview and observed bar dates for traded instruments, signal inputs and benchmark. Include the history needed before the first signal.

- With `use_cnequity=true`, follow the [overlay diagnostics](runtime.md). Keep the selected source and settings intact.
- Use the configured location, even for a custom path. A valid instance with no bundle can receive its first download. Replace only a dedicated, reproducible official cache. Preserve user files, curated datasets and synthetic fixtures. Resolve uncertain ownership before replacing a directory.
- Check listing dates, conversions, suspensions and the exchange calendar. A weekend, an unfinished session or a pre-listing gap does not make a bundle stale. Skip the download if the installed data meet the request or the latest release is already in use.

## Fetch once per study

For the [public monthly bundle](https://rqalpha.readthedocs.io/zh-cn/latest/intro/install.html), use the official HTTPS endpoint for RQAlpha 6.4.2, `https://bundle.assets.ricequant.com/bundles_v4/rqbundle_YYYYMM.tar.bz2`. Try the current Shanghai month, then the previous month if unpublished. A December release may end in November.

Check space for both the archive and extracted data. Allow time for a gigabyte-scale transfer. Use bounded retries and resume only against the same object. Verify completeness and any published digest. Extract only trusted data into a fresh directory with safe path handling, e.g. Python 3.12 `tarfile` with `filter="data"`. RQAlpha loads serialized instrument metadata.

The 6.4.2 CLI uses plain HTTP for `rqalpha download-bundle`. Prefer the HTTPS archive. The command appends `bundle` to the directory passed to `-d` and removes the target before extraction. Never point it at the active data. Reserve `update-bundle` for an existing RQDatac workflow with authorized access.

## Validate and switch

1. On the target filesystem, choose a new disposable validation root outside the live instance. Run `investorch init --root "$CHECK" --json`. Use `investorch config show --root "$CHECK" --json` to locate its bundle directory. Put the candidate there and repeat the overview and symbol checks with `--root "$CHECK"`. Stop this disposable service with `investorch service stop --root "$CHECK" --json` before cleanup, including after validation failures.
2. Require a loadable bundle that improves relevant coverage without losing required history. If validation fails or coverage does not improve, discard the candidate and leave active data intact. Before switching, check `investorch service status --root "$ROOT" --json`. Verify the original target is unchanged and idle, including queued tasks. Coordinate with other users to keep it idle during the switch. Leave active jobs alone.
3. Replace the complete directory at the configured location, preserving path links. Use a directory exchange or briefly rename the old directory while moving the candidate into place. Recheck the original instance with `backtest inspect`. If the switch fails, restore the original directory. Once verified, remove the displaced official cache. Clean up this task's staging files. Keep no backup.
4. Report source, release, observed dates before and after, and remaining gaps. Use one verified release for all comparisons. Run through the supported cutoff if the request allows it. Resolve any change to a fixed interval first. Keep external quotes out of the bundle and report any independent calculation separately from native engine results.
