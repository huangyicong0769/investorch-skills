# InvestOrch Skills

[简体中文](README.zh-CN.md)

Four portable investment workflows for local use. A host can read the files directly. The Core workflows use the public `investorch` command, without a model account, chat history or plug-in.

| Skill | What it helps you do |
| --- | --- |
| [investorch](skills/investorch/SKILL.md) | Discover Core, verify an instance, inspect defaults, diagnose data and plan a backup or migration. |
| [investorch-portfolio](skills/investorch-portfolio/SKILL.md) | Record confirmed facts and check Ledger receipts, cash, holdings and paired transfers. |
| [rqalpha-strategy](skills/rqalpha-strategy/SKILL.md) | Check data, compare daily strategies and verify signals against fills and positions. |
| [qmt-strategy](skills/qmt-strategy/SKILL.md) | Prepare an observation-only Big QMT file and simulate callbacks locally for human review. |

## Use a reviewed copy

Choose a versioned archive and the accompanying `SHA256SUMS` from a trusted release. Verify the digest before unpacking. From a directory containing only that release's files on macOS, use `shasum -a 256 -c SHA256SUMS`. Linux also supports `sha256sum -c SHA256SUMS`. Extract into a new directory. Read [the manifest](manifest.json) for individual versions, paths, file digests and compatibility.

Point the host to the desired directory under `skills/` or copy it intact to a new location recognized by the host. Keep its references, assets and scripts together. Check for an existing copy or local edits first. To upgrade, compare versions and preserve any custom work. This collection installs nothing automatically.

For the Core workflows, verify `investorch version --json` reports stable 0.4.x and JSON schema 1. See [installation instructions](skills/investorch/references/configuration.md). Use the selected instance's absolute root. The observer has a standalone Python check and no broker connection. The host owns authorization. Run only reviewed scripts.

## Try the offline example

Use a trusted, local Core 0.4.0 wheel in an isolated environment. Set `COLLECTION` to the absolute path of the extracted directory, `WHEEL` to the wheel and `DEMO` to a new output path with an existing parent. Run from an empty working directory with a populated uv cache or a local dependency source. Python, NumPy and h5py come from the Core environment.

```sh
uv run --offline --isolated --no-project --python 3.12 --with "$WHEEL" \
  python -B "$COLLECTION/examples/offline_study.py" "$DEMO"
```

The [example](examples/offline_study.py) creates a fresh instance, records an illustrative purchase, checks its receipt, and compares both supplied momentum strategies over a [synthetic weekday calendar](examples/synthetic_bundle.py). It checks 261 observations per strategy and writes `comparison.csv`, `report.json`, `transcript.jsonl` and `instance/workspace/qmt-observation/qmt_observation.py`. All prices and dates belong to an artificial fixture, including weekdays that fall on exchange holidays. The demonstration establishes local software behavior only.

The report flags RQAlpha's English chart fallback with `font_fallback` on machines without Chinese fonts. Other warnings or errors stop the example.

Avoid concurrent writes to one portfolio. Check history after uncertain outcomes, use paired transfers and leave strategy files unchanged during execution. These workflows do not place broker orders.

## Distribution

Version 0.1.0 follows the [source and attribution record](ORIGIN.md). The collection has an independent release cycle. See [release instructions](RELEASE.md), [LICENSE](LICENSE), [NOTICE](NOTICE) and [third-party notices](THIRD_PARTY_NOTICES.md).
