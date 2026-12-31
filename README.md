# InvestOrch Skills

[简体中文](README.zh-CN.md)

Four investment workflows you can use directly or install together in local Codex. They use the public `investorch` CLI for Core operations. Reading the guides and running local examples require no model account or prior chat history.

| Skill | What it helps you do |
| --- | --- |
| [investorch](skills/investorch/SKILL.md) | Discover Core, verify an instance, inspect defaults, diagnose data and plan a backup or migration. |
| [investorch-portfolio](skills/investorch-portfolio/SKILL.md) | Record confirmed facts and check Ledger receipts, cash, holdings and paired transfers. |
| [rqalpha-strategy](skills/rqalpha-strategy/SKILL.md) | Check and refresh RQAlpha data, compare daily strategies and verify signals against fills and positions. |
| [qmt-strategy](skills/qmt-strategy/SKILL.md) | Prepare an observation-only Big QMT file and simulate callbacks locally for human review. |

## Ask Codex to install and follow stable releases

Send this message to local Codex. The agent can run the commands for you.

> Install and enable InvestOrch using INSTALL.md from https://github.com/huangyicong0769/investorch-skills. Follow the codex-marketplace release branch. Migrate an existing local ZIP installation while keeping the original folder. Verify the source, version and four Skills.

The [agent instructions](INSTALL.md) use the built-in Codex plugin commands. The agent needs Git, Codex CLI, access to GitHub and permission to update the intended local profile. Open a new local conversation after installation. Install Core separately.

Codex can refresh Git marketplaces at app-server startup. If the desktop stays open, ask the agent to refresh the investorch-skills marketplace and verify the version, then open a new chat. Plugin updates leave Core and business data alone.

## Offline installation

