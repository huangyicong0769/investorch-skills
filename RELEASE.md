# Releasing InvestOrch Skills

## 0.2.0

The portable archive and the local Codex marketplace ship the same four workflows under one collection tag. The guides now distinguish inspection from changes, proposed trades from confirmed fills, report review from execution, and local observation from broker deployment. The daily research workflow can refresh the configured official RQAlpha bundle before a backtest. Individual Skill versions and file digests are in the [portable manifest](manifest.json).

The Core workflows target stable InvestOrch Core 0.4.x with JSON schema 1. The integration checks use Core 0.4.0. Core, Python, the model and market data are separate installations. See the [installation and rollback guide](README.md) or [中文说明](README.zh-CN.md).

### Qualification scope

| Client | Coverage |
| --- | --- |
| Codex CLI 0.179.0 on macOS and Linux arm64 | Local source registration, installation, four-Skill discovery, resource integrity, a simulated patch, rollback, removal and reinstallation |
| Core 0.4.0 with the portable ZIP and installed plugin on macOS and Linux arm64 | Offline studies, portfolio writes and rejections, recovery, failure handling and post-removal readback |
| Codex CLI 0.179.0 on macOS arm64 | Model-driven tasks in new local conversations, including a follow-up after an interrupted receipt |
| Codex mode in the macOS desktop app 26.1215.41732 | Folder registered by CLI, installation, four enabled Skills, inspection, hypothetical and confirmed trades, duplicate prevention, daily strategy comparison, observation-only QMT, removal and reinstallation |

Model trials used GPT-6.2 Sol on macOS. Outcomes and Skill selection can vary by model and task. Linux checks used a local, offline client without a model account. Cloud tasks, IDEs, remote agents, native Windows Core and other client versions need separate qualification. A GitHub Release supplies a local marketplace. Direct installation from the repository URL and public marketplace discovery are outside this distribution.

Keep a single writer per portfolio. Reconcile an interrupted write before retrying. Do not correct one leg of a paired transfer. Keep working strategy files stable during execution. Simulations use synthetic prices and callbacks. They do not validate broker behavior.

## Build and review

Use Python 3.12 and uv. Compare each Skill directory with the preceding release, including its references, scripts and assets. Bump `metadata.version` only for changed Skills. Set the collection version in `pyproject.toml`, update the lock and regenerate the manifest. Review the compatibility fields, individual hashes and packaged notices.

```sh
uv lock
uv sync --locked --dev
uv run --locked python scripts/package.py refresh
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked python -m unittest discover -s tests -v
```

Commit the reviewed changes. From that clean commit, use a new output directory. The single-archive `build` command remains available for portable consumers in a separate directory.

```sh
OUT="$(mktemp -d)"
uv run --locked python scripts/package.py release "$OUT"
uv run --locked python scripts/package.py verify "$OUT"/investorch-skills-*.zip
uv run --locked python scripts/package.py verify-codex "$OUT"/investorch-codex-*.zip
uv run --locked python scripts/package.py verify-release "$OUT"
(cd "$OUT" && shasum -a 256 -c SHA256SUMS)
```

CI builds twice, compares all three files and saves the verified artifacts. Client jobs verify the downloaded artifacts and use a pinned, checksum-verified Codex CLI. Review any unavailable client or failed job before release.

## Qualify a candidate

Set `CODEX` to a trusted executable and `WHEEL` to a reviewed local Core wheel. The first check uses a disposable client profile without a model login. The other checks need a populated uv cache for offline installation. Each study has its own temporary instance.

```sh
uv run --locked python scripts/smoke_codex.py "$OUT"/investorch-codex-*.zip --codex "$CODEX"
uv run --locked python scripts/smoke.py "$OUT"/investorch-skills-*.zip --core "$WHEEL" --offline
uv run --locked python scripts/qualify_codex.py "$OUT"/investorch-codex-*.zip \
  --codex "$CODEX" --core "$WHEEL" --offline
```

Complete the model and desktop cases in `docs/codex/qualification.md` in the source checkout. Keep redacted evidence with the candidate hashes. Repeat affected tests on changed bytes. A passing offline check alone cannot establish model selection.

## Publish and roll back

1. After review, tag the approved main commit with its matching `vX.Y.Z`. CI passes the actual tag to `release --tag`. Verify that the commit and all three files match the approved candidate. Resolve any difference and repeat affected checks before proceeding.
2. Attach exactly `investorch-skills-V.zip`, `investorch-codex-V.zip` and `SHA256SUMS` to a GitHub Release manually. Include the tested clients, Core contract, limitations, update and removal steps. The workflow has read-only repository access.
3. Download those three published files into a new empty directory. Check their digests against the approved candidate. Run `verify-release`, the client lifecycle check and a read-only instance lookup (A01) from the downloaded package.
4. If a regression appears, remove the plugin and its dedicated source. Reinstall the preceding verified version or restore the user's portable Skill directories. Keep Core data and local edits intact. Publish a new version for corrections.

## 0.1.0

The original portable distribution introduced the `investorch` entry for local settings and retained the three research workflows. It can be used independently of a plugin.
