# Source and attribution

InvestOrch Skills starts from [InvestOrch Agent v0.3.3](https://github.com/huangyicong0769/investorch-agent/tree/4cd79ca78b21941590625d10b3be793cdc2961ee) at commit `4cd79ca78b21941590625d10b3be793cdc2961ee`. The original repository retains its Git history. This repository has an independent release history.

Original paths below are relative to `src/investorch/resources/skills/`.

| Upstream | Destination | Adaptation |
| --- | --- | --- |
| `investorch-portfolio/` 1.1.0 | `skills/investorch-portfolio/` | Ledger workflows and the worked purchase |
| `rqalpha-strategy/` 1.0.9 | `skills/rqalpha-strategy/` | Daily simulation, diagnostics and both momentum assets |
| `qmt-strategy/` 1.1.0 | `skills/qmt-strategy/` | Built-in client reference and the observation-only example |
| `investorch-configuration/` 1.3.2 | `skills/investorch/` | New entry point for Core paths, settings, diagnostics and backups |

The initial snapshot imports the ten files in the first three directories unchanged. Subsequent changes separate portable research decisions from execution instructions, replace product-specific calls and move versions into the `metadata` map. The strategy files retain their original calculations. Host configuration, credential management, installation and review remain with their respective hosts.

The [original license](https://github.com/huangyicong0769/investorch-agent/blob/4cd79ca78b21941590625d10b3be793cdc2961ee/LICENSE) was Apache-2.0. The current collection uses [MITNC-1.1](LICENSE) and retains the contributors’ attribution in [NOTICE](NOTICE). No model settings, user installations, accounts, market data feeds or release credentials are included.