For a fixed version or offline use, download one ZIP and `SHA256SUMS` from the same trusted [GitHub release](https://github.com/huangyicong0769/investorch-skills/releases). These packages contain the same four workflows. Keep any customizations and check for duplicate installations before enabling a copy.

| Package | Use |
| --- | --- |
| `investorch-codex-0.3.0.zip` | Local folder marketplace. Stays on the downloaded version. |
| `investorch-skills-0.3.0.zip` | Portable directories, [manifest](manifest.json), guides and offline study. |

In the download directory, set `ZIP` to the file you chose. Check the digest before extracting. Linux users can substitute `sha256sum -c -` for `shasum -a 256 -c -`. Continue only if the chosen filename reports `OK`.

```sh
ZIP=investorch-codex-0.3.0.zip
awk -v file="$ZIP" '$2 == file {sum=$1; n++} END {if (n==1) print sum "  " file}' SHA256SUMS |
  shasum -a 256 -c -
```

**Portable installation.** Extract the portable ZIP to a new directory. Point your host to the desired subdirectories under `skills/` or copy each directory intact to a location recognized by the host. Preserve references, scripts and assets. Skip the Codex installation below.

### Install the ZIP in local Codex

Use a fresh, permanent directory. Check each command before proceeding. The marketplace root must contain both the hidden `.agents/plugins/marketplace.json` and `plugins/investorch/plugin.json`. If the source name is already taken, inspect it with `codex plugin marketplace list --json` before making changes.

```sh
MARKETPLACE="$HOME/investorch-codex-0.3.0"
mkdir "$MARKETPLACE" && unzip -q "$ZIP" -d "$MARKETPLACE"
codex --version
codex plugin marketplace add "$MARKETPLACE"
codex plugin list --available --marketplace investorch-skills --json
codex plugin add investorch@investorch-skills
codex plugin list --marketplace investorch-skills --json
```

Check for `investorch@investorch-skills`, version `0.3.0`, enabled. On macOS desktop, use the same local Codex profile. After adding the folder with the CLI you can also open Plugins, search for InvestOrch and connect it from the **folder marketplace**. Choose one installation method. The folder and Git sources share a marketplace name. Use only one at a time.

Open a fresh local conversation in any working directory. Give the absolute instance path for Core tasks. Try “Check my InvestOrch environment and existing portfolios without changing anything” or “Prepare and simulate the six-close Big QMT observer locally, without deployment.”

## Requirements and permissions

Install [InvestOrch Core](skills/investorch/references/configuration.md) separately for local records, data and backtests. Check `investorch version --json` for a stable release in `>=0.5.0,<0.6`, schema 1 and the capabilities you need. A desktop process may have a different PATH. Supply the absolute path of a known executable if necessary. The standalone observation example needs Python only. The plugin carries no Core installation, data, account or credentials.

The first business call starts a shared local service for the selected Root. It stays up after the client exits. Check `investorch service status --root "$ROOT" --json` and `investorch doctor --root "$ROOT" --json` before switching environments. The service starts a separate worker for each backtest. See [worker selection](skills/investorch/references/configuration.md) and [offline upgrades and backups](skills/investorch/references/maintenance.md). Core 0.4.1 users can keep the Skills 0.2.1 ZIP until they upgrade Core.

For long runs, add `--detach` to `investorch backtest run` and save the Root and run ID. A later session can [check status, wait, inspect results or cancel the task](skills/rqalpha-strategy/references/operations.md). Leaving a wait lets the job continue. Submission captures the entry source and Core parameters. Keep dependencies, settings and market data stable during execution.

The Skills guide the model. Your host controls command and file access. Grant access to the intended instance or workspace as needed. A tool approval establishes no transaction facts. Check history after an uncertain result and use paired transfers. These workflows record completed trades and simulate strategies. They cannot submit orders.

When a backtest needs missing or newer data, the agent may automatically download and verify the [official monthly bundle](skills/rqalpha-strategy/references/bundle.md) and replace the old official copy without a backup. Actual coverage depends on the instruments and benchmark. Coverage checks, report reviews, pinned snapshots and offline requests skip automatic updates.

## Update, remove or troubleshoot

Ask the agent to [migrate from a ZIP](INSTALL.md#migrate-an-existing-folder) for automatic updates. To pin a previous release, use its verified ZIP. Keep the source folder and local edits. For a manual switch or removal, first remove the plugin.

```sh
codex plugin remove investorch@investorch-skills
```

Only if `investorch-skills` is the dedicated source you added and no other installation needs it, run `codex plugin marketplace remove investorch-skills`. Add the new verified folder and install again. For rollback, use the previous folder or return to a verified portable copy. Open a new conversation and check the same instance read-only. Leave every Core database and user-created file in place.

If discovery fails, check the extracted directory level, hidden index, client version and enabled status. Look for a second manual installation. Preserve local edits and disable duplicates in the host. For missing assets, recheck the ZIP and reinstall from a clean folder. Avoid editing the client cache. See [tested clients and limits](RELEASE.md).

## Try the offline example

Use a trusted, compatible Core wheel in an isolated environment. Set `COLLECTION` to the absolute path of the extracted directory, `WHEEL` to the wheel and `DEMO` to a new output path with an existing parent. Run from an empty working directory with a populated uv cache or a local dependency source. Python, NumPy and h5py come from the Core environment.

```sh
uv run --offline --isolated --no-project --python 3.12 --with "$WHEEL" \
  python -B "$COLLECTION/examples/offline_study.py" "$DEMO"
```

The [example](examples/offline_study.py) creates a fresh instance, records an illustrative purchase, checks its receipt, and compares both supplied momentum strategies over a [synthetic weekday calendar](examples/synthetic_bundle.py). It checks 261 observations per strategy and writes `comparison.csv`, `report.json`, `transcript.jsonl` and `instance/workspace/qmt-observation/qmt_observation.py`. All prices and dates belong to an artificial fixture, including weekdays that fall on exchange holidays. The demonstration establishes local software behavior only.

The study waits for the first run and submits the second in detached mode. It checks separate workers and the shared service, then stops its own service. The report flags RQAlpha's English chart fallback with `font_fallback` on machines without Chinese fonts. Other warnings or errors stop the example.

## Distribution

Version 0.3.0 follows the [source and attribution record](ORIGIN.md). The collection has an independent release cycle. See [release instructions](RELEASE.md), [MITNC-1.1 license](LICENSE), [NOTICE](NOTICE) and [third-party notices](THIRD_PARTY_NOTICES.md).
