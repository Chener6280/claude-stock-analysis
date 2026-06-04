from __future__ import annotations

from pathlib import Path

from astock_pipeline.report.report_outline import REPORT_SECTIONS
from astock_pipeline.storage.json_store import load_json


def render_report_markdown(code: str, name: str, output_dir: Path) -> Path:
    quality = load_json(output_dir / "quality" / "source_health.json")
    source_lines = [f"- {source}: {status}" for source, status in quality["source_status"].items()]
    warning_lines = [f"- {warning}" for warning in quality.get("critical_warnings", [])]
    lines = [
        "# A 股个股投研备忘录",
        "",
        f"- 股票：{name}（{code}）",
        f"- 数据质量：{quality.get('overall_status', 'unknown')}",
        "- 说明：本文由结构化证据包生成，不构成投资建议。",
        "",
    ]
    for idx, section in enumerate(REPORT_SECTIONS, start=1):
        heading = f"## {idx}. {section}" if section != "附录" else "## 附录"
        lines.extend([heading, ""])
        if section == "核心结论":
            lines.extend(
                [
                    "- 当前版本只输出可审计投研备忘录骨架；强结论需等待关键数据源成功。",
                    "- 所有结论默认按质量报告降权。",
                    "",
                ]
            )
        elif section == "数据覆盖与质量说明":
            lines.extend(source_lines or ["- 尚未发现数据源输出。"])
            lines.extend(["", "降权/失败提示："])
            lines.extend(warning_lines or ["- 暂无 critical warning。"])
            lines.append("")
        elif section == "技术面、择时与回测":
            lines.extend(
                [
                    "- 大盘、行业、个股、实验性信号已在 `analysis/signal_summary.json` 中分开保存。",
                    "- 回测不足或跳过时，不得写策略有效性强结论。",
                    "",
                ]
            )
        elif section == "附录":
            lines.extend(
                [
                    "- 数据源清单见 `quality/source_health.json`。",
                    "- 证据包见 `analysis/evidence_pack.md`。",
                    "- 免责声明：本项目输出仅用于研究流程演示和信息整理，不构成任何投资建议。",
                    "",
                ]
            )
        else:
            lines.extend(["- 待 LLM 基于 evidence pack 补写；不得超出证据包范围。", ""])

    path = output_dir / "report" / "report.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
