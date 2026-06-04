# Claude A 股股票分析工具包

本项目是一个面向 A 股单票研究的 Claude Code 工具包。v0.2 的核心变化是把原先的“巨型 prompt 控制流”下沉为可运行、可复现、可审计的 Python pipeline：数据先结构化落盘，再由 Claude 读取证据包生成报告。

> 本项目仅用于投研流程自动化和信息整理，不构成任何投资建议。A 股非官方接口可能存在字段漂移、频控、临时失效和数据口径变化，精确数字必须以落盘证据和原始数据源为准。

## 快速安装

```bash
git clone https://github.com/Chener6280/claude-stock-analysis.git
cd claude-stock-analysis
python3 -m pip install -r requirements.txt
./install.sh
```

开发依赖：

```bash
python3 -m pip install -r requirements-dev.txt
```

Kronos 是可选增强功能，不默认安装：

```bash
python3 -m pip install -r requirements-kronos.txt
```

## 使用方式

直接运行 pipeline：

```bash
python3 -m astock_pipeline run --code 600519 --name 贵州茅台 --output ~/stock/贵州茅台 --skip-kronos
```

如果你连接了 VPN，国内行情和研报接口可能会被系统代理带偏。v0.2 默认让 A 股国内数据源绕过系统代理；如需显式控制：

```bash
# 推荐：连着 VPN 时也让 A 股接口直连
ASTOCK_USE_SYSTEM_PROXY=0 python3 -m astock_pipeline run --code 600519 --name 贵州茅台 --skip-kronos

# 如你的网络必须通过代理访问外网，则改为继承系统代理
python3 -m astock_pipeline run --code 600519 --name 贵州茅台 --skip-kronos --use-system-proxy
```

也可以在 `.env` 或 shell 中设置：

- `ASTOCK_USE_SYSTEM_PROXY=0`：不继承 `HTTP_PROXY/HTTPS_PROXY/ALL_PROXY`
- `ASTOCK_USE_SYSTEM_PROXY=1`：继承系统代理
- `ASTOCK_PROXY_URL=http://127.0.0.1:7890`：手动指定代理，仅在 `ASTOCK_USE_SYSTEM_PROXY=1` 时使用
- `ASTOCK_HTTP_TIMEOUT=10`、`ASTOCK_HTTP_RETRIES=2`：控制超时和重试

也可以分阶段运行：

```bash
python3 -m astock_pipeline collect --code 600519 --name 贵州茅台
python3 -m astock_pipeline analyze --code 600519 --name 贵州茅台
python3 -m astock_pipeline render --code 600519 --name 贵州茅台
```

Claude Code 命令入口仍保留：

```text
/stock-analysis 贵州茅台 600519
```

该命令现在只负责调用 pipeline、读取证据包、生成报告，不再承担完整数据采集控制流。

## 输出结构

```text
~/stock/股票名称/
  data/
    raw/
    normalized/
  quality/
    source_health.json
  analysis/
    evidence_pack.md
    signal_summary.json
    backtest_summary.json
  report/
    report.md
```

所有原始采集结果都带有：

- `meta.source`
- `meta.fetched_at`
- `meta.status`
- `meta.schema_version`
- `meta.warnings`
- `meta.errors`

任一数据源失败不会中断全流程；失败源会进入 `quality/source_health.json`，并在 `analysis/evidence_pack.md` 中提示报告不得写确定性结论。

## 安装脚本做什么

`install.sh` 会真实执行以下动作：

- 创建 `~/.claude/skills`
- 创建 `~/.claude/commands`
- 创建 `~/.claude/stock-tools`
- 复制 `skills/a-stock-data`
- 复制 `commands/stock-analysis.md`
- 复制 `tools/*`
- 安装 `requirements.txt`

脚本不会复制字体文件。字体只需要在本机准备：

- macOS：优先使用 PingFang / STHeiti
- Linux：优先使用 Noto Sans CJK / Source Han Sans

`tools/fonts.conf` 只作为 fontconfig 隔离配置使用，避免文档渲染扫描系统字体时触发 GUI 或安全弹窗。

## 仓库结构

```text
astock_pipeline/        # v0.2 Python pipeline
  collectors/           # 数据源适配器，失败时返回 failed SourceResult
  schemas/              # Pydantic schema
  storage/              # JSON/parquet/sqlite 存储辅助
  quality/              # 数据质量报告
  report/               # evidence pack 和 Markdown 报告
  signals/              # 大盘/行业/个股/实验性信号分组
  backtest/             # 回测摘要与降权规则
  pipeline/             # collect/analyze/render/run 编排
commands/
  stock-analysis.md     # 轻量 Claude Code 入口
  archive/              # v0.1 巨型流程归档
skills/
  a-stock-data/
tools/
  legacy/               # 旧采集脚本暂存
tests/
examples/
```

## 数据源与降级

当前 v0.2 基线包含以下 collector：

- 腾讯行情：实时行情和估值快照，网络失败时记为 `failed`
- 东方财富研报：研报列表，接口无返回时记为 `partial`
- akshare：个股基础信息，依赖安装或接口失败时记为 `failed`
- mootdx、百度、巨潮：先以 `skipped` 形式接入，保留适配器边界，避免报告误写确定性结论

AnySearch、iwencai、Kronos、外部回测服务都属于可选增强功能，不作为基础安装依赖。真实 API key、cookie、模型路径请放在本地环境或 `.env` 中，不要提交到仓库。

## 测试

```bash
ruff check .
pytest
python3 -m astock_pipeline --help
python3 -m astock_pipeline collect --code 600519 --name 贵州茅台 --skip-kronos --skip-backtest
python3 -m astock_pipeline run --code 600519 --name 贵州茅台 --skip-kronos
```

单元测试不依赖真实网络，外部接口通过 mock 或离线模式验证。

## License

MIT
