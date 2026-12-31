# InvestOrch Skills

[English](README.md)

四套投资研究工作流，可独立阅读，也可作为本地 Codex 插件一次安装。涉及 Core 的操作只使用公开的 `investorch` 命令。阅读材料和运行本地示例无需模型账号或已有会话。

| Skill | 用途 |
| --- | --- |
| [investorch](skills/investorch/SKILL.md) | 检查 Core 版本、定位实例、读取业务设置、诊断、备份与迁移 |
| [investorch-portfolio](skills/investorch-portfolio/SKILL.md) | 记录已确认的经济事实，核对流水、现金、持仓和成对转账 |
| [rqalpha-strategy](skills/rqalpha-strategy/SKILL.md) | 检查和更新 RQAlpha 行情包、比较日频策略，按信号核对模拟成交与实际持仓 |
| [qmt-strategy](skills/qmt-strategy/SKILL.md) | 编写大 QMT 观察脚本，在本地模拟回调，供人工审核 |

## 让 Codex 安装并跟随正式版

把下面这句话发给本机 Codex 即可，无需自己执行命令。

> 请按 https://github.com/huangyicong0769/investorch-skills 仓库的 INSTALL.md 为我安装并启用 InvestOrch，跟踪 codex-marketplace 正式版分支。如果已有本地 ZIP 版，请迁移并保留原目录。核对来源、版本和四个技能。

[Agent 安装步骤](INSTALL.md)使用 Codex 自带的插件管理命令。需要本机已安装 Git 和 Codex CLI，并允许访问 GitHub 和写入当前 Codex 配置。安装后新开本地对话即可使用。Core 另行安装。

Codex 的应用服务启动时会尝试更新 Git 来源。桌面端一直开着时，可以让 Agent “立即刷新 investorch-skills 插件市场并核对版本”，然后新开对话。正式发布只更新插件，Core 版本由你单独管理。

## 离线安装

