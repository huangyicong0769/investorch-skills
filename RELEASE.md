# Releasing InvestOrch Skills

## 0.3.0

Both the portable collection and the Codex plugin now use [MIT + No Capture (MITNC-1.1)](LICENSE) for InvestOrch content. [Third-party terms](THIRD_PARTY_NOTICES.md) remain unchanged.

Use stable InvestOrch Core `>=0.5.0,<0.6` with JSON schema 1, `service` and `backtest_tasks`. This collection adds shared-service discovery, worker verification, offline upgrade instructions and cross-session backtest tracking. A lost receipt calls for readback before another write. Position transfers still take quantity with Core-derived cost. Big QMT observation remains independent of Core.

The portable study exercises a synchronous run and a detached run on a single synthetic instance. Verify both archives against a local Core candidate using the steps below. Run the separate cross-session model trial in `docs/codex/qualification.md` with the actual installed plugin. The earlier client results below apply to their recorded releases.

## 0.2.1

Use stable InvestOrch Core `>=0.4.1,<0.5` with JSON schema 1. Position transfers take the instrument and quantity. Core derives the cost and reports it on both ledger entries. The daily research workflow checks the RQAlpha environment, initialized settings and registered fee models against the request and fills. The offline study verifies the stored observation on readback. QMT remains observation-only.

## 0.2.0

The Git marketplace and both ZIPs ship the same four workflows under one collection tag. Ask a local Codex agent to [install the plugin and follow stable releases](INSTALL.md). The guides now distinguish inspection from changes, proposed trades from confirmed fills, report review from execution, and local observation from broker deployment. The daily research workflow can refresh the configured official RQAlpha bundle before a backtest. Individual Skill versions and file digests are in the [portable manifest](manifest.json).

The Core workflows target stable InvestOrch Core 0.4.x with JSON schema 1. The integration checks use Core 0.4.0. Core, Python, the model and market data are separate installations. See the [installation and rollback guide](README.md) or [中文说明](README.zh-CN.md).

### Qualification scope

| Client | Coverage |
| --- | --- |
| Codex CLI 0.179.0 on macOS and Linux arm64 | Local source registration, installation, four-Skill discovery, resource integrity, a simulated patch, rollback, removal and reinstallation |
| Core 0.4.0 with the portable ZIP and installed plugin on macOS and Linux arm64 | Offline studies, portfolio writes and rejections, recovery, failure handling and post-removal readback |
| Codex CLI 0.179.0 on macOS arm64 with a local Git remote | Agent installation, migration from a folder, repeat setup, unavailable branch and automatic update on app-server startup |
| Codex CLI 0.179.0 on macOS arm64 | Model-driven tasks in new local conversations, including a follow-up after an interrupted receipt |
| Codex mode in the macOS desktop app 26.1215.41732 | Folder registered by CLI, installation, four enabled Skills, inspection, hypothetical and confirmed trades, duplicate prevention, daily strategy comparison, observation-only QMT, removal and reinstallation |

Model trials used GPT-6.2 Sol on macOS. Outcomes and Skill selection can vary by model and task. Linux checks used a local, offline client without a model account. Cloud tasks, IDEs, remote agents, native Windows Core and other client versions need separate qualification. The Git source follows the dedicated `codex-marketplace` branch. ZIP installations keep their local source. Public directory discovery is outside this distribution.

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

1. After review, tag the approved main commit with the matching `vX.Y.Z`. Check tag CI, including both clients, and compare its three files with the approved build.
2. Attach exactly `investorch-skills-X.Y.Z.zip`, `investorch-codex-X.Y.Z.zip` and `SHA256SUMS` to a draft GitHub Release. Publish it as a stable release from GitHub or an authorized maintainer CLI. Publishing with a workflow's own [GITHUB_TOKEN](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow) normally suppresses follow-up release events.
3. Check **Publish Codex marketplace**. Only the release job has repository contents write access. It checks the published release, tag and default-branch ancestry, downloads the assets and verifies them against the tagged source. Drafts, pre-releases and tag pushes alone do not advance the branch.
4. Verify the new `codex-marketplace` tip and compare its complete tracked tree with the Codex ZIP, including the hidden marketplace index. Use a fresh profile to check [installation](INSTALL.md), four enabled Skills and the released version. Repeat the read-only instance lookup on a test instance.

The first publish creates an independent branch. Later releases add fast-forward commits. Duplicate events for the same content are harmless. Older releases cannot move the branch back. A changed plugin with an existing version needs a new release. For a failed transfer, check the assets and rerun the failed job. If a release needs a correction, publish a higher patch version. Users can switch to a verified local ZIP to pin an older version. Preserve their Core data and local edits.

## 0.1.0

The original portable distribution introduced the `investorch` entry for local settings and retained the three research workflows. It can be used independently of a plugin.
