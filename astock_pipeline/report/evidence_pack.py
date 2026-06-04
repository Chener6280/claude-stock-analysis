from __future__ import annotations

from pathlib import Path

from astock_pipeline.storage.json_store import load_json


def generate_evidence_pack(code: str, name: str, output_dir: Path) -> Path:
    quality_path = output_dir / "quality" / "source_health.json"
    quality = load_json(quality_path) if quality_path.exists() else {}
    raw_dir = output_dir / "data" / "raw"
    lines = [
        "# Evidence Pack",
        "",
        "## 基本信息",
        f"- 代码：{code}",
        f"- 名称：{name}",
        f"- 输出目录：{output_dir}",
        "",
        "## 数据源状态",
    ]
    for source, status in quality.get("source_status", {}).items():
        lines.append(f"- {source}: {status}")

    lines.extend(["", "## 关键事实"])
    for path in sorted(raw_dir.glob("*.json")):
        payload = load_json(path)
        meta = payload.get("meta", {})
        status = meta.get("status")
        source = meta.get("source", path.stem)
        fetched_at = meta.get("fetched_at")
        if status == "success":
            lines.append(f"- source={source}; fetched_at={fetched_at}; confidence=medium; data_file={path.name}")
        else:
            warnings = "; ".join(meta.get("warnings", []) + meta.get("errors", []))
            lines.append(f"- source={source}; status={status}; confidence=low; note={warnings}")

    lines.extend(
        [
            "",
            "## 禁止写法",
            "- 失败数据源相关内容不得写确定性结论。",
            "- 如果公告失败，不得写“近期公告显示……”。",
            "- 如果研报少于 3 篇，不得写“市场一致预期明显……”。",
            "- 如果 Kronos 是 backtest 模式，不得写“模型预测未来……”。",
            "- 所有投资建议类表达必须带免责声明。",
        ]
    )
    path = output_dir / "analysis" / "evidence_pack.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
