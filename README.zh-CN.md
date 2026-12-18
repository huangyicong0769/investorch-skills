# InvestOrch Skills

[English](README.md)

四套可独立阅读和安装的投资研究工作流。使用 Core 的流程仅调用公开的 `investorch` 命令，无需模型账号、已有会话或专用插件。

| Skill | 用途 |
| --- | --- |
| [investorch](skills/investorch/SKILL.md) | 检查 Core 版本、定位实例、读取业务设置、诊断、备份与迁移 |
| [investorch-portfolio](skills/investorch-portfolio/SKILL.md) | 记录已确认的经济事实，核对流水、现金、持仓和成对转账 |
| [rqalpha-strategy](skills/rqalpha-strategy/SKILL.md) | 检查行情覆盖、比较日频策略，按信号核对模拟成交与实际持仓 |
| [qmt-strategy](skills/qmt-strategy/SKILL.md) | 编写大 QMT 观察脚本，在本地模拟回调，供人工审核 |

## 使用

从可信的同一版本取得 ZIP 和 `SHA256SUMS`，先验摘要，再解压至新目录。macOS 可在仅含该发行文件的目录运行 `shasum -a 256 -c SHA256SUMS`，Linux 也可用 `sha256sum -c SHA256SUMS`。[清单](manifest.json) 列出各项版本、路径、逐文件摘要与兼容范围。

让宿主读取 `skills/` 下所需目录，或把该目录完整复制到宿主支持的新位置。保留引用资料、脚本与资产的相对路径。升级前先比较版本并保留自定义内容。归档不会安装、更新或覆盖现有文件。

使用 Core 前先执行 `investorch version --json`，确认稳定版 0.4.x、JSON 契约 1 和所需能力。可查阅[隔离安装示例](skills/investorch/references/configuration.md)。业务操作显式指定目标实例的绝对路径。QMT 观察脚本的本地检查独立运行，无需连接券商。写入和脚本执行沿用宿主授权流程，只执行已审阅的代码。

## 离线演练

把 `COLLECTION` 设为解压目录的绝对路径，`WHEEL` 设为可信的 Core 0.4.0 本地 wheel，`DEMO` 设为尚不存在且父目录已建立的新目录。请在空工作目录执行。离线安装需已有 uv 缓存或本地依赖源。Python、NumPy 和 h5py 由独立 Core 环境提供。

```sh
uv run --offline --isolated --no-project --python 3.12 --with "$WHEEL" \
  python -B "$COLLECTION/examples/offline_study.py" "$DEMO"
```

[演练程序](examples/offline_study.py) 新建临时业务实例，录入一笔虚构交易并查回，使用[合成交易日历与价格](examples/synthetic_bundle.py)对两份动量策略分别核对 261 个观测日，生成 `comparison.csv`、`report.json`、`transcript.jsonl` 和 `instance/workspace/qmt-observation/qmt_observation.py`。合成日历包含实际休市的工作日，结果仅用于验证软件行为。

系统缺少中文字体时，RQAlpha 会改用英文图表，报告用 `font_fallback` 记录这一情况。其他警告或错误会中止示例。

避免多个进程同时写入同一组合。结果不明时先查看流水，组合间转账只做成对操作，回测期间保持策略文件不变。流程不向券商下单。

## 分发

合集 0.1.0 独立发版。参见[来源](ORIGIN.md)、[发布说明](RELEASE.md)、[许可](LICENSE)、[归属](NOTICE)与[第三方声明](THIRD_PARTY_NOTICES.md)。