如需固定版本或离线使用，从同一版 [GitHub Release](https://github.com/huangyicong0769/investorch-skills/releases) 下载一个 ZIP 和 `SHA256SUMS`。两份归档共用四个 Skill。安装前检查是否已有同名副本，保留本地改动。

| 发行包 | 用途 |
| --- | --- |
| `investorch-codex-0.3.0.zip` | Codex 本地文件夹插件源。保留当前版本，不跟随 Git 分支 |
| `investorch-skills-0.3.0.zip` | 通用目录、[清单](manifest.json)、使用指南和离线演练 |

在下载目录将 `ZIP` 设为选中的文件名。Linux 也可将最后一行换成 `sha256sum -c -`。确认对应文件显示 `OK` 后再解压。

```sh
ZIP=investorch-codex-0.3.0.zip
awk -v file="$ZIP" '$2 == file {sum=$1; n++} END {if (n==1) print sum "  " file}' SHA256SUMS |
  shasum -a 256 -c -
```

**通用安装**　将通用 ZIP 解压到新目录。让宿主读取 `skills/` 下所需目录，或将各目录完整复制到宿主识别的位置。保留引用资料、脚本与资源的相对路径，跳过下方的 Codex 安装步骤。

### 从 ZIP 安装到本地 Codex

选用全新且长期保留的目录，逐条确认命令成功。解压根目录应直接包含隐藏的 `.agents/plugins/marketplace.json` 和 `plugins/investorch/plugin.json`。如果已存在同名来源，先用 `codex plugin marketplace list --json` 核对归属。

```sh
MARKETPLACE="$HOME/investorch-codex-0.3.0"
mkdir "$MARKETPLACE" && unzip -q "$ZIP" -d "$MARKETPLACE"
codex --version
codex plugin marketplace add "$MARKETPLACE"
codex plugin list --available --marketplace investorch-skills --json
codex plugin add investorch@investorch-skills
codex plugin list --marketplace investorch-skills --json
```

检查 `investorch@investorch-skills` 版本为 `0.3.0` 且已启用。macOS 桌面端应与 CLI 使用相同的本地 Codex 配置。用 CLI 添加目录后，也可以在「插件」中搜索 InvestOrch，核对「文件夹市场插件」来源后点击「连接」。两种方式任选一种即可。本地 ZIP 和 Git 来源共用同一个市场名，选择一种即可。

在任意工作目录新开本地对话。使用 Core 时请给出目标实例的绝对路径。可以试试“看看我的 InvestOrch 环境和已有组合，先别改任何东西”或“把大 QMT 的六收盘价示例整理成观察脚本，在本地模拟检查，不部署”。

## 依赖与授权

组合、配置和回测需要另行[安装 InvestOrch Core](skills/investorch/references/configuration.md)。用 `investorch version --json` 确认稳定版本在 `>=0.5.0,<0.6` 范围内、JSON 契约 1 和所需能力。桌面端的 PATH 可能不同，找不到命令时可提供已安装程序的绝对路径。独立观察样例只需要 Python。插件不包含 Core、业务数据、账号或凭证。

首次业务调用会为目标实例启动本地常驻服务。关闭会话后，同一实例仍复用原服务。切换 Python 环境前，用 `investorch service status --root "$ROOT" --json` 和 `investorch doctor --root "$ROOT" --json` 核对客户端、服务和回测进程。每次回测都使用独立进程。参见[解释器设置](skills/investorch/references/configuration.md)与[离线升级和备份](skills/investorch/references/maintenance.md)。还在使用 Core 0.4.1 时，可先保留 Skills 0.2.1 的 ZIP 版。

长回测可以在 `investorch backtest run` 时加 `--detach`，保存实例路径和任务 ID。其他会话可[查询、等待、查看结果或取消](skills/rqalpha-strategy/references/operations.md)。结束等待后任务继续运行。提交时保存策略入口源码和 Core 参数，依赖、外部配置和行情需保持稳定。

Skills 为模型提供操作指引。命令和文件访问由宿主管理，按需授权目标实例及工作区。批准执行命令不能替代成交依据。回执不明先查流水，组合间转账只做成对操作。工作流只记录已发生成交、模拟策略，不向券商下单。

回测缺少所需行情时，Agent 可自动下载并验证[官方月度行情包](skills/rqalpha-strategy/references/bundle.md)，替换实例中的旧官方包，不保留备份。实际截止日以标的和基准的日线为准。只查覆盖、审阅报告、使用指定快照或要求离线时不会自动更新。

## 更新、移除与排查

从 ZIP 切换为自动更新可直接让 Agent 按[迁移步骤](INSTALL.md#migrate-an-existing-folder)操作。需要回退时选择旧版已核验的 ZIP。保留原目录和自定义内容。手动更换来源或卸载时，先移除插件。

```sh
codex plugin remove investorch@investorch-skills
```

仅在确认 `investorch-skills` 归本插件专用且没有其他依赖后，执行 `codex plugin marketplace remove investorch-skills`。添加已核验的新目录并重新安装。回退时改用旧版目录，首次发行也可恢复原有通用安装。新开对话，只读核对同一实例。无需恢复、删除或重写业务数据和用户文件。

找不到插件时检查解压层级、隐藏文件、客户端版本和启用状态。遇到同名手工副本，保留本地改动并在宿主内停用重复项。缺少资源时重新核验 ZIP，并从新目录安装，避免直接改缓存。参见[已验收客户端及限制](RELEASE.md)。

## 离线演练

把 `COLLECTION` 设为解压目录的绝对路径，`WHEEL` 设为已核验且兼容的 Core 本地 wheel，`DEMO` 设为尚不存在且父目录已建立的新目录。请在空工作目录执行。离线安装需已有 uv 缓存或本地依赖源。Python、NumPy 和 h5py 由独立 Core 环境提供。

```sh
uv run --offline --isolated --no-project --python 3.12 --with "$WHEEL" \
  python -B "$COLLECTION/examples/offline_study.py" "$DEMO"
```

[演练程序](examples/offline_study.py) 新建临时业务实例，录入一笔虚构交易并查回，使用[合成交易日历与价格](examples/synthetic_bundle.py)对两份动量策略分别核对 261 个观测日，生成 `comparison.csv`、`report.json`、`transcript.jsonl` 和 `instance/workspace/qmt-observation/qmt_observation.py`。合成日历包含实际休市的工作日，结果仅用于验证软件行为。

演练会同步等待第一个任务，异步提交并查回第二个任务，核对共享服务和两个独立进程后停止演练实例的服务。系统缺少中文字体时，RQAlpha 会改用英文图表，报告用 `font_fallback` 记录这一情况。其他警告或错误会中止示例。

## 分发

合集 0.3.0 独立发版。参见[来源](ORIGIN.md)、[发布说明](RELEASE.md)、[MITNC-1.1 许可证](LICENSE)、[归属](NOTICE)与[第三方声明](THIRD_PARTY_NOTICES.md)。
