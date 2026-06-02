# Claude A股股票分析工具包

本仓库整合了 Claude Code 的 A 股股票深度分析工具，包含：

- **stock-analysis** — Claude Code 自定义命令，用于生成个股深度研报（PPT / Word / PDF 三格式输出）
  - 新增：Kronos AI 技术分析与预测、筹码分布分析、策略回测验证、择时信号（RSRS/QRS/HT/HHT+ML）、行为金融因子
- **a-stock-data** — Claude Code Skill，A股全栈数据工具包，覆盖行情/研报/信号/新闻/财务/公告六层数据源
- **tools/** — 配套工具脚本（防弹窗环境、Markdown 转 PPT/Word/PDF、字体隔离、择时信号、筹码分析、行为金融因子、Kronos AI 预测、回测框架）

## 快速安装

```bash
git clone https://github.com/YOUR_USERNAME/claude-stock-analysis.git
cd claude-stock-analysis
./install.sh
```

`install.sh` 默认安装到 `~/.claude/stock-tools/`，并自动配置 `fonts.conf` 中的绝对路径。

## 手动安装

### 1. 安装 Python 依赖

```bash
pip install weasyprint markdown python-pptx python-docx mootdx akshare requests pandas stockstats numpy scikit-learn --break-system-packages

# 如需使用 Kronos AI 预测，还需安装 torch（根据 CUDA 版本选择）
# pip install torch torchvision
```

### 2. 复制 Claude Code 配置

```bash
# 复制 skill
cp -R skills/a-stock-data ~/.claude/skills/

# 复制 command
cp commands/stock-analysis.md ~/.claude/commands/
```

### 3. 复制工具脚本

```bash
mkdir -p ~/.claude/stock-tools
cp -R tools/* ~/.claude/stock-tools/
mkdir -p ~/.claude/stock-tools/fonts
```

### 4. 准备中文字体

将中文字体文件复制到 `~/.claude/stock-tools/fonts/`：

```bash
cp /System/Library/Fonts/PingFang.ttc ~/.claude/stock-tools/fonts/    # macOS 示例
cp /usr/share/fonts/truetype/noto/*.ttf ~/.claude/stock-tools/fonts/  # Linux 示例
```

> **注意**：字体文件体积较大，未包含在本仓库中，请自行准备。常用字体：PingFang（苹方）、STHeiti（华文黑体）、Source Han Sans（思源黑体）。

### 5. 配置 fonts.conf 路径

编辑 `~/.claude/stock-tools/fonts.conf`，将 `__STOCK_TOOLS_DIR__` 替换为实际路径（如果你运行了 `install.sh`，这一步已自动完成）：

```xml
<dir>/Users/YOURNAME/.claude/stock-tools/fonts</dir>
```

### 6. 创建报告输出目录

```bash
mkdir -p ~/stock
```

## 使用方式

在 Claude Code 中输入：

```
/stock-analysis 股票名称 股票代码
```

例如：

```
/stock-analysis 贵州茅台 600519
```

Claude 会自动：
1. 采集实时行情、财务数据、研报、新闻等
2. 生成 18,000-40,000 字的深度研报
3. 输出 PPT、Word、PDF 三种格式到 `~/stock/股票名称/`

## 仓库结构

```
.
├── commands/
│   └── stock-analysis.md          # Claude Code 自定义命令
├── skills/
│   └── a-stock-data/
│       └── SKILL.md               # A股数据工具包 Skill
├── tools/
│   ├── stock_guard.sh             # 防弹窗环境守卫脚本
│   ├── safe_python.sh             # 安全 Python 包装器
│   ├── md_to_ppt.py               # Markdown → PPT
│   ├── md_to_docx.py              # Markdown → Word
│   ├── docx_to_pdf.py             # Word → PDF（无弹窗）
│   ├── md_to_pdf.py               # Markdown → PDF（备用）
│   ├── anti_popup.py              # 弹窗拦截辅助
│   ├── fonts.conf                 # fontconfig 隔离配置
│   ├── rsrs_signal.py             # RSRS 择时信号（光大证券）
│   ├── qrs_signal.py              # QRS 改进版 RSRS（中金公司）
│   ├── ht_signal.py               # HT 希尔伯特变换信号（招商证券）
│   ├── hht_ml_signal.py           # HHT+ML 择时信号（招商证券）
│   ├── timing_signals_summary.py  # 择时信号汇总（RSRS/QRS/HT 共识）
│   ├── chip_factor.py             # 筹码分布因子（广发证券 ASR/CYQK_C/CKDW/PRP）
│   ├── chip_distribution_fetcher.py # 筹码分布数据获取
│   ├── behavior_factors.py        # 行为金融因子（球队硬币/STR/STV）
│   ├── kronos_stock_predict.py    # Kronos AI 预测（AAAI 2026）
│   ├── enhanced_sentiment_fetcher.py # 增强舆情获取
│   ├── collect_structured_enhanced.py # 增强结构化数据采集
│   ├── backtest_strategy.py       # 回测策略框架
│   ├── backtest_runner.py         # 回测执行器
│   ├── backtest_brokerage.py      # 回测经纪商模拟
│   ├── backtest_portfolio.py      # 回测组合管理
│   ├── backtest_datafeed.py       # 回测数据喂入
│   └── backtest_analyzer.py       # 回测绩效分析
├── install.sh                     # 一键安装脚本
└── README.md                      # 本文件
```

## 跨机器同步

本仓库的设计目标就是方便在多台电脑间同步。在新电脑上只需：

```bash
git clone https://github.com/YOUR_USERNAME/claude-stock-analysis.git
cd claude-stock-analysis
./install.sh
# 复制字体文件到 ~/.claude/stock-tools/fonts/
```

## 注意事项

- **macOS 安全弹窗**：工具包已做 fontconfig 隔离，避免 weasyprint 扫描系统字体目录触发 macOS 安全通知。如仍遇到弹窗，请检查 `fonts.conf` 中的路径是否正确。
- **docx2pdf 已禁用**：为避免 Microsoft Word GUI 弹窗，所有脚本已屏蔽 `docx2pdf` 模块，PDF 转换优先使用 `weasyprint` 或 `LibreOffice --headless`。
- **子 Agent 限制**：stock-analysis 明确不使用子 Agent 执行，因为子 Agent 不继承 MCP 工具权限且会触发 macOS TCC 弹窗。

## 数据来源

- 行情：mootdx、腾讯财经 API
- 研报：东方财富 reportapi、akshare、iwencai
- 信号：同花顺热点/北向、百度股市通、龙虎榜、RSRS/QRS/HT/HHT+ML 择时、筹码分布因子、行为金融因子
- 新闻：akshare、财联社
- 财务：mootdx finance、F10
- 公告：巨潮 cninfo
- AI 预测：Kronos 金融 K 线基础模型（需自行安装 Kronos 项目）
- 回测：内置多策略历史回测框架（MA金叉/KDJ/布林带/量能突破/缠论）

## License

MIT
